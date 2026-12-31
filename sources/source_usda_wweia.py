"""USDA What We Eat in America (WWEIA) food categories source for
term_harvester.py.

WWEIA, the dietary interview part of NHANES, sorts every food and beverage
reported in the survey into WWEIA food categories, each with a
4-digit number (1002 "Milk, whole", 3602 "Pizza", 9999 "Not included in a
food category").  The USDA Agricultural Research Service (ARS), Food Surveys
Research Group, publishes them per survey cycle on its WWEIA Food Categories
page (CATEGORIES_PAGE), and FoodData Central (FDC) ships the current list as
wweia_food_category.csv in its Survey (FNDDS) download.  Every FNDDS food
code belongs to one category (FDC's survey_fndds_food.csv, column
wweia_category_number, and ARS's "FNDDS codes linked to WWEIA Food Categories"
workbooks), so an FNDDS module can point its foods at these values.

Files
-----
Two files make one source, both kept in sources/{key}.zip:

  wweia_food_category.csv   FDC's table (wweia_food_category,
                            wweia_food_category_description): the codes and
                            their names.  -f takes it out of FDC's survey zip
                            (FDC_SURVEY_URL); only this member is kept.
  wweia_<cycle>.pdf         ARS's "WWEIA Food Categories <cycle>" table (one
                            per survey cycle in cycles:), the only file that
                            shows the hierarchy: group headings in capitals
                            (MILK AND DAIRY), subgroup headings (Flavored
                            Milk), then "<code> <name> <FNDDS codes> <day 1>
                            <day 2>" rows.  Reading it needs pypdf.

The first cycle in the entry's cycles: (default CURRENT_CYCLE) is the current
list; any older cycle's PDF only adds the categories that are not in the
current one, as status obsolete.

-a takes the word WWEIA (or USDA_WWEIA), the ARS page URL, FDC's survey zip
URL, or a saved copy of the survey zip, of wweia_food_category.csv or of a
category PDF; a saved file is added to sources/{key}.zip next to the files
already there (a PDF replaces the one of the same cycle).

Enum
----
One enum, USDA_WWEIA_Food_Category: group > subgroup > category by is_a,
in the PDF's order.  Categories are keyed by their number as a CURIE,
wweia:1002.  When the PDF is parsed, groups and subgroups (which have no
numbers) are keyed by name slug (wweia:Milk_and_Dairy, wweia:Flavored_Milk).
When the built-in fallback hierarchy is used instead (no PDF available),
groups are keyed by their leading digit (wweia:1) and subgroups by their
first two digits (wweia:10, wweia:12, …).  A subgroup with its group's own
name (FATS AND OILS > Fats and Oils) adds no level, so its categories sit
under the group.  The prefix is a term-harvester stub (PREFIX_URL); USDA has
no page per category.  No value has a meaning.

Each value: title = name (FDC's description for a category; a different
name in the current PDF goes to aliases); annotation wweia_level (group or
subgroup only; categories have none); an obsolete category also has
wweia_last_cycle.  A code in the CSV that the PDF does not place sits at
the top with a warning.

-c also writes sources/{key}_hierarchy.tsv (code, name, subgroup, group,
cycle, from the PDFs) for review.  When the PDF cannot be read the right way,
an edited copy named in the entry's hierarchy_file: is read in its place.

include.concepts / minus.concepts are value keys (a group or subgroup keeps
or drops its branch), applied at -c like ASFIS's.

Public API used by term_harvester.py:
    process_usda_wweia_source(key, source, config_file=MENU_CONFIG)
    fetch_usda_wweia_source(key, source, config_file)
    match_usda_wweia(url, config_file)
"""

import csv
import datetime
import io
import os
import re
import sys
import urllib.parse
import urllib.request
import zipfile

import yaml

from source_utils import (
    BROWSER_HEADERS,
    IndentedDumper,
    MENU_CONFIG,
    keys_from_minus,
    log_extraction,
    make_config_schema,
    make_source_entry,
    update_source_config,
    write_config,
)
from source_asfis import filter_branches

CONTENT_TYPE = "USDA_WWEIA"
DEFAULT_KEY = "USDA_WWEIA"
ENUM = "USDA_WWEIA_Food_Category"
PREFIX = "wweia"
PREFIX_URL = "https://github.com/ClimateSmartAgCollab/term-harvester/USDA_WWEIA_Food_Category/"
PREFIXES = {PREFIX: PREFIX_URL}

CATEGORIES_PAGE = "https://www.ars.usda.gov/Services/docs.htm?docid=23429"
WWEIA_PAGE = "https://www.ars.usda.gov/Services/docs.htm?docid=18354"
FDC_PAGE = "https://fdc.nal.usda.gov/download-datasets"
FDC_SURVEY_URL = ("https://fdc.nal.usda.gov/fdc-datasets/"
                  "FoodData_Central_survey_food_csv_2024-10-31.zip")
