"""USDA Food and Nutrient Database for Dietary Studies (FNDDS) source for term_harvester.py.

FNDDS is USDA ARS's database of the foods and beverages people report eating
in What We Eat in America (WWEIA), the dietary interview of NHANES: one 8-digit
food code per food "as eaten", with its nutrient values, household portions and
the recipe of SR Legacy / Foundation Foods ingredients it was calculated from.
This source reads FNDDS as FoodData Central (FDC) publishes it, the "Survey
Foods (FNDDS)" CSV download:

  Download page:  https://fdc.nal.usda.gov/download-datasets
  Release zip:    https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_survey_food_csv_YYYY-MM-DD.zip
  ARS page:       https://www.ars.usda.gov/northeast-area/beltsville-md-bhnrc/beltsville-human-nutrition-research-center/food-surveys-research-group/docs/fndds/

Each FDC release covers one WWEIA survey cycle (2024-10-31 is FNDDS
2021-2023).  ``sources/{key}.zip`` keeps every release zip it has been given,
unmodified, as a member named as FDC names it; ``-a`` with another release
(URL or saved zip) adds it, ``-f`` adds the newest one from the download page.
-a with a survey zip (or USDA_FNDDS) also adds a USDA_WWEIA source from the
same file when the config has none.
The newest cycle gives the values; a food code found only in older cycles is
kept with ``status: obsolete`` and ``annotations.fndds_last_cycle`` (FNDDS
never reuses a discontinued code).  A plain FDC survey zip saved as
``sources/{key}.zip`` also works (one cycle).

Licence: FNDDS is a U.S. Government work in the public domain; data.gov lists
it with the U.S. public domain label (https://www.usa.gov/publicdomain/label/1.0/).
ARS asks users to cite it (CITATION below).

Enumerations (the entry's ``enums:`` picks some)
------------------------------------------------
USDA_FNDDS_Food
    The WWEIA food category menu with the FNDDS foods under it.  The WWEIA
    values (groups, subgroups and categories, keyed wweia:1002 etc.) are
    copied as they are from the USDA_WWEIA source's yaml (named in uses:,
    else any in the config; run its -c first), or, without one, built by the
    WWEIA module from this release's wweia_food_category.csv and its built-in
    hierarchy.  (LinkML's enum inherits is not something -b resolves, so the
    values are copied.)  Each FNDDS food code is a value keyed
    ``fndds_food:<code>`` (``fndds_food:11111000``) ``is_a`` its WWEIA
    category, titled with the main food description; additional descriptions
    and common names in ``aliases``; annotations ``fdc_id``,
    ``fndds_food_group`` (the code's first two digits, the FNDDS food coding
    scheme's group) and, when not 0, ``moisture_change`` (%).
    A food made from one ingredient with no retention code and no moisture
    change is that ingredient: ``exact_mappings`` gets it as a CURIE
    (``usda_ndb:1077``, ``usda_ndb:9501FF``, or an FNDDS food code
    ingredient as ``fndds_food:``).  FNDDS ingredient codes are NDB
    numbers of SR Legacy or of Foundation Foods, keyed as the USDA_FDC source
    keys its foods (``source_usda_fdc.ndb_curie``).  For the few numbers that
    Foundation Foods reuses for a different food (FF_NDB_CLASHES) the
    ingredient's description is compared with the FDC food lists (the
    USDA_FDC source's zips, or ``fdc_food_zips:``) to pick the dataset
    (IngredientCodes); without them those numbers are taken as SR Legacy,
    with a warning.
    FoodOn: the shipped SSSOM file FOODON_MAPPING_FILE
    (``sources/source_usda_fndds_foodon.sssom.tsv``; a project's
    ``sources/{key}_foodon_mappings.sssom.tsv`` or ``foodon_mapping_file:``
    wins) gives exact and broad matches to FoodOn food material terms
    (FoodOnMatcher; exact rows checked by hand), and the FoodOn reference
    source in uses: (FOODON_REF, its FOODON_Reference_Food enum) adds the
    links of a one-ingredient food's USDA food.  They go in exact_mappings,
    broad_mappings (the FoodOn term is broader), narrow_mappings and
    close_mappings; an exact FoodOn term drops the looser ones.  No value has
    a ``meaning`` unless ``foodon_meaning: true``, which makes a food's one
    exact FoodOn term its meaning.  ``sources/{key}_foodon.sssom.tsv`` lists
    every link used, with where it came from.
    ``include.concepts`` / ``minus.concepts`` are value keys (WWEIA values or
    foods), applied at -c (skipped at -b).
USDA_FNDDS_Portion
    FNDDS portion codes (household measures such as "1 cup", "1 fl oz",
    "Quantity not specified"), keyed ``fndds_portion:<code>``, code order.

Data tables (written into sources/{key}.zip; ``data_tables:`` picks some)
------------------------------------------------------------------------
USDA_FNDDS_Nutrients.tsv
    One row per food code, one column per nutrient: its value per 100 g.
    Four header rows like the USDA_FDC nutrient tables: the nutrient's group
    (source_usda_fdc.classify_nutrient), title, id (usda_fdc_nutrient:<id>)
    and UCUM unit per 100 g.
USDA_FNDDS_Portions.tsv
    One row per portion of a food: portion code and description, gram weight,
    and for a volume measure ("1 cup", "1 fl oz") its UCUM code, volume in mL
    and the household density (g/mL).  Three header rows (title, id, unit).
USDA_FNDDS_Ingredients.tsv
    One row per recipe ingredient of a food: ingredient CURIE (usda_ndb:,
    fndds_food: or, for the FSRG-made 6-digit codes,
    fndds_ingredient:),
    description, amount and unit as FNDDS gives them, gram weight, its share of
    the recipe weight (%), and the retention code (a USDA_NRF row of the
    USDA_FDC source).  Three header rows.

Config entry (see README.md):

    USDA_FNDDS:
      content_type: USDA_FNDDS
      file_format: zip
      reachable_from:
        source_ontology: https://fdc.nal.usda.gov/download-datasets
      enums: [USDA_FNDDS_Food, USDA_FNDDS_Portion]
      uses: [USDA_WWEIA, FOODON_Reference_Ingredient]

Public API used by term_harvester.py:
    process_usda_fndds_source(key, source, config_file=MENU_CONFIG)
    fetch_usda_fndds_source(key, source, config_file)
    match_usda_fndds(url, config_file)
"""

import collections
import copy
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
    keys_from_minus,
    log_extraction,
    make_config_schema,
    make_source_entry,
    update_source_config,
    write_config,
)
from source_efsa_foodex2 import filter_branches
from source_engineers_toolbox import write_zip_members
import source_usda_wweia as wweia
from source_usda_fdc import (
    FF_NDB_CLASHES,
    NDB_PREFIX,
    NDB_PREFIX_URL,
    ndb_curie,
    _VOLUME_ALIASES,
    _VOLUME_MEASURES,
    _VOLUME_RE,
    _ucum_unit,
    classify_nutrient,
)

CONTENT_TYPE = "USDA_FNDDS"
DEFAULT_KEY = "USDA_FNDDS"
FDC_DOWNLOAD_PAGE = "https://fdc.nal.usda.gov/download-datasets"
FDC_DATASET_BASE = "https://fdc.nal.usda.gov/fdc-datasets/"
INFO_PAGE = ("https://www.ars.usda.gov/northeast-area/beltsville-md-bhnrc/"
             "beltsville-human-nutrition-research-center/food-surveys-research-group/"
             "docs/fndds/")
