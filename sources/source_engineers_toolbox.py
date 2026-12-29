"""The Engineering ToolBox (ETB) tables source for term_harvester.py.

The Engineering ToolBox (https://www.engineeringtoolbox.com/) publishes
reference tables of physical properties.  This module reads nine of them,
each with its own parser (TABLES[key]["parser"]), keeping metric values only:

    key             table (citation title)                          values (unit)
    ETB_BD          Food Products - Bulk Densities (2012)           bulk density (kg/m3)
    ETB_SHC_Isobaric_Food         Food and Foodstuff - Specific Heat (2003)       specific heat above and
                                                                    below freezing (kJ/(kg.K))
    ETB_SHC_Isobaric_Liquid  Specific Heat of Common Liquids and             specific heat (kJ/(kg.K)) and
                    Fluids (2003)                                   the temperature a name gives (Cel)
    ETB_SHC_Isobaric_Solid   Solids - Specific Heats (2003)                  specific heat (kJ/(kg.K)) and
                                                                    the temperature a name gives (Cel)
    ETB_SHC_Isobaric_Water   Specific Heat Capacity of Water:                specific heat (kJ/(kg.K)) of
                    Temperature-Dependent Data and Calculator       liquid water at the temperatures
                    (2004)                                          kept (Cel): 0.01, 20 and 100
    ETB_DENSITY     Densities of common Products (2010)             density (kg/m3)
    ETB_PH          Food and Foodstuff - pH Values (2003)           pH
    ETB_STORAGE     Fruits and Vegetables - Optimal Storage         storage temperature, chill and
                    Conditions (2004)                               freezing point (Cel), humidity (%),
                                                                    storage life (d), yes/no columns
    ETB_WATER       Water Content in Food and other Products (2003) water content before and
                                                                    after drying (%)

Config entries (content_type: ETB):

  * ETB, the main entry (``-a https://www.engineeringtoolbox.com/``), takes in
    every table listed in its ``tables:`` (all of them by default), except a
    table that has its own config entry.
  * One entry per table (``-a`` with the table's page URL), keyed and named by
    the table's key, whose title is the page's citation title, e.g. "The
    Engineering ToolBox (2003). Food and Foodstuff - pH Values", and whose
    reachable_from: source_ontology is the page URL given in that citation.

-a and -f download each table's HTML page, read its table with the table's
parser and keep it as a cleaned TSV, ``{key}.tsv``, in the shared
sources/ETB.zip: columns id (the material's CURIE), material, then the table's
columns (TABLES[key]["columns"]): a min and a max column for each value (a
range such as "2.9 - 3.3" fills both; a single value fills both with it), and
text columns kept as the page gives them.  Values a page gives in US
customary units (oF, lb/ft3) are read as such and converted to metric here;
the metric values that some pages' "(deg C)" and "(kg/m3)" buttons show or
hide in <span>s across several columns are not used.  A page saved by hand can be read
instead: ``-a path/to/page.html`` or ``-a path/to/page.mhtml``.

-c writes sources/{key}.yaml with one enum per table, named for the table's key
(ETB_PH, ...), whose permissible values are the table's materials: the key is
the material's CURIE (etb_ph:apples) — a quoted YAML key — where the prefix is
the lower-case table key and the local part is the material name in lower case
with runs of non-alphanumeric characters turned into "_" ("Grain, Corn - shelled"
is etb_bd:grain_corn_shelled), and the title the material's name as the table
gives it, under a prefix that expands to the page URL plus "#".  The values themselves stay in
the TSVs, the data tables that other sources (USDA FDC Reference Terms) map to.
The yaml also holds the tables' schema: a slot per TSV column, named for its
header, each min/max column is_a a slot for the variable it measures
(VARIABLES, with UCUM unit and mappings), and a class per table
(TABLES[key]["class"]) whose slots are its columns.  term_harvester.py leaves
ETB yaml files out of auto-slots and copies these slots and classes into
schema.yaml.

Public API used by term_harvester.py:
    fetch_etb_source(key, source, config_file)
    process_etb_source(key, source, config_file, locales=None)
    match_etb(url, config_file)
"""

import csv
import datetime
import email
import email.policy
import html
import io
import os
import re
import sys
import urllib.parse
import urllib.request
import zipfile
from html.parser import HTMLParser

import yaml

from source_utils import (
    MENU_CONFIG,
    IndentedDumper,
    log_extraction,
    make_config_schema,
    make_source_entry,
    update_source_config,
    write_config,
)

CONTENT_TYPE = "ETB"
MAIN_KEY = "ETB"
ZIP_PATH = os.path.join("sources", "ETB.zip")
SITE = "https://www.engineeringtoolbox.com/"
SITE_TITLE = "The Engineering ToolBox"
# From the site's home page (December 2026).
SITE_DESCRIPTION = (
    "The Engineering ToolBox provides a wide range of free tools, calculators, and "
    "information resources aimed at engineers and designers. It offers detailed "
    "technical data and calculations for various fields such as fluid mechanics, "
    "material properties, HVAC systems, electrical engineering, and more. [...] The "
    "content in The Engineering ToolBox is copyrighted but can be used with NO "
    "WARRANTY or LIABILITY.")