LICENSE = "https://creativecommons.org/publicdomain/zero/1.0/"
LICENSE_NOTE = (
    "WWEIA and FoodData Central are works of the USDA Agricultural Research "
    "Service, in the public domain in the United States; data.gov lists the "
    "WWEIA database under CC0 1.0 (doi:10.15482/USDA.ADC/1178144).")

_ARS_PDF = "https://www.ars.usda.gov/ARSUserFiles/80400530/pdf/"
# ARS's "WWEIA Food Categories <cycle>" table per survey cycle, newest first
# (the PDF with group and subgroup headings and category numbers, not the
# shorter "List of WWEIA Food Categories", which has no numbers).
CYCLES = {
    "2021-2023": _ARS_PDF + "2123/Food_categories_August 2021-August 2023.pdf",
    "2017-2020": _ARS_PDF + "1720/Food_Categories_2017-March 2020 Prepandemic.pdf",
    "2017-2018": _ARS_PDF + "1718/Food_categories_2017-2018.pdf",
    "2015-2016": _ARS_PDF + "1516/Food_categories_2015-2016.pdf",
    "2013-2014": _ARS_PDF + "1314/Food_categories_2013-2014.pdf",
    "2011-2012": _ARS_PDF + "1112/Food_categories_2011-2012.pdf",
    "2009-2010": _ARS_PDF + "0910/Food_categories_2009-2010.pdf",
    "2007-2008": _ARS_PDF + "0708/Food_categories_2007-2008.pdf",
}
CURRENT_CYCLE = "2021-2023"
CSV_MEMBER = "wweia_food_category.csv"

_PAGE_RE = re.compile(r"^https?://(?:www\.)?ars\.usda\.gov/Services/docs\.htm\?docid=23429$", re.I)
_SURVEY_RE = re.compile(r"FoodData_Central_survey_food_csv[^/]*\.zip$", re.I)
_SURVEY_DATE_RE = re.compile(r"survey_food_csv_\s*(\d{4}-\d{2}-\d{2})", re.I)


def curie(local):
    return f"{PREFIX}:{local}"


def local_id(key):
    return key.split(":", 1)[1] if key.startswith(PREFIX + ":") else key


# ---------------------------------------------------------------------------
# Reading the files
# ---------------------------------------------------------------------------

def _clean(text):
    return re.sub(r"\s+", " ", (text or "").replace("\u00a0", " ")).strip()


def read_category_csv(data):
    """{code: description} from FDC's wweia_food_category.csv (bytes or text).
    The code column is wweia_food_category (or ..._code), the name column
    wweia_food_category_description."""
    if isinstance(data, bytes):
        data = data.decode("utf-8-sig", errors="replace")
    rows = list(csv.DictReader(io.StringIO(data)))
    out = {}
    if not rows:
        return out
    cols = {c.strip().lower(): c for c in rows[0]}
    code_col = next((cols[c] for c in ("wweia_food_category", "wweia_food_category_code",
                                        "wweia_category_code", "wweia_category_number", "code") if c in cols), None)
    desc_col = next((cols[c] for c in cols if c.endswith("description")), None)
    if not code_col or not desc_col:
        raise ValueError(f"no code/description columns in {list(rows[0])}")
    for r in rows:
        code = _clean(r.get(code_col)).split(".")[0]
        if code.isdigit():
            out[code.zfill(4)] = _clean(r.get(desc_col))
    return out


def _cycle_from_text(text, fallback=""):
    """'2021-2023' from a title like 'Food Categories August 2021 - August
    2023' or a file name like 'Food_categories_2017-2018.pdf'."""
    years = re.findall(r"(?<!\d)((?:19|20)\d{2})(?!\d)", text or "")
    if len(years) >= 2:
        return f"{years[0]}-{years[1]}"
    return fallback


def pdf_lines(data):
    """Text lines of a PDF (bytes), page by page."""
    try:
        import pypdf
    except ImportError:
        raise RuntimeError("reading the WWEIA category PDF needs pypdf (pip install pypdf)")
    reader = pypdf.PdfReader(io.BytesIO(data))
    lines = []
    for page in reader.pages:
        lines.extend((page.extract_text() or "").splitlines())
    return lines


_CODE_ROW_RE = re.compile(r"^(\d{4})\s*(\D.*)$")
_NUMBER_RE = re.compile(r"^(?:\d[\d,]*|[*\u2020\u2021\u2014\u2013-]+|n/?a)$", re.I)
_BOILERPLATE_RE = re.compile(
    r"what we eat|food categor|food surveys|research service|department of|"
    r"\bcodes?\d*\b|\bday\s*\d|source|citation|www\.|https?:|nhanes|fndds|"
    r"page \d|reported|number of|individuals|beltsville|survey", re.I)
