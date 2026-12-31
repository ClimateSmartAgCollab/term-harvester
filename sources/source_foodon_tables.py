"""FoodOn reference tables: tables of values drawn from several reference
sources, joined on FoodOn, built as an option of the FOODON_REF source.

A ``reference_table:`` block on the FOODON_Reference_Ingredient entry names one
or more tables; each names its rows, its variables (columns) and the source
tables to draw from.  ``-c FOODON_Reference_Ingredient`` builds them, after
its enums, into ``sources/FOODON_Reference_Ingredient_Tables.zip``: for each
table ``{name}.tsv``, ``{name}_Glossary.tsv`` (one row per column: title,
definition, unit, source columns) and, with ``provenance: true``,
``{name}_Provenance.tsv`` (same rows and columns, each cell naming where its
value came from).  They read, and never change:

- the FOODON_REF source's own output (``sources/FOODON_Reference_Ingredient.yaml``,
  its curated ETB mapping file and the USDA foods it reads): which USDA foods
  and Engineering ToolBox rows map to which FoodOn term, and FoodOn parents;
- the USDA_FDC source's data tables (``USDA_FF_`` / ``USDA_SR_``
  ``Analytic_Nutrients``, ``Derived_Nutrients``, ``Household_Density``);
- the ETB tables in ``sources/ETB.zip``.

Two row sets:

food
    Keyed by ``FoodOn_id``, ``ETB_id`` and ``NDB_id``, at least one present.
    Rows are the union of FoodOn terms with exactly mapped members, every ETB
    food row and every USDA food with nutrient data, joined on exact links
    only: an ETB row joins the row of a FoodOn term it maps to exactly; a USDA
    food joins the row of a FoodOn term it maps to exactly, or else the row of
    a FoodOn term that an ETB row it maps to exactly sits on.  A FoodOn term
    with several USDA foods gets one row per food (the FoodOn id repeats; its
    ETB rows join each).  An ETB row with no exact FoodOn term joins a USDA
    food it maps to exactly, or stands alone; a USDA food with neither stands
    alone.
non_food
    One row per Engineering ToolBox row that is not food, with the FoodOn and
    ChEBI terms the curated mapping file gives it (any predicate).

Config (see docs/sources/foodon_tables.md); ``-a FOODON_TABLES`` adds the
default block:

    FOODON_Reference_Ingredient:
      content_type: FOODON_REF
      ...
      reference_table:
        Food_Table:
          rows:
            set: food                   # food | non_food
            # reachable_from:           # only rows under these FoodOn terms
            #   source_nodes: [FOODON:00001057]
            #   include_self: true
            # keep_empty_rows: false
          columns:                      # default: every variable with a source
            - variable: ref_var:water_content_before_drying
              from: [usda_ff_analytic_nutrients, usda_sr_analytic_nutrients, etb_water]
            - variable: usda_fdc_nutrient:1003
            - variable: etb:storage_temperature
            - group: "nutrient: mineral"
          match: [exact]      # FoodOn-to-row links that may lend values
          combine: median     # first | mean | median | min_max
          ranges: min_max     # min_max | midpoint
          inherit: false      # fill gaps from the nearest is_a ancestor
          provenance: true
          # food_items: [etb_density:citric_acid]   # move ETB rows to the food table
          # non_food_items: [etb_density:cat_food]  # or to the non-food table
        Non_Food_Table:
          rows:
            set: non_food
"""

import collections
import csv
import io
import os
import re
import statistics
import sys
import zipfile

import yaml

import source_engineers_toolbox as etb
import source_foodon_reference as fr
import source_usda_fdc as usda
from source_utils import (
    MENU_CONFIG,
    IndentedDumper,
        write_config,
)

BLOCK = "reference_table"
ADD_KEYWORD = "FOODON_TABLES"
FOOD_KEY = "Food_Table"
NON_FOOD_KEY = "Non_Food_Table"

# ETB tables whose rows are all food (the page's subject is foods).
FOOD_TABLES = ("ETB_BD", "ETB_SHC_Isobaric_Food", "ETB_SHC_Isobaric_Water",
               "ETB_PH", "ETB_STORAGE")
# Liquids kept on the food side, by use as ingredient, additive or processing
# aid (Damion, 2026-12-16; weave design decision 6).  The rest of the liquids
# table (refrigerants, coolants, heating and equipment fluids) is non-food.
FOOD_LIQUIDS = {f"etb_shc_isobaric_liquid:{x}" for x in (
    "milk",
    "alcohol_ethyl_104_of_ethanol", "ethanol", "ethanol_95", "alcohol_ethyl_31_of_ethanol",
    "acetic_acid", "salt_solution_20", "water_sea_36_of", "glycerine", "propylene_glycol",
    "oil_olive", "olive_oil", "rapeseed_oil", "soya_bean_oil", "sesame_oil",
    "oil_vegetable", "citron_oil", "oil_castor", "castor_oil", "linseed_oil",
    "calcium_chloride", "sodium_hydrate", "potassium_hydrate", "hydrochlor_acid",
    "hexane", "acetone", "oil_mineral", "paraffin", "silicone_oil")}
# Ice: water below 0 oC (weave design 7.6), food like ETB_SHC_Isobaric_Water.
FOOD_SOLIDS = {f"etb_shc_isobaric_solid:{x}" for x in (
    "ice_111_of", "ice_40_of", "ice_4_of", "ice_31_of_0_oc")}
# Left out of both tables: water's specific heat comes from
# ETB_SHC_Isobaric_Water rather than the undated "Water, fresh" row
# (decision 6).
LEFT_OUT = {"etb_shc_isobaric_liquid:water_fresh"}

USDA_VALUE_TABLES = ("USDA_FF_Analytic_Nutrients", "USDA_SR_Analytic_Nutrients",
                     "USDA_FF_Derived_Nutrients", "USDA_SR_Derived_Nutrients")