# Also a saved copy renamed by a browser ("..._2024-10-31 (2).zip").
_ZIP_NAME_RE = re.compile(
    r"FoodData_Central_survey_food_csv_(?:%20)?(\d{4}-\d{2}-\d{2})[^/]*?\.zip", re.IGNORECASE)
_WORDS = {"USDA_FNDDS", "FNDDS"}
_ARS_PAGE_RE = re.compile(r"^https?://(?:www\.)?ars\.usda\.gov/.*/docs/fndds[\w-]*/?$",
                          re.IGNORECASE)

LICENSE = ("Public domain (U.S. Government work; "
           "https://www.usa.gov/publicdomain/label/1.0/)")
CITATION = ("U.S. Department of Agriculture, Agricultural Research Service. "
            "USDA Food and Nutrient Database for Dietary Studies {cycle}. "
            "Food Surveys Research Group Home Page, www.ars.usda.gov/nea/bhnrc/fsrg")

ENUMS = ("USDA_FNDDS_Food", "USDA_FNDDS_Portion")
DATA_TABLES = ("USDA_FNDDS_Nutrients", "USDA_FNDDS_Portions", "USDA_FNDDS_Ingredients")

# Stub prefixes: USDA publishes no page per food code, nutrient or portion code,
# so these expand under term-harvester namespaces (as USDA_FDC's do) until it
# does; an entry's prefixes: overrides any of them.  usda_ndb,
# usda_sr_nutrient and usda_fdc_nutrient are the USDA_FDC / FOODON_REF sources'
# own prefixes.
# WWEIA_PREFIX is the USDA_WWEIA source's prefix for its values.
_TH = "https://fdc.nal.usda.gov/download-datasets/"
WWEIA_PREFIX = wweia.PREFIX
PREFIXES = {
    "fndds_food":       _TH,
    "fndds_portion":    _TH,
    "fndds_ingredient": _TH,
    NDB_PREFIX: NDB_PREFIX_URL,
    "usda_sr_nutrient": _TH,
    "usda_fdc_nutrient": _TH,
    WWEIA_PREFIX: wweia.PREFIX_URL,
    "FOODON": "http://purl.obolibrary.org/obo/FOODON_",
}

_MOISTURE_RE = re.compile(r"Moisture change:\s*(-?[\d.]+)\s*%", re.IGNORECASE)
_FOODON_SLOTS = {"exact_mappings": "exact_mappings", "close_mappings": "close_mappings",
                 "broad_mappings": "narrow_mappings", "narrow_mappings": "broad_mappings"}
_PREDICATES = {"exact_mappings": "skos:exactMatch", "close_mappings": "skos:closeMatch",
               "broad_mappings": "skos:broadMatch", "narrow_mappings": "skos:narrowMatch"}


def _natural(code):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", str(code))]


# ---------------------------------------------------------------------------
# Reading FDC survey releases
# ---------------------------------------------------------------------------

class Release:
    """One FDC survey (FNDDS) CSV release: its tables, cycle and release date."""

    def __init__(self, name, data):
        self.name = name
        self._zip = zipfile.ZipFile(io.BytesIO(data))
        self._members = {os.path.basename(n): n for n in self._zip.namelist()
                         if not os.path.basename(n).startswith(".")
                         and "__MACOSX" not in n}
        m = _ZIP_NAME_RE.search(name)
        self.release = m.group(1) if m else ""
        survey = self.rows("survey_fndds_food.csv")
        starts = sorted({r.get("start_date", "")[:4] for r in survey} - {""})
        ends = sorted({r.get("end_date", "")[:4] for r in survey} - {""})
        self.end = max((r.get("end_date", "") for r in survey), default="")
        self.cycle = (f"{starts[0]}-{ends[-1]}" if starts and ends and starts[0] != ends[-1]
                      else (ends[-1] if ends else self.release))

    def has(self, table):
        return table in self._members

    def read(self, table):
        """The bytes of member *table*, or b""."""
        return self._zip.read(self._members[table]) if table in self._members else b""

    def rows(self, table):
        if table not in self._members:
            return []
        text = self._zip.read(self._members[table]).decode("utf-8-sig", errors="replace")
        return list(csv.DictReader(io.StringIO(text)))


def is_survey_zip(path_or_bytes):
    """True if a zip (path or bytes) is an FDC survey release (has survey_fndds_food.csv)."""
    try:
        src = io.BytesIO(path_or_bytes) if isinstance(path_or_bytes, bytes) else path_or_bytes
        with zipfile.ZipFile(src) as z:
            return any(os.path.basename(n) == "survey_fndds_food.csv" for n in z.namelist())
    except (zipfile.BadZipFile, OSError):
        return False


def read_releases(zip_path):
    """Releases in sources/{key}.zip, oldest first: the release zips it holds,
    or the zip itself when it is one release."""
    out = []
    with zipfile.ZipFile(zip_path) as z:
        names = z.namelist()
        if any(os.path.basename(n) == "survey_fndds_food.csv" for n in names):
            with open(zip_path, "rb") as f:
                out.append(Release(os.path.basename(zip_path), f.read()))
        else:
            for n in names:
                if n.lower().endswith(".zip"):
                    data = z.read(n)
                    if is_survey_zip(data):
                        out.append(Release(n, data))
    out.sort(key=lambda r: (r.end, r.release))
    return out


# ---------------------------------------------------------------------------
# Foods
# ---------------------------------------------------------------------------

def _foods(rel):
    """{food code: info} for one release."""
    food = {r["fdc_id"]: r for r in rel.rows("food.csv")}
    attrs = collections.defaultdict(lambda: collections.defaultdict(list))
    types = {r["id"]: r.get("name", "") for r in rel.rows("food_attribute_type.csv")}
    for r in sorted(rel.rows("food_attribute.csv"),
                    key=lambda r: _natural(r.get("seq_num") or "0")):
        kind = types.get(r.get("food_attribute_type_id", ""), "")
        if kind in ("Attribute", "Update Log") and r.get("name"):
            kind = r["name"]
        attrs[r["fdc_id"]][kind].append((r.get("value") or "").strip())
    out = {}
    for r in rel.rows("survey_fndds_food.csv"):
        code = (r.get("food_code") or "").strip()
        if not code:
            continue
        a = attrs.get(r["fdc_id"], {})
        moisture = None
        for v in a.get("Adjustments", []):
            m = _MOISTURE_RE.search(v)
            if m:
                moisture = m.group(1)
        out[code] = {
            "fdc_id": r["fdc_id"],
            "description": (food.get(r["fdc_id"], {}).get("description") or "").strip(),
            "wweia": (r.get("wweia_category_number") or "").strip(),
            "aliases": [(v[1:-1] if v.startswith('"') and v.endswith('"') else v)
                        for v in a.get("Additional Description", []) + a.get("Common Name", [])
                        if v],
            "moisture": moisture,
        }
    return out


def _ingredients(rel):
    """{fdc_id: [input_food rows, by seq_num]}."""
    out = collections.defaultdict(list)
    for r in rel.rows("input_food.csv"):
        out[r["fdc_id"]].append(r)
    for rows in out.values():
        rows.sort(key=lambda r: _natural(r.get("seq_num") or "0"))
    return out


def _norm(text):
    return re.sub(r"\s+", " ", (text or "").strip().lower())