_SMALL_WORDS = {"and", "or", "of", "the", "a", "an", "in", "to", "with", "for"}


def _strip_counts(name):
    """'Milk, whole 7 1,239 1,030' -> 'Milk, whole' (drops up to three
    trailing count columns)."""
    toks = name.split()
    n = 0
    while toks and n < 3 and _NUMBER_RE.match(toks[-1]):
        toks.pop()
        n += 1
    return " ".join(toks)


def _is_group(line):
    letters = re.sub(r"[^A-Za-z]", "", line)
    return (len(letters) >= 4 and letters.isupper() and not re.search(r"\d", line)
            and not _BOILERPLATE_RE.search(line) and len(line) <= 60
            and letters not in ("WWEIA", "NHANES", "FNDDS", "USDA"))


def _is_subgroup(line):
    return (bool(re.match(r"^(?:[A-Z]|\d+% )", line)) and re.search(r"[A-Za-z]{3}", line)
            and len(line) <= 60 and not line.endswith((".", ":"))
            and not _BOILERPLATE_RE.search(line) and not _is_group(line))


def group_title(text):
    """MILK AND DAIRY -> Milk and Dairy."""
    words = _clean(text).lower().split(" ")
    return " ".join(w if (i and w in _SMALL_WORDS) else
                    "-".join(p[:1].upper() + p[1:] for p in w.split("-"))
                    for i, w in enumerate(words))


def parse_category_pdf_lines(lines):
    """[(code, name, subgroup, group)] in the PDF's order.

    A capitalised heading starts a group; a short heading in title case
    starts a subgroup (a heading that looks like page boilerplate keeps the
    current one, so a subgroup carries over a page break); a line that starts
    with a 4-digit number is a category, its count columns dropped (pypdf may
    also give the number, the name and each count on lines of their own); a
    line after it that starts in lower case, or follows a name ending in a
    comma or "and", continues its name."""
    rows, group, subgroup, pending = [], "", "", None
    for raw in lines:
        line = _clean(raw)
        if not line:
            continue
        if re.fullmatch(r"\d{4}", line):          # a code alone; its name follows
            pending = line
            continue
        if all(_NUMBER_RE.match(t) for t in line.split()):
            continue                              # count columns, page numbers
        m = _CODE_ROW_RE.match(line)
        if m or (pending and not _is_group(line)):
            code, name = (m.group(1), m.group(2)) if m else (pending, line)
            pending = None
            name = _strip_counts(name)
            if name:
                rows.append([code, name, subgroup, group])
            continue
        pending = None
        if rows and (line[:1].islower() or re.search(r"(,|\band|&)$", rows[-1][1])) \
                and not _is_group(line):
            rows[-1][1] = _strip_counts(rows[-1][1] + " " + line)
            continue
        if _is_group(line):
            group, subgroup = group_title(line), ""
        elif _is_subgroup(line):
            subgroup = line
    return [tuple(r) for r in rows]


def read_category_pdf(data, name=""):
    """(cycle, rows) for one ARS category PDF."""
    lines = pdf_lines(data)
    titles = [l for l in lines[:12] if re.search(r"food categor", l, re.I)]
    cycle = (next((c for c in map(_cycle_from_text, titles) if c), "")
             or _cycle_from_text(name)
             or _cycle_from_text(" ".join(_clean(l) for l in lines[:6])))
    return cycle, parse_category_pdf_lines(lines)


def read_hierarchy_tsv(path):
    """[(code, name, subgroup, group, cycle)] from a hierarchy TSV
    (the columns -c writes to sources/{key}_hierarchy.tsv)."""
    with open(path, encoding="utf-8") as f:
        return [(r["code"].zfill(4), r["name"], r.get("subgroup", ""), r.get("group", ""),
                 r.get("cycle", ""))
                for r in csv.DictReader(f, delimiter="\t") if (r.get("code") or "").strip()]


def write_hierarchy_tsv(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["code", "name", "subgroup", "group", "cycle"])
        w.writerows(rows)


def read_zip(zip_path):
    """(categories {code: description}, {cycle: rows}, fdc_release)."""
    cats, pdfs, release = {}, {}, ""
    with zipfile.ZipFile(zip_path) as z:
        for info in z.infolist():
            base = os.path.basename(info.filename)
            if base.lower() == CSV_MEMBER:
                cats = read_category_csv(z.read(info))
            elif base.lower().endswith(".pdf"):
                try:
                    cycle, rows = read_category_pdf(z.read(info), base)
                except Exception as e:
                    print(f"  Warning: {zip_path}: {base} not read: {e}", file=sys.stderr)
                    continue
                m = re.match(r"wweia_(\d{4}-\d{4})\.pdf$", base)
                cycle = (m.group(1) if m else "") or cycle or base
                pdfs[cycle] = rows
            elif base.lower() == "fdc_release.txt":
                release = z.read(info).decode().strip()
    return cats, pdfs, release