# key -> the table's page, its citation (year, title) as the page's "This page
# can be cited as" text gives it (December 2026; -a and -f read it again from
# the page), what it gives, the name of its material column, its value columns
# as (min column, max column, words the column's header must hold, UCUM unit),
# and the source class name -c gives the entry.
TABLES = {
    "ETB_BD": {
        "page": SITE + "foods-materials-bulk-density-d_1819.html",
        "year": "2012", "page_title": "Food Products - Bulk Densities",
        "what": "bulk density", "subject": "foods and food materials",
        "class": "ETBBulkDensity", "parser": "parse_etb_bd",
        "columns": [("bulk_density_min_kg_per_m3", "kg/m3"),
                    ("bulk_density_max_kg_per_m3", "kg/m3")]},
    "ETB_SHC_Isobaric_Food": {
        "page": SITE + "specific-heat-capacity-food-d_295.html",
        "year": "2003", "page_title": "Food and Foodstuff - Specific Heat",
        "what": "isobaric specific heat (cp)", "subject": "foods",
        "class": "ETBIsobaricSpecificHeatFood", "parser": "parse_etb_shc_isobaric_food",
        "columns": [("specific_heat_above_freezing_min_kJ_per_kg_K", "kJ/(kg.K)"),
                    ("specific_heat_above_freezing_max_kJ_per_kg_K", "kJ/(kg.K)"),
                    ("specific_heat_below_freezing_min_kJ_per_kg_K", "kJ/(kg.K)"),
                    ("specific_heat_below_freezing_max_kJ_per_kg_K", "kJ/(kg.K)")]},
    "ETB_SHC_Isobaric_Liquid": {
        "page": SITE + "specific-heat-fluids-d_151.html",
        "year": "2003", "page_title": "Specific Heat of Common Liquids and Fluids",
        "what": "isobaric specific heat (cp)", "subject": "liquids and fluids",
        "class": "ETBIsobaricSpecificHeatLiquid", "parser": "parse_etb_shc_isobaric_liquid",
        "columns": [("temperature_min_C", "Cel"), ("temperature_max_C", "Cel"),
                    ("specific_heat_min_kJ_per_kg_K", "kJ/(kg.K)"),
                    ("specific_heat_max_kJ_per_kg_K", "kJ/(kg.K)")]},
    "ETB_SHC_Isobaric_Solid": {
        "page": SITE + "specific-heat-solids-d_154.html",
        "year": "2003", "page_title": "Solids - Specific Heats",
        "what": "isobaric specific heat (cp)", "subject": "solids",
        "class": "ETBIsobaricSpecificHeatSolid", "parser": "parse_etb_shc_isobaric_solid",
        "columns": [("temperature_min_C", "Cel"), ("temperature_max_C", "Cel"),
                    ("specific_heat_min_kJ_per_kg_K", "kJ/(kg.K)"),
                    ("specific_heat_max_kJ_per_kg_K", "kJ/(kg.K)")]},
    # Liquid water's cp by temperature.  Only the rows at "temperatures" are
    # kept: just above freezing, room temperature and boiling (Damion,
    # December 2026); below 0 oC water is ice, in ETB_SHC_Isobaric_Solid.
    "ETB_SHC_Isobaric_Water": {
        "page": SITE + "specific-heat-capacity-water-d_660.html",
        "year": "2004",
        "page_title": "Specific Heat Capacity of Water: Temperature-Dependent Data and Calculator",
        "what": "isobaric specific heat (cp)", "subject": "liquid water",
        "class": "ETBIsobaricSpecificHeatWater", "parser": "parse_etb_shc_isobaric_water",
        "temperatures": ["0.01", "20", "100"],
        "columns": [("temperature_min_C", "Cel"), ("temperature_max_C", "Cel"),
                    ("specific_heat_min_kJ_per_kg_K", "kJ/(kg.K)"),
                    ("specific_heat_max_kJ_per_kg_K", "kJ/(kg.K)")]},
    "ETB_DENSITY": {
        "page": SITE + "density-materials-d_1652.html",
        "year": "2010", "page_title": "Densities of common Products",
        "what": "density", "subject": "common products",
        "class": "ETBDensity", "parser": "parse_etb_density",
        "columns": [("density_min_kg_per_m3", "kg/m3"),
                    ("density_max_kg_per_m3", "kg/m3")]},
    "ETB_PH": {
        "page": SITE + "food-ph-d_403.html",
        "year": "2003", "page_title": "Food and Foodstuff - pH Values",
        "what": "pH", "subject": "foods",
        "class": "ETBpH", "parser": "parse_etb_ph",
        "columns": [("ph_min", "[pH]"), ("ph_max", "[pH]")]},
    "ETB_STORAGE": {
        "page": SITE + "fruits-vegetables-storage-conditions-d_710.html",
        "year": "2004", "page_title": "Fruits and Vegetables - Optimal Storage Conditions",
        "what": "storage conditions", "subject": "fruits and vegetables",
        "class": "ETBStorageConditions", "parser": "parse_etb_storage",
        "columns": [("storage_temperature_min_C", "Cel"),
                    ("storage_temperature_max_C", "Cel"),
                    ("chill_point_C", "Cel"),
                    ("freezing_point_C", "Cel"),
                    ("relative_humidity_min_percent", "%"),
                    ("relative_humidity_max_percent", "%"),
                    ("top_ice_accepted", None),
                    ("water_sprinkle_accepted", None),
                    ("ethylene_production", None),
                    ("ethylene_sensitive", None),
                    ("storage_life", None),
                    ("storage_life_min_days", "d"),
                    ("storage_life_max_days", "d"),
                    ("comments", None)]},
    "ETB_WATER": {
        "page": SITE + "water-content-d_131.html",
        "year": "2003", "page_title": "Water Content in Food and other Products",
        "what": "water content", "subject": "foods and other products",
        "class": "ETBWaterContent", "parser": "parse_etb_water",
        "columns": [("water_before_drying_min_percent", "%"),
                    ("water_before_drying_max_percent", "%"),
                    ("water_after_drying_min_percent", "%"),
                    ("water_after_drying_max_percent", "%")]},
}

PREFIXES = {k.lower(): t["page"] + "#" for k, t in TABLES.items()}
# Prefix of the measured variables (etb:storage_temperature), as the FoodOn reference
# tables name their ETB columns (Damion, 2026-12-29).
VARIABLE_PREFIX = {"etb": "https://github.com/ClimateSmartAgCollab/term-harvester/ETB/"}

_HTTP_HEADERS = {
    "User-Agent": "Mozilla/5.0 (term-harvester; +https://github.com/ClimateSmartAgCollab/term-harvester)",
    "Accept": "text/html,application/xhtml+xml",
}


def etb_id(material, key="ETB_BD"):
    """The CURIE of a material in table *key*: etb_ph:apples."""
    return f"{key.lower()}:" + local_id(material)


def local_id(material):
    return re.sub(r"[^a-z0-9]+", "_", material.lower()).strip("_")


def citation_title(key, year=None, page_title=None):
    t = TABLES[key]
    return f"{SITE_TITLE} ({year or t['year']}). {page_title or t['page_title']}"


# ---------------------------------------------------------------------------
# Reading a page's table
# ---------------------------------------------------------------------------