class IngredientCodes:
    """Turns FNDDS ingredient codes into CURIEs.

    An 8-digit code is an FNDDS food (or a recipe-only 9999 code), a 6-digit
    code starting with 9 one of FSRG's own ingredients, and a 4-5 digit code an
    NDB number, of SR Legacy or of Foundation Foods, as usda_ndb: (ndb_curie).
    Foundation Foods nearly always reuses an SR Legacy number for the same
    food; for the few it reused for a different food (FF_NDB_CLASHES: 9501 is
    golden delicious in SR Legacy, honeycrisp in Foundation Foods) the
    Foundation Foods food is usda_ndb:9501FF.  With the FDC food lists at hand
    (*ff*, *sr*: {NDB number: description}) the ingredient description picks
    which: FF when only Foundation Foods has that number with that
    description.  Without them such a number is taken as SR Legacy and
    *unchecked* counts it."""

    def __init__(self, ff=None, sr=None):
        self.ff, self.sr = ff or {}, sr or {}
        self.checked = bool(self.ff and self.sr)
        self.unchecked = set()
        self.unmatched = set()

    def curie(self, code, description=""):
        code = (code or "").strip()
        if not code.isdigit():
            return ""
        if len(code) == 8:
            return f"fndds_food:{code}"
        if len(code) == 6 and code.startswith("9"):
            return f"fndds_ingredient:{code}"
        ndb = str(int(code))
        if ndb not in FF_NDB_CLASHES:
            return ndb_curie(ndb)
        if not self.checked:
            self.unchecked.add(ndb)
            return ndb_curie(ndb)
        d = _norm(description)
        in_ff, in_sr = _norm(self.ff.get(ndb)) == d, _norm(self.sr.get(ndb)) == d
        if not (in_ff or in_sr):
            self.unmatched.add(ndb)
        return ndb_curie(ndb, foundation=in_ff and not in_sr)


def fdc_food_lists(source, config_file=MENU_CONFIG):
    """({NDB: description} of Foundation Foods, of SR Legacy) from the FDC CSV
    zips in the entry's fdc_food_zips:, else the USDA_FDC source's zip and its
    nutrient_value_zips (the SR Legacy download)."""
    paths = list(source.get("fdc_food_zips") or [])
    if not paths:
        try:
            with open(config_file) as f:
                cfg = (yaml.safe_load(f) or {}).get("sources") or {}
        except FileNotFoundError:
            cfg = {}
        for k, s in cfg.items():
            if (s or {}).get("content_type") == "USDA_FDC":
                paths += [f"sources/{k}.zip"] + list(s.get("nutrient_value_zips") or [])
    lists = {"foundation_food.csv": {}, "sr_legacy_food.csv": {}}
    for path in paths:
        if not os.path.exists(path) or not zipfile.is_zipfile(path):
            continue
        with zipfile.ZipFile(path) as z:
            names = {os.path.basename(n): n for n in z.namelist()
                     if not os.path.basename(n).startswith(".")}
            if "food.csv" not in names:
                continue
            read = lambda n: csv.DictReader(io.TextIOWrapper(z.open(names[n]),
                                                             encoding="utf-8-sig"))
            wanted = [n for n in lists if n in names]
            if not wanted:
                continue
            desc = {r["fdc_id"]: r.get("description", "") for r in read("food.csv")}
            for n in wanted:
                for r in read(n):
                    ndb = (r.get("NDB_number") or "").strip()
                    if ndb.isdigit():
                        lists[n][str(int(ndb))] = desc.get(r["fdc_id"], "")
    return lists["foundation_food.csv"], lists["sr_legacy_food.csv"]


def single_ingredient(rows, moisture, codes):
    """The CURIE of a food's only ingredient when the food is just that
    ingredient (no retention code, no moisture change), else ""."""
    if len(rows) != 1:
        return ""
    r = rows[0]
    if (r.get("retention_code") or "0").strip() not in ("0", ""):
        return ""
    if moisture not in (None, "0", "0.0"):
        return ""
    return codes.curie(r.get("sr_code"), r.get("sr_description"))


def _config_sources(config_file):
    try:
        with open(config_file) as f:
            return (yaml.safe_load(f) or {}).get("sources") or {}
    except FileNotFoundError:
        return {}


def _used_keys(source, config_file, content_type):
    """Keys of the sources of *content_type* named in uses:, else all in the config."""
    cfg = _config_sources(config_file)
    keys = [k for k in source.get("uses") or []
            if (cfg.get(k) or {}).get("content_type") == content_type]
    return keys or [k for k, s in cfg.items() if (s or {}).get("content_type") == content_type]


def foodon_links(source, config_file=MENU_CONFIG):
    """{usda_ndb CURIE: [(slot seen from the USDA food, FoodOn CURIE, label)]}
    from FOODON_Reference_Food in the yaml of each FOODON_REF source in uses:."""
    out = collections.defaultdict(list)
    for key in _used_keys(source, config_file, "FOODON_REF"):
        path = f"sources/{key}.yaml"
        if not os.path.exists(path):
            print(f"  Warning: {path} not found (run -c {key} first); no FoodOn links "
                  "through one-ingredient foods", file=sys.stderr)
            continue
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        pvs = (((data.get("enums") or {}).get("FOODON_Reference_Food") or {})
               .get("permissible_values") or {})
        for k, pv in pvs.items():
            pv = pv or {}
            curie = pv.get("meaning") or k.replace("_", ":", 1)
            if pv.get("status") == "obsolete":
                continue
            for slot, mine in _FOODON_SLOTS.items():
                for m in pv.get(slot) or []:
                    pfx, _, local = str(m).partition(":")
                    if pfx.lower() == NDB_PREFIX and local:
                        out[f"{pfx.lower()}:{local}"].append((mine, curie, pv.get("title", "")))
    return out


def wweia_values(source, config_file, rel):
    """(WWEIA permissible values, where they came from): the
    USDA_WWEIA_Food_Category enum of the USDA_WWEIA source's yaml (uses:, else
    any in the config), else built by the WWEIA module from this release's
    wweia_food_category.csv with its built-in hierarchy."""
    for key in _used_keys(source, config_file, wweia.CONTENT_TYPE):
        path = f"sources/{key}.yaml"
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
            pvs = ((data.get("enums") or {}).get(wweia.ENUM) or {}).get("permissible_values")
            if pvs:
                return copy.deepcopy(pvs), f"sources/{key}.yaml"
        print(f"  Warning: {path} not found (run -c {key} first); using the WWEIA "
              "module's built-in hierarchy", file=sys.stderr)
    data = rel.read(wweia.CSV_MEMBER)
    if not data:
        return {}, ""
    cats = wweia.read_category_csv(data)
    rows = wweia._hierarchy_rows({}, {}, [rel.cycle], cats, rel.cycle)
    pvs, _unplaced, _old = wweia.build_values(cats, rows, rel.cycle)
    return pvs, f"{wweia.CSV_MEMBER} of the {rel.release or rel.name} release"


# ---------------------------------------------------------------------------
# FNDDS foods to FoodOn
# ---------------------------------------------------------------------------
# The shipped SSSOM file FOODON_MAPPING_FILE maps FNDDS food codes to FoodOn
# food material terms: skos:exactMatch, skos:broadMatch (the FoodOn term is
# broader), skos:narrowMatch, skos:closeMatch.  -c reads it (a project's
# sources/{key}_foodon_mappings.sssom.tsv, or foodon_mapping_file:, wins);
# `python sources/source_usda_fndds.py --foodon FOODON_ZIP SURVEY_ZIP` rebuilds
# it from FoodOn (the FOODON_REF source's zip) by match_foodon.