# ---------------------------------------------------------------------------
# Enum
# ---------------------------------------------------------------------------

def _slug(text):
    return re.sub(r"_+", "_", re.sub(r"[^A-Za-z0-9]+", "_", text)).strip("_")


def build_values(cats, hierarchy, current):
    """Permissible values in tree order.

    cats: {code: FDC description} (may be empty, then the PDF names are used)
    hierarchy: [(code, name, subgroup, group, cycle[, grp_key[, sub_key]])],
    the current cycle's rows first, then older cycles' rows in cycle order
    (newest first).  The optional grp_key and sub_key override the slug-based
    CURIE local for group and subgroup headings (used by _fallback_hierarchy_rows
    to give numeric keys like "1", "10")."""
    pvs, used = {}, {}
    level_of = {}

    def heading_key(title, level, key_override=None):
        raw = key_override if key_override is not None else _slug(title)
        k = curie(raw)
        if k in pvs and level_of.get(k) != level:
            k = curie(raw + "_" + level)
        return k

    def add_heading(title, level, parent, cycle=None, key_override=None):
        k = heading_key(title, level, key_override)
        if k not in pvs:
            pv = {"title": title}
            if parent:
                pv["is_a"] = parent
            if cycle:                     # only in an older cycle
                pv["status"] = "obsolete"
            pv["annotations"] = {"wweia_level": level}
            if cycle:
                pv["annotations"]["wweia_last_cycle"] = cycle
            pvs[k] = pv
            level_of[k] = level
        return k

    def parent_of(subgroup, group, cycle=None, grp_key=None, sub_key=None):
        g = add_heading(group, "group", None, cycle, grp_key) if group else None
        if subgroup and _clean(subgroup).casefold() != _clean(group).casefold():
            return add_heading(subgroup, "subgroup", g, cycle, sub_key)
        return g

    placed, via_old = set(), []
    for code, name, subgroup, group, cycle, *extra in hierarchy:
        grp_key = extra[0] if extra else None
        sub_key = extra[1] if len(extra) > 1 else None
        if code in placed:
            continue
        old = cycle != current and code not in cats
        if cycle != current and code in cats:
            via_old.append(code)          # a current code only an older PDF places
        parent = parent_of(subgroup, group, cycle if old else None, grp_key, sub_key)
        title = cats.get(code) or name
        pv = {"title": title}
        if parent:
            pv["is_a"] = parent
        if name and name != title and not old:
            pv["aliases"] = [name]
        if old:
            pv["status"] = "obsolete"
            pv["annotations"] = {"wweia_last_cycle": cycle}
        pvs[curie(code)] = pv
        placed.add(code)
    unplaced = [c for c in sorted(cats) if c not in placed]
    for code in unplaced:
        pvs[curie(code)] = {"title": cats[code]}
    return tree_order(pvs), unplaced, via_old


def tree_order(pvs):
    """pvs with each value right after its siblings under the same parent
    (first-seen order), so older cycles' values sit in their branch."""
    kids, roots = {}, []
    for k, pv in pvs.items():
        p = pv.get("is_a")
        (kids.setdefault(p, []) if p in pvs else roots).append(k)
    out = {}

    def visit(k):
        out[k] = pvs[k]
        for c in kids.get(k, []):
            visit(c)
    for k in roots:
        visit(k)
    return out