USDA_DENSITY_TABLES = ("USDA_FF_Household_Density", "USDA_SR_Household_Density")
_FOUNDATION = {"USDA_FF": True, "USDA_SR": False}

_MAPPING_SLOTS = ("exact_mappings", "narrow_mappings", "broad_mappings",
                  "close_mappings", "related_mappings")
_MATCH_WORDS = {s.split("_")[0]: s for s in _MAPPING_SLOTS}
_COMBINE = ("first", "mean", "median", "min_max")
_RANGES = ("min_max", "midpoint")

# Default columns: every variable with a source.  A nutrient a Reference
# variable already draws on (water, 1051) is not repeated.
DEFAULT_FOOD_COLUMNS = [
    {"variable": "ref_var:water_content_before_drying"},
    {"variable": "ref_var:water_content_after_drying"},
    {"variable": "ref_var:specific_heat_capacity_ambient"},
    {"variable": "ref_var:specific_heat_capacity_below_freezing"},
    {"variable": "etb:specific_heat"},
    {"variable": "etb:temperature"},
    {"variable": "ref_var:bulk_density"},
    {"variable": "ref_var:household_density"},
    {"variable": "etb:density"},
    {"variable": "ref_var:ph"},
    {"variable": "etb:storage_temperature"},
    {"variable": "etb:relative_humidity"},
    {"variable": "etb:storage_life_duration"},
    {"group": "all"},
]
DEFAULT_NON_FOOD_COLUMNS = [
    {"variable": "etb:density"},
    {"variable": "etb:specific_heat"},
    {"variable": "etb:temperature"},
    {"variable": "etb:water_before_drying"},
    {"variable": "etb:water_after_drying"},
]

FOOD_KEY_COLUMNS = [("FoodOn_id", ""), ("ETB_id", ""), ("NDB_id", ""),
                    ("label", "rdfs:label"), ("USDA_description", ""),
                    ("parent", "rdfs:subClassOf")]
NON_FOOD_KEY_COLUMNS = [("ETB_id", ""), ("label", "rdfs:label"),
                        ("FoodOn_id", ""), ("ChEBI_id", "")]


# ---------------------------------------------------------------------------
# Config helpers
# ---------------------------------------------------------------------------

