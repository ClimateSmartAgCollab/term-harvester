"""FAO/INFOODS food component identifiers (tagnames) source for term_harvester.py.

INFOODS tagnames are the short codes FAO's International Network of Food Data
Systems gives food components (PROCNT protein, total, calculated from total
nitrogen; FAT; VITC vitamin C; F18D2CN6 fatty acid 18:2 cis n-6).  Food
composition tables worldwide label their columns with them; USDA's SR Legacy
nutrient table carries them in its Tagname column.

FAO's page (INFO_PAGE) credits the list to Klensin et al., "Identification of
Food Components for INFOODS Data Interchange" (United Nations University,
1989), revised as tags were added until 2007.  FAO keeps the list as plain
files in its food composition upload folder (FAO_FOLDER):

  PART1.TXT .. PART4.TXT       the 1989 list, alphabetical (AAA .. ZN), one
                               <TAG> block per component: description,
                               Unit, Synonyms, Comments, Tables (food tables
                               that report it: USDA 203, SFK, MW ...),
                               Keywords, Examples
  PART5.TXT                    the 1989 derived components (ratios and
                               amounts per nitrogen, protein or fatty acid),
                               which an INFOODS interchange file puts inside
                               <DRVD-COMP>, so its tags are a second
                               namespace (F24D6 is fatty acid 24:6 in g in
                               PART2, but 24:6 per 100 g fatty acid here)
  TAGREV.xls                   tagnames added or revised 2006-2012
  Tagname_new_April_2010.xls   tagnames added in 2010 (many from EuroFIR)

Only the PART*.TXT files are still in FAO's folder; the two .xls files are
no longer at fao.org, so DEFAULT_URLS takes them from the copies of FAO's
files in the GitHub repository nodef/infoods (XLS_COPIES, pinned to a
commit).  Config `files:` lists every address or saved path; -a also takes
saved copies (a file, a folder or a zip).  fao.org may refuse scripted
downloads; then save the TXT files in a browser and add them the same way.

-a takes the word INFOODS, FAO's tagnames page, one of the file URLs, or saved
files (a file, a folder or a zip): every file is stored in sources/{key}.zip,
replacing one of the same name.  .xls files are also written into the zip as
<name>.tsv (this needs the xlrd package, `pip install xlrd`), so -c needs no
Excel reader; a saved .csv/.tsv of an .xls (same name) works too.  -f
downloads every file of `files:` again.

-c writes two enums:

  INFOODS_Component          PART1-4, TAGREV, 2010 and BioFoodComp4.0 tags,
                             keyed infoods:<TAG>, under BioFoodComp4.0's
                             component headings
  INFOODS_Derived_Component  PART5 tags, keyed infoods_drvd:<TAG>

INFOODS has no per-tag web page, so infoods: and infoods_drvd: are stub
prefixes under the term-harvester repository (as usda_sr_nutrient: is);
config `prefixes:` overrides them.  No value gets a `meaning` except a ChEBI
term (see below), since INFOODS tags are not ontology terms.

Each value: title = INFOODS's description, aliases = its synonyms,
comments = its comments, notes, keywords (INFOODS's codes for a method or
factor set, such as KJA) and unit note (such as kcal instead of kJ),
examples (interchange-file examples); unit.ucum_code from the recommended unit (mcg -> ug,
g/100 g fatty acid -> g/(100.g{fatty_acid}), with descriptive_name the
INFOODS unit); annotations: short_description (the 2006/2010 lists' short
label), infoods_tables (the food tables the 1989 list names, USDA nnn being
the 1989 USDA Handbook 8 number), infoods_list (1989 list, 2006 revisions,
2010 additions; several when a later list revises a tag).  A later list's
row replaces an earlier one (its text wins), except tags in KEEP_EARLIER,
where the later row gives another component (MALAC: malic acid in 1989,
malonic acid in TAGREV) and the earlier meaning is kept, with the later row
in comments.  status: obsolete where INFOODS's comment says "Obsolete".
BioFoodComp4.0 (FAO/INFOODS Food Composition Database for Biodiversity,
2017; BIOFOODCOMP_TSV, its Components sheet shipped with this module) adds
the tags FAO used then: new ones take the sheet's name as title; older ones
keep theirs and get the sheet's comment as description, its name as alias
and its heading.  INFOODS_Component values are `is_a` the sheet's headings
(GROUP_PARENTS, keyed by name; tags the sheet lacks under OTHER_GROUP), in
tree order; config `groups: false` makes it flat and sorted by tag, and
`biofoodcomp: false` leaves the sheet out.  INFOODS_Derived_Component is
flat, sorted by tag (natural number order).

USDA links: sources/source_infoods_usda.sssom.tsv beside this module (or
sources/{key}_usda.sssom.tsv in the project, or config `usda_mapping:`)
gives, per tag, the USDA SR nutrient numbers whose SR Legacy Tagname is that
tag (USDA's own assertion: ENERC_KCAL, TRP_G and the like are the INFOODS tag
plus a unit), and their FDC nutrient ids, as exact_mappings
usda_sr_nutrient:208 / usda_fdc_nutrient:1008 (narrow_mappings where USDA's
nutrient is narrower: VITA_RAE under VITA when the BioFoodComp4.0 sheet,
which has VITA_RAE, is left out).  `python
sources/source_infoods.py --nutr-def NUTR_DEF.txt --fdc-nutrient
nutrient.csv` rebuilds that file.

ChEBI: where a USDA_FDC source is in `uses:` (default: the first USDA_FDC
source in the config) and its CDNO file (sources/<usda key>_cdno.owl) is
there, every tag whose exact USDA links all resolve through CDNO to one
exact ChEBI chemical, which no other tag gets, takes that ChEBI term as its
`meaning`; other ChEBI hits go in close_mappings.

include.concepts / minus.concepts at -b work as for any source (value keys).

Licence: FAO copyright.  FAO's terms (https://www.fao.org/contact-us/terms/en/)
allow copying and downloading for private study, research and teaching, or
for non-commercial products or services, with acknowledgement of FAO as the
source and copyright holder; translation, adaptation and commercial use need
FAO's permission.  Every enum description ends with LICENCE.

Public API used by term_harvester.py:
    process_infoods_source(key, source, config_file=MENU_CONFIG)
    fetch_infoods_source(key, source, config_file)
    match_infoods(url, config_file)
"""

import csv
import datetime
import io
import os
import re
import sys
import urllib.request
import zipfile

import yaml

from source_utils import (
    BROWSER_HEADERS,
    IndentedDumper,
    MENU_CONFIG,
    log_extraction,
    make_config_schema,
    make_source_entry,
    normalize_text,
    update_source_config,
    write_config,
)

CONTENT_TYPE = "INFOODS"
DEFAULT_KEY = "INFOODS"
INFO_PAGE = ("https://www.fao.org/infoods/infoods/standards-guidelines/"
             "food-component-identifiers-tagnames/en/")