# Built-in fallback hierarchy for when no ARS category PDF can be parsed.
# Each entry: (group_title, group_code, subgroup_title, subgroup_code,
#              range_min, range_max)
# group_code  = first digit of category codes  (e.g. "1" for all 1xxx codes)
# subgroup_code = first two digits              (e.g. "10", "12", ...)
# range_min/max are inclusive 4-digit integers.
# Derived from the ARS WWEIA Food Categories 2021–2023 report.
_FALLBACK_HIERARCHY = [
    # Group 1: Milk and Dairy (1xxx)
    ("Milk and Dairy",             "1",  "Milk",                                   "10", 1000, 1099),
    ("Milk and Dairy",             "1",  "Flavored Milk",                          "12", 1200, 1299),
    ("Milk and Dairy",             "1",  "Dairy Drinks",                           "14", 1400, 1499),
    ("Milk and Dairy",             "1",  "Cheese",                                 "16", 1600, 1699),
    ("Milk and Dairy",             "1",  "Yogurt",                                 "18", 1800, 1899),
    ("Milk and Dairy",             "1",  "Plant-based Dairy",                      "19", 1900, 1999),
    # Group 2: Protein Foods (2xxx)
    # red meat 20xx, poultry 22xx, fish/shellfish 24xx, eggs 25xx,
    # cured meats 26xx, plant proteins 28xx
    ("Protein Foods",              "2",  "Red Meat",                               "20", 2000, 2099),
    ("Protein Foods",              "2",  "Poultry",                                "22", 2200, 2299),
    ("Protein Foods",              "2",  "Fish and Shellfish",                     "24", 2400, 2499),
    ("Protein Foods",              "2",  "Eggs",                                   "25", 2500, 2599),
    ("Protein Foods",              "2",  "Cured Meats",                            "26", 2600, 2699),
    ("Protein Foods",              "2",  "Plant Proteins",                         "28", 2800, 2899),
    # Group 3: Mixed Dishes (3xxx)
    # meat dishes 30xx, bean/veg 31xx, grain 32xx, Asian 34xx,
    # Mexican 35xx, pizza 36xx, sandwiches 37xx, soups 38xx
    ("Mixed Dishes",               "3",  "Meat, Poultry, and Seafood Mixed Dishes","30", 3000, 3099),
    ("Mixed Dishes",               "3",  "Bean and Vegetable Dishes",              "31", 3100, 3199),
    ("Mixed Dishes",               "3",  "Grain-based Dishes",                     "32", 3200, 3299),
    ("Mixed Dishes",               "3",  "Asian Dishes",                           "34", 3400, 3499),
    ("Mixed Dishes",               "3",  "Mexican Dishes",                         "35", 3500, 3599),
    ("Mixed Dishes",               "3",  "Pizza",                                  "36", 3600, 3699),
    ("Mixed Dishes",               "3",  "Sandwiches",                             "37", 3700, 3799),
    ("Mixed Dishes",               "3",  "Soups",                                  "38", 3800, 3899),
    # Group 4: Grains (4xxx)
    # cooked grains 40xx, breads 42xx, quick breads 44xx,
    # RTE cereals 46xx, hot cereals 48xx
    ("Grains",                     "4",  "Cooked Grains, Pasta, and Rice",         "40", 4000, 4099),
    ("Grains",                     "4",  "Breads, Rolls, and Tortillas",           "42", 4200, 4299),
    ("Grains",                     "4",  "Quick Breads and Bread Products",        "44", 4400, 4499),
    ("Grains",                     "4",  "Ready-to-eat Cereals",                   "46", 4600, 4699),
    ("Grains",                     "4",  "Hot Cereals and Grits",                  "48", 4800, 4899),
    # Group 5: Snacks and Sweets (5xxx)
    # chips/popcorn 50xx, crackers 52xx, bars 54xx,
    # sweet bakery 55xx, candy 57xx, frozen/gelatin desserts 58xx
    ("Snacks and Sweets",          "5",  "Chips, Pretzels, and Popcorn",           "50", 5000, 5099),
    ("Snacks and Sweets",          "5",  "Crackers",                               "52", 5200, 5299),
    ("Snacks and Sweets",          "5",  "Snack/Meal Bars",                        "54", 5400, 5499),
    ("Snacks and Sweets",          "5",  "Sweet Bakery Products",                  "55", 5500, 5599),
    ("Snacks and Sweets",          "5",  "Candy",                                  "57", 5700, 5799),
    ("Snacks and Sweets",          "5",  "Frozen Desserts",                        "58", 5800, 5899),
    # Group 6: Fruit and Vegetables (6xxx)
    # fruit 60xx, vegetables 64xx, white potatoes 68xx
    ("Fruit and Vegetables",       "6",  "Fruit",                                  "60", 6000, 6099),
    ("Fruit and Vegetables",       "6",  "Vegetables",                             "64", 6400, 6499),
    ("Fruit and Vegetables",       "6",  "White Potatoes",                         "68", 6800, 6899),
    # Group 7: Beverages and Water (7xxx)
    # 100% juice 70xx, diet 71xx, sweetened/smoothies 72xx,
    # coffee/tea 73xx, alcoholic 75xx, plain water 77xx, flavored water 78xx
    ("Beverages and Water",        "7",  "100% Juice",                             "70", 7000, 7099),
    ("Beverages and Water",        "7",  "Diet Beverages",                         "71", 7100, 7199),
    ("Beverages and Water",        "7",  "Sweetened Beverages and Drinks",         "72", 7200, 7299),
    ("Beverages and Water",        "7",  "Coffee and Tea",                         "73", 7300, 7399),
    ("Beverages and Water",        "7",  "Alcoholic Beverages",                    "75", 7500, 7599),
    ("Beverages and Water",        "7",  "Plain Drinking Water",                   "77", 7700, 7799),
    ("Beverages and Water",        "7",  "Flavored and Enhanced Water",            "78", 7800, 7899),
    # Group 8: Fats, Condiments, and Sugars (8xxx)
    # fats/oils 80xx, condiments/sauces 84xx, sugars 88xx
    ("Fats, Condiments, and Sugars", "8", "Fats and Oils",                         "80", 8000, 8099),
    ("Fats, Condiments, and Sugars", "8", "Condiments, Sauces, and Gravies",       "84", 8400, 8499),
    ("Fats, Condiments, and Sugars", "8", "Sugars and Sweets",                     "88", 8800, 8899),
    # Group 9: Baby Foods and Infant Formulas (9xxx)
    # baby foods 90xx, baby drinks 92xx, formula 94xx, human milk 96xx,
    # nutritional powders 98xx, uncategorized 9999
    ("Baby Foods and Infant Formulas", "9", "Baby Foods",                          "90", 9000, 9099),
    ("Baby Foods and Infant Formulas", "9", "Baby Drinks",                         "92", 9200, 9299),
    ("Baby Foods and Infant Formulas", "9", "Infant Formula and Supplements",      "94", 9400, 9499),
    ("Baby Foods and Infant Formulas", "9", "Human Milk",                          "96", 9600, 9699),
    ("Baby Foods and Infant Formulas", "9", "Nutritional Powders",                 "98", 9800, 9899),
    ("Baby Foods and Infant Formulas", "9", "Uncategorized",                       "99", 9999, 9999),
]