class _TableParser(HTMLParser):
    """Collect every <table> as a list of rows of (text, is_header, colspan, metric).

    Many ETB pages give the US customary value as a cell's text and the metric
    value in a <span> whose class ends in "Value" (kgm3Value, celsiusValue)
    that the page's buttons show or hide; that span's text is kept apart as
    the cell's *metric* part, left out of its text, and not used by the
    parsers, which convert the text's US customary values themselves.  A cell with rowspan is repeated in the rows
    below it, so every row lines up with the header (the Food column of the
    specific heat table spans its two header rows)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables, self._stack = [], []
        self._cell = None
        self._spans = []                     # is each open <span> a metric one

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self._stack.append([])
        elif not self._stack:
            return
        elif tag == "tr":
            self._stack[-1].append([])
        elif tag in ("td", "th"):
            if not self._stack[-1]:
                self._stack[-1].append([])
            a = dict(attrs)
            self._cell = [[], tag == "th", _span(a.get("colspan")),
                          _span(a.get("rowspan")), []]
            self._spans = []
        elif self._cell is None:
            return
        elif tag == "span":
            self._spans.append(bool(re.search(r"Value\b", dict(attrs).get("class") or "")))
        elif tag == "br":
            self._part().append(" ")

    def _part(self):
        return self._cell[4] if any(self._spans) else self._cell[0]

    def handle_endtag(self, tag):
        if not self._stack:
            return
        if tag == "span" and self._spans:
            self._spans.pop()
        elif tag in ("td", "th") and self._cell is not None:
            text, metric = (re.sub(r"\s+", " ", "".join(p)).strip()
                            for p in (self._cell[0], self._cell[4]))
            self._stack[-1][-1].append(
                (text, self._cell[1], self._cell[2], self._cell[3], metric))
            self._cell = None
        elif tag == "table":
            rows = _fill_rowspans([r for r in self._stack.pop() if r])
            if rows:
                self.tables.append(rows)

    def handle_data(self, data):
        if self._cell is not None:
            self._part().append(data)


def _span(value):
    try:
        return max(1, int(value or 1))
    except ValueError:
        return 1


def _fill_rowspans(rows):
    """Rows of (text, is_header, colspan, metric) with rowspan cells copied downward."""
    out, carry = [], {}                       # column -> [cell, rows left]
    for row in rows:
        cells, col, cells_in = [], 0, list(row)
        while cells_in or any(c >= col for c in carry):
            if col in carry:
                cell, left = carry[col]
                cells.append(cell)
                left -= 1
                if left:
                    carry[col][1] = left
                else:
                    del carry[col]
                col += cell[2]
                continue
            if not cells_in:
                col += 1
                continue
            text, is_th, cspan, rspan, metric = cells_in.pop(0)
            cell = (text, is_th, cspan, metric)
            cells.append(cell)
            if rspan > 1:
                carry[col] = [cell, rspan - 1]
            col += cspan
        out.append(cells)
    return out


def _expand(row):
    """Cells of a row with each colspan repeated, as (text, is_header, metric)."""
    out = []
    for text, is_th, span, metric in row:
        out.extend([(text, is_th, metric)] * span)
    return out


def _norm(text):
    return re.sub(r"\s+", " ", text.lower()).strip()


_NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")
# A minus is a sign only where no digit comes just before it: "-1.11 - -0.556"
# gives -1.11 and -0.556, "90-95" gives 90 and 95.
_SIGNED_RE = re.compile(r"(?:(?<![\d.])-)?\d+(?:\.\d+)?")


def _numbers(text, signed=False):
    """Numbers in a cell: "6.1 - 6.4" gives 6.1 and 6.4; "1,050" gives 1050.
    With *signed*, a minus sign that no digit comes just before is kept."""
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text or "")
    text = text.replace(",", ".")
    return [float(x) for x in (_SIGNED_RE if signed else _NUMBER_RE).findall(text)]


def _fmt(x):
    return f"{round(x, 3):g}"


def _range(text, signed=False):
    """(min, max) of the numbers in *text* as strings; ("", "") when it has none."""
    nums = _numbers(text, signed)
    return (_fmt(min(nums)), _fmt(max(nums))) if nums else ("", "")


def _f_to_c(f):
    return round((f - 32) * 5 / 9, 1)


LB_PER_FT3 = 16.018463                       # kg/m3 in one lb/ft3


def _lb_ft3_to_kg_m3(x):
    return float(f"{x * LB_PER_FT3:.4g}")      # four significant figures


def _converted_range(text, convert, signed=False):
    """(min, max) of the numbers in *text*, each converted by *convert*."""
    nums = [convert(x) for x in _numbers(text, signed)]
    return (_fmt(min(nums)), _fmt(max(nums))) if nums else ("", "")


def parse_citation(page_html):
    """(year, title) from the page's "This page can be cited as" text, or (None, None)."""
    text = re.sub(r"<[^>]+>", " ", page_html)
    text = re.sub(r"\s+", " ", html.unescape(text))
    m = re.search(r"The Engineering ToolBox \((\d{4})\)\.\s*(.+?)\.?\s*\[online\]", text)
    return (m.group(1), m.group(2).strip().rstrip(".")) if m else (None, None)


def _find_table(page_html, material_header, *columns):
    """(header texts, data rows) of the first table on the page whose first
    column's header holds *material_header* and that has a column for each of
    *columns* (each a tuple of words its header must hold); (None, []) if none.
    The header texts are lower case, one per column, the header rows' texts
    joined; data rows are lists of (text, is_header, metric)."""
    parser = _TableParser()
    parser.feed(page_html)
    for table in parser.tables:
        rows = [_expand(r) for r in table]
        # Header rows: leading rows of <th> cells, or whose first cell is the
        # material column's name or empty.
        n_head = 0
        for r in rows:
            first = _norm(r[0][0]) if r else ""
            if all(c[1] for c in r) or first in ("", material_header):
                n_head += 1
            else:
                break
        if not n_head:
            continue
        width = max(len(r) for r in rows)
        heads = [" ".join(_norm(r[i][0]) for r in rows[:n_head] if i < len(r))
                 for i in range(width)]
        if material_header not in heads[0]:
            continue
        if all(_column(heads, *words) is not None for words in columns):
            return heads, rows[n_head:]
    return None, []


def _column(heads, *words):
    """Index of the first column after the material column whose header holds
    every one of *words*, or None."""
    return next((i for i, h in enumerate(heads[1:], 1) if all(w in h for w in words)),
                None)


def _body(rows):
    """(material name, cells) for each data row, padded to the widest row, less
    rows with no name and headings spanning the row."""
    width = max((len(r) for r in rows), default=0)
    for r in rows:
        name = r[0][0].strip() if r else ""
        if not name or len({c[0] for c in r}) == 1:
            continue
        yield name, r + [("", False, "")] * (width - len(r))


def _add(out, key, name, values):
    """Add the row {id, material, **values} to *out*.  A row whose material has
    the id of one the table already gave ("Polyethylene, pellet" and
    "Polyethylene pellet") is dropped when its values are the same, and kept as
    id_2 (and so on) when they differ."""
    row = {"id": etb_id(name, key), "material": name, **values}
    again = re.compile(re.escape(row["id"]) + r"(?:_\d+)?")
    same = [r for r in out if again.fullmatch(r["id"])]
    if any(all(r.get(c, "") == row.get(c, "") for c, _u in TABLES[key]["columns"])
           for r in same):
        print(f"  Note: {key} lists '{name}' again with the same values; kept one",
              file=sys.stderr)
        return
    if same:
        row["id"] += f"_{len(same) + 1}"
        print(f"  Warning: {key} lists '{name}' again with other values; "
              f"kept it as {row['id']}", file=sys.stderr)
    out.append(row)