FOODON_MAPPING_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                   "source_usda_fndds_foodon.sssom.tsv")
SSSOM_COLUMNS = ["subject_id", "subject_label", "predicate_id", "predicate_modifier",
                 "object_id", "object_label",
                 "mapping_justification", "confidence", "comment", "reviewer_label"]
_SLOT_OF = {"skos:exactMatch": "exact_mappings", "skos:broadMatch": "broad_mappings",
            "skos:narrowMatch": "narrow_mappings", "skos:closeMatch": "close_mappings"}
# "NFS" / "NS as to ..." say a detail is unknown, not what the food is.
_NOT_SPECIFIED_RE = re.compile(r"\b(?:NFS|NS as to [^,]*|not further specified)\b", re.I)
# Label words of a FoodOn term reached by a synonym that may be missing from
# the FNDDS description without making the term narrower.
# A dropped part that says the food was made up from a dry form, and the
# FoodOn labels of such dry forms, which are then not broader.
_MADE_UP_RE = re.compile(r"\b(reconstituted|prepared|made with)\b", re.I)
# A bare "100%" part is a purity qualifier, not a semantic modifier: strip it
# before trying an exact match ("Pomegranate juice, 100%" == "pomegranate juice").
_HUNDRED_PCT_RE = re.compile(r"^100\s*%$")
_DRY_FORM_RE = re.compile(r"\b(dry|dried|powder\w*|concentrate\w*|mix)\b", re.I)
# Meats and fish that FNDDS names first, before the cut or product
# ("Beef, steak", "Chicken, drumstick"), so the second part may hold the head.
_MEATS = {"beef", "pork", "lamb", "veal", "chicken", "turkey", "duck", "goat", "fish",
          "venison", "bison", "rabbit", "goose", "mutton"}
_NEUTRAL_WORDS = {"food", "product", "liquid", "drink", "beverage", "dish", "prepared"}


def _norm_words(text, bag):
    """The words of *text* in order, normalised as the matcher's word bags are."""
    return [w for w in (" ".join(sorted(bag(w))) for w in re.split(r"\s+", text)) if w]


def _parts(description):
    d = re.sub(r"\([^)]*\)", " ", description or "")
    d = _NOT_SPECIFIED_RE.sub(" ", d)
    return [p.strip() for p in d.split(",") if p.strip()]


class FoodOnMatcher:
    """FoodOn food material terms for FNDDS food descriptions, by word bags.

    Exact: the description's words (without NFS / NS as to ..., parentheses)
    are a FoodOn label's words (high confidence), or a synonym's (medium).
    Broad: the same for the description with its last comma parts dropped,
    one at a time, so the first hit is the narrowest broader term (medium for
    a label, low for a synonym).  A term reached by a synonym must have no
    label word that the description lacks (other than _NEUTRAL_WORDS), or it
    is more specific in some other way ("Milk, human" is not "cow milk").
    The term's head word (the last word of its label before any parenthesis
    or comma, past _NEUTRAL_WORDS) must be a word of the description's first
    part, which names the food in FNDDS ("Tortilla, flour" is not "tortilla
    flour"); after a meat named first ("Beef, steak") the second part
    counts too.  A description with a parenthesis that FNDDS uses for a brand or
    detail ("Cheeseburger (McDonalds)") gets broadMatch, not exactMatch.  A
    description that lists foods (a part after the first starts with "and" or
    "or") gets no broadMatch, since its first part is only one of them."""

    def __init__(self, fo, terms):
        from source_foodon_reference import _bag
        self._bag = _bag
        self.fo = fo
        self.label_idx = collections.defaultdict(set)
        self.syn_idx = collections.defaultdict(set)
        for t in terms:
            if fo.label.get(t):
                self.label_idx[_bag(fo.label[t])].add(t)
            for n in fo.synonyms.get(t, ()):
                self.syn_idx[_bag(n)].add(t)

    def head(self, term):
        label = re.split(r"[(,]", self.fo.label.get(term, ""))[0]
        words = [w for w in self._bag(label) and _norm_words(label, self._bag)
                 if w not in _NEUTRAL_WORDS]
        return words[-1] if words else ""

    def _look(self, words, desc_bag, first):
        if not words:
            return [], ""
        for idx, how in ((self.label_idx, "label"), (self.syn_idx, "synonym")):
            ts = sorted(t for t in idx.get(words) or () if self.head(t) in first)
            if how == "synonym":
                ts = [t for t in ts
                      if not (self._bag(self.fo.label.get(t, "")) - words - _NEUTRAL_WORDS)]
            if ts:
                return ts, how
        return [], ""

    def match(self, description):
        """(predicate, [terms], confidence, how) or ("", [], "", "")."""
        parts = _parts(description)
        if not parts:
            return "", [], "", ""
        desc_bag = self._bag(" ".join(parts))
        first = self._bag(parts[0])
        if first & _MEATS and len(parts) > 1:
            first = first | self._bag(parts[1])   # "Beef, steak, chuck": a beef steak
        detail = re.findall(r"\(([^)]*)\)", description or "")
        ts, how = self._look(desc_bag, desc_bag, first)
        if ts and detail:
            return ("skos:broadMatch", ts, "medium" if how == "label" else "low",
                    f"{how}, without '({'), ('.join(detail)})'")
        if ts:
            return "skos:exactMatch", ts, "high" if how == "label" else "medium", how
        # "X juice, 100%" is semantically equivalent to "X juice": strip bare
        # percentage qualifiers and retry as an exact match.
        if not detail:
            pct_parts = [p for p in parts if not _HUNDRED_PCT_RE.match(p)]
            if pct_parts and pct_parts != parts:
                ts, how = self._look(self._bag(" ".join(pct_parts)), desc_bag, first)
                if ts:
                    return ("skos:exactMatch", ts, "high" if how == "label" else "medium",
                            f"{how}, without '100%'")
        if any(re.match(r"(and|or)\b", p, re.I) for p in parts[1:]):
            return "", [], "", ""   # a list of foods ("Corned beef, potatoes, and ...")
        for n in range(len(parts) - 1, 0, -1):
            ts, how = self._look(self._bag(" ".join(parts[:n])), desc_bag, first)
            if _MADE_UP_RE.search(", ".join(parts[n:])):
                # "Milk, dry, reconstituted": not the dry form any more
                ts = [t for t in ts if not _DRY_FORM_RE.search(self.fo.label.get(t, ""))]
            if ts:
                dropped = ", ".join(parts[n:])
                return ("skos:broadMatch", ts, "medium" if how == "label" else "low",
                        f"{how}, without '{dropped}'")
        return "", [], "", ""


def foodon_terms(fo):
    """FoodOn food material terms (FOODON:00002403 minus agency product types),
    not deprecated or obsolete."""
    import source_foodon_reference as fr
    out = fo.descendants(fr.FOOD_MATERIAL) - fo.descendants(fr.AGENCY_PRODUCT_TYPE)
    return {t for t in out if t.startswith("FOODON:") and t not in fo.deprecated
            and not fo.label.get(t, "").lower().startswith("obsolete")}