def _fallback_hierarchy_rows(cats, cycle):
    """(code, name, subgroup_title, group_title, cycle, group_code, subgroup_code)
    rows from _FALLBACK_HIERARCHY for all codes in cats.  The extra group_code and
    subgroup_code fields give numeric CURIEs (wweia:1, wweia:10, …) rather than
    name slugs (wweia:Milk_and_Dairy)."""
    rows = []
    for code, name in sorted(cats.items()):
        n = int(code)
        placed = False
        for grp_title, grp_code, sub_title, sub_code, lo, hi in _FALLBACK_HIERARCHY:
            if lo <= n <= hi:
                rows.append((code, name, sub_title, grp_title, cycle, grp_code, sub_code))
                placed = True
                break
        if not placed:
            rows.append((code, name, "", "", cycle))
    return rows


def _hierarchy_rows(source, pdfs, cycles, cats=None, current=None):
    """Hierarchy rows (code, name, subgroup, group, cycle), current cycle first."""
    if source.get("hierarchy_file"):
        return read_hierarchy_tsv(source["hierarchy_file"])
    if not pdfs and cats:
        cycle = current or (cycles[0] if cycles else CURRENT_CYCLE)
        return _fallback_hierarchy_rows(cats, cycle)
    rows = []
    for cycle in cycles:
        rows.extend((c, n, s, g, cycle) for c, n, s, g in pdfs.get(cycle, []))
    for cycle in sorted(set(pdfs) - set(cycles), reverse=True):   # PDFs added by -a
        rows.extend((c, n, s, g, cycle) for c, n, s, g in pdfs[cycle])
    return rows


def _cycles(source):
    cycles = [_cycle_key(c) for c in (source.get("cycles") or [CURRENT_CYCLE])]
    return cycles or [CURRENT_CYCLE]


def _cycle_key(value):
    value = str(value)
    if value in CYCLES:
        return value
    for k, url in CYCLES.items():
        if value == url:
            return k
    return _cycle_from_text(os.path.basename(urllib.parse.unquote(value))) or value