def _min_max_table(key, page_html, material_header, *columns, convert=None):
    """Rows of a table whose value columns each give a number or a range, read
    as a min and a max; *columns* are (header words, the table's min column,
    max column) in the order of TABLES[key]["columns"].  *convert*, given a
    column's header, returns a function that turns its values into the TSV's
    metric unit, or None to keep them."""
    heads, rows = _find_table(page_html, material_header, *(w for w, _lo, _hi in columns))
    if heads is None:
        return []
    idx = []
    for w, lo, hi in columns:
        i = _column(heads, *w)
        idx.append((i, lo, hi, convert(heads[i]) if convert else None))
    out = []
    for name, r in _body(rows):
        values = {}
        for i, lo, hi, conv in idx:
            values[lo], values[hi] = (_converted_range(r[i][0], conv) if conv
                                      else _range(r[i][0]))
        _add(out, key, name, values)
    return out


def _per_lb_ft3(header):
    """Convert values from lb/ft3 when the column's header gives that unit."""
    return _lb_ft3_to_kg_m3 if re.search(r"lbs?\s*/\s*ft", header) else None


# One parser per table: parse_etb_xx(page_html) -> rows as dicts with the
# columns of TABLES[key]["columns"], every value in metric units.

def parse_etb_bd(page_html):
    """Food Products - Bulk Densities: Food Material | Bulk Density, in kg/m3,
    or in lb/ft3 (as the header says), which is converted to kg/m3."""
    return _min_max_table("ETB_BD", page_html, "food material",
                          (("bulk density",), "bulk_density_min_kg_per_m3",
                           "bulk_density_max_kg_per_m3"), convert=_per_lb_ft3)


def parse_etb_shc_isobaric_food(page_html):
    """Food and Foodstuff - Specific Heat: Food | above and below freezing, each
    in Btu/(lb oF), kJ/(kg K) and kcal/(kg oC); the kJ/(kg K) columns are read."""
    return _min_max_table(
        "ETB_SHC_Isobaric_Food", page_html, "food",
        (("above freezing", "kj"), "specific_heat_above_freezing_min_kJ_per_kg_K",
         "specific_heat_above_freezing_max_kJ_per_kg_K"),
        (("below freezing", "kj"), "specific_heat_below_freezing_min_kJ_per_kg_K",
         "specific_heat_below_freezing_max_kJ_per_kg_K"))


# A temperature in a material's name: "Ammonia, 238 oF", "Alcohol, methyl.
# 60 - 70 oF", "R-12 saturated -40 oF", "Iron, 20 oC", "Ice 31 oF (0 oC)".
_NAME_TEMP_RE = re.compile(
    r"((?:(?<![\d.])-)?\d+(?:\.\d+)?)(?:\s*-\s*(-?\d+(?:\.\d+)?))?\s*(?:o|°|deg)\s*([FC])\b")


def _name_temperature(name):
    """(min, max) in oC of the temperature a material's name gives, ("", "")
    if none.  A value given in oF is converted; one given in oC (also when it
    follows an oF value in brackets) is kept."""
    found = {}
    for m in _NAME_TEMP_RE.finditer(name):
        nums = [float(x) for x in m.groups()[:2] if x is not None]
        found.setdefault(m.group(3), nums)
    if "C" in found:
        temps = found["C"]
    elif "F" in found:
        temps = [_f_to_c(x) for x in found["F"]]
    else:
        return "", ""
    return _fmt(min(temps)), _fmt(max(temps))


def _specific_heat_table(key, page_html):
    """Rows of a Product | specific heat table (liquids, solids): the kJ/(kg K)
    column is read (not the Btu/(lb oF) = kcal/(kg oC) one), and a temperature
    the product's name gives fills the temperature columns, in oC; the name
    stays as the page gives it.  Rows with no value ("Timber, see wood") are
    left out."""
    heads, rows = _find_table(page_html, "product", ("specific heat", "kj"))
    if heads is None:
        return []
    i = _column(heads, "specific heat", "kj")
    out = []
    for name, r in _body(rows):
        lo, hi = _range(r[i][0])
        if not lo:
            continue
        t_lo, t_hi = _name_temperature(name)
        _add(out, key, name, {"temperature_min_C": t_lo, "temperature_max_C": t_hi,
                              "specific_heat_min_kJ_per_kg_K": lo,
                              "specific_heat_max_kJ_per_kg_K": hi})
    return out


def parse_etb_shc_isobaric_liquid(page_html):
    """Specific Heat of Common Liquids and Fluids: Product | kJ/(kg K) |
    Btu/(lb oF) and kcal/(kg oC).  Liquid water is "Water, fresh"."""
    return _specific_heat_table("ETB_SHC_Isobaric_Liquid", page_html)


def parse_etb_shc_isobaric_solid(page_html):
    """Solids - Specific Heats: Product | Btu/(lb oF) and kcal/(kg oC) |
    kJ/(kg K).  Water as ice is "Ice -111 oF" to "Ice 31 oF (0 oC)"."""
    return _specific_heat_table("ETB_SHC_Isobaric_Solid", page_html)


def parse_etb_shc_isobaric_water(page_html):
    """Specific Heat Capacity of Water: Temperature (oC) | isochoric specific
    heat (Cv) | isobaric specific heat (Cp), each in J/(mol K), kJ/(kg K),
    kWh/(kg K) and kcal/(kg K).  The oC table's Cp kJ/(kg K) column is read
    (the page's second table, in oF, is not), at the temperatures that
    TABLES["ETB_SHC_Isobaric_Water"]["temperatures"] lists; each row is named
    "Water, 20 oC" in the style of the liquids table."""
    key = "ETB_SHC_Isobaric_Water"
    heads, rows = _find_table(page_html, "temperature", ("isobaric", "kj"))
    if heads is None or not heads[0].rstrip().endswith("c)"):
        return []
    i = _column(heads, "isobaric", "kj")
    keep = {float(t) for t in TABLES[key]["temperatures"]}
    out = []
    for temp, r in _body(rows):
        t = _numbers(temp, signed=True)
        cp = r[i][0].strip()
        if len(t) != 1 or t[0] not in keep or not re.fullmatch(r"\d+(?:\.\d+)?", cp):
            continue
        tc = _fmt(t[0])
        # The page's four decimals are kept (_fmt would round 4.2199 to 4.22).
        _add(out, key, f"Water, {tc} oC", {"temperature_min_C": tc, "temperature_max_C": tc,
                                         "specific_heat_min_kJ_per_kg_K": cp,
                                         "specific_heat_max_kJ_per_kg_K": cp})
    return out