FAO_FOLDER = "https://www.fao.org/fileadmin/templates/food_composition/documents/upload/"
BASE_FILES = ["PART1.TXT", "PART2.TXT", "PART3.TXT", "PART4.TXT"]
DERIVED_FILE = "PART5.TXT"
REVISIONS_FILE = "TAGREV.xls"
NEW_2010_FILE = "Tagname_new_April_2010.xls"
FILES = BASE_FILES + [DERIVED_FILE, REVISIONS_FILE, NEW_2010_FILE]
# FAO's folder still serves the TXT files; the .xls files are gone from it
# (page not found, checked by Damion 2026-12-30).  Their only copies found are
# in the GitHub repository nodef/infoods (tagnames/sources/: FAO's own files,
# created by FAO staff 2006, last saved 2012), pinned to its commit 09af854
# so the files cannot change under a project (Damion chose these, 2026-12-30).
XLS_COPIES = ("https://raw.githubusercontent.com/nodef/infoods/"
              "09af85479962bcee26c9baf7df20a4465e818ee9/tagnames/sources/")
DEFAULT_URLS = ([FAO_FOLDER + f for f in BASE_FILES + [DERIVED_FILE]]
                + [XLS_COPIES + f for f in (REVISIONS_FILE, NEW_2010_FILE)])
# Which list each file is, oldest first (a later list's row wins).
LISTS = {
    **{f: "1989 list" for f in BASE_FILES},
    DERIVED_FILE: "1989 list",
    REVISIONS_FILE: "2006 revisions",
    NEW_2010_FILE: "2010 additions",
}

COMPONENT_ENUM = "INFOODS_Component"
DERIVED_ENUM = "INFOODS_Derived_Component"
STUB = "https://github.com/ClimateSmartAgCollab/term-harvester/"
PREFIXES = {
    "infoods": STUB + "INFOODS/",
    "infoods_drvd": STUB + "INFOODS_Derived/",
}
# USDA nutrient stubs, as source_usda_fdc._FDC_PREFIXES.
USDA_PREFIXES = {
    "usda_fdc_nutrient": STUB + "USDA_FDC_Nutrient/",
    "usda_sr_nutrient": STUB + "USDA_SR_Nutrient/",
}
CHEBI_PREFIX = {"CHEBI": "http://purl.obolibrary.org/obo/CHEBI_"}

LICENCE = (
    "INFOODS tagnames are FAO copyright (list first published by the United "
    "Nations University, 1989). FAO's terms of use allow copying for private "
    "study, research and teaching, or for non-commercial products or services, "
    "with acknowledgement of FAO as the source and copyright holder; "
    "translation, adaptation and commercial use need FAO's permission "
    "(https://www.fao.org/contact-us/terms/en/).")
LICENSE_FIELD = "FAO copyright; non-commercial reuse with acknowledgement (https://www.fao.org/contact-us/terms/en/)"

# Tags whose later row names another component: keep the earlier meaning.
KEEP_EARLIER = {
    "MALAC": ("the 1989 list (with USDA 243 and SFK data) defines MALAC as "
              "malic acid; FAO's 2006 revisions list gives it as malonic acid "
              "(propanedioic acid), from a Slovak table"),
}

# INFOODS recommended unit -> (UCUM code, descriptive name or None).
UNITS = {
    "g": ("g", None),
    "mg": ("mg", None),
    "mcg": ("ug", "mcg"),
    "mcg dfe": ("ug{DFE}", "mcg dietary folate equivalents"),
    "iu": ("[IU]", "international unit"),
    "kj": ("kJ", None),
    "kj/g": ("kJ/g", None),
    "kcal": ("kcal", None),
    "kcal/g": ("kcal/g", None),
    "%": ("%", None),
    "g/100 g": ("g/(100.g)", "g/100 g"),
    "g/100 g fatty acid": ("g/(100.g{fatty_acid})", "g/100 g fatty acid"),
    "g/100 g total fatty acid": ("g/(100.g{fatty_acid})", "g/100 g total fatty acid"),
    "mg/g nitrogen": ("mg/g{nitrogen}", "mg/g nitrogen"),
    "mg/100 g protein": ("mg/(100.g{protein})", "mg/100 g protein"),
    "g/cubic cm": ("g/cm3", "g/cubic cm"),
}
_NO_UNIT = {"", "none", "?"}

_FIELD_RE = re.compile(
    r"^\s+(Units?|Comments?|Tables?|Synonyms?|Keywords?|Examples?)\s*:\s*(.*)$")
_FIELD_NAMES = {"unit": "unit", "units": "unit", "comment": "comments",
                "comments": "comments", "table": "tables", "tables": "tables",
                "synonym": "synonyms", "synonyms": "synonyms", "keyword": "keywords",
                "keywords": "keywords", "example": "examples", "examples": "examples"}
_WORDS = {"INFOODS", "INFOODS_TAGNAMES", "TAGNAMES"}
_PAGE_RE = re.compile(
    r"^https?://(?:www\.)?fao\.org/infoods/infoods/standards-guidelines/"
    r"food-component-identifiers-tagnames(?:/[a-z]{2})?/?$", re.IGNORECASE)
_FILE_NAMES = {f.lower(): f for f in FILES}
_MODULE_DIR = os.path.dirname(os.path.abspath(__file__))
USDA_MAPPING = os.path.join(_MODULE_DIR, "source_infoods_usda.sssom.tsv")

# FAO/INFOODS Food Composition Database for Biodiversity, version 4.0 (2017):
# its Components sheet lists the tagnames FAO used then, with newer tags than
# the 2010 list (VITA_RAE, F18D2N6 ...).  The sheet is shipped beside this
# module as BIOFOODCOMP_TSV (one row per sheet row: its heading, then the
# sheet's four columns as written), so a project can rebuild the enums
# without FAO's site; `python sources/source_infoods.py --biofoodcomp
# BioFoodComp4.0.xlsx` rebuilds the file.
BIOFOODCOMP_TSV = os.path.join(_MODULE_DIR, "source_infoods_biofoodcomp4.tsv")
BIOFOODCOMP_LIST = "2017 BioFoodComp4.0"
BIOFOODCOMP_COLUMNS = ["group", "tag_column", "component_name", "unit", "comment"]
# The Components sheet's headings and the heading each sits under (the sheet
# shows the levels by layout only; these parents are read from its order and
# wording).  Order is the sheet's.
GROUP_PARENTS = {
    "General description of food": None,
    "Macronutrients including energy": None,
    "Energy": "Macronutrients including energy",
    "Alcohol": "Macronutrients including energy",
    "Protein": "Macronutrients including energy",
    "Individual amino acids and aggregations": "Protein",
    "Nitrogen and protein expressions, conversion factors": "Protein",
    "Protein components": "Protein",
    "Other nitrogen-containing components": "Protein",
    "Fat, fatty acids, fatty acid conversion factor": "Macronutrients including energy",
    "Fatty acids": "Fat, fatty acids, fatty acid conversion factor",
    "Fat components": "Fat, fatty acids, fatty acid conversion factor",
    "Glycolipids": "Fat, fatty acids, fatty acid conversion factor",
    "Phospholipids": "Fat, fatty acids, fatty acid conversion factor",
    "Carbohydrates, carbohydrate fractions": "Macronutrients including energy",
    "Sugars": "Carbohydrates, carbohydrate fractions",
    "Monosaccharides": "Sugars",
    "Disaccharides": "Sugars",
    "Oligosaccharides": "Carbohydrates, carbohydrate fractions",
    "Polysaccharides": "Carbohydrates, carbohydrate fractions",
    "Dietary fibre, fibre, dietary fibre fractions": "Carbohydrates, carbohydrate fractions",
    "Dietary fibre fractions": "Dietary fibre, fibre, dietary fibre fractions",
    "Water": "Macronutrients including energy",
    "Ash and other solids": "Macronutrients including energy",
    "Polyols": "Macronutrients including energy",
    "Organic acids": "Macronutrients including energy",
    "Minerals and trace elements": None,
    "Toxic trace elements and contaminants": None,
    "Vitamins": None,
    "Fat-soluble vitamins": "Vitamins",
    "Vitamin A, retinol": "Fat-soluble vitamins",
    "Carotenoids": "Fat-soluble vitamins",
    "Vitamin D": "Fat-soluble vitamins",
    "Vitamin E": "Fat-soluble vitamins",
    "Vitamin K": "Fat-soluble vitamins",
    "Water-soluble vitamins": "Vitamins",
    "Thiamin (vitamin B1)": "Water-soluble vitamins",
    "Riboflavin (vitamin B2)": "Water-soluble vitamins",
    "Folate": "Water-soluble vitamins",
    "Niacin": "Water-soluble vitamins",
    "Pantothenic acid": "Water-soluble vitamins",
    "Vitamin B6": "Water-soluble vitamins",
    "Vitamin B12": "Water-soluble vitamins",
    "Biotin": "Water-soluble vitamins",
    "Vitamin C": "Water-soluble vitamins",
    "Sterols": None,
    "Plant sterols": "Sterols",
    "Cholesterol": "Sterols",
    "Bioactive constituents": None,
    "Flavonoids": "Bioactive constituents",
    "Flavanols/flavans": "Flavonoids",
    "Flavanones": "Flavonoids",
    "Flavones": "Flavonoids",
    "Flavonols": "Flavonoids",
    "Tannins": "Bioactive constituents",
    "Phenolic acids": "Bioactive constituents",
    "Other bioactive compounds": "Bioactive constituents",
    "Choline and derivatives": "Bioactive constituents",
    "Miscellaneous": None,
}
# Tags of the older lists that BioFoodComp4.0 does not list go under this group.
OTHER_GROUP = "Other INFOODS tagnames"