def process_usda_wweia_source(key, source, config_file=MENU_CONFIG):
    """Write sources/{key}.yaml from sources/{key}.zip."""
    zip_path = f"sources/{key}.zip"
    if not os.path.exists(zip_path):
        print(f"  Skipping {key}: {zip_path} not found - run -f {key} first",
              file=sys.stderr)
        return
    cats, pdfs, release = read_zip(zip_path)
    cycles = _cycles(source)
    current = cycles[0]
    if current not in pdfs and pdfs and not source.get("hierarchy_file"):
        current = sorted(pdfs, reverse=True)[0]
        print(f"  Warning: {key}: no PDF for cycle {cycles[0]}; using {current}",
              file=sys.stderr)
        cycles = [current] + [c for c in cycles if c != current]
    if not pdfs and not source.get("hierarchy_file"):
        if cats:
            print(f"  Warning: {key}: no WWEIA category PDF in {zip_path}; "
                  "using built-in fallback hierarchy (add the PDF with -a for exact structure)",
                  file=sys.stderr)
        else:
            print(f"  Error: {zip_path} holds neither {CSV_MEMBER} nor a category PDF",
                  file=sys.stderr)
            return
    hierarchy = _hierarchy_rows(source, pdfs, cycles, cats, current)
    if pdfs and not source.get("hierarchy_file"):
        write_hierarchy_tsv(f"sources/{key}_hierarchy.tsv", hierarchy)
    if cats and hierarchy:
        pdf_now = {r[0] for r in hierarchy if r[4] == current}
        missing = sorted(pdf_now - set(cats))
        if missing:
            print(f"  Warning: {key}: {len(missing)} codes in the {current} PDF are not "
                  f"in {CSV_MEMBER}: {', '.join(missing[:10])}", file=sys.stderr)
    pvs, unplaced, via_old = build_values(cats, hierarchy, current)
    if via_old:
        print(f"  Warning: {key}: {len(via_old)} categories the {current} PDF does not "
              f"place are placed as an older PDF does: {', '.join(via_old[:10])}",
              file=sys.stderr)
    if unplaced and hierarchy:
        print(f"  Warning: {key}: {len(unplaced)} categories the PDF does not place, "
              f"listed at the top: {', '.join(unplaced[:10])}", file=sys.stderr)
    include = keys_from_minus((source.get("include") or {}).get("concepts"))
    minus = keys_from_minus((source.get("minus") or {}).get("concepts"))
    if include or minus:
        pvs, unknown = filter_branches(pvs, include, minus)
        if unknown:
            print(f"  {key}: include/minus concepts that match no WWEIA value: "
                  + ", ".join(unknown), file=sys.stderr)
    version = str(source.get("version") or current)
    enum = {
        "name": ENUM,
        "title": "USDA WWEIA food category",
        "description": (
            "What We Eat in America (WWEIA) food categories, USDA ARS Food "
            f"Surveys Research Group, survey cycle {current}: group > subgroup > "
            "category by is_a. Categories are keyed by their 4-digit WWEIA "
            "number as a CURIE (wweia:1002), groups and "
            "subgroups by name. Every FNDDS food code belongs to one category. "
            + LICENSE_NOTE),
        "see_also": [CATEGORIES_PAGE, FDC_PAGE],
        "permissible_values": pvs,
    }
    schema = make_config_schema(
        id=(source.get("reachable_from") or {}).get("source_ontology") or CATEGORIES_PAGE,
        name=key,
        title=source.get("title") or f"USDA What We Eat in America (WWEIA) Food Categories {current}",
        description=source.get("description") or _DESCRIPTION,
        version=version,
        license=LICENSE,
        prefixes=dict(PREFIXES),
        enums={ENUM: enum},
    )
    with open(f"sources/{key}.yaml", "w", encoding="utf-8") as f:
        yaml.dump(schema, f, Dumper=IndentedDumper, default_flow_style=False,
                  sort_keys=False, allow_unicode=True)
    n_groups = sum(1 for pv in pvs.values()
                   if (pv.get("annotations") or {}).get("wweia_level") == "group")
    n_subgroups = sum(1 for pv in pvs.values()
                      if (pv.get("annotations") or {}).get("wweia_level") == "subgroup")
    n_categories = len(pvs) - n_groups - n_subgroups
    obsolete = sum(1 for pv in pvs.values() if pv.get("status") == "obsolete")
    log_extraction(ENUM, doc_detail=f"WWEIA {current}"
                   + (f", FDC {release}" if release else ""), count=len(pvs))
    print(f"  {n_categories} categories ({obsolete} obsolete), "
          f"{n_subgroups} subgroups, {n_groups} groups")


_DESCRIPTION = (
    "The What We Eat in America (WWEIA) food categories of the USDA "
    "Agricultural Research Service, Food Surveys Research Group: the groups, "
    "subgroups and numbered categories that every food and beverage reported "
    "in WWEIA, NHANES is sorted into, with FoodData Central's category names.")


# ---------------------------------------------------------------------------
# Fetch (-f) and add (-a)
# ---------------------------------------------------------------------------

def _get(url):
    url = urllib.parse.quote(url, safe=":/?=&%")
    req = urllib.request.Request(url, headers=BROWSER_HEADERS)
    return urllib.request.urlopen(req, timeout=300).read()