def build_foodon_mappings(foodon_zip, release):
    """SSSOM rows for the release's foods, matched to FoodOn in *foodon_zip*;
    a description with more than one term at its best step gets none."""
    import source_foodon_reference as fr
    fo = fr.read_foodon(foodon_zip)
    m = FoodOnMatcher(fo, foodon_terms(fo))
    rows = []
    for code, info in sorted(_foods(release).items(), key=lambda x: _natural(x[0])):
        pred, ts, conf, how = m.match(info["description"])
        if len(ts) != 1:
            continue
        rows.append({"subject_id": f"fndds_food:{code}",
                     "subject_label": info["description"], "predicate_id": pred,
                     "object_id": ts[0], "object_label": fo.label.get(ts[0], ""),
                     "mapping_justification": "semapv:LexicalMatching",
                     "confidence": conf, "comment": how, "reviewer_label": ""})
    return rows


_SSSOM_HEADER = (
    "# mapping_set_id: https://fdc.nal.usda.gov/download-datasets/"
    "sources/source_usda_fndds_foodon.sssom.tsv\n"
    "# mapping_set_description: USDA FNDDS {cycle} foods to FoodOn food material terms, "
    "by word bags of the FNDDS description and FoodOn labels and synonyms "
    "(source_usda_fndds.FoodOnMatcher); skos:broadMatch means the FoodOn term is "
    "broader. Rows with a reviewer_label were checked by hand and are kept on rebuild; predicate_modifier Not marks a match turned down.\n"
    "# mapping_date: {date}\n"
    "# curie_map:\n"
    "#   fndds_food: https://fdc.nal.usda.gov/download-datasets/\n"
    "#   FOODON: http://purl.obolibrary.org/obo/FOODON_\n"
    "#   skos: http://www.w3.org/2004/02/skos/core#\n"
    "#   semapv: https://w3id.org/semapv/vocab/\n")