# ---------------------------------------------------------------------------
# Reading the files
# ---------------------------------------------------------------------------

def _clean(text):
    """One line of plain text: literal \\n markers dropped, spaces collapsed."""
    text = (text or "").replace("\\n", " ").replace("\xa0", " ")
    return normalize_text(re.sub(r"\s+", " ", text).strip())


def parse_txt(text, file_name=""):
    """Entries of one PART*.TXT file: [{tag, description, unit, comments,
    tables, synonyms, keywords, examples, file}] in file order."""
    entries, cur, field = [], None, None
    for line in text.splitlines():
        if line.startswith("#"):
            continue
        m = re.match(r"^<([^>\s]+)>\s*(.*)$", line)
        if m:
            cur = {"tag": m.group(1).strip(), "description": [m.group(2)],
                   "file": file_name}
            entries.append(cur)
            field = "description"
            continue
        if cur is None or not line.strip():
            continue
        # FAO's files write a note as "Note:" (some copies "Note#").
        nm = re.match(r"^\s+Note\s*[#:]\s*(.*)$", line)
        if nm:
            field = "notes"
            cur.setdefault("notes", []).append("\x00" + nm.group(1))
            continue
        fm = _FIELD_RE.match(line)
        if fm:
            field = _FIELD_NAMES[fm.group(1).lower()]
            cur.setdefault(field, []).append(fm.group(2))
            continue
        if field:
            cur.setdefault(field, []).append(line.strip())
    out = []
    for e in entries:
        row = {"tag": e["tag"], "file": e["file"],
               "description": _clean(" ".join(e.get("description") or []))}
        for f in ("unit", "comments", "tables", "synonyms", "keywords"):
            row[f] = _clean(" ".join(e.get(f) or []))
        # "Note:" paragraphs, one comment each.
        row["notes"] = [n for n in (_clean(x) for x in
                                    " ".join(e.get("notes") or []).split("\x00")) if n]
        # An example is prose then interchange-file lines; INFOODS ends each
        # with a literal \n marker.
        raw = " ".join(e.get("examples") or [])
        chunks = [x for x in (_clean(c) for c in raw.split("\\n")) if x]
        examples = []
        for c in chunks:
            if examples and examples[-1].endswith(":"):
                examples[-1] += " " + c      # prose that introduces the code line
            else:
                examples.append(c)
        row["examples"] = examples
        out.append(row)
    return out


_XLS_COLUMNS = {"tagname": "tag", "short description": "short_description",
                "description": "description", "recommended units": "unit",
                "comment": "comments", "synonyms": "synonyms"}


def _table_rows(header, rows, file_name):
    names = [_XLS_COLUMNS.get(str(h).strip().lower()) for h in header]
    out = []
    for r in rows:
        row = {"file": file_name}
        for name, value in zip(names, r):
            if name:
                v = value
                if isinstance(v, float) and v.is_integer():
                    v = str(int(v))
                row[name] = _clean(str(v))
        if row.get("tag"):
            row["tag"] = row["tag"].replace(" ", "")
            if row.get("comments") in ("-",):
                row["comments"] = ""
            out.append(row)
    return out


def xls_to_rows(data):
    """[header, *rows] of the first sheet of an .xls file (needs xlrd)."""
    try:
        import xlrd
    except ImportError:
        raise RuntimeError("reading an INFOODS .xls file needs the xlrd package "
                           "(pip install xlrd), or save the sheet as CSV")
    sheet = xlrd.open_workbook(file_contents=data).sheet_by_index(0)
    return [[c.value for c in sheet.row(r)] for r in range(sheet.nrows)]


def rows_to_tsv(rows):
    buf = io.StringIO()
    w = csv.writer(buf, delimiter="\t", lineterminator="\n")
    for r in rows:
        w.writerow([str(int(v)) if isinstance(v, float) and v.is_integer() else str(v)
                    for v in r])
    return buf.getvalue()


def _read_table_text(text, file_name):
    dialect = "\t" if text.split("\n", 1)[0].count("\t") else ","
    rows = list(csv.reader(io.StringIO(text), delimiter=dialect))
    return _table_rows(rows[0], rows[1:], file_name) if rows else []


def read_files(zip_path):
    """{file name: entries} for every INFOODS file in the zip (TXT parsed;
    .xls read from its .tsv copy, else from the .xls with xlrd)."""
    out = {}
    with zipfile.ZipFile(zip_path) as z:
        members = {os.path.basename(n).lower(): n for n in z.namelist()
                   if not n.endswith("/") and "__MACOSX" not in n}
        for fname in FILES:
            low = fname.lower()
            if low.endswith(".txt"):
                if low in members:
                    text = z.read(members[low]).decode("utf-8", errors="replace")
                    out[fname] = parse_txt(text, fname)
                continue
            stem = low.rsplit(".", 1)[0]
            for ext in (".tsv", ".csv"):
                if stem + ext in members:
                    text = z.read(members[stem + ext]).decode("utf-8-sig", errors="replace")
                    out[fname] = _read_table_text(text, fname)
                    break
            else:
                if low in members:
                    rows = xls_to_rows(z.read(members[low]))
                    out[fname] = _table_rows(rows[0], rows[1:], fname) if rows else []
    return out


# ---------------------------------------------------------------------------
# Building the enums
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# BioFoodComp4.0 Components sheet
# ---------------------------------------------------------------------------