def parse_etb_density(page_html):
    """Densities of common Products: Material | Density (lb/ft3), converted to
    kg/m3 (four significant figures)."""
    return _min_max_table("ETB_DENSITY", page_html, "material",
                          (("density",), "density_min_kg_per_m3", "density_max_kg_per_m3"),
                          convert=_per_lb_ft3)


def parse_etb_ph(page_html):
    """Food and Foodstuff - pH Values: Product | approximate pH."""
    return _min_max_table("ETB_PH", page_html, "product", (("ph",), "ph_min", "ph_max"))


def parse_etb_water(page_html):
    """Water Content in Food and other Products: Product | water content before
    and after drying (%)."""
    return _min_max_table(
        "ETB_WATER", page_html, "product",
        (("before drying",), "water_before_drying_min_percent",
         "water_before_drying_max_percent"),
        (("after drying",), "water_after_drying_min_percent",
         "water_after_drying_max_percent"))


_DAYS = {"day": 1, "week": 7, "month": 30, "year": 365}
_LIFE_RE = re.compile(r"(\d+(?:\.\d+)?)(?:\s*-\s*(\d+(?:\.\d+)?))?\s*(day|week|month|year)s?",
                      re.I)
# "35-40 F (2-4 C)": the oF value and the same in oC in brackets.
_COMMENT_F_C_RE = re.compile(r"-?\d+(?:\.\d+)?(?:\s*-\s*-?\d+(?:\.\d+)?)?\s*F\s*\(([^()]*C)\)")


def parse_etb_storage(page_html):
    """Fruits and Vegetables - Optimal Storage Conditions: Product | optimal
    storage temperature, chill point and freezing point (oF, with the oC value
    beside each) | optimal humidity (%) | top ice accepted | water sprinkle
    accepted | ethylene production | sensitive to ethylene | approximate
    storage life | comments.  Temperatures are read in oF and converted to oC
    (one decimal), not taken from the oC values that the page's "(deg C)"
    button shows or hides across its columns; the storage life is
    kept as the page gives it and also as days (a month taken as 30 days); a
    comment's "35-40 F (2-4 C)" becomes "2-4 C"."""
    key = "ETB_STORAGE"
    cols = {"temp": ("storage temperature",), "chill": ("chill point",),
            "freeze": ("freezing point",), "rh": ("humidity",),
            "ice": ("top ice",), "sprinkle": ("water sprinkle",),
            "production": ("ethylene production",), "sensitive": ("sensitive to ethylene",),
            "life": ("storage life",), "comments": ("comments",)}
    heads, rows = _find_table(page_html, "product", *cols.values())
    if heads is None:
        return []
    i = {k: _column(heads, *w) for k, w in cols.items()}
    out = []
    for name, r in _body(rows):
        t_lo, t_hi = _converted_range(r[i["temp"]][0], _f_to_c, signed=True)
        rh_lo, rh_hi = _range(r[i["rh"]][0])
        life = r[i["life"]][0]
        days = []
        for m in _LIFE_RE.finditer(life):
            per = _DAYS[m.group(3).lower()]
            days += [float(x) * per for x in m.groups()[:2] if x is not None]
        values = {
            "storage_temperature_min_C": t_lo, "storage_temperature_max_C": t_hi,
            "chill_point_C": _converted_range(r[i["chill"]][0], _f_to_c, signed=True)[0],
            "freezing_point_C": _converted_range(r[i["freeze"]][0], _f_to_c, signed=True)[0],
            "relative_humidity_min_percent": rh_lo, "relative_humidity_max_percent": rh_hi,
            "top_ice_accepted": r[i["ice"]][0],
            "water_sprinkle_accepted": r[i["sprinkle"]][0],
            "ethylene_production": r[i["production"]][0],
            "ethylene_sensitive": r[i["sensitive"]][0],
            "storage_life": life,
            "storage_life_min_days": _fmt(min(days)) if days else "",
            "storage_life_max_days": _fmt(max(days)) if days else "",
            "comments": _COMMENT_F_C_RE.sub(lambda m: m.group(1).strip(),
                                            r[i["comments"]][0]),
        }
        _add(out, key, name, values)
    return out


def parse_table(key, page_html):
    """Rows {"id", "material", value columns...} of table *key* read from its
    page by the table's own parser."""
    return globals()[TABLES[key]["parser"]](page_html)


def _columns(key):
    return ["id", "material"] + [c for c, _u in TABLES[key]["columns"]]