def read_sssom(path):
    with open(path, encoding="utf-8") as f:
        lines = [l for l in f if not l.startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t"))


def write_sssom(path, rows, header=""):
    with open(path, "w", encoding="utf-8", newline="") as f:
        if header:
            f.write(header)
        w = csv.DictWriter(f, SSSOM_COLUMNS, delimiter="\t", lineterminator="\n",
                           extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def foodon_mappings(key, source):
    """{food code: [(slot, FoodOn CURIE, label, justification, comment)]} from
    the project's or the shipped FoodOn SSSOM file."""
    path = source.get("foodon_mapping_file") or f"sources/{key}_foodon_mappings.sssom.tsv"
    if not os.path.exists(path):
        path = FOODON_MAPPING_FILE
    out = collections.defaultdict(list)
    if not os.path.exists(path):
        print(f"  Warning: no FoodOn mapping file ({path}); FNDDS foods get no FoodOn "
              "mappings but those through one-ingredient foods", file=sys.stderr)
        return out
    for r in read_sssom(path):
        if (r.get("predicate_modifier") or "").strip() == "Not":
            continue            # reviewed and turned down
        slot = _SLOT_OF.get((r.get("predicate_id") or "").strip())
        code = (r.get("subject_id") or "").split(":", 1)[-1].strip()
        if slot and code and r.get("object_id"):
            out[code].append((slot, r["object_id"].strip(), r.get("object_label", ""),
                              r.get("mapping_justification", ""), r.get("comment", "")))
    return out


# ---------------------------------------------------------------------------
# USDA_FNDDS_Food
# ---------------------------------------------------------------------------

def build_food_enum(releases, source, wpvs, chain, lexical, review, codes):
    """permissible_values of USDA_FNDDS_Food: the WWEIA values (wpvs), with each
    food under its WWEIA category, in tree order; and the food codes WWEIA does
    not place."""
    newest = releases[-1]
    current = _foods(newest)
    ingredients = _ingredients(newest)
    older = {}
    for rel in releases[:-1]:
        for code, info in _foods(rel).items():
            if code not in current:
                older[code] = dict(info, cycle=rel.cycle)
    pvs = dict(wpvs)
    unplaced = []
    use_meaning = bool(source.get("foodon_meaning"))
    for code in sorted(set(current) | set(older), key=_natural):
        info = current.get(code) or older[code]
        parent = f"{WWEIA_PREFIX}:{info['wweia']}" if info["wweia"] else ""
        if parent not in wpvs:
            unplaced.append(code)
            parent = ""
        pvs[f"fndds_food:{code}"] = _food_pv(
            code, info, parent,
            ingredients.get(info["fdc_id"], []) if code in current else [],
            chain, lexical.get(code, []), review, codes, use_meaning,
            obsolete=code not in current)
    if unplaced:
        print(f"  Warning: {len(unplaced)} FNDDS foods whose WWEIA category is not among "
              f"the WWEIA values, listed at the top: {', '.join(unplaced[:10])}",
              file=sys.stderr)
    return wweia.tree_order(pvs)


def _food_pv(code, info, parent, rows, chain, lexical, review, codes, use_meaning,
             obsolete=False):
    pv = {"title": info["description"] or code}
    if parent:
        pv["is_a"] = parent
    aliases = [a for a in dict.fromkeys(info["aliases"]) if a != pv["title"]]
    if aliases:
        pv["aliases"] = aliases
    if obsolete:
        pv["status"] = "obsolete"
    subject = f"fndds_food:{code}"
    links = []          # (slot, FoodOn CURIE, label, justification, comment)
    links += lexical
    one = single_ingredient(rows, info["moisture"], codes)
    if one:
        pv["exact_mappings"] = [one]
        for slot, curie, label in chain.get(one, []):
            links.append((slot, curie, label, "semapv:MappingChaining",
                          f"via {one} ({rows[0].get('sr_description', '')}), the food's "
                          "only ingredient"))
    exact = {c for s, c, *_ in links if s == "exact_mappings"}
    seen = set()
    for slot, curie, label, why, comment in links:
        if exact and slot != "exact_mappings":
            continue            # an exact FoodOn term makes the looser links redundant
        if (slot, curie) in seen:
            continue
        seen.add((slot, curie))
        if use_meaning and slot == "exact_mappings" and len(exact) == 1:
            pv["meaning"] = curie
        else:
            pv.setdefault(slot, []).append(curie)
        review.append({"subject_id": subject, "subject_label": pv["title"],
                       "predicate_id": _PREDICATES[slot], "object_id": curie,
                       "object_label": label, "mapping_justification": why,
                       "comment": comment})
    ann = {"fdc_id": int(info["fdc_id"]) if info["fdc_id"].isdigit() else info["fdc_id"],
           "fndds_food_group": code[:2]}
    if info["moisture"] not in (None, "0", "0.0"):
        ann["moisture_change"] = float(info["moisture"])
    if obsolete:
        ann["fndds_last_cycle"] = info["cycle"]
    pv["annotations"] = ann
    order = ("title", "aliases", "meaning", "is_a", "status", "exact_mappings",
             "close_mappings", "broad_mappings", "narrow_mappings", "annotations")
    return {k: pv[k] for k in order if k in pv}


# ---------------------------------------------------------------------------
# Nutrients and portions
# ---------------------------------------------------------------------------

def _nutrient_info(rel):
    """[(code, fdc nutrient row)] for the nutrients FNDDS gives values for, FDC rank order."""
    by_nbr = {}
    for r in rel.rows("nutrient.csv"):
        nbr = (r.get("nutrient_nbr") or "").strip()
        if nbr and nbr not in by_nbr:
            by_nbr[nbr] = r
    used = {r.get("nutrient_id") for r in rel.rows("food_nutrient.csv")}
    out = [(c, by_nbr.get(c, {"id": "", "name": c, "unit_name": "", "rank": ""}))
           for c in used if c]

    def rank(item):
        try:
            return (float(item[1].get("rank") or "inf"), _natural(item[0]))
        except ValueError:
            return (float("inf"), _natural(item[0]))
    return sorted(out, key=rank)




def build_portion_enum(rel):
    seen = {}
    for r in rel.rows("food_portion.csv"):
        code = (r.get("modifier") or "").strip()
        desc = (r.get("portion_description") or "").strip()
        if code.isdigit() and desc and code not in seen:
            seen[code] = desc
    return {f"fndds_portion:{c}": {"title": seen[c]} for c in sorted(seen, key=_natural)}


# ---------------------------------------------------------------------------
# Data tables
# ---------------------------------------------------------------------------

def _tsv(head_rows, rows):
    buf = io.StringIO()
    w = csv.writer(buf, delimiter="\t", lineterminator="\n")
    w.writerows(head_rows)
    w.writerows(rows)
    return buf.getvalue()


def _num(text, places=3):
    try:
        v = float(text)
    except (TypeError, ValueError):
        return text or ""
    return (f"{v:.{places}f}".rstrip("0").rstrip(".")) or "0"


def nutrient_table(rel, foods):
    nutrients = _nutrient_info(rel)
    by_fdc = {info["fdc_id"]: code for code, info in foods.items()}
    values = collections.defaultdict(dict)
    for r in rel.rows("food_nutrient.csv"):
        code = by_fdc.get(r.get("fdc_id"))
        if code and (r.get("amount") or "") != "":
            values[code][r["nutrient_id"]] = r["amount"]
    groups, titles, ids, units = (["", "", "", ""], ["food_code", "fdc_id", "description",
                                                       "WWEIA category"],
                                  ["fndds_food", "", "rdfs:label", WWEIA_PREFIX],
                                  ["", "", "", ""])
    for code, r in nutrients:
        group, _rule = classify_nutrient(r.get("name", ""), r.get("id", ""))
        groups.append(group or "")
        titles.append(r.get("name") or code)
        ids.append(f"usda_fdc_nutrient:{r['id']}" if r.get("id")
                   else f"usda_sr_nutrient:{code}")
        unit = (_ucum_unit(r.get("unit_name")) or {}).get("ucum_code", "")
        units.append(f"{unit}/(100.g)" if unit else "")
    rows = []
    for code in sorted(values, key=_natural):
        info = foods[code]
        rows.append([code, info["fdc_id"], info["description"], info["wweia"]]
                    + [values[code].get(c, "") for c, _r in nutrients])
    return _tsv([groups, titles, ids, units], rows), len(rows), len(nutrients)


_NUMBER_RE = re.compile(r"^\s*(\d+\s+\d+/\d+|\d+/\d+|\d*\.?\d+)\s+(.*)$")


def portion_volume(description):
    """(UCUM code, mL) of a portion description such as "1 cup" or
    "1/2 fl oz", or None when it is not a volume measure."""
    m = _NUMBER_RE.match(description or "")
    if not m:
        return None
    qty_text, rest = m.groups()
    v = _VOLUME_RE.match(rest)
    if not v:
        return None
    name = _VOLUME_ALIASES.get(v.group(1).lower(), v.group(1).lower())
    if name not in _VOLUME_MEASURES:
        return None
    qty = 0.0
    for part in qty_text.split():
        if "/" in part:
            a, b = part.split("/")
            qty += float(a) / float(b)
        else:
            qty += float(part)
    ucum, ml = _VOLUME_MEASURES[name]
    return ucum, qty * ml


def portion_table(rel, foods):
    by_fdc = {info["fdc_id"]: code for code, info in foods.items()}
    head = [["food_code", "fdc_id", "description", "seq_num", "portion code",
             "portion description", "gram weight", "measure unit UCUM", "measure volume",
             "household density"],
            ["fndds_food", "", "rdfs:label", "", "fndds_portion", "", "", "", "", ""],
            ["", "", "", "", "", "", "g", "", "mL", "g/mL"]]
    rows, dens = [], 0
    for r in rel.rows("food_portion.csv"):
        code = by_fdc.get(r.get("fdc_id"))
        if not code:
            continue
        desc = r.get("portion_description", "")
        vol = portion_volume(desc)
        grams = r.get("gram_weight", "")
        ucum = ml = density = ""
        if vol:
            ucum, ml_v = vol
            ml = _num(ml_v, 3)
            try:
                if float(grams) > 0 and ml_v > 0:
                    density = _num(float(grams) / ml_v, 4)
                    dens += 1
            except ValueError:
                pass
        rows.append([code, r.get("fdc_id", ""), foods[code]["description"],
                     r.get("seq_num", ""), r.get("modifier", ""), desc, _num(grams),
                     ucum, ml, density])
    rows.sort(key=lambda x: (_natural(x[0]), _natural(x[3] or "0")))
    return _tsv(head, rows), len(rows), dens


def ingredient_table(rel, foods, codes):
    by_fdc = {info["fdc_id"]: code for code, info in foods.items()}
    ingredients = _ingredients(rel)
    head = [["food_code", "fdc_id", "description", "seq_num", "ingredient",
             "ingredient code", "ingredient description", "amount", "unit", "portion code",
             "portion description", "gram weight", "share of recipe", "retention code"],
            ["fndds_food", "", "rdfs:label", "", "", "", "", "", "", "fndds_portion",
             "", "", "", "USDA_NRF"],
            ["", "", "", "", "", "", "", "", "", "", "", "g", "%", ""]]
    rows = []
    for fdc_id, items in ingredients.items():
        code = by_fdc.get(fdc_id)
        if not code:
            continue
        try:
            total = sum(float(i.get("gram_weight") or 0) for i in items)
        except ValueError:
            total = 0
        for i in items:
            try:
                share = _num(100 * float(i.get("gram_weight") or 0) / total, 2) if total else ""
            except ValueError:
                share = ""
            rows.append([code, fdc_id, foods[code]["description"], i.get("seq_num", ""),
                         codes.curie(i.get("sr_code"), i.get("sr_description")),
                         i.get("sr_code", ""),
                         i.get("sr_description", ""), _num(i.get("amount")), i.get("unit", ""),
                         i.get("portion_code", ""), i.get("portion_description", ""),
                         _num(i.get("gram_weight")), share, i.get("retention_code", "")])
    rows.sort(key=lambda x: (_natural(x[0]), _natural(x[3] or "0")))
    return _tsv(head, rows), len(rows)


def write_data_tables(key, source, rel, codes):
    wanted = list(source.get("data_tables") or DATA_TABLES)
    unknown = [t for t in wanted if t not in DATA_TABLES]
    if unknown:
        print(f"  Warning: data_tables: {', '.join(unknown)} not one of "
              f"{', '.join(DATA_TABLES)}", file=sys.stderr)
    foods = _foods(rel)
    members = {}
    if "USDA_FNDDS_Nutrients" in wanted:
        text, n, c = nutrient_table(rel, foods)
        members["USDA_FNDDS_Nutrients.tsv"] = text
        print(f"  USDA_FNDDS_Nutrients: {n} foods x {c} nutrients")
    if "USDA_FNDDS_Portions" in wanted:
        text, n, d = portion_table(rel, foods)
        members["USDA_FNDDS_Portions.tsv"] = text
        print(f"  USDA_FNDDS_Portions: {n} portions, {d} with a household density")
    if "USDA_FNDDS_Ingredients" in wanted:
        text, n = ingredient_table(rel, foods, codes)
        members["USDA_FNDDS_Ingredients.tsv"] = text
        print(f"  USDA_FNDDS_Ingredients: {n} recipe ingredients")
    if members:
        write_zip_members(members, f"sources/{key}.zip")


# ---------------------------------------------------------------------------
# -c
# ---------------------------------------------------------------------------

def _title(rel):
    return f"USDA FNDDS {rel.cycle} (Food and Nutrient Database for Dietary Studies)"


_DESCRIPTION = (
    "USDA's Food and Nutrient Database for Dietary Studies (FNDDS): the foods and "
    "beverages reported in What We Eat in America, NHANES, by 8-digit food code, "
    "with their nutrient values, household portions and recipes, as FoodData "
    "Central publishes it.")

_ENUM_TEXT = {
    "USDA_FNDDS_Food": (
        "FNDDS foods",
        "The WWEIA food category menu (USDA_WWEIA_Food_Category) with the FNDDS "
        "foods and beverages, by food code, under their WWEIA categories; the USDA "
        "food a one-ingredient food is made of as an exact mapping, and FoodOn terms "
        "as exact, broad, narrow or close mappings."),
    "USDA_FNDDS_Portion": (
        "FNDDS portions",
        "FNDDS portion codes: the household measures foods are reported in."),
}


def process_usda_fndds_source(key, source, config_file=MENU_CONFIG):
    """Write sources/{key}.yaml (and the data tables) from sources/{key}.zip."""
    zip_path = f"sources/{key}.zip"
    if not os.path.exists(zip_path):
        print(f"  Skipping {key}: {zip_path} not found - run -f {key} first",
              file=sys.stderr)
        return
    releases = read_releases(zip_path)
    if not releases:
        print(f"  Error: {zip_path} holds no FDC survey (FNDDS) release", file=sys.stderr)
        return
    newest = releases[-1]
    wanted = list(source.get("enums") or ENUMS)
    unknown = [e for e in wanted if e not in ENUMS]
    if unknown:
        print(f"  {key}: enums: {', '.join(unknown)} not one of {', '.join(ENUMS)}",
              file=sys.stderr)
    citation = CITATION.format(cycle=newest.cycle)
    enums, review = {}, []
    codes = IngredientCodes(*fdc_food_lists(source, config_file))
    wsource = ""
    if "USDA_FNDDS_Food" in wanted:
        wpvs, wsource = wweia_values(source, config_file, newest)
        pvs = build_food_enum(releases, source, wpvs, foodon_links(source, config_file),
                              foodon_mappings(key, source), review, codes)
        include = keys_from_minus((source.get("include") or {}).get("concepts"))
        minus = keys_from_minus((source.get("minus") or {}).get("concepts"))
        if include or minus:
            pvs, unknown_keys = filter_branches(pvs, include, minus)
            if unknown_keys:
                print(f"  {key}: include/minus concepts that match no value: "
                      + ", ".join(unknown_keys), file=sys.stderr)
        enums["USDA_FNDDS_Food"] = pvs
    if "USDA_FNDDS_Portion" in wanted:
        enums["USDA_FNDDS_Portion"] = build_portion_enum(newest)
    see_also = source.get("see_also") or INFO_PAGE
    out = {}
    for name, pvs in enums.items():
        if not pvs:
            continue
        title, text = _ENUM_TEXT[name]
        out[name] = {"title": f"{title} {newest.cycle}",
                     "description": f"{text} Source: {citation}. Public domain.",
                     "see_also": [see_also],
                     "permissible_values": pvs}
    prefixes = dict(PREFIXES)
    prefixes.update(source.get("prefixes") or {})
    schema = make_config_schema(
        id=(source.get("reachable_from") or {}).get("source_ontology") or FDC_DOWNLOAD_PAGE,
        name=key,
        title=source.get("title") or _title(newest),
        description=source.get("description") or f"{_DESCRIPTION} {citation}.",
        version=str(source.get("version") or newest.cycle),
        license=LICENSE,
        prefixes=prefixes,
        enums=out,
    )
    with open(f"sources/{key}.yaml", "w", encoding="utf-8") as f:
        yaml.dump(schema, f, Dumper=IndentedDumper, default_flow_style=False,
                  sort_keys=False, allow_unicode=True)
    if review:
        write_sssom(f"sources/{key}_foodon.sssom.tsv", review)
    write_data_tables(key, source, newest, codes)
    foods = out.get("USDA_FNDDS_Food", {}).get("permissible_values", {})
    nfood = sum(1 for k in foods if k.startswith("fndds_food:"))
    obsolete = sum(1 for pv in foods.values() if pv.get("status") == "obsolete")
    one = sum(1 for pv in foods.values()
              if any(not str(m).startswith("FOODON:") for m in pv.get("exact_mappings") or []))
    by_slot = collections.Counter()
    for k, pv in foods.items():
        if k.startswith("fndds_food:"):
            for slot in ("meaning", "exact_mappings", "broad_mappings", "narrow_mappings",
                         "close_mappings"):
                v = pv.get(slot)
                if v and any(str(x).startswith("FOODON:") for x in ([v] if isinstance(v, str) else v)):
                    by_slot[slot] += 1
                    break
    log_extraction(key, doc_detail=f"FNDDS {newest.cycle}",
                   count=sum(len(e["permissible_values"]) for e in out.values()))
    print(f"  {nfood} foods ({obsolete} obsolete) under {len(foods) - nfood} WWEIA values "
          f"from {wsource or 'nowhere'}; {one} made of one ingredient; FoodOn: "
          + ", ".join(f"{n} {s.replace('_mappings', '')}" for s, n in by_slot.items())
          + "; releases: " + ", ".join(f"{r.cycle} ({r.release or r.name})" for r in releases))
    if not codes.checked:
        print(f"  Warning: no FDC Foundation Foods / SR Legacy food lists (USDA_FDC "
              f"source zips or fdc_food_zips:), so {len(codes.unchecked)} NDB ingredient "
              "numbers that Foundation Foods reuses for another food are taken as SR "
              "Legacy: " + ", ".join(sorted(codes.unchecked, key=_natural)),
              file=sys.stderr)
    elif codes.unmatched:
        print(f"  {len(codes.unmatched)} clashing NDB ingredients whose FNDDS description "
              "matches neither FDC list, taken as SR Legacy: "
              + ", ".join(sorted(codes.unmatched, key=_natural)[:20]), file=sys.stderr)


# ---------------------------------------------------------------------------
# -f and -a
# ---------------------------------------------------------------------------

def _http_get(url, timeout=300):
    req = urllib.request.Request(url, headers=BROWSER_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def latest_zip_url(page=FDC_DOWNLOAD_PAGE):
    """The newest survey (FNDDS) CSV zip linked from FDC's download page, or None."""
    html = _http_get(page, timeout=60).decode("utf-8", errors="replace")
    dates = sorted({m.group(1) for m in _ZIP_NAME_RE.finditer(html)})
    return f"{FDC_DATASET_BASE}FoodData_Central_survey_food_csv_{dates[-1]}.zip" if dates else None


def _manual_hint():
    return ("  Download the 'Survey Foods (FNDDS)' CSV zip from\n"
            f"    {FDC_DOWNLOAD_PAGE}\n"
            "  and run:  python term_harvester.py -a path/to/FoodData_Central_survey_food_csv_YYYY-MM-DD.zip")


def add_release(data, name, zip_path):
    """Put release zip *data* into sources/{key}.zip as member *name*,
    replacing a member of that name; a single-release zip there is moved in
    as a member first."""
    if os.path.exists(zip_path) and is_survey_zip(zip_path):
        with open(zip_path, "rb") as f:
            old = f.read()
        os.remove(zip_path)
        write_zip_members({os.path.basename(zip_path) if _ZIP_NAME_RE.search(zip_path)
                           else "FoodData_Central_survey_food_csv_unknown.zip": old}, zip_path)
    write_zip_members({os.path.basename(name): data}, zip_path)


def _get_release(url):
    """(bytes, member name) of a release from a URL or saved path, or (None, None)."""
    if os.path.isfile(url):
        with open(url, "rb") as f:
            data = f.read()
        name = os.path.basename(url)
    else:
        if not url.lower().endswith(".zip"):
            try:
                url = latest_zip_url(url if url.startswith("http") and "fdc.nal" in url
                                     else FDC_DOWNLOAD_PAGE)
            except Exception as e:
                print(f"  Error reading {FDC_DOWNLOAD_PAGE}: {e}\n{_manual_hint()}",
                      file=sys.stderr)
                return None, None
            if not url:
                print(f"  No survey CSV zip link found on {FDC_DOWNLOAD_PAGE}\n{_manual_hint()}",
                      file=sys.stderr)
                return None, None
        print(f"  Downloading {url} ...")
        try:
            data = _http_get(url)
        except Exception as e:
            print(f"  Error downloading {url}: {e}\n{_manual_hint()}", file=sys.stderr)
            return None, None
        name = os.path.basename(url).replace("%20", "")
    if not is_survey_zip(data):
        print(f"  Error: {url} is not an FDC survey (FNDDS) CSV zip", file=sys.stderr)
        return None, None
    m = _ZIP_NAME_RE.search(name)
    if m:
        name = f"FoodData_Central_survey_food_csv_{m.group(1)}.zip"
    return data, name


def fetch_usda_fndds_source(key, source, config_file=MENU_CONFIG):
    """Add the entry's release (a zip URL, or the newest on the download page)
    to sources/{key}.zip, keeping older releases; then rebuild the YAML."""
    url = (source.get("reachable_from") or {}).get("source_ontology") or FDC_DOWNLOAD_PAGE
    data, name = _get_release(url)
    if data:
        add_release(data, name, f"sources/{key}.zip")
        newest = read_releases(f"sources/{key}.zip")[-1]
        update_source_config(key, {"download_date": datetime.date.today().isoformat(),
                                   "version": newest.cycle}, config_file)
        source = dict(source, version=newest.cycle)
    process_usda_fndds_source(key, source, config_file)


def _is_fndds(url):
    if url.upper() in _WORDS or _ARS_PAGE_RE.match(url):
        return True
    if _ZIP_NAME_RE.search(url):
        return True
    return os.path.isfile(url) and is_survey_zip(url)


def match_usda_fndds(url, config_file=MENU_CONFIG):
    """Return True if *url* is an FNDDS source and was handled.

    Accepts:
        USDA_FNDDS or FNDDS                    (the newest release on FDC's download page)
        the ARS FNDDS page URL                 (the same)
        https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_survey_food_csv_2024-10-31.zip
        path/to/FoodData_Central_survey_food_csv_2024-10-31.zip   (a saved release)
    A release added to an existing entry is kept beside the ones it holds.
    FNDDS foods sit under the WWEIA food categories, so a config with no
    USDA_WWEIA source gets one from the same file first (match_usda_wweia)."""
    url = url.strip()
    if not _is_fndds(url):
        return False
    key = DEFAULT_KEY
    try:
        with open(config_file) as f:
            config = yaml.safe_load(f) or {}
    except FileNotFoundError:
        config = {}
    sources = config.setdefault("sources", {})
    if key in sources and (url.upper() in _WORDS or _ARS_PAGE_RE.match(url)):
        print(f"  Skipping {url}: source key '{key}' already exists in {config_file} "
              f"(-f {key} adds the newest release)", file=sys.stderr)
        return True
    if not any((s or {}).get("content_type") == wweia.CONTENT_TYPE for s in sources.values()):
        wweia.match_usda_wweia(url if (os.path.isfile(url) or url.lower().endswith(".zip"))
                               else "WWEIA", config_file)
        try:
            with open(config_file) as f:
                config = yaml.safe_load(f) or {}
        except FileNotFoundError:
            config = {}
        sources = config.setdefault("sources", {})
    data, name = _get_release(url)
    if not data:
        return True
    os.makedirs("sources", exist_ok=True)
    zip_path = f"sources/{key}.zip"
    add_release(data, name, zip_path)
    newest = read_releases(zip_path)[-1]
    if key in sources:
        entry = sources[key]
        entry["version"] = newest.cycle
        entry["download_date"] = datetime.date.today().isoformat()
        print(f"  Added release {name} to {zip_path}")
    else:
        zip_url = url if url.startswith("http") and url.lower().endswith(".zip") else (
            f"{FDC_DATASET_BASE}{name}" if _ZIP_NAME_RE.search(name) else FDC_DOWNLOAD_PAGE)
        entry = make_source_entry(key, zip_url, CONTENT_TYPE, "zip", title=_title(newest),
                                  version=newest.cycle, description=_DESCRIPTION)
        entry["see_also"] = INFO_PAGE
        entry["enums"] = list(ENUMS)
        uses = [k for k, s in sources.items()
                if (s or {}).get("content_type") in (wweia.CONTENT_TYPE, "FOODON_REF")]
        if uses:
            entry["uses"] = uses
        sources[key] = entry
        print(f"  Added source '{key}' to {config_file}")
    write_config(config, config_file)
    process_usda_fndds_source(key, entry, config_file)
    return True


# ---------------------------------------------------------------------------
# Command line: a summary of a release zip
# ---------------------------------------------------------------------------

def _main(argv):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("zip", help="an FDC survey CSV zip, or a sources/USDA_FNDDS.zip")
    ap.add_argument("--foodon", metavar="FOODON_ZIP",
                    help="rebuild the FoodOn SSSOM file from this FOODON_REF source zip "
                         "(foodon-edit.ofn and imports)")
    ap.add_argument("--out", default=FOODON_MAPPING_FILE,
                    help="SSSOM file to write with --foodon (default: the shipped one)")
    a = ap.parse_args(argv)
    if a.foodon:
        rel = read_releases(a.zip)[-1]
        rows = build_foodon_mappings(a.foodon, rel)
        reviewed = {}
        if os.path.exists(a.out):
            reviewed = {(r["subject_id"], r["object_id"]): r for r in read_sssom(a.out)
                        if r.get("reviewer_label")}
        keep = {r["subject_id"] for r in reviewed.values()}
        rows = [r for r in rows if r["subject_id"] not in keep] + list(reviewed.values())
        rows.sort(key=lambda r: _natural(r["subject_id"]))
        write_sssom(a.out, rows, _SSSOM_HEADER.format(cycle=rel.cycle,
                                                      date=datetime.date.today().isoformat()))
        print(f"Wrote {a.out}: " + ", ".join(
            f"{n} {p}" for p, n in collections.Counter(r["predicate_id"] for r in rows).items()))
        return
    for rel in read_releases(a.zip):
        foods = _foods(rel)
        ing = _ingredients(rel)
        codes = IngredientCodes()
        single = sum(1 for info in foods.values()
                     if single_ingredient(ing.get(info["fdc_id"], []), info["moisture"], codes))
        print(f"{rel.name}: FNDDS {rel.cycle}, {len(foods)} foods, {single} made of one "
              f"ingredient, {len(_nutrient_info(rel))} nutrients")


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    _main(sys.argv[1:])