def _components_sheet_rows(path):
    """The Components sheet's rows (lists of cell text) from BioFoodComp4.0.xlsx
    (needs openpyxl) or from a text dump with "## Sheet: Components"."""
    if zipfile.is_zipfile(path):
        try:
            import openpyxl
        except ImportError:
            raise RuntimeError("reading BioFoodComp4.0.xlsx needs openpyxl (pip install openpyxl)")
        ws = openpyxl.load_workbook(path, read_only=True, data_only=True)["Components"]
        return [["" if c is None else str(c) for c in r] for r in ws.iter_rows(values_only=True)]
    rows, inside = [], False
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith("## Sheet:"):
                inside = line.strip() == "## Sheet: Components"
                continue
            if inside:
                rows.append(line.rstrip("\n").split("\t"))
    return rows


def build_biofoodcomp_rows(path):
    """Rows for BIOFOODCOMP_TSV: each component row of the Components sheet
    with the heading it sits under."""
    out, group, unknown = [], None, []
    for cells in _components_sheet_rows(path):
        cells = [c.strip() for c in cells]
        while cells and not cells[-1]:
            cells.pop()
        if not cells or cells[0].startswith("...") or cells[0].startswith("Components List") \
                or cells[0].startswith("Component ID"):
            continue
        if len(cells) == 1:
            group = re.sub(r"\s+", " ", cells[0]).strip()
            if group not in GROUP_PARENTS:
                unknown.append(group)
            continue
        cells += [""] * (4 - len(cells))
        out.append(dict(zip(BIOFOODCOMP_COLUMNS, [group or ""] + cells[:4])))
    if unknown:
        print("  Headings not in GROUP_PARENTS: " + "; ".join(unknown), file=sys.stderr)
    return out