def _tsv(key, rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=_columns(key), delimiter="\t",
                       lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def write_zip_members(members, zip_path=ZIP_PATH):
    """Write {name: text} into the zip, keeping its other members."""
    keep = {}
    if os.path.exists(zip_path) and zipfile.is_zipfile(zip_path):
        with zipfile.ZipFile(zip_path) as z:
            keep = {n: z.read(n) for n in z.namelist() if n not in members}
    os.makedirs(os.path.dirname(zip_path) or ".", exist_ok=True)
    tmp = zip_path + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for n, data in keep.items():
            z.writestr(n, data)
        for n, text in members.items():
            z.writestr(n, text)
    os.replace(tmp, zip_path)


def read_table(key, zip_path=ZIP_PATH):
    """Rows of {key}.tsv from the zip as dicts; [] when it is missing."""
    if not os.path.exists(zip_path):
        return []
    with zipfile.ZipFile(zip_path) as z:
        if f"{key}.tsv" not in z.namelist():
            return []
        text = z.read(f"{key}.tsv").decode("utf-8")
    return list(csv.DictReader(io.StringIO(text), delimiter="\t"))


def _http_get(url, timeout=120):
    req = urllib.request.Request(url, headers=_HTTP_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="replace")


def _store(key, page_html, origin):
    """Parse table *key* from *page_html* into the zip; return (n rows, year, title)."""
    rows = parse_table(key, page_html)
    if not rows:
        print(f"  Error: no {TABLES[key]['what']} table found in {origin}; "
              f"{ZIP_PATH} left as it was", file=sys.stderr)
        return 0, None, None
    year, title = parse_citation(page_html)
    write_zip_members({f"{key}.tsv": _tsv(key, rows)})
    print(f"  Saved {len(rows)} {TABLES[key]['what']} rows as {key}.tsv in {ZIP_PATH}")
    return len(rows), year, title


def _fetch_table(key):
    """Download table *key*'s page into the zip; return (n rows, year, title)."""
    url = TABLES[key]["page"]
    print(f"  Fetching {url}")
    try:
        page_html = _http_get(url)
    except Exception as e:
        keep = " (keeping the copy already there)" if read_table(key) else ""
        print(f"  Error fetching {url}: {e}{keep}\n"
              f"  Manual workaround: save the page from a browser and run\n"
              f"    python term_harvester.py -a path/to/page.html", file=sys.stderr)
        return 0, None, None
    return _store(key, page_html, url)


# ---------------------------------------------------------------------------
# Config entries
# ---------------------------------------------------------------------------

def _config(config_file):
    try:
        with open(config_file) as f:
            return yaml.safe_load(f) or {}
    except OSError:
        return {}


def _entry_tables(key, source, config_file=MENU_CONFIG):
    """The tables an entry takes in: its own, or the main entry's tables that
    have no config entry of their own."""
    if key in TABLES:
        return [key]
    wanted = source.get("tables") or list(TABLES)
    own = set((_config(config_file).get("sources") or {}))
    out = []
    for t in wanted:
        if t not in TABLES:
            print(f"  Warning: {key} tables: '{t}' is not one of {', '.join(TABLES)}",
                  file=sys.stderr)
        elif t in own:
            print(f"  Note: {t} has its own config entry; {key} leaves it to that entry")
        else:
            out.append(t)
    return out


def _table_entry(key, year=None, page_title=None):
    t = TABLES[key]
    entry = make_source_entry(
        key, t["page"], CONTENT_TYPE, "zip",
        title=citation_title(key, year, page_title),
        version=None,
        description=(f"{t['page_title']} table of {SITE_TITLE}: "
                     f"{t['what']} of {t['subject']}. {SITE_DESCRIPTION}"))
    entry["see_also"] = SITE
    entry["slots"] = "all"
    return entry


def _main_entry():
    entry = make_source_entry(MAIN_KEY, SITE, CONTENT_TYPE, "zip",
                              title=SITE_TITLE, version=None,
                              description=SITE_DESCRIPTION)
    entry["tables"] = list(TABLES)
    entry["slots"] = "all"
    return entry


def fetch_etb_source(key, source, config_file=MENU_CONFIG):
    """-f: download the entry's table pages into sources/ETB.zip."""
    fetched = 0
    for t in ([key] if key in TABLES else (source.get("tables") or list(TABLES))):
        if t not in TABLES:
            continue
        n, year, title = _fetch_table(t)
        fetched += bool(n)
        if n and key == t and year and title:
            update_source_config(key, {"title": citation_title(t, year, title)}, config_file)
    if fetched:
        update_source_config(key, {"download_date": datetime.date.today().isoformat()},
                             config_file)


# ---------------------------------------------------------------------------
# -c
# ---------------------------------------------------------------------------

# The variables the tables measure.  Each min/max column pair of a table is
# two slots (the column names) under one variable slot (is_a), which carries
# the variable's title, description, UCUM unit and mappings.  "is_a" gives a
# narrower variable's parent variable.
VARIABLES = {
    "bulk_density": {
        "title": "bulk density", "ucum": "kg/m3",
        "exact_mappings": ["NCIT:C134260"],
        "description": "Mass of a powdered, milled or granular material divided by "
                       "the volume it fills, spaces between particles included."},
    "specific_heat": {
        "title": "isobaric specific heat capacity", "ucum": "kJ/(kg.K)",
        "exact_mappings": ["OM:SpecificHeatCapacity"],
        "description": "Heat needed at constant pressure to raise the temperature "
                       "of a unit mass of the material by one kelvin (cp)."},
    "specific_heat_above_freezing": {
        "title": "isobaric specific heat capacity above freezing",
        "is_a": "specific_heat", "ucum": "kJ/(kg.K)",
        "description": "Isobaric specific heat capacity of the food above its "
                       "freezing point.  The table names no temperature."},
    "specific_heat_below_freezing": {
        "title": "isobaric specific heat capacity below freezing",
        "is_a": "specific_heat", "ucum": "kJ/(kg.K)",
        "description": "Isobaric specific heat capacity of the frozen food, below "
                       "its freezing point."},
    "temperature": {
        "title": "temperature", "ucum": "Cel",
        "description": "Temperature at which the table gives the material's "
                       "specific heat."},
    "density": {
        "title": "density", "ucum": "kg/m3",
        "description": "Mass of the material divided by its volume."},
    "ph": {
        "title": "pH", "ucum": "[pH]",
        "exact_mappings": ["NCIT:C45997"],
        "description": "Acidity of the food (approximate values)."},
    "storage_temperature": {
        "title": "storage temperature", "ucum": "Cel",
        "description": "Recommended temperature for storing the produce."},
    "relative_humidity": {
        "title": "storage relative humidity", "ucum": "%",
        "description": "Recommended relative humidity of the air the produce is "
                       "stored in."},
    "storage_life_duration": {
        "title": "storage life", "ucum": "d",
        "description": "Storage life under the recommended conditions, in days "
                       "(a week counted as 7 days, a month as 30, a year as 365)."},
    "water_content": {
        "title": "water content", "ucum": "%",
        "exact_mappings": ["AGROVOC:c_4886"],
        "description": "Water in the material as a percentage of its mass."},
    "water_before_drying": {
        "title": "water content before drying", "is_a": "water_content", "ucum": "%",
        "description": "Water content of the fresh food."},
    "water_after_drying": {
        "title": "water content after drying", "is_a": "water_content", "ucum": "%",
        "description": "Water content of the food once dried."},
}

# Prefixes of the variables' mappings.
MAPPING_PREFIXES = {
    "AGROVOC": "http://aims.fao.org/aos/agrovoc/",
    "NCIT": "http://purl.obolibrary.org/obo/NCIT_",
    "OM": "http://www.ontology-of-units-of-measure.org/resource/om-2/",
}

# Columns that are not a min/max pair: (title, description).
COLUMN_SLOTS = {
    "id": ("ETB id", "The material's CURIE in its ETB table (etb_ph:apples), "
                     "also the enum's permissible value key for this material."),
    "material": ("material", "The material's name as the ETB table gives it."),
    "chill_point_C": ("chill point", "Chill point the table gives for the produce."),
    "freezing_point_C": ("freezing point",
                         "Freezing point the table gives for the produce."),
    "top_ice_accepted": ("top ice accepted",
                         "Whether the produce accepts top ice, as the table gives it "
                         "(Yes or No)."),
    "water_sprinkle_accepted": ("water sprinkle accepted",
                                "Whether the produce accepts a water sprinkle, as the "
                                "table gives it (Yes or No)."),
    "ethylene_production": ("ethylene production",
                            "How much ethylene the produce gives off, as the table "
                            "gives it (for example High or Low)."),
    "ethylene_sensitive": ("ethylene sensitive",
                           "Whether the produce is sensitive to ethylene, as the table "
                           "gives it (Yes or No)."),
    "storage_life": ("storage life as given",
                     "Storage life as the table gives it (for example \"1-12 "
                     "months\"); storage_life_min_days and storage_life_max_days "
                     "give it in days."),
    "comments": ("comments", "The table's comments, with temperatures given in "
                             "degrees Celsius only."),
}

# Column name -> (variable, "min" or "max"); storage_life_min/max_days are
# storage_life_duration because storage_life is the text column.
_BOUND_RE = re.compile(r"^(.*)_(min|max)(?:_[A-Za-z]+(?:_per_[A-Za-z0-9]+)*(?:_[A-Z])?)?$")
_VARIABLE_OF = {"storage_life": "storage_life_duration"}


def column_variable(column):
    """(variable, "min"/"max") of a min or max column, else (None, None)."""
    m = _BOUND_RE.match(column)
    if not m:
        return None, None
    var = _VARIABLE_OF.get(m.group(1), m.group(1))
    return (var, m.group(2)) if var in VARIABLES else (None, None)


def _unit(ucum):
    return {"ucum_code": ucum}


def _variable_slot(name):
    v = VARIABLES[name]
    slot = {"name": name, "title": v["title"], "description": v["description"]}
    if v.get("is_a"):
        slot["is_a"] = v["is_a"]
    slot["range"] = "float"
    slot["unit"] = _unit(v["ucum"])
    for m in ("exact_mappings", "broad_mappings"):
        if v.get(m):
            slot[m] = list(v[m])
    return slot


def _column_slot(column, ucum):
    var, bound = column_variable(column)
    if var:
        v = VARIABLES[var]
        word = {"min": "minimum", "max": "maximum"}[bound]
        slot = {"name": column, "title": f"{v['title']}, {word}",
                "description": (f"{'Lowest' if bound == 'min' else 'Highest'} "
                                f"{v['title']} the table gives for the material; "
                                f"min and max are the same when the table gives one "
                                f"value."),
                "is_a": var, "range": "float"}
    else:
        title, desc = COLUMN_SLOTS[column]
        slot = {"name": column, "title": title, "description": desc,
                "range": "float" if ucum else "string"}
    if column == "id":
        slot["identifier"] = True
        slot["range"] = "uriorcurie"
    if ucum:
        slot["unit"] = _unit(ucum)
    return slot


def schema_slots(tables):
    """Slots for *tables*: one per TSV column (named for its header), and above
    each min/max pair the variable it measures, with that variable's parents."""
    slots = {}
    for key in tables:
        for column, ucum in [("id", None), ("material", None)] + TABLES[key]["columns"]:
            if column in slots:
                continue
            var, _b = column_variable(column)
            chain = []
            while var and var not in slots and var not in chain:
                chain.append(var)
                var = VARIABLES[var].get("is_a")
            for v in reversed(chain):       # a parent variable before its child
                slots[v] = _variable_slot(v)
            slots[column] = _column_slot(column, ucum)
    # Variables first, then the columns.
    order = sorted(slots, key=lambda n: n not in VARIABLES)
    return {n: slots[n] for n in order}


def schema_classes(tables):
    """One class per table, whose slots are the table's TSV columns."""
    out = {}
    for key in tables:
        t = TABLES[key]
        out[t["class"]] = {
            "name": t["class"],
            "title": f"ETB {t['page_title']}",
            "description": (f"A row of {key}.tsv in sources/ETB.zip "
                            f"({citation_title(key)}): one material and its "
                            f"{t['what']} values."),
            "see_also": [t["page"]],
            "slots": _columns(key),
        }
    return out

# ETB rows map primarily to FoodOn.  The FOODON_Reference_Ingredient source
# keeps those mappings in a curated SSSOM file (seeded by its matcher, then
# edited by hand); each ETB value gets its FoodOn term from it.  Set
# foodon_mapping_file in the ETB entry to read another file.
FOODON_MAPPING_FILE = os.path.join("sources", "FOODON_Reference_Ingredient_mappings.tsv")
_FOODON_SLOTS = {
    "skos:exactMatch": "exact_mappings",
    "skos:closeMatch": "close_mappings",
    "skos:broadMatch": "broad_mappings",
    "skos:narrowMatch": "narrow_mappings",
    "skos:relatedMatch": "related_mappings",
}


def foodon_mappings(path=FOODON_MAPPING_FILE):
    """{ETB CURIE: [(mapping slot, FoodOn CURIE)]} from the curated SSSOM file."""
    out = {}
    if not path or not os.path.exists(path):
        return out
    with open(path, encoding="utf-8") as f:
        lines = [ln for ln in f if not ln.startswith("#")]
    for r in csv.DictReader(lines, delimiter="\t"):
        sid = (r.get("subject_id") or "").strip()
        oid = (r.get("object_id") or "").strip()
        slot = _FOODON_SLOTS.get((r.get("predicate_id") or "").strip())
        if sid and oid and slot and (slot, oid) not in out.get(sid, []):
            out.setdefault(sid, []).append((slot, oid))
    return out


def _build_enum(key, foodon=None):
    rows = read_table(key)
    if not rows:
        print(f"  Warning: {key}.tsv is not in {ZIP_PATH}; run -f {key} first",
              file=sys.stderr)
        return None
    t = TABLES[key]
    pvs = {}
    for r in rows:
        # Normalise to lowercase prefix in case the TSV was built before the rename.
        raw = r["id"]
        pfx, lid = raw.split(":", 1) if ":" in raw else (key, raw)
        curie = f"{pfx.lower()}:{lid}"
        pv = {"title": r["material"]} if r["material"].lower() != lid else {}
        for slot, oid in (foodon or {}).get(curie, ()):
            pv.setdefault(slot, []).append(oid)
        pvs[curie] = pv
    units = ", ".join(sorted({u for _c, u in t["columns"] if u}))
    enum = {
        "name": key,
        "title": f"ETB {t['page_title']}",
        "description": (f"{t['subject'][0].upper() + t['subject'][1:]} in {citation_title(key)}, whose "
                        f"{t['what']} values ({units}) are in {key}.tsv in sources/ETB.zip."),
        "see_also": [t["page"]],
        "permissible_values": pvs,
    }
    log_extraction(key, doc_detail="ETB table", count=len(pvs))
    return enum


def process_etb_source(key, source, config_file=MENU_CONFIG, locales=None):
    """Build sources/{key}.yaml from the entry's tables in sources/ETB.zip."""
    if not os.path.exists(ZIP_PATH):
        print(f"Skipping {key}: {ZIP_PATH} not found — run -f {key} to fetch first",
              file=sys.stderr)
        return
    enums = {}
    foodon = foodon_mappings(source.get("foodon_mapping_file") or FOODON_MAPPING_FILE)
    for t in _entry_tables(key, source, config_file):
        enum = _build_enum(t, foodon)
        if enum:
            enums[t] = enum
    if not enums:
        print(f"  Warning: {key} has no ETB tables to build", file=sys.stderr)
        return
    slots = schema_slots(enums)
    prefixes = {t.lower(): PREFIXES[t.lower()] for t in enums}
    used = {m.split(":", 1)[0] for d in slots.values()
            for k in ("exact_mappings", "broad_mappings") for m in d.get(k) or []}
    prefixes.update({p: u for p, u in MAPPING_PREFIXES.items() if p in used})
    prefixes.update(VARIABLE_PREFIX)
    # FoodOn terms on the ETB values (and any other OBO terms the file names).
    for p in sorted({m.split(":", 1)[0] for e in enums.values()
                     for pv in e["permissible_values"].values()
                     for slot in _FOODON_SLOTS.values() for m in pv.get(slot) or []}):
        prefixes.setdefault(p, f"http://purl.obolibrary.org/obo/{p}_")
    n_foodon = sum(any(pv.get(s) for s in _FOODON_SLOTS.values())
                   for e in enums.values() for pv in e["permissible_values"].values())
    if n_foodon:
        print(f"  {n_foodon} ETB values carry a FoodOn term "
              f"({source.get('foodon_mapping_file') or FOODON_MAPPING_FILE})")
    schema = make_config_schema(
        id=(source.get("reachable_from") or {}).get("source_ontology") or SITE,
        name=key,
        title=source.get("title") or (citation_title(key) if key in TABLES else SITE_TITLE),
        description=source.get("description") or SITE_DESCRIPTION,
        version=source.get("version") or "",
        prefixes=prefixes,
        enums=enums,
    )
    # The schema's slots are the tables' variables and columns, and its classes
    # one per table (not the generic one-slot-per-enum menus: term_harvester
    # leaves ETB yaml files out of its auto-slots).
    schema["slots"] = slots
    schema["classes"] = schema_classes(enums)
    yaml_path = f"sources/{key}.yaml"
    with open(yaml_path, "w", encoding="utf-8") as f:
        yaml.dump(schema, f, Dumper=IndentedDumper, default_flow_style=False, sort_keys=False)
    print(f"  Written {len(enums)} enum(s), {len(schema['slots'])} slots and "
          f"{len(schema['classes'])} class(es) to {yaml_path} ("
          + ", ".join(f"{k} {len(e['permissible_values'])}" for k, e in enums.items()) + ")")
    update_source_config(key, {"prefixes": prefixes}, config_file)


# ---------------------------------------------------------------------------
# -a detection
# ---------------------------------------------------------------------------

def _page_key(url):
    """MAIN_KEY for the site's home page, a table key for a table page, "" for
    another ETB page, None for a URL not on the site."""
    p = urllib.parse.urlparse(url)
    if not re.fullmatch(r"(www\.)?engineeringtoolbox\.com", p.netloc.lower()):
        return None
    path = p.path.lower().rstrip("/")
    if path in ("", "/index.html", "/index.htm"):
        return MAIN_KEY
    for k, t in TABLES.items():
        if path == urllib.parse.urlparse(t["page"]).path.lower():
            return k
    return ""


def _saved_page_url(page_html):
    """The page URL a saved page gives: its citation's "Available at:" URL, else
    its canonical link; None when it gives neither."""
    text = html.unescape(re.sub(r"<[^>]+>", " ", page_html))
    m = re.search(r"Available at:\s*(https?://\S+?\.html?)", text)
    if m:
        return m.group(1)
    m = re.search(r'<link[^>]+rel="canonical"[^>]+href="([^"]+)"', page_html)
    return m.group(1) if m else None


def _saved_page_key(text):
    """The table key of a saved page: from the URL the page gives, else the
    first table whose page URL it names; None when it names none."""
    url = _saved_page_url(text)
    if url and _page_key(url):
        return _page_key(url)
    for k, t in TABLES.items():
        if urllib.parse.urlparse(t["page"]).path.lstrip("/") in text:
            return k
    return None


def read_saved_page(path):
    """(HTML, page URL or None) of a page saved from a browser: a .html/.htm
    file, or a .mhtml/.mht web archive ("Save as: webpage, single file"), whose
    HTML part is read and whose Snapshot-Content-Location gives the URL."""
    if path.lower().endswith((".mhtml", ".mht")):
        with open(path, "rb") as f:
            msg = email.message_from_bytes(f.read(), policy=email.policy.default)
        url = msg.get("Snapshot-Content-Location")
        for part in msg.walk():
            if part.get_content_type() == "text/html":
                return part.get_content(), url
        return "", url
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read(), None


def match_etb(url, config_file=MENU_CONFIG):
    """Return True if *url* is an ETB food table, the ETB site, or a saved table
    page, and was handled.

    Accepts:
        https://www.engineeringtoolbox.com/                     (the ETB entry: every food table)
        https://www.engineeringtoolbox.com/food-ph-d_403.html   (the ETB_PH entry; also with #...)
        path/to/food-ph-d_403.html                              (a page saved from a browser,
        path/to/Food_and_Foodstuff_-_pH_Values.mhtml             as HTML or as a web archive)
    """
    page_html = None
    if os.path.isfile(url) and url.lower().endswith((".html", ".htm", ".mhtml", ".mht")):
        page_html, saved_url = read_saved_page(url)
        key = (_page_key(saved_url) if saved_url else None) or _saved_page_key(page_html)
        if not key or key == MAIN_KEY:
            if "engineeringtoolbox" in page_html.lower():
                print(f"  {url} is not one of the ETB tables "
                      f"({', '.join(TABLES)})", file=sys.stderr)
                return True
            return False
    else:
        key = _page_key(url)
        if key is None:
            return False
        if key == "":
            print(f"  Skipping {url}: not one of the ETB tables. Known tables:\n"
                  + "\n".join(f"    {k}: {t['page']}" for k, t in TABLES.items()),
                  file=sys.stderr)
            return True

    config = _config(config_file)
    if key in (config.get("sources") or {}):
        print(f"  Skipping {url}: source key '{key}' already exists in {config_file}",
              flush=True)
        return True

    os.makedirs("sources", exist_ok=True)
    if key == MAIN_KEY:
        entry = _main_entry()
        if not sum(bool(_fetch_table(t)[0]) for t in TABLES):
            entry["download_date"] = None
    else:
        if page_html is not None:
            n, year, title = _store(key, page_html, url)
        else:
            n, year, title = _fetch_table(key)
        entry = _table_entry(key, year, title)
        if not n:
            entry["download_date"] = None

    config.setdefault("sources", {})[key] = entry
    write_config(config, config_file)
    print(f"  Added '{key}' to {config_file}")
    process_etb_source(key, entry, config_file)
    return True