def _survey_csv(data):
    """wweia_food_category.csv's bytes from FDC's survey zip (bytes)."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for name in z.namelist():
            if os.path.basename(name).lower() == CSV_MEMBER:
                return z.read(name)
    return None


def _write_members(zip_path, members):
    """Write members {name: bytes} into zip_path, keeping its other members."""
    keep = {}
    if os.path.exists(zip_path):
        with zipfile.ZipFile(zip_path) as z:
            keep = {n: z.read(n) for n in z.namelist() if n not in members}
    keep.update(members)
    os.makedirs(os.path.dirname(zip_path) or ".", exist_ok=True)
    tmp = zip_path + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for n in sorted(keep):
            z.writestr(n, keep[n])
    os.replace(tmp, zip_path)


def members_from_file(path_or_bytes, name):
    """{member: bytes} for a saved FDC survey zip, wweia_food_category.csv or
    category PDF; {} if it is none of them."""
    data = path_or_bytes
    if isinstance(data, str):
        with open(data, "rb") as f:
            data = f.read()
    if data[:4] == b"PK\x03\x04":
        csv_data = _survey_csv(data)
        if csv_data is None:
            return {}
        out = {CSV_MEMBER: csv_data}
        m = _SURVEY_DATE_RE.search(name)
        if m:
            out["fdc_release.txt"] = m.group(1).encode()
        return out
    if data[:5] == b"%PDF-":
        cycle, rows = read_category_pdf(data, name)
        if not rows:
            return {}
        return {f"wweia_{cycle}.pdf" if re.match(r"^\d{4}-\d{4}$", cycle) else name: data}
    try:
        if read_category_csv(data):
            return {CSV_MEMBER: data}
    except (ValueError, UnicodeDecodeError, csv.Error):
        pass
    return {}


def fetch_usda_wweia_source(key, source, config_file=MENU_CONFIG):
    """FDC's wweia_food_category.csv and ARS's category PDF of each cycle
    into sources/{key}.zip; then rebuild the YAML.  A file that cannot be
    fetched keeps the copy already in the zip."""
    zip_path = f"sources/{key}.zip"
    members, failed = {}, []
    fdc = source.get("fdc_url") or FDC_SURVEY_URL
    try:
        data = _get(fdc) if re.match(r"^https?://", fdc) else open(fdc, "rb").read()
        members.update(members_from_file(data, os.path.basename(fdc)))
    except Exception as e:
        failed.append((fdc, e))
    for cycle in _cycles(source):
        url = CYCLES.get(cycle, cycle)
        try:
            data = _get(url) if re.match(r"^https?://", url) else open(url, "rb").read()
            got = members_from_file(data, os.path.basename(urllib.parse.unquote(url)))
            if not got:
                raise ValueError("not a WWEIA category table")
            members.update(got)
        except Exception as e:
            failed.append((url, e))
    for url, e in failed:
        print(f"  Error fetching {url}: {e}\n  Save it in a browser and run "
              f"-a with the saved file's path.", file=sys.stderr)
    if members:
        _write_members(zip_path, members)
        update_source_config(key, {"download_date": datetime.date.today().isoformat()},
                             config_file)
    process_usda_wweia_source(key, source, config_file)


def match_usda_wweia(url, config_file=MENU_CONFIG):
    """Return True if url is WWEIA / USDA_WWEIA, ARS's WWEIA food categories
    page, FDC's survey zip URL or a saved WWEIA file, and was handled."""
    url = url.strip()
    word = url.upper() in ("WWEIA", CONTENT_TYPE)
    local = os.path.isfile(url)
    members = {}
    if local:
        base = os.path.basename(url)
        if not re.search(r"wweia|food_?categor|survey_food", base, re.I):
            return False
        try:
            members = members_from_file(url, base)
        except Exception:
            members = {}
        if not members:
            return False
    elif not (word or _PAGE_RE.match(url) or _SURVEY_RE.search(url)
              or any(url == u for u in CYCLES.values())):
        return False
    try:
        with open(config_file) as f:
            config = yaml.safe_load(f) or {}
    except FileNotFoundError:
        config = {}
    key = DEFAULT_KEY
    sources = config.setdefault("sources", {})
    if key in sources and not local:
        print(f"  Skipping {url}: source key '{key}' already exists in {config_file}",
              file=sys.stderr)
        return True
    if key not in sources:
        entry = make_source_entry(
            key, CATEGORIES_PAGE, CONTENT_TYPE, "zip",
            title=f"USDA What We Eat in America (WWEIA) Food Categories {CURRENT_CYCLE}",
            version=CURRENT_CYCLE, description=_DESCRIPTION)
        entry["see_also"] = CATEGORIES_PAGE
        entry["cycles"] = [CURRENT_CYCLE]
        entry["enums"] = [ENUM]
        if _SURVEY_RE.search(url) and not local:
            entry["fdc_url"] = url
        sources[key] = entry
        write_config(config, config_file)
        print(f"  Added source '{key}' to {config_file}")
    entry = sources[key]
    if local:
        cycles = list(entry.get("cycles") or [CURRENT_CYCLE])
        added = [m[6:-4] for m in members if re.match(r"wweia_\d{4}-\d{4}\.pdf$", m)]
        if any(c not in cycles for c in added):
            # newest first; the first stays the current list
            entry["cycles"] = cycles[:1] + sorted(set(cycles[1:]) | (set(added) - set(cycles[:1])),
                                                  reverse=True)
            write_config(config, config_file)
        _write_members(f"sources/{key}.zip", members)
        print(f"  Stored {', '.join(sorted(members))} from {url} in sources/{key}.zip")
        process_usda_wweia_source(key, entry, config_file)
    else:
        fetch_usda_wweia_source(key, entry, config_file)
    return True