def write_biofoodcomp_tsv(rows, path=BIOFOODCOMP_TSV):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write("# FAO/INFOODS Food Composition Database for Biodiversity, version 4.0 "
                "(BioFoodComp4.0, FAO 2017), sheet Components, as written (FAO copyright; "
                "non-commercial reuse with acknowledgement of FAO).\n")
        w = csv.DictWriter(f, fieldnames=BIOFOODCOMP_COLUMNS, delimiter="\t",
                           lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def read_biofoodcomp(path=BIOFOODCOMP_TSV):
    """{tag: row} from the shipped Components sheet: row = {tag, file,
    description (the component name), comments, unit, group, lists, notes}.
    A tag the sheet gives in several units (ENERC in kJ and kcal) is one row:
    the first unit is its unit, the others go in a comment."""
    if not path or not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        lines = [ln for ln in f if not ln.startswith("#")]
    out = {}
    for r in csv.DictReader(lines, delimiter="\t"):
        m = re.match(r"^(\S+?)\s*(?:\(([^)]*)\))?\s*(?:\((.*)\))?$", r["tag_column"].strip())
        if not m:
            continue
        tag, tag_unit, extra = m.group(1), (m.group(2) or "").strip(), m.group(3)
        col_unit = r["unit"].strip()
        notes = []
        if tag_unit and tag_unit.lower() not in UNITS and tag_unit.lower() not in _NO_UNIT:
            notes.append(f"BioFoodComp4.0 lists {r['tag_column'].strip()}")
            tag_unit = ""          # "XFA (internal use)", "GALF(b)"
        unit = tag_unit or col_unit
        if tag_unit and col_unit and tag_unit.lower() != col_unit.lower():
            notes.append(f"BioFoodComp4.0's Unit column gives {col_unit} for {r['tag_column'].strip()}")
        if extra:
            notes.append(f"BioFoodComp4.0 lists {r['tag_column'].strip()}")
        name = _clean(r["component_name"])
        comment = _clean(r["comment"])
        if tag not in out:
            out[tag] = {"tag": tag, "file": BIOFOODCOMP_LIST, "description": name,
                        "bfc_comment": comment, "unit": unit, "units": [unit] if unit else [],
                        "group": r["group"], "lists": [BIOFOODCOMP_LIST],
                        "bfc_notes": [n for n in notes if n]}
            continue
        row = out[tag]
        if unit and unit not in row["units"]:
            row["units"].append(unit)
        if comment and comment not in row["bfc_comment"]:
            row["bfc_comment"] = "; ".join(x for x in (row["bfc_comment"], comment) if x)
        row["bfc_notes"] += [n for n in notes if n and n not in row["bfc_notes"]]
    for row in out.values():
        if len(row["units"]) > 1:
            row["bfc_notes"].append("BioFoodComp4.0 also gives it in "
                                    + ", ".join(row["units"][1:]))
    return out


def natural_key(tag):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", tag.upper())]


def split_unit(text):
    """(unit, note): the recommended unit and any sentence after it."""
    text = _clean(text)
    unit, note = text, ""
    m = re.search(r"\s+Note\s*[#:]\s*", text)
    if m:      # a note run into the unit line
        text, note = text[:m.start()], text[m.end():]
        unit = text
    extra = ""
    if "(" in text:
        unit, extra = text.split("(", 1)
        extra = extra.strip().rstrip(")").strip()
    elif ". " in text:
        unit, extra = text.split(". ", 1)
    note = " ".join(x for x in (f"Unit: {extra}" if extra else "",
                                f"Note: {note}" if note else "") if x)
    unit = unit.strip().rstrip(",.")
    if unit.lower().startswith("mass per unit volume"):
        unit, note = "g/cubic cm", f"Unit: {text}"
    return unit, note


def ucum(unit):
    """LinkML unit dict for an INFOODS unit, or None."""
    u = re.sub(r"\s+", " ", unit.replace("100g", "100 g")).strip()
    if u.lower() in _NO_UNIT:
        return None
    code, name = UNITS.get(u.lower(), (None, None))
    if not code:
        if u.endswith("?"):
            return {"descriptive_name": u}
        print(f"  Warning: no UCUM code for INFOODS unit '{u}'", file=sys.stderr)
        return {"descriptive_name": u}
    out = {"ucum_code": code}
    if name:
        out["descriptive_name"] = name
    return out


def merge(files):
    """(component rows {tag: row}, derived rows {tag: row}, notes).

    Lists are applied oldest first; a later row replaces an earlier one (its
    lists noted in row['lists']), except KEEP_EARLIER tags."""
    comp, drvd, notes = {}, {}, []
    for fname in FILES:
        target = drvd if fname == DERIVED_FILE else comp
        seen_here = {}
        for row in files.get(fname) or []:
            tag = row["tag"]
            row = dict(row, lists=[LISTS[fname]])
            if tag in seen_here:
                if seen_here[tag]["description"] != row["description"]:
                    notes.append(f"{fname}: {tag} is listed twice "
                                 f"('{seen_here[tag]['description']}', "
                                 f"'{row['description']}'); the later row is kept")
                else:
                    continue
            seen_here[tag] = row
            old = target.get(tag)
            if old and old["file"] != fname:
                lists = old["lists"] + [l for l in row["lists"] if l not in old["lists"]]
                if tag in KEEP_EARLIER:
                    old["lists"] = lists
                    old["kept_note"] = (f"Kept the earlier definition: {KEEP_EARLIER[tag]}. "
                                        f"{LISTS[fname]}: {row['description']}"
                                        + (f" ({row['comments']})" if row.get("comments") else ""))
                    notes.append(f"{tag}: kept the {old['lists'][0]} meaning ({KEEP_EARLIER[tag]})")
                    continue
                merged = dict(old)
                for f, v in row.items():
                    if v:
                        merged[f] = v
                merged["lists"] = lists
                merged["earlier_description"] = old["description"]
                target[tag] = merged
            else:
                target[tag] = row
    return comp, drvd, notes


def _split_list(text, sep=";"):
    return [x.strip().rstrip(".") for x in (text or "").split(sep) if x.strip()]


def make_pv(row, prefix):
    pv = {}
    if row.get("description"):
        pv["title"] = row["description"]
    # The sheet's comment is the description, except "as in source", which is
    # about BioFoodComp's own values.
    bfc_comment = row.get("bfc_comment") or ""
    if bfc_comment and not bfc_comment.lower().startswith("as in source"):
        pv["description"] = bfc_comment
    syn_notes = []
    if row.get("synonyms"):
        aliases = []
        # The 1989 list separates synonyms with ";", the Excel lists with ", "
        # (chemical names keep their own commas: 5,6,7,8-tetrahydrofolic acid).
        sep = ";" if row["file"].upper().endswith(".TXT") else ", "
        for a in _split_list(row["synonyms"], sep):
            a = re.sub(r"^or\s+", "", a.strip().rstrip(","))
            # "ascorbate (Note that these terms are not true synonyms ...)"
            m = re.match(r"^(.*?)\s*\((.{20,})\)$", a)
            if m:
                a = m.group(1)
                syn_notes.append(f"Synonym {a}: {m.group(2)}")
            if a and a.lower() != row["description"].lower() and a not in aliases:
                aliases.append(a)
        if aliases:
            pv["aliases"] = aliases
    if row.get("bfc_alias") and row["bfc_alias"] not in (pv.get("aliases") or []):
        pv.setdefault("aliases", []).append(row["bfc_alias"])
    unit_text, unit_note = split_unit(row.get("unit") or "")
    if ", " in unit_text:
        # "g/100g total fatty acid, nonadecanoic acid": a name after the unit.
        unit_text, name = unit_text.split(", ", 1)
        if name.lower() not in [a.lower() for a in pv.get("aliases") or []]:
            pv.setdefault("aliases", []).append(name)
    comments = []
    if row.get("comments") and _clean(row["comments"]).rstrip(".").lower() \
            not in (pv.get("description") or "").lower():
        comments.append(row["comments"])
    comments += syn_notes
    comments += row.get("bfc_notes") or []
    comments += [f"Note: {n}" for n in row.get("notes") or []]
    if row.get("keywords"):
        # INFOODS keywords are codes for a method or factor set (KJA, STDA ...).
        comments.append(f"INFOODS keywords: {row['keywords']}")
    if unit_note:
        comments.append(unit_note)
    if row.get("kept_note"):
        comments.append(row["kept_note"])
    elif row.get("earlier_description") and \
            row["earlier_description"].lower() != (row.get("description") or "").lower():
        comments.append(f"1989 list: {row['earlier_description']}")
    if comments:
        pv["comments"] = comments
    if row.get("examples"):
        pv["examples"] = [{"value": x} for x in row["examples"]]
    if re.match(r"^obsolete\b", row.get("comments") or "", re.IGNORECASE):
        pv["status"] = "obsolete"
    unit = ucum(unit_text)
    if unit:
        pv["unit"] = unit
    ann = {}
    if row.get("short_description") and \
            row["short_description"].lower() != (row.get("description") or "").lower():
        ann["short_description"] = row["short_description"]
    if row.get("tables"):
        ann["infoods_tables"] = row["tables"].rstrip(".")
    ann["infoods_list"] = "; ".join(row["lists"])
    pv["annotations"] = ann
    return f"{prefix}:{row['tag']}", pv


def read_sssom(path):
    if not path or not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        lines = [ln for ln in f if not ln.startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t"))


_PREDICATE_SLOTS = {"skos:exactMatch": "exact_mappings", "skos:narrowMatch": "narrow_mappings",
                    "skos:broadMatch": "broad_mappings", "skos:closeMatch": "close_mappings",
                    "skos:relatedMatch": "related_mappings"}


def _mapping_path(key, source):
    for p in (source.get("usda_mapping"), f"sources/{key}_usda.sssom.tsv", USDA_MAPPING):
        if p and os.path.exists(p):
            return p
    return None


def add_usda_mappings(pvs, rows):
    """Put the SSSOM rows' objects on the values; returns the number linked."""
    linked = set()
    for r in rows:
        pv = pvs.get(r.get("subject_id"))
        slot = _PREDICATE_SLOTS.get(r.get("predicate_id"))
        if pv is None or not slot:
            continue
        lst = pv.setdefault(slot, [])
        if r["object_id"] not in lst:
            lst.append(r["object_id"])
        linked.add(r["subject_id"])
    return len(linked)


def _usda_source(source, config_file):
    try:
        with open(config_file) as f:
            srcs = (yaml.safe_load(f) or {}).get("sources") or {}
    except FileNotFoundError:
        return None, None
    names = source.get("uses") or [k for k, v in srcs.items()
                                   if (v or {}).get("content_type") == "USDA_FDC"]
    for k in names:
        if (srcs.get(k) or {}).get("content_type") == "USDA_FDC":
            return k, srcs[k]
    return None, None


def chebi_for_fdc(source, config_file):
    """{FDC nutrient id: (CHEBI curie, how)} through CDNO, via the USDA_FDC
    source in uses: ({} when it or its CDNO file is missing)."""
    ukey, usrc = _usda_source(source, config_file)
    if not ukey:
        return {}
    zip_path = f"sources/{ukey}.zip"
    try:
        import source_usda_fdc as usda
    except ImportError:
        return {}
    if not os.path.exists(zip_path) or not os.path.exists(usda._cdno_path(ukey)):
        print(f"  {DEFAULT_KEY}: no ChEBI meanings ({zip_path} or "
              f"{usda._cdno_path(ukey)} not found)", file=sys.stderr)
        return {}
    _member, rows = usda._read_fdc_table(zip_path, ("nutrient", "nutrients"))
    chebi_map, _meta = usda._fdc_chebi_from_cdno(ukey, usrc, rows or [])
    return chebi_map


def add_chebi(pvs, chebi_map):
    """meaning = ChEBI for values whose exact FDC links all give one exact
    ChEBI term that no other value gets; other hits -> close_mappings."""
    hits = {}
    for key, pv in pvs.items():
        fdc = [m.split(":", 1)[1] for m in pv.get("exact_mappings") or []
               if m.startswith("usda_fdc_nutrient:")]
        found = {chebi_map[i] for i in fdc if i in chebi_map}
        if found:
            hits[key] = found
    counts = {}
    for found in hits.values():
        for chem, _how in found:
            counts[chem] = counts.get(chem, 0) + 1
    meanings = close = 0
    for key, found in hits.items():
        chems = {c for c, _ in found}
        exact = all("close" not in (how or "").lower() for _, how in found)
        pv = pvs[key]
        if len(chems) == 1 and exact and counts[next(iter(chems))] == 1:
            pv["meaning"] = next(iter(chems))
            meanings += 1
        else:
            lst = pv.setdefault("close_mappings", [])
            for c in sorted(chems):
                if c not in lst:
                    lst.append(c)
            close += 1
    return meanings, close


def _order(pv):
    """Field order of a value as the other sources write it."""
    order = ["title", "description", "is_a", "meaning", "aliases", "status", "unit",
             "exact_mappings", "narrow_mappings", "broad_mappings", "close_mappings",
             "related_mappings", "comments", "examples", "annotations"]
    return {k: pv[k] for k in order if k in pv}


def _enum_description(text):
    return f"{text} {LICENCE}"


def add_biofoodcomp(comp, drvd, bfc):
    """Add the BioFoodComp4.0 Components sheet to the merged rows: a tag of
    the older lists keeps its title and unit (the sheet's name becomes an
    alias, its unit fills a missing one) and gets the sheet's comment as
    description and its group; a new tag becomes a row.  Returns notes."""
    added = updated = 0
    for tag, b in bfc.items():
        # The sheet lists food components only, so its tags join the component
        # enum (its PH, pH of the food, is also a PART5 derived tag).
        target = comp
        row = target.get(tag)
        if row is None:
            target[tag] = dict(b)
            added += 1
            continue
        updated += 1
        row["lists"] = row["lists"] + [BIOFOODCOMP_LIST]
        row["group"] = b["group"]
        row["bfc_comment"] = b["bfc_comment"]
        row["bfc_notes"] = b["bfc_notes"]
        old_title = (row.get("description") or "").lower()
        # an alias only when the sheet's name differs, not when it only adds a
        # note to the same name ("... (original as from source)")
        if b["description"].lower() != old_title and not b["description"].lower().startswith(old_title):
            row["bfc_alias"] = b["description"]
        if not split_unit(row.get("unit") or "")[0] and b["unit"]:
            row["unit"] = b["unit"]
    return [f"BioFoodComp4.0: {added} new tags, {updated} tags of the older lists"]


def _group_pvs(pvs, rows, prefix):
    """Place values under the BioFoodComp4.0 groups by is_a (others under
    OTHER_GROUP) and return the values in tree order: each group, then its
    values in sheet order, then its subgroups."""
    members = {g: [] for g in GROUP_PARENTS}
    members[OTHER_GROUP] = []
    for tag in rows:                      # rows keep sheet order for BioFoodComp tags
        g = rows[tag].get("group") or OTHER_GROUP
        members.setdefault(g, []).append(f"{prefix}:{tag}")
    members[OTHER_GROUP].sort(key=natural_key)
    children = {}
    for g, parent in list(GROUP_PARENTS.items()) + [(OTHER_GROUP, None)]:
        children.setdefault(parent, []).append(g)
    out = {}

    def visit(g):
        if not members.get(g) and not any(_has_members(c) for c in children.get(g, [])):
            return
        entry = {"annotations": {"infoods_level": "group (BioFoodComp4.0 heading)"
                                 if g != OTHER_GROUP else "group"}}
        if GROUP_PARENTS.get(g):
            entry = {"is_a": GROUP_PARENTS[g], **entry}
        if g == OTHER_GROUP:
            entry["description"] = "INFOODS tagnames that BioFoodComp4.0's Components sheet does not list."
        out[g] = entry
        for k in members.get(g, []):
            pv = pvs[k]
            out[k] = {**({"is_a": g}), **pv}
        for c in children.get(g, []):
            visit(c)

    def _has_members(g):
        return bool(members.get(g)) or any(_has_members(c) for c in children.get(g, []))

    for top in children[None]:
        visit(top)
    return out


def build_enums(files, key=DEFAULT_KEY, source=None, config_file=MENU_CONFIG):
    """(enums, notes) from read_files() output."""
    source = source or {}
    comp, drvd, notes = merge(files)
    bfc = {}
    if source.get("biofoodcomp", True):
        bfc = read_biofoodcomp(source.get("biofoodcomp_file") or BIOFOODCOMP_TSV)
        if bfc:
            notes += add_biofoodcomp(comp, drvd, bfc)
            # BioFoodComp tags first, in sheet order, so groups list them so
            comp = {**{t: comp[t] for t in bfc if t in comp},
                    **{t: r for t, r in comp.items() if t not in bfc}}
    prefixes = dict(PREFIXES, **{k: v for k, v in (source.get("prefixes") or {}).items()
                                  if k in PREFIXES})
    enums = {}
    for name, rows, prefix, title, text in (
            (COMPONENT_ENUM, comp, "infoods", "INFOODS food component",
             "FAO/INFOODS food component identifiers (tagnames): the 1989 list "
             "(PART1-4), the 2006 revisions, the 2010 additions and the components of "
             "FAO/INFOODS BioFoodComp4.0 (2017), keyed infoods:<TAG>, under "
             "BioFoodComp4.0's component headings (keyed by name) by is_a, other tags "
             "under 'Other INFOODS tagnames'. Units are INFOODS's recommended units, "
             "per 100 g edible portion."),
            (DERIVED_ENUM, drvd, "infoods_drvd", "INFOODS derived food component",
             "FAO/INFOODS derived food components (1989 list, PART5): ratios and "
             "amounts per nitrogen, protein or fatty acid, used inside "
             "<DRVD-COMP> in INFOODS interchange files, keyed infoods_drvd:<TAG>.")):
        pvs = {}
        grouped = name == COMPONENT_ENUM and bfc and source.get("groups", True)
        for tag in (rows if grouped else sorted(rows, key=natural_key)):
            k, pv = make_pv(rows[tag], prefix)
            pvs[k] = pv
        if grouped:
            pvs = _group_pvs(pvs, rows, prefix)
        if pvs:
            enums[name] = {"title": title, "description": _enum_description(text),
                           "see_also": [INFO_PAGE], "permissible_values": pvs}
    comp_pvs = (enums.get(COMPONENT_ENUM) or {}).get("permissible_values") or {}
    mpath = _mapping_path(key, source)
    linked = add_usda_mappings(comp_pvs, read_sssom(mpath)) if mpath else 0
    notes.append(f"{linked} tags linked to USDA nutrients"
                 + (f" ({os.path.basename(mpath)})" if mpath else " (no mapping file)"))
    chebi_map = chebi_for_fdc(source, config_file)
    if chebi_map:
        m, c = add_chebi(comp_pvs, chebi_map)
        notes.append(f"ChEBI through CDNO: {m} meanings, {c} close mappings")
    for e in enums.values():
        e["permissible_values"] = {k: _order(v) for k, v in e["permissible_values"].items()}
    return enums, notes, prefixes


def process_infoods_source(key, source, config_file=MENU_CONFIG):
    """Write sources/{key}.yaml from sources/{key}.zip."""
    zip_path = f"sources/{key}.zip"
    if not os.path.exists(zip_path):
        print(f"  Skipping {key}: {zip_path} not found - run -f {key} first",
              file=sys.stderr)
        return
    try:
        files = read_files(zip_path)
    except RuntimeError as e:
        print(f"  Error: {key}: {e}", file=sys.stderr)
        return
    missing = [f for f in FILES if f not in files]
    if missing:
        print(f"  {key}: not in {zip_path}: " + ", ".join(missing), file=sys.stderr)
        if any(f.endswith(".xls") for f in missing):
            print(f"  {key}: the .xls lists are no longer at fao.org; -f {key} takes "
                  f"them from {XLS_COPIES}, or add saved copies with -a <file>",
                  file=sys.stderr)
    if not files:
        print(f"  Error: {zip_path} holds no INFOODS tagname file", file=sys.stderr)
        return
    enums, notes, prefixes = build_enums(files, key, source, config_file)
    used = {m.split(":", 1)[0] for e in enums.values() for pv in e["permissible_values"].values()
            for f in ("exact_mappings", "narrow_mappings", "close_mappings", "meaning")
            for m in ([pv[f]] if isinstance(pv.get(f), str) else pv.get(f) or [])}
    prefixes.update({p: u for p, u in USDA_PREFIXES.items() if p in used})
    if "CHEBI" in used:
        prefixes.update(CHEBI_PREFIX)
    schema = make_config_schema(
        id=INFO_PAGE,
        name=key,
        title=source.get("title") or _TITLE,
        description=source.get("description") or _DESCRIPTION,
        version=str(source.get("version") or ""),
        license=LICENSE_FIELD,
        prefixes=prefixes,
        enums=enums,
    )
    with open(f"sources/{key}.yaml", "w", encoding="utf-8") as f:
        yaml.dump(schema, f, Dumper=IndentedDumper, default_flow_style=False,
                  sort_keys=False, allow_unicode=True)
    counts = {n: len(e["permissible_values"]) for n, e in enums.items()}
    log_extraction(key, doc_detail=", ".join(sorted(files)), count=sum(counts.values()))
    print("  " + "; ".join(f"{n}: {c} values" for n, c in counts.items()))
    for n in notes:
        print(f"  {n}")


_TITLE = "FAO/INFOODS food component identifiers (tagnames)"
_DESCRIPTION = (
    "FAO/INFOODS food component identifiers (tagnames), the short codes food "
    "composition tables use for nutrients and other food components (PROCNT, FAT, "
    "VITC): the 1989 list (Klensin et al., United Nations University) with FAO's "
    "2006 revisions and 2010 additions. " + LICENCE)


# ---------------------------------------------------------------------------
# Fetch (-f) and add (-a)
# ---------------------------------------------------------------------------

def _download(url):
    print(f"  Fetching {url} ...")
    req = urllib.request.Request(url, headers=BROWSER_HEADERS)
    return urllib.request.urlopen(req, timeout=120).read()


def _canonical(name):
    """The INFOODS file name a saved file stands for, or None."""
    base = os.path.basename(name).lower()
    if base in _FILE_NAMES:
        return _FILE_NAMES[base]
    stem, _, ext = base.rpartition(".")
    if ext in ("csv", "tsv"):
        for f in (REVISIONS_FILE, NEW_2010_FILE):
            if f.lower().rsplit(".", 1)[0] == stem:
                return f.rsplit(".", 1)[0] + "." + ext
    return None


def _members(name, data):
    """[(zip member, bytes)] to store for one INFOODS file: the file and, for
    .xls, its .tsv copy."""
    out = [(name, data)]
    if name.lower().endswith(".xls"):
        try:
            out.append((name.rsplit(".", 1)[0] + ".tsv",
                        rows_to_tsv(xls_to_rows(data)).encode("utf-8")))
        except RuntimeError as e:
            print(f"  Warning: {e}; stored {name} only", file=sys.stderr)
    return out


def store(zip_path, items):
    """Write [(member, bytes)] into zip_path, keeping its other members."""
    keep = {}
    if os.path.exists(zip_path):
        with zipfile.ZipFile(zip_path) as z:
            keep = {n: z.read(n) for n in z.namelist()}
    stems = {n.lower().rsplit(".", 1)[0] for n, _ in items}
    for n in list(keep):
        if n.lower().rsplit(".", 1)[0] in stems:
            del keep[n]
    keep.update(dict(items))
    os.makedirs(os.path.dirname(zip_path) or ".", exist_ok=True)
    tmp = zip_path + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for n in sorted(keep, key=lambda n: (FILES.index(_canonical(n)) if _canonical(n) in FILES
                                             else 99, n)):
            z.writestr(n, keep[n])
    os.replace(tmp, zip_path)


def _local_items(path):
    """[(member, bytes)] of the INFOODS files in a saved file, folder or zip."""
    items = []
    if os.path.isdir(path):
        for n in sorted(os.listdir(path)):
            c = _canonical(n)
            if c and os.path.isfile(os.path.join(path, n)):
                with open(os.path.join(path, n), "rb") as f:
                    items += _members(c, f.read())
    elif zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                c = _canonical(n)
                if c and "__MACOSX" not in n:
                    items += _members(c, z.read(n))
    else:
        c = _canonical(path)
        if c:
            with open(path, "rb") as f:
                items += _members(c, f.read())
    return items


def _file_urls(source):
    files = source.get("files") or DEFAULT_URLS
    return [str(f) for f in files]


def fetch_infoods_source(key, source, config_file=MENU_CONFIG):
    zip_path = f"sources/{key}.zip"
    got, failed = [], []
    for url in _file_urls(source):
        name = _canonical(url.split("?", 1)[0])
        if not name:
            print(f"  {key}: {url} is not an INFOODS tagname file name ({', '.join(FILES)})",
                  file=sys.stderr)
            continue
        try:
            if re.match(r"^https?://", url):
                data = _download(url)
            else:
                with open(url, "rb") as f:
                    data = f.read()
        except Exception as e:
            failed.append(f"{name} ({e})")
            continue
        if name.lower().endswith(".txt") and b"<" not in data[:2000]:
            failed.append(f"{name} (not a tagname list)")
            continue
        got += _members(name, data)
    if got:
        store(zip_path, got)
        update_source_config(key, {"download_date": datetime.date.today().isoformat()},
                             config_file)
    if failed:
        print(f"  {key}: could not fetch " + "; ".join(failed)
              + f"; kept any earlier copy in {zip_path}. Save the file in a browser "
              f"and run -a with its path.", file=sys.stderr)
    process_infoods_source(key, source, config_file)


def _is_url(url):
    return bool(re.match(r"^https?://", url))


def match_infoods(url, config_file=MENU_CONFIG):
    """Return True if url is INFOODS (the word, FAO's tagnames page, a tagname
    file URL, or saved tagname files) and was handled."""
    url = url.strip()
    local_items = []
    if os.path.exists(url):
        local_items = _local_items(url)
        if not local_items:
            return False
    elif not (url.upper() in _WORDS or _PAGE_RE.match(url)
              or (_is_url(url) and _canonical(url.split("?", 1)[0])
                  and "fao.org" in url.lower())):
        return False
    key = DEFAULT_KEY
    try:
        with open(config_file) as f:
            config = yaml.safe_load(f) or {}
    except FileNotFoundError:
        config = {}
    zip_path = f"sources/{key}.zip"
    srcs = config.get("sources") or {}
    if key not in srcs:
        entry = make_source_entry(key, INFO_PAGE, CONTENT_TYPE, "zip", title=_TITLE,
                                  description=_DESCRIPTION)
        entry["see_also"] = INFO_PAGE
        entry["files"] = list(DEFAULT_URLS)
        entry["prefixes"] = dict(PREFIXES)
        uses = [k for k, v in srcs.items() if (v or {}).get("content_type") == "USDA_FDC"][:1]
        if uses:
            entry["uses"] = uses
        config.setdefault("sources", {})[key] = entry
        write_config(config, config_file)
        print(f"  Added source '{key}' to {config_file}")
    elif not local_items and not _is_url(url):
        print(f"  Skipping {url}: source key '{key}' already exists in {config_file}",
              file=sys.stderr)
        return True
    entry = (config.get("sources") or {})[key]
    if local_items:
        store(zip_path, local_items)
        print(f"  Stored " + ", ".join(n for n, _ in local_items) + f" in {zip_path}")
        process_infoods_source(key, entry, config_file)
    elif _is_url(url) and _canonical(url.split("?", 1)[0]):
        fetch_infoods_source(key, dict(entry, files=[url]), config_file)
    else:
        fetch_infoods_source(key, entry, config_file)
    return True


# ---------------------------------------------------------------------------
# Building the USDA crosswalk (command line)
# ---------------------------------------------------------------------------

# USDA tagnames that are an INFOODS tag plus a unit, or USDA's own spelling.
_USDA_SUFFIXES = ("_KCAL", "_KJ", "_IU", "_G")
_USDA_TAG_FIXES = {
    "FLD": ("FD", "skos:exactMatch", "USDA's tagname FLD for fluoride; INFOODS's is FD"),
    "VITA_RAE": ("VITA", "skos:narrowMatch",
                 "USDA's vitamin A in retinol activity equivalents (RAE), one way of "
                 "summing vitamin A activity; INFOODS's VITA predates RAE"),
}


def read_nutr_def(path):
    """[{nbr, unit, tag, name}] from USDA SR NUTR_DEF (ASCII ~ ^ file or CSV)."""
    with open(path, encoding="latin-1") as f:
        text = f.read()
    rows = []
    if "~^~" in text or text.startswith("~"):
        for line in text.splitlines():
            parts = [p.strip("~") for p in line.strip().split("^")]
            if len(parts) >= 4:
                rows.append({"nbr": parts[0], "unit": parts[1], "tag": parts[2],
                             "name": parts[3]})
    else:
        for r in csv.DictReader(io.StringIO(text)):
            r = {k.strip().lower(): (v or "").strip() for k, v in r.items()}
            rows.append({"nbr": r.get("nutr_no", ""), "unit": r.get("units", ""),
                         "tag": r.get("tagname", ""), "name": r.get("nutrdesc", "")})
    return [r for r in rows if r["nbr"]]


def read_fdc_ids(path):
    """{SR nutrient number: (FDC nutrient id, FDC name)} from FDC nutrient.csv
    (first row of a number wins, as in source_usda_fdc)."""
    out = {}
    if not path:
        return out
    with open(path, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            nbr = (r.get("nutrient_nbr") or "").strip()
            if nbr.endswith(".0"):
                nbr = nbr[:-2]
            if nbr and nbr not in out:
                out[nbr] = ((r.get("id") or "").strip(),
                            re.sub(r"\s+", " ", (r.get("name") or "").strip()))
    return out


def build_usda_mapping(tags, nutr_def, fdc_ids, sr_version="SR28"):
    """(SSSOM rows, unmatched USDA rows)."""
    rows, unmatched = [], []
    for n in nutr_def:
        tag = n["tag"].strip()
        if not tag:
            continue
        target, pred, why = None, "skos:exactMatch", f"USDA {sr_version} NUTR_DEF Tagname {tag}"
        if tag in tags:
            target = tag
        elif tag in _USDA_TAG_FIXES:
            target, pred, note = _USDA_TAG_FIXES[tag]
            why += f"; {note}"
        else:
            for suf in _USDA_SUFFIXES:
                if tag.endswith(suf) and tag[:-len(suf)] in tags:
                    target = tag[:-len(suf)]
                    why += f" (INFOODS tag {target} with the unit {n['unit']})"
                    break
        if not target or target not in tags:
            unmatched.append(n)
            continue
        label = tags[target]
        objs = [(f"usda_sr_nutrient:{n['nbr']}", n["name"])]
        if n["nbr"] in fdc_ids:
            fid, fname = fdc_ids[n["nbr"]]
            objs.append((f"usda_fdc_nutrient:{fid}", fname or n["name"]))
        for obj, olabel in objs:
            rows.append({"subject_id": f"infoods:{target}", "subject_label": label,
                         "predicate_id": pred, "object_id": obj, "object_label": olabel,
                         "mapping_justification": "semapv:ManualMappingCuration",
                         "comment": why})
    return rows, unmatched


SSSOM_COLUMNS = ["subject_id", "subject_label", "predicate_id", "object_id",
                 "object_label", "mapping_justification", "comment"]


def write_sssom(path, rows, comment):
    lines = ["# INFOODS tagnames to USDA SR and FDC nutrients", "# curie_map:"]
    for p, u in {**PREFIXES, **USDA_PREFIXES, "semapv": "https://w3id.org/semapv/vocab/",
                 "skos": "http://www.w3.org/2004/02/skos/core#"}.items():
        lines.append(f"#   {p}: {u}")
    lines.append(f"# comment: {comment}")
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write("\n".join(lines) + "\n")
        w = csv.DictWriter(f, fieldnames=SSSOM_COLUMNS, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: (natural_key(r["subject_id"]),
                                                r["object_id"].split(":")[0],
                                                natural_key(r["object_id"]))))


def _main(argv):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("files", nargs="?", help="sources/INFOODS.zip, or a folder or zip of the FAO files")
    ap.add_argument("--nutr-def", help="USDA SR NUTR_DEF.txt (or .csv) to build the USDA crosswalk")
    ap.add_argument("--fdc-nutrient", help="FDC nutrient.csv, for FDC nutrient ids")
    ap.add_argument("--sr-version", default="SR28")
    ap.add_argument("--out", default=USDA_MAPPING)
    ap.add_argument("--biofoodcomp", help="BioFoodComp4.0.xlsx (or a text dump of it) "
                    "to rebuild " + os.path.basename(BIOFOODCOMP_TSV))
    a = ap.parse_args(argv)
    if a.biofoodcomp:
        rows = build_biofoodcomp_rows(a.biofoodcomp)
        write_biofoodcomp_tsv(rows)
        print(f"{len(rows)} Components rows -> {BIOFOODCOMP_TSV}")
    tmp = None
    path = a.files
    if not path:
        return
    if not (zipfile.is_zipfile(path) and any(_canonical(n) for n in zipfile.ZipFile(path).namelist())):
        tmp = path = "/tmp/_infoods_files.zip"
        store(path, _local_items(a.files))
    files = read_files(path)
    comp, drvd, notes = merge(files)
    print(f"{len(comp)} component tags, {len(drvd)} derived tags")
    for n in notes:
        print(f"  {n}")
    bfc = read_biofoodcomp()
    if bfc:
        print(f"  " + add_biofoodcomp(comp, drvd, bfc)[0])
    if a.nutr_def:
        tags = {t: r["description"] for t, r in comp.items()}
        rows, unmatched = build_usda_mapping(tags, read_nutr_def(a.nutr_def),
                                             read_fdc_ids(a.fdc_nutrient), a.sr_version)
        write_sssom(a.out, rows,
                    f"Built from USDA {a.sr_version} NUTR_DEF (public domain) Tagname column; "
                    "USDA tagnames that add a unit (_KCAL, _KJ, _IU, _G) map to the INFOODS tag.")
        print(f"{len(rows)} mapping rows -> {a.out}; USDA tagnames not in INFOODS: "
              + ", ".join(f"{u['tag']} ({u['nbr']})" for u in unmatched if u["tag"]))
    if tmp:
        os.remove(tmp)


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    _main(sys.argv[1:])