def _config(config_file):
    if not os.path.exists(config_file):
        return {}
    with open(config_file, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _warn(msg):
    print(f"  Warning: {msg}", file=sys.stderr)


# ---------------------------------------------------------------------------
# Value tables
# ---------------------------------------------------------------------------
# A value is (low, high, mid): low = high = mid for one number; an ETB min/max
# pair gives mid = their midpoint; household density gives its min, max and
# median.

def _num(text):
    text = (text or "").strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _value(lo, hi=None, mid=None):
    if lo is None and hi is None:
        return None
    lo = hi if lo is None else lo
    hi = lo if hi is None else hi
    return (lo, hi, (lo + hi) / 2 if mid is None else mid)


def _read_zip_tsv(zip_path, name):
    """Rows of a TSV in a zip, its member name matched in any case
    (USDA_FF_Analytic_Nutrients.tsv or usda_ff_analytic_nutrients.tsv)."""
    if not os.path.exists(zip_path):
        return None
    with zipfile.ZipFile(zip_path) as z:
        member = next((m for m in z.namelist() if m.lower() == name.lower()), None)
        if member is None:
            return None
        text = z.read(member).decode("utf-8")
    return list(csv.reader(io.StringIO(text), delimiter="\t"))


def read_usda_value_table(zip_path, name):
    """{"columns": {nutrient CURIE: (group, title, unit, index)}, "order": [...],
    "values": {food CURIE: {CURIE: value}}, "labels": {food CURIE: description}}
    from a USDA nutrient table (4 header rows: group, title, id, unit)."""
    rows = _read_zip_tsv(zip_path, f"{name}.tsv")
    if not rows or len(rows) < 4:
        return None
    group, title, ids, units = rows[:4]
    foundation = _FOUNDATION[name[:7].upper()]
    cols, order = {}, []
    ids = [normalise_variable(c) if c.upper().startswith("USDA_") else c for c in ids]
    for i, cid in enumerate(ids):
        if i >= 4 and cid:
            cols[cid] = (group[i], title[i], units[i] if i < len(units) else "", i)
            order.append(cid)
    values, labels = {}, {}
    for r in rows[4:]:
        ndb = usda._ndb_key(r[0] if r else "")
        if not ndb:
            continue
        food = usda.ndb_curie(ndb, foundation)
        labels[food] = r[2] if len(r) > 2 else ""
        vals = {}
        for cid, (_g, _t, _u, i) in cols.items():
            v = _num(r[i]) if i < len(r) else None
            if v is not None:
                vals[cid] = _value(v)
        values[food] = vals
    return {"columns": cols, "order": order, "values": values, "labels": labels}


def read_usda_density_table(zip_path, name):
    """{food CURIE: value} of a Household_Density table (median, min, max)."""
    rows = _read_zip_tsv(zip_path, f"{name}.tsv")
    if not rows or len(rows) < 3:
        return None
    title = rows[0]
    try:
        i_mid, i_lo, i_hi = (title.index("household density"),
                             title.index("household density min"),
                             title.index("household density max"))
    except ValueError:
        _warn(f"{name}.tsv has no household density columns; left out")
        return None
    foundation = _FOUNDATION[name[:7].upper()]
    out, labels = {}, {}
    for r in rows[3:]:
        ndb = usda._ndb_key(r[0] if r else "")
        if not ndb or len(r) <= max(i_mid, i_lo, i_hi):
            continue
        v = _value(_num(r[i_lo]), _num(r[i_hi]), _num(r[i_mid]))
        if v is not None:
            out[usda.ndb_curie(ndb, foundation)] = v
        labels[usda.ndb_curie(ndb, foundation)] = r[2] if len(r) > 2 else ""
    return {"values": out, "labels": labels}


def etb_curie(raw_id, table):
    """An ETB row's CURIE with the lowercase prefix, whatever the TSV holds."""
    pfx, lid = raw_id.split(":", 1) if ":" in raw_id else (table, raw_id)
    return f"{pfx.lower()}:{lid}"


def read_etb_tables(zip_path=etb.ZIP_PATH):
    """{table: [(CURIE, material, row dict)]} for every ETB table in the zip."""
    out = {}
    for t in etb.TABLES:
        rows = etb.read_table(t, zip_path)
        out[t] = [(etb_curie(r["id"], t), r.get("material") or "", r)
                  for r in rows if r.get("id")]
    return out


# ---------------------------------------------------------------------------
# Columns
# ---------------------------------------------------------------------------

class Column:
    """One table variable: its header cells, its glossary entry and its sources
    in precedence order, each (table name, {item CURIE: value})."""

    def __init__(self, cid, title, group, unit, definition="", meaning=""):
        self.id, self.title, self.group, self.unit = cid, title, group, unit
        self.definition, self.meaning = definition, meaning
        self.sources = []
        self.codes = {}         # table -> (min column name, max column name)
        self.ranged = False     # a source gives min/max pairs

    def add(self, table, values, ranged=False, codes=None):
        if values:
            self.sources.append((table, values))
            self.ranged = self.ranged or ranged
            if codes:
                self.codes[table] = codes if isinstance(codes, tuple) else (codes, codes)


class Tables:
    """Every value table a reference table can draw on."""

    def __init__(self, usda_zip, etb_zip=etb.ZIP_PATH):
        self.usda = {n: t for n in USDA_VALUE_TABLES
                     if (t := read_usda_value_table(usda_zip, n))}
        self.density = {n: t for n in USDA_DENSITY_TABLES
                        if (t := read_usda_density_table(usda_zip, n))}
        self.etb_rows = read_etb_tables(etb_zip)
        self.etb = {}           # {table: {column: {CURIE: number}}}
        for t, rows in self.etb_rows.items():
            cols = {}
            for c, _u in etb.TABLES[t]["columns"]:
                cols[c] = {cur: v for cur, _m, r in rows
                           if (v := _num(r.get(c))) is not None}
            self.etb[t] = cols
        missing = [n for n in USDA_VALUE_TABLES if n not in self.usda]
        if missing:
            _warn(f"not in {usda_zip}: {', '.join(missing)}")

    def all_names(self):
        return list(USDA_VALUE_TABLES) + list(USDA_DENSITY_TABLES) + list(etb.TABLES)

    def usda_labels(self):
        out = {}
        for t in list(self.usda.values()) + list(self.density.values()):
            for k, v in t["labels"].items():
                out.setdefault(k, v)
        return out

    def usda_foods_with_data(self):
        foods = set()
        for t in self.usda.values():
            foods |= {f for f, vals in t["values"].items() if vals}
        return foods

    # -- sources of one variable ------------------------------------------
    def etb_pair(self, table, lo_col, hi_col):
        cols = self.etb.get(table) or {}
        lo, hi = cols.get(lo_col) or {}, cols.get(hi_col) or {}
        return {k: v for k in set(lo) | set(hi)
                if (v := _value(lo.get(k), hi.get(k))) is not None}

    def etb_variable(self, var):
        """[(table, {CURIE: value})] of every ETB column pair measuring *var*."""
        out = []
        for t in etb.TABLES:
            pair = {}
            for c, _u in etb.TABLES[t]["columns"]:
                v, bound = etb.column_variable(c)
                if v == var:
                    pair[bound] = c
            if "min" in pair or "max" in pair:
                out.append((t, self.etb_pair(t, pair.get("min"), pair.get("max")),
                            (pair.get("min") or pair.get("max"),
                             pair.get("max") or pair.get("min"))))
        return out

    def nutrient(self, cid):
        """[(table, {food: value})] and (group, title, unit) of a nutrient CURIE."""
        out, meta = [], None
        for n in USDA_VALUE_TABLES:
            t = self.usda.get(n)
            if t and cid in t["columns"]:
                meta = meta or t["columns"][cid][:3]
                out.append((n, {f: vals[cid] for f, vals in t["values"].items()
                                if cid in vals}))
        return out, meta

    def nutrient_order(self, group=None):
        seen = []
        for n in USDA_VALUE_TABLES:
            t = self.usda.get(n)
            if not t:
                continue
            for cid in t["order"]:
                if cid not in seen and (group in (None, "all") or t["columns"][cid][0] == group):
                    seen.append(cid)
        return seen


def table_prefix(table):
    """A source table's name as the reference tables write it: lowercase, like
    the CURIE prefixes (usda_ff_analytic_nutrients, etb_ph)."""
    return table.lower()


def _reference_nutrients(var):
    return [m for m in (usda._REFERENCE_VARIABLES.get(var, {}).get("exact_mappings") or [])
            if m.startswith("usda_fdc_nutrient:")]


def _reference_for_nutrient(cid):
    return [k for k in usda._REFERENCE_VARIABLES if cid in _reference_nutrients(k)]


def build_column(spec_var, tables):
    """A Column for one variable CURIE, or None with a warning."""
    spec_var = normalise_variable(spec_var)
    if spec_var.startswith("ref_var:"):
        k = spec_var.split(":", 1)[1]
        v = usda._REFERENCE_VARIABLES.get(k)
        if not v:
            _warn(f"{spec_var} is not a Reference_Variable value; column left out")
            return None
        col = Column(spec_var, v["title"], "reference", v.get("ucum", ""),
                     v.get("description", ""), v.get("meaning", ""))
        for cid in _reference_nutrients(k):
            for t, vals in tables.nutrient(cid)[0]:
                col.add(t, vals, codes=cid)
        if k == "household_density":
            for n in USDA_DENSITY_TABLES:
                if n in tables.density:
                    col.add(n, tables.density[n]["values"], ranged=True,
                            codes=("household density min", "household density max"))
        if v.get("etb"):
            t, lo, hi = v["etb"]
            col.add(t, tables.etb_pair(t, lo, hi), ranged=True, codes=(lo, hi))
        return col
    if spec_var.startswith("usda_fdc_nutrient:"):
        sources, meta = tables.nutrient(spec_var)
        if not meta:
            _warn(f"{spec_var} is in no USDA nutrient table; column left out")
            return None
        col = Column(spec_var, meta[1], meta[0], meta[2],
                     f"{meta[1]} ({meta[0]}): amount in 100 g of the food, as USDA "
                     f"FoodData Central gives it.")
        for t, vals in sources:
            col.add(t, vals, codes=spec_var)
        for k in _reference_for_nutrient(spec_var):
            e = usda._REFERENCE_VARIABLES[k].get("etb")
            if e:
                col.add(e[0], tables.etb_pair(*e), ranged=True, codes=(e[1], e[2]))
        return col
    if spec_var.startswith("etb:"):
        k = spec_var.split(":", 1)[1]
        v = etb.VARIABLES.get(k)
        if not v:
            _warn(f"{spec_var}: no ETB variable '{k}' (one of {', '.join(etb.VARIABLES)}); "
                  f"column left out")
            return None
        maps = list(v.get("exact_mappings") or [])
        col = Column(spec_var, v["title"], "etb", v.get("ucum", ""),
                     v.get("description", ""), maps[0] if maps else "")
        for t, vals, codes in tables.etb_variable(k):
            col.add(t, vals, ranged=True, codes=codes)
        return col
    _warn(f"variable '{spec_var}' is not a Reference_Variable, USDA_FDC_Nutrient "
          f"or etb: variable; column left out")
    return None


def normalise_variable(var):
    """A variable CURIE with its prefix in lower case (usda_fdc_nutrient:1003,
    ref_var:ph, etb:density), whatever case the config uses."""
    var = str(var or "").strip()
    pfx, sep, local = var.partition(":")
    return f"{pfx.lower()}{sep}{local}" if sep else var


def build_columns(specs, tables):
    """Columns from the config's column list, each source list ordered by from:."""
    known = set(tables.all_names())
    cols, used = [], set()
    for spec in specs:
        spec = spec if isinstance(spec, dict) else {"variable": str(spec)}
        if spec.get("group") is not None:
            ids = tables.nutrient_order(str(spec["group"]))
            if not ids:
                _warn(f"no USDA nutrient columns in group '{spec['group']}'")
            items = [dict(spec, variable=i) for i in ids if i not in used]
        else:
            items = [spec]
        for item in items:
            var = normalise_variable(item.get("variable"))
            if var in used:
                continue
            col = build_column(var, tables)
            if col is None:
                continue
            order = item.get("from")
            if order:
                # Table names in any case: usda_ff_analytic_nutrients, etb_ph.
                canon = {t.lower(): t for t in known}
                order = [canon.get(str(t).lower(), str(t)) for t in order]
                bad = [t for t in order if t not in known]
                if bad:
                    _warn(f"{var}: from: names unknown tables {', '.join(bad)}")
                rank = {t: i for i, t in enumerate(order)}
                col.sources = sorted((s for s in col.sources if s[0] in rank),
                                     key=lambda s: rank[s[0]])
                col.ranged = any(s[0] in etb.TABLES or s[0] in USDA_DENSITY_TABLES
                                 for s in col.sources)
            if not col.sources:
                _warn(f"{var}: no source table holds values; column left out")
                continue
            used.add(var)
            used.update(_reference_nutrients(var.split(":", 1)[-1])
                        if var.startswith("ref_var:") else [])
            cols.append(col)
    return cols


# ---------------------------------------------------------------------------
# Combining values
# ---------------------------------------------------------------------------

def combine(values, mode):
    """One value from several (low, high, mid) values."""
    if not values:
        return None
    if mode == "first" or len(values) == 1:
        return values[0]
    los, his, mids = zip(*values)
    if mode == "mean":
        return (statistics.fmean(los), statistics.fmean(his), statistics.fmean(mids))
    if mode == "min_max":
        return (min(los), max(his), statistics.median(mids))
    return (statistics.median(los), statistics.median(his), statistics.median(mids))


def fmt(x):
    if x is None:
        return ""
    x = round(x, 6)
    s = format(x, ".10g")
    return "0" if s == "-0" else s


# ---------------------------------------------------------------------------
# Rows
# ---------------------------------------------------------------------------

class Row:
    def __init__(self):
        self.foodon = []        # FoodOn CURIEs (exact)
        self.term = None        # FOODON_Reference_Food key of the row's term
        self.etb = []           # ETB CURIEs
        self.usda = []          # USDA_SR_Food / USDA_FF_Food CURIEs
        self.how = {}           # member CURIE -> how it joined ("exact", "via ...")
        self.chebi = []
        self.label = ""
        self.usda_label = ""
        self.parent = ""

    def members(self):
        return self.usda + self.etb


class FoodOnTerms:
    """FOODON_Reference_Food read from the FOODON_REF source's yaml."""

    def __init__(self, yaml_path):
        with open(yaml_path, encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        enum = (data.get("enums") or {}).get("FOODON_Reference_Food") or {}
        self.pvs = enum.get("permissible_values") or {}
        self.order = list(self.pvs)
        self.key_of = {}        # FoodOn CURIE -> value key
        for k, pv in self.pvs.items():
            self.key_of[(pv or {}).get("meaning") or k.replace("_", ":", 1)] = k
        self.children = collections.defaultdict(set)
        for k, pv in self.pvs.items():
            for p in [(pv or {}).get("is_a")] + list((pv or {}).get("mixins") or []):
                if p:
                    self.children[p].add(k)

    def curie(self, k):
        return (self.pvs.get(k) or {}).get("meaning") or k.replace("_", ":", 1)

    def items(self, k, slot):
        return list((self.pvs.get(k) or {}).get(slot) or [])

    def branch(self, nodes, include_self=True):
        starts = [self.key_of.get(n, n.replace(":", "_", 1)) for n in nodes]
        for s in starts:
            if s not in self.pvs:
                _warn(f"reachable_from node {s} is not in FOODON_Reference_Food")
        out, stack = set(), [c for s in starts for c in self.children.get(s, ())]
        while stack:
            k = stack.pop()
            if k not in out:
                out.add(k)
                stack.extend(self.children.get(k, ()))
        if include_self:
            out.update(s for s in starts if s in self.pvs)
        return out

    def ancestors(self, k):
        """Nearest first, by is_a."""
        out, seen = [], {k}
        p = (self.pvs.get(k) or {}).get("is_a")
        while p and p not in seen:
            out.append(p)
            seen.add(p)
            p = (self.pvs.get(p) or {}).get("is_a")
        return out


def classify_etb(tables, etb_foodon, etb_usda, source=None):
    """(food CURIEs, non-food CURIEs) of the ETB rows.

    Food: rows of the food tables, the food liquids, ice, and rows of the
    other tables (density, solids, water content) that map to a FoodOn term
    (any predicate) or exactly to a USDA food.  The entry's food_items and
    non_food_items lists (ETB CURIEs) move rows either way."""
    source = source or {}
    to_food = {str(x).strip() for x in source.get("food_items") or []}
    to_non_food = {str(x).strip() for x in source.get("non_food_items") or []}
    food, non_food = [], []
    for t, rows in tables.etb_rows.items():
        for cur, _m, _r in rows:
            if cur in LEFT_OUT and cur not in to_food | to_non_food:
                continue
            if cur in to_food or cur in to_non_food:
                is_food = cur in to_food
            elif t == "ETB_SHC_Isobaric_Liquid":
                is_food = cur in FOOD_LIQUIDS
            else:
                is_food = (t in FOOD_TABLES or cur in FOOD_SOLIDS
                           or any(o.startswith("FOODON:") for _p, o in etb_foodon.get(cur, ()))
                           or bool(etb_usda.get(cur)))
            (food if is_food else non_food).append(cur)
    return food, non_food


def etb_usda_links(fsource, foods, mc_foods):
    """{ETB CURIE: [USDA food CURIE]} of the hand-checked exact ETB-to-USDA links
    (source_foodon_reference's _ETB_ALL_MAPPINGS and the entry's etb_mappings)."""
    out = collections.defaultdict(list)
    for ndb, maps in fr._etb_mappings(fsource).items():
        food = foods.get(ndb) or mc_foods.get(ndb)
        if not food:
            continue
        ucur = fr._usda_curie(ndb, food)
        for slot, ecur in maps:
            if slot == "exact_mappings" and ucur not in out[ecur]:
                out[ecur].append(ucur)
    return out


def food_rows(terms, tables, food_etb, etb_usda, foods_with_data):
    """The food row set, in FoodOn tree order, then USDA foods, then ETB rows."""
    food_etb = set(food_etb)
    etb_terms = collections.defaultdict(list)     # ETB CURIE -> [term key] (exact)
    usda_terms = collections.defaultdict(list)    # USDA CURIE -> [term key] (exact)
    for k in terms.order:
        for m in terms.items(k, "exact_mappings"):
            if m in food_etb:
                etb_terms[m].append(k)
            elif m.startswith("usda_"):
                usda_terms[m].append(k)

    rows, by_usda = [], collections.defaultdict(list)
    placed_etb = set()
    for k in terms.order:
        e_members = [m for m in terms.items(k, "exact_mappings") if m in food_etb]
        u_members = [m for m in terms.items(k, "exact_mappings") if m.startswith("usda_")]
        how = {m: "exact" for m in e_members + u_members}
        for e in e_members:
            for u in etb_usda.get(e, ()):
                if u not in usda_terms and u not in u_members:
                    u_members.append(u)
                    how[u] = f"via {e}"
        if not e_members and not u_members:
            continue
        for u in (u_members or [None]):
            r = Row()
            r.term, r.foodon = k, [terms.curie(k)]
            r.etb = list(e_members)
            r.usda = [u] if u else []
            r.how = {m: how[m] for m in r.members()}
            rows.append(r)
            if u:
                by_usda[u].append(r)
        placed_etb.update(e_members)

    # ETB food rows with no exact FoodOn term: join the USDA foods they map to.
    loose = []
    for e in sorted(food_etb - placed_etb, key=lambda c: (list(etb.TABLES).index(
            next(t for t in etb.TABLES if c.startswith(t.lower() + ":"))), c)):
        targets = etb_usda.get(e) or []
        if not targets:
            loose.append(e)
            continue
        for u in targets:
            if u not in by_usda:
                r = Row()
                r.usda, r.how = [u], {u: ""}
                rows.append(r)
                by_usda[u].append(r)
            for r in by_usda[u]:
                if e not in r.etb:
                    r.etb.append(e)
                    r.how[e] = f"via {u}"

    # USDA foods with nutrient data not yet in a row.
    for u in sorted(foods_with_data - set(by_usda), key=_usda_sort):
        r = Row()
        r.usda, r.how = [u], {u: ""}
        rows.append(r)
        by_usda[u].append(r)

    for e in loose:
        r = Row()
        r.etb, r.how = [e], {e: ""}
        rows.append(r)

    # Order: FoodOn rows in tree order (already), then the rest by USDA food, ETB.
    head = [r for r in rows if r.term]
    tail = [r for r in rows if not r.term]
    tail.sort(key=lambda r: (0, _usda_sort(r.usda[0])) if r.usda else (1, ("", 0)))
    return head + tail


def _usda_sort(c):
    pfx, n = c.split(":", 1)
    return (pfx, int(n) if n.isdigit() else 0, n)


def non_food_rows(non_food, etb_foodon):
    rows = []
    for e in non_food:
        r = Row()
        r.etb, r.how = [e], {e: ""}
        for _p, o in etb_foodon.get(e, ()):
            if o.startswith("FOODON:") and o not in r.foodon:
                r.foodon.append(o)
            elif o.startswith("CHEBI:") and o not in r.chebi:
                r.chebi.append(o)
        rows.append(r)
    return rows


# ---------------------------------------------------------------------------
# Filling cells
# ---------------------------------------------------------------------------

def fill(rows, cols, terms, opts):
    """{(row index, column index): (value, provenance)} for every filled cell."""
    extra = [_MATCH_WORDS[m] for m in opts["match"] if m != "exact"]
    cells = {}
    for ri, r in enumerate(rows):
        members = r.members()
        for ci, col in enumerate(cols):
            got = _from_items(col, [(m, r.how.get(m, "")) for m in members], opts)
            if not got and extra and r.term:
                linked = [(m, s.split("_")[0]) for s in extra
                          for m in terms.items(r.term, s)]
                got = _from_items(col, linked, opts)
            if got:
                cells[(ri, ci)] = got
    if opts["inherit"]:
        _inherit(rows, cols, terms, cells, opts)
    return cells


def _from_items(col, items, opts):
    for table, vals in col.sources:
        hit = [(m, how, vals[m]) for m, how in items if m in vals]
        if hit:
            v = combine([h[2] for h in hit], opts["combine"])
            prov = " | ".join(f"{m} {how}".strip() for m, how, _v in hit)
            return v, prov
    return None


def _inherit(rows, cols, terms, cells, opts):
    by_term = collections.defaultdict(list)
    for ri, r in enumerate(rows):
        if r.term:
            by_term[r.term].append(ri)
    for ri, r in enumerate(rows):
        if not r.term:
            continue
        for ci in range(len(cols)):
            if (ri, ci) in cells:
                continue
            for a in terms.ancestors(r.term):
                vals = [cells[(x, ci)][0] for x in by_term.get(a, ()) if (x, ci) in cells
                        and not cells[(x, ci)][1].startswith("inherited")]
                if vals:
                    cells[(ri, ci)] = (combine(vals, opts["combine"]),
                                       f"inherited {terms.curie(a)}")
                    break


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

def _header(cols, opts, key_cols):
    group = ["row"] * len(key_cols)
    title = [c for c, _i in key_cols]
    ids = [i for _c, i in key_cols]
    units = [""] * len(key_cols)
    spans = []
    for col in cols:
        two = col.ranged and opts["ranges"] == "min_max"
        for suffix in (("min", "max") if two else ("",)):
            group.append(col.group)
            title.append(f"{col.title} {suffix}".strip())
            ids.append(f"{col.id}_{suffix}" if suffix else col.id)
            units.append(col.unit)
        spans.append(two)
    return [group, title, ids, units], spans


GLOSSARY_COLUMNS = ["column_id", "title", "definition", "unit", "group", "variable",
                    "ontology_term", "source_columns"]
_KEY_DEFINITIONS = {
    "FoodOn_id": "FoodOn term of the row (exact match); repeats on the rows of "
                 "several USDA foods on one term.",
    "ETB_id": "Engineering ToolBox rows on this row, as etb_<table>:<material> "
              "CURIEs joined with |.",
    "NDB_id": "USDA food of the row, as usda_ndb:<NDB number> (SR Legacy or "
              "Foundation Foods; usda_ndb:<NDB number>FF for a Foundation Foods "
              "number that SR Legacy uses for another food).",
    "label": "FoodOn label, else the USDA description, else the ETB material name.",
    "USDA_description": "USDA FoodData Central description of the row's food.",
    "parent": "FoodOn parent (is_a) of the row's FoodOn term.",
    "ChEBI_id": "ChEBI terms the curated ETB mapping file gives the row (any predicate).",
}


def glossary_rows(cols, opts, key_cols):
    """One row per table column: its id, title, definition, unit, the variable it
    belongs to, an ontology term where one is known, and the source table
    columns it is read from (in precedence order)."""
    out = []
    for name, cid in key_cols:
        d = _KEY_DEFINITIONS.get(name, "")
        if name == "FoodOn_id" and key_cols is NON_FOOD_KEY_COLUMNS:
            d = "FoodOn terms the curated ETB mapping file gives the row (any predicate)."
        out.append({"column_id": name, "title": name, "definition": d,
                    "group": "row", "ontology_term": cid})
    for col in cols:
        two = col.ranged and opts["ranges"] == "min_max"
        bounds = (("min", 0), ("max", 1)) if two else (("", None),)
        for bound, i in bounds:
            word = {"min": "Lowest", "max": "Highest"}.get(bound)
            definition = col.definition
            if word:
                definition = (f"{word} value of {col.title} the sources give "
                              f"(min and max are the same for one value). {definition}")
            elif col.ranged:
                definition = (f"Midpoint of the sources' range of {col.title} "
                              f"(household density: its median). {definition}")
            srcs = []
            for t, _v in col.sources:
                c = col.codes.get(t)
                if c:
                    name = c[i] if i is not None else (c[0] if c[0] == c[1]
                                                       else f"{c[0]}, {c[1]}")
                    srcs.append(f"{table_prefix(t)}: {name}")
            out.append({"column_id": f"{col.id}_{bound}" if bound else col.id,
                        "title": f"{col.title} {bound}".strip(),
                        "definition": definition.strip(), "unit": col.unit,
                        "group": col.group, "variable": col.id,
                        "ontology_term": col.meaning, "source_columns": "; ".join(srcs)})
    return out


def write_tables(key, rows, cols, cells, opts, set_name):
    key_cols = FOOD_KEY_COLUMNS if set_name == "food" else NON_FOOD_KEY_COLUMNS
    header, spans = _header(cols, opts, key_cols)
    out_rows, prov_rows = [], []
    for ri, r in enumerate(rows):
        if set_name == "food":
            keys = ["|".join(r.foodon), "|".join(r.etb), "|".join(r.usda),
                    r.label, r.usda_label, r.parent]
        else:
            keys = ["|".join(r.etb), r.label, "|".join(r.foodon), "|".join(r.chebi)]
        line, pline = list(keys), list(keys)
        for ci, two in enumerate(spans):
            got = cells.get((ri, ci))
            if two:
                line += [fmt(got[0][0]), fmt(got[0][1])] if got else ["", ""]
                pline += [got[1], got[1]] if got else ["", ""]
            else:
                v = got[0][2] if got and opts["ranges"] == "midpoint" else (got[0][0] if got else None)
                line.append(fmt(v))
                pline.append(got[1] if got else "")
        out_rows.append(line)
        prov_rows.append(pline)

    def tsv(body):
        buf = io.StringIO()
        w = csv.writer(buf, delimiter="\t", lineterminator="\n")
        w.writerows(header + body)
        return buf.getvalue()

    members = {f"{key}.tsv": tsv(out_rows)}
    gbuf = io.StringIO()
    gw = csv.DictWriter(gbuf, fieldnames=GLOSSARY_COLUMNS, delimiter="\t",
                        lineterminator="\n", extrasaction="ignore")
    gw.writeheader()
    gw.writerows(glossary_rows(cols, opts, key_cols))
    members[f"{key}_Glossary.tsv"] = gbuf.getvalue()
    if opts["provenance"]:
        members[f"{key}_Provenance.tsv"] = tsv(prov_rows)
    return members


def _options(source):
    match = [str(m) for m in (source.get("match") or ["exact"])]
    bad = [m for m in match if m not in _MATCH_WORDS]
    if bad:
        _warn(f"match: {', '.join(bad)} not one of {', '.join(_MATCH_WORDS)}; ignored")
        match = [m for m in match if m in _MATCH_WORDS] or ["exact"]
    opts = {"match": match,
            "combine": str(source.get("combine") or "median"),
            "ranges": str(source.get("ranges") or "min_max"),
            "inherit": bool(source.get("inherit", False)),
            "provenance": bool(source.get("provenance", True))}
    if opts["combine"] not in _COMBINE:
        _warn(f"combine: {opts['combine']} not one of {', '.join(_COMBINE)}; median used")
        opts["combine"] = "median"
    if opts["ranges"] not in _RANGES:
        _warn(f"ranges: {opts['ranges']} not one of {', '.join(_RANGES)}; min_max used")
        opts["ranges"] = "min_max"
    return opts


# ---------------------------------------------------------------------------
# Entry points
# ---------------------------------------------------------------------------

def tables_zip_path(fkey):
    return os.path.join("sources", f"{fkey}_Tables.zip")


class _Shared:
    """What every reference table of one FOODON_REF source reads, loaded once."""

    def __init__(self, fkey, fsource, config_file):
        ukey, usrc = fr._usda_source(fsource, config_file)
        if ukey:
            self.foods, other, self.mc_foods = fr._usda_foods(ukey, usrc)
            usda_zip = os.path.join("sources", f"{ukey}.zip")
        else:
            _warn(f"{fkey}: names no USDA_FDC source in uses:; USDA left out of its "
                  f"reference tables")
            self.foods, other, self.mc_foods, usda_zip = {}, {}, {}, ""
        self.terms = FoodOnTerms(os.path.join("sources", f"{fkey}.yaml"))
        self.tables = Tables(usda_zip)
        self.etb_foodon = etb.foodon_mappings(fr.mapping_file(fkey, fsource))
        self.etb_usda = etb_usda_links(fsource, self.foods, self.mc_foods)
        self.etb_labels = {c: m for rows in self.tables.etb_rows.values()
                           for c, m, _r in rows}
        self.usda_labels = self.tables.usda_labels()
        for group in (self.foods, other, self.mc_foods):
            for nkey, food in group.items():
                self.usda_labels.setdefault(fr._usda_curie(nkey, food), food.get("title", ""))


def build_table(name, tcfg, shared):
    """One reference table: (members {file name: text}, set name, rows, cols, cells,
    dropped), or None when it has no columns."""
    rows_cfg = tcfg.get("rows") or {}
    set_name = str(rows_cfg.get("set") or "food")
    if set_name not in ("food", "non_food"):
        _warn(f"{name}: rows.set '{set_name}' is not food or non_food; food used")
        set_name = "food"
    opts = _options(tcfg)
    terms, tables = shared.terms, shared.tables
    food_etb, non_food_etb = classify_etb(tables, shared.etb_foodon, shared.etb_usda, tcfg)

    if set_name == "food":
        rows = food_rows(terms, tables, food_etb, shared.etb_usda,
                         tables.usda_foods_with_data())
        reach = rows_cfg.get("reachable_from") or {}
        if reach.get("source_nodes"):
            branch = terms.branch([str(n) for n in reach["source_nodes"]],
                                  reach.get("include_self", True))
            rows = [r for r in rows if r.term in branch]
            have = {r.term for r in rows}
            if opts["inherit"]:
                for k in terms.order:
                    if k in branch and k not in have:
                        r = Row()
                        r.term, r.foodon = k, [terms.curie(k)]
                        rows.append(r)
                pos = {k: i for i, k in enumerate(terms.order)}
                rows.sort(key=lambda r: pos.get(r.term, len(pos)))
        for r in rows:
            if r.term:
                pv = terms.pvs.get(r.term) or {}
                r.label = pv.get("title") or ""
                r.parent = terms.curie(pv["is_a"]) if pv.get("is_a") else ""
            if r.usda:
                r.usda_label = shared.usda_labels.get(r.usda[0], "")
            if not r.label:
                r.label = r.usda_label or (shared.etb_labels.get(r.etb[0], "")
                                           if r.etb else "")
        default_cols = DEFAULT_FOOD_COLUMNS
    else:
        rows = non_food_rows(non_food_etb, shared.etb_foodon)
        for r in rows:
            r.label = shared.etb_labels.get(r.etb[0], "")
        default_cols = DEFAULT_NON_FOOD_COLUMNS

    cols = build_columns(tcfg.get("columns") or default_cols, tables)
    if not cols:
        print(f"  Error: {name}: no columns with a source; table left out", file=sys.stderr)
        return None
    cells = fill(rows, cols, terms, opts)
    if not rows_cfg.get("keep_empty_rows", False):
        filled = {ri for ri, _ci in cells}
        kept = [(ri, r) for ri, r in enumerate(rows) if ri in filled]
        remap = {old: new for new, (old, _r) in enumerate(kept)}
        dropped = len(rows) - len(kept)
        rows = [r for _ri, r in kept]
        cells = {(remap[ri], ci): v for (ri, ci), v in cells.items()}
    else:
        dropped = 0
    members = write_tables(name, rows, cols, cells, opts, set_name)
    return members, set_name, rows, cols, cells, dropped


def build_reference_tables(fkey, fsource, config_file=MENU_CONFIG):
    """-c of a FOODON_REF source with a reference_table: block: build each table
    into sources/{fkey}_Tables.zip.  Called after the source's yaml is written."""
    block = fsource.get(BLOCK) or {}
    if not isinstance(block, dict) or not block:
        return False
    fyaml = os.path.join("sources", f"{fkey}.yaml")
    if not os.path.exists(fyaml):
        print(f"  Error: {fkey}: {fyaml} not found; reference tables not built",
              file=sys.stderr)
        return False
    print(f"  Building {len(block)} reference table{'s' if len(block) != 1 else ''}: "
          f"{', '.join(block)}")
    shared = _Shared(fkey, fsource, config_file)
    members = {}
    for name, tcfg in block.items():
        built = build_table(str(name), tcfg or {}, shared)
        if built:
            m, set_name, rows, cols, cells, dropped = built
            members.update(m)
            _report(str(name), set_name, rows, cols, cells, dropped)
    if not members:
        return False
    zip_path = tables_zip_path(fkey)
    os.makedirs("sources", exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for fname, text in members.items():
            z.writestr(fname, text)
    print(f"  Wrote {zip_path} ({len(members)} files)")
    return True


def _report(key, set_name, rows, cols, cells, dropped):
    n = len(rows)
    print(f"  {key} ({set_name}): {n:,} rows, {len(cols):,} variables"
          + (f"; {dropped:,} row{'s' if dropped != 1 else ''} with no value left out"
             if dropped else ""))
    if set_name == "food":
        fo = sum(1 for r in rows if r.foodon)
        e = sum(1 for r in rows if r.etb)
        u = sum(1 for r in rows if r.usda)
        print(f"    rows with a FoodOn id {fo:,}, an ETB id {e:,}, an NDB id {u:,}; "
              f"FoodOn + ETB + NDB {sum(1 for r in rows if r.foodon and r.etb and r.usda):,}")
    per_table = collections.Counter()
    for (_ri, _ci), (_v, prov) in cells.items():
        for part in prov.split(" | "):
            item = part.split(" ")[0]
            if item == "inherited":
                per_table["inherited"] += 1
                break
            per_table[item.split(":")[0]] += 1
    print("    values by source: " + ", ".join(f"{k} {v:,}" for k, v in
                                               sorted(per_table.items())))


def default_block():
    """The reference_table: block -a FOODON_TABLES adds."""
    table = {"match": ["exact"], "combine": "median", "ranges": "min_max",
             "inherit": False, "provenance": True}
    return {FOOD_KEY: {"rows": {"set": "food"}, **table},
            NON_FOOD_KEY: {"rows": {"set": "non_food"}, **table}}


def match_foodon_tables(url, config_file=MENU_CONFIG):
    """-a FOODON_TABLES: add the default reference_table: block (Food_Table and
    Non_Food_Table) to the FOODON_REF entry, then build the tables if that
    source has been built."""
    if str(url).strip().upper() != ADD_KEYWORD:
        return False
    config = _config(config_file)
    srcs = config.setdefault("sources", {})
    fkey = next((k for k, v in srcs.items()
                 if (v or {}).get("content_type") == fr.CONTENT_TYPE), None)
    if not fkey:
        print(f"  Error: {url}: no FOODON_REF source in {config_file}; add FoodOn's "
              f"foodon-edit.ofn with -a first", file=sys.stderr)
        return True
    block = srcs[fkey].get(BLOCK)
    if not isinstance(block, dict):
        block = {}
    added = [k for k in default_block() if k not in block]
    for k in added:
        block[k] = default_block()[k]
    if not added:
        print(f"  Skipping {url}: {fkey} already has {', '.join(default_block())} in "
              f"its {BLOCK}: block")
        return True
    srcs[fkey][BLOCK] = block
    write_config(config, config_file)
    print(f"  Added {', '.join(added)} to the {BLOCK}: block of '{fkey}' in {config_file}")
    if os.path.exists(os.path.join("sources", f"{fkey}.yaml")):
        build_reference_tables(fkey, srcs[fkey], config_file)
    else:
        print(f"  Run -c {fkey} to build them")
    return True
