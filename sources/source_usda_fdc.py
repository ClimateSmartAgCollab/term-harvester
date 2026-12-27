"""USDA FoodData Central (FDC) "USDA FDC Reference Terms" source for term_harvester.py.

Unlike the PDF-extraction sources (CODEX, NASIS, ...), this source works from
the tabular CSV release of USDA FoodData Central Foundation Foods:

  Download page:  https://fdc.nal.usda.gov/download-datasets
  Release zip:    https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_foundation_food_csv_YYYY-MM-DD.zip

The zip is stored unmodified as ``sources/{key}.zip``.  During ``-c`` the
relevant FDC tables are read straight out of it.  Each enumeration this source
can produce has its own builder function in ``_ENUM_BUILDERS``; a config entry
may restrict which ones are built with an ``enums:`` list.

Enumerations
------------
USDA_FDC_Nutrient  (enum_uri CHEBI:33284 "nutrient")
    Every row of the FDC ``nutrient`` table (``nutrient.csv``: id, name,
    unit_name, nutrient_nbr, rank) except FDC's own group-header rows, placed
    with ``is_a`` under a group, which sits under one of three branches:

      macronutrient         CHEBI:33937  amino acid, carbohydrate, lipid, protein
      micronutrient         CHEBI:27027  mineral, vitamin
      other food component  CHEBI:78295  carotenoid, composition measure,
                                         flavonoid, organic acid, other bioactive
                                         compound, other compound, other element

    Each nutrient's key is its FDC nutrient id (e.g. ``1222``) and its title
    the FDC nutrient name ("Alanine"); ``exact_mappings`` gives the SR nutrient
    number as a USDA_SR_Nutrient CURIE (USDA_SR_Nutrient:513), and
    ``unit.ucum_code`` the FDC unit as UCUM (see _FDC_UCUM).  Groups and their children are sorted alphabetically (case-insensitive,
    natural number order).  The FDC table has no macro/micro flag, so a
    nutrient is placed by ``classify_nutrient`` (see its docstring for the
    rule).  Rows marked "DO NOT USE" get ``status: obsolete``.  Config options:

      branches: [macronutrient, micronutrient]   # emit only these branches
      nutrient_classes:            # per-nutrient overrides, by FDC id or exact name
        lipid: [1253]              #   group key, e.g. Cholesterol under lipid
        omit: [1008]               #   drop a nutrient the rule would place

    A review table, ``sources/{key}_nutrient_classification.tsv``, lists every
    nutrient with its branch, group and the rule that placed it.

USDA_Single_Taxon_Food  (FoodOn mappings; not from the zip)
    Single-organism SR Legacy and Foundation Foods items from the Complete
    Mappings tab of the FoodOn / USDA mapping sheet (SINGLE_TAXON_SHEET),
    saved by -a / -f as ``sources/{key}_single_taxon.csv`` or read from the
    config's ``single_taxon_url``.  Key = ``ndb_id``, title = the curated
    ``object_label``, ``is_a`` = its USDA food category (the sheet's
    ``object_category``, matched to food_category.csv without regard to case;
    category values are keyed by FDC category code (0100) and map exactly to
    USDA_Food_Category), ``annotations.single_taxon`` = its level 1 to 7
    (levels 0 and "?" are left out).  The FoodOn
    ``subject:id`` goes in exact / broad / narrow / related mappings with the
    sheet's SKOS match type turned around for the USDA food; closeMatch and
    blank rows are re-judged by ``_judge_close``.  Foods that match a
    material in one of four Engineering ToolBox tables also carry it as a
    CURIE: ``ETB_BD`` bulk density (_ETB_MAPPINGS), ``ETB_SHC_Isobaric_Food`` specific heat,
    ``ETB_PH`` pH and ``ETB_WATER`` water content (_ETB_SHC_MAPPINGS and so
    on).  Review table: ``sources/{key}_single_taxon_mapping.tsv``.

USDA_Multi_Component_Food  (FoodOn mappings; not from the zip)
    Hand-listed multi-component foods (single taxon 0 in the same sheet) that
    a reference table names, such as the ETB table's mayonnaise: same keys,
    titles and category grouping, FoodOn terms from _MULTI_COMPONENT_FOODS
    where the sheet gives none, and ETB mappings.  Every single taxon 0 food
    that an ETB table names joins it.

FoodOn mappings turned around (FoodOn term -> USDA foods) are built by the
FOODON_Reference_Ingredient source (source_foodon_reference.py): its
FOODON_FDC_Map and FOODON_Reference_Food enums read the foods built here.

Reference_Enumeration  (hand-built)
    The physical variables reference values are given in: specific heat
    capacity at ambient room temperature, just below freezing and at boiling
    point, bulk density, pH, water content before and after drying, and the
    true nutrient retention factor, each with ``unit.ucum_code`` and an
    ontology term in ``meaning`` where one was found, and the ETB table
    columns that give its values.

Data tables  (written into sources/{key}.zip by -c, not enums)
    ``USDA_FF_Analytic_Nutrients.tsv`` and ``USDA_FF_Derived_Nutrients.tsv``
    (Foundation Foods), ``USDA_SR_Analytic_Nutrients.tsv`` and
    ``USDA_SR_Derived_Nutrients.tsv`` (SR Legacy): one row per NDB number
    (with fdc_id, description, food category), one column per nutrient
    holding its amount per 100 g (a Foundation Foods mean).  A value is in
    the Analytic table when its derivation's FDC source is analytical (codes
    1, 6, 12, 13; ``analytic_sources:``), else in the Derived table (also when
    FDC gives no derivation).  ``USDA_FF_Derivation.tsv`` and
    ``USDA_SR_Derivation.tsv``: the same rows and columns, each cell the
    USDA_FDC_Derivation code of that value (A analytical, AS summed, NC
    calculated ...).  Read from this zip and the config's
    ``nutrient_value_zips`` (the SR Legacy CSV download).  SR Legacy rows are
    only the USDA_Single_Taxon_Food foods with a FoodOn term unless
    ``sr_legacy_foods: all``.
    ``USDA_NRF.tsv`` (USDA Nutrient Retention Factors): one row per retention
    code of the USDA Table of Nutrient Retention Factors, Release 6 (retn06.txt,
    which -f downloads into the zip), with its FDC food category, one column
    per nutrient.  Food category columns hold the FDC food category code
    (0100), the USDA_Food_Category key.  The nutrient and derivation tables
    have four header rows: the column's group, its title, its ontology id,
    its UCUM unit; USDA_NRF has no group row and titles its columns
    "Calcium, Ca %, ID:1087".
    ``USDA_FF_Portions.tsv`` and ``USDA_SR_Portions.tsv``: FDC's household
    measures (food_portion.csv), one row per portion of a food: amount,
    measure unit, modifier, gram weight, and for a volume measure (cup,
    tablespoon, fl oz ...; for SR Legacy read from the modifier's first
    words) its UCUM code, its volume in mL and the household density (gram
    weight / volume, g/mL).  Three header rows (title, ontology id, unit).
    ``USDA_FF_Household_Density.tsv`` and ``USDA_SR_Household_Density.tsv``:
    one row per food with a household density: the median of its cup
    measures' densities, else of its other volume measures', with min, max,
    count, basis and the modifiers they were measured as.
    ``data_tables:`` picks some.
    The Engineering ToolBox tables are data tables of the Engineers_Toolbox
    source, in sources/ETB.zip.

USDA_SR_Nutrient  (enum_uri CHEBI:33284)
    One value per legacy SR (Standard Reference) nutrient number, the
    ``nutrient_nbr`` column of the same table: key = number (e.g. ``203``),
    title = FDC nutrient name, ``exact_mappings`` = the FDC nutrient id as a
    USDA_FDC_Nutrient CURIE (USDA_FDC_Nutrient:1003), ``unit`` = UCUM
    code, numeric order, flat.  FDC group-header rows
    and the newer FDC nutrients that have no SR number are skipped.

CDNO_Nutrient  (enum_uri CHEBI:33284; needs CDNO, see below)
    An ontology view of the same nutrients: one value per ChEBI chemical (or
    CDNO component class) that an FDC nutrient maps to through the
    Compositional Dietary Nutrition Ontology.  Key = ontology code
    (``CHEBI_15756``), title = its label, ``meaning`` = its CURIE, description
    = its definition, ``related_mappings`` = the CDNO "concentration of ..."
    term(s), ``exact_mappings`` = the FDC nutrient id(s) as USDA_FDC_Nutrient
    CURIEs; close matches go in broad_mappings / narrow_mappings
    (``close_match: close|exact|comments`` to change).  Branches and
    groups are those of USDA_FDC_Nutrient, keyed by their ChEBI codes.  FDC
    nutrients are linked by CDNO's own ``USDA_fdc_id`` xrefs, then a built-in
    fatty acid crosswalk, then an exact label match; ``cdno_map`` overrides
    any of these ({fdc id: CDNO term or omit}).  CDNO's cdno.owl is fetched
    from ``cdno_url`` (default: the master branch on GitHub) to
    ``sources/{key}_cdno.owl``; ``sources/{key}_cdno_mapping.tsv`` lists every
    FDC nutrient with its match.

USDA_FDC_Derivation
    FDC's nutrient value derivations (food_nutrient_derivation.csv: key =
    code, ``A``, ``NC``; title = description) under their sources
    (food_nutrient_source.csv: key = code, ``1`` Analytical or derived from
    analytical, ``4`` Calculated or imputed) by ``is_a``.  Read from this zip
    or nutrient_value_zips (the SR Legacy download has both tables).

USDA_Food_Category  (no enum_uri unless food_category_uri is set)
    One value per row of the FDC ``food_category`` table (id, code,
    description): key = the 4-digit code (``0100``), title = description
    ("Dairy and Egg Products"), code order, flat.  Skipped with a warning if the zip has no food_category.csv.

FDC nutrients have no published IRI, so USDA_FDC_Nutrient and USDA_SR_Nutrient values
set no ``meaning``.  Their FDC unit_name becomes a LinkML UnitOfMeasure
(``unit: {ucum_code: mg}``); units with an equivalence basis use a UCUM
annotation (MCG_RE -> ug{RE}).  ``ucum_codes: {FDC unit: code}`` overrides.

Public API used by term_harvester.py:
    fetch_usda_fdc_source(key, source, config_file)
    process_usda_fdc_source(key, source, config_file, locales=None)
    match_usda_fdc(url, config_file)
"""

import collections
import csv
import datetime
import io
import os
import re
import shutil
import sys
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

import yaml

from source_engineers_toolbox import (
    PREFIXES as ETB_PREFIXES,
    TABLES as ETB_TABLES,
    etb_id,
    write_zip_members,
)
from source_utils import (
    MENU_CONFIG,
    IndentedDumper,
    add_permissible_value,
    log_extraction,
    make_config_schema,
    make_source_entry,
    update_source_config,
    write_config,
)


CONTENT_TYPE = "USDA_FDC"
SOURCE_KEY = "USDA_FDC_Reference_Terms"

FDC_DOWNLOAD_PAGE = "https://fdc.nal.usda.gov/download-datasets"
_FDC_DATASET_BASE = "https://fdc.nal.usda.gov/fdc-datasets/"
_ZIP_NAME_RE = re.compile(
    r'FoodData_Central_foundation_food_csv_(?:%20)?(\d{4}-\d{2}-\d{2})\.zip', re.IGNORECASE)

_SOURCE_TITLE = "USDA FDC Reference Terms (FoodData Central Foundation Foods)"
_SOURCE_DESCRIPTION = (
    "Reference term vocabularies drawn from the tables of the USDA FoodData "
    "Central (FDC) Foundation Foods CSV release, published by the USDA Agricultural "
    "Research Service. Foundation Foods provides nutrient and food component values "
    "for commodity and minimally processed foods, with extensive analytical metadata."
)

_CHEBI_PREFIXES = {"CHEBI": "http://purl.obolibrary.org/obo/CHEBI_"}
# OBO ontologies whose CURIEs a meaning or mapping may use; process declares
# any of them that a built enum uses and no prefix list above gives.
_OBO_PREFIXES = {"CHEBI", "CDNO", "ENVO", "FOODON", "NCBITaxon", "NCIT", "OBI",
                 "PATO", "PO", "UBERON", "UO"}


def _curie_prefixes(enums):
    """Prefixes of the CURIEs in the enums' meanings and mappings."""
    out = set()
    for e in enums.values():
        for pv in ((e or {}).get("permissible_values") or {}).values():
            pv = pv or {}
            vals = [pv.get("meaning")] + [m for k in ("exact_mappings", "close_mappings",
                                                       "broad_mappings", "narrow_mappings",
                                                       "related_mappings")
                                          for m in pv.get(k) or []]
            for v in vals:
                if isinstance(v, str) and re.match(r"^[A-Za-z][\w.]*:\S", v) \
                        and not v.startswith(("http:", "https:")):
                    out.add(v.split(":", 1)[0])
    return out
# USDA publishes no IRIs for FDC nutrient ids or SR nutrient numbers, so the
# exact_mappings between USDA_FDC_Nutrient and USDA_SR_Nutrient (USDA_SR_Nutrient:513,
# USDA_FDC_Nutrient:1222) expand under these term-harvester namespaces by default.
# Override with prefix_dict: {USDA_FDC_Nutrient: ..., USDA_SR_Nutrient: ...}.
_FDC_PREFIXES = {
    "USDA_FDC_Nutrient":
        "https://github.com/ClimateSmartAgCollab/term-harvester/USDA_FDC_Nutrient/",
    "USDA_SR_Nutrient":
        "https://github.com/ClimateSmartAgCollab/term-harvester/USDA_SR_Nutrient/",
}

_HTTP_HEADERS = {
    "User-Agent": (
        "term-harvester/1.0 (https://github.com/ClimateSmartAgCollab/term-harvester) "
        "Python-urllib/3"
    ),
}


# ---------------------------------------------------------------------------
# Download
# ---------------------------------------------------------------------------

def _http_get(url, timeout=300):
    req = urllib.request.Request(url, headers=_HTTP_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _latest_zip_url(page_url=FDC_DOWNLOAD_PAGE):
    """Return the newest Foundation Foods CSV zip URL linked from the FDC download page."""
    html = _http_get(page_url, timeout=60).decode("utf-8", errors="replace")
    dates = sorted({m.group(1) for m in _ZIP_NAME_RE.finditer(html)})
    if not dates:
        return None
    return f"{_FDC_DATASET_BASE}FoodData_Central_foundation_food_csv_{dates[-1]}.zip"


def _release_date(url_or_path):
    m = _ZIP_NAME_RE.search(url_or_path or "")
    return m.group(1) if m else None


def _download_zip(url, zip_path):
    """Download *url* to *zip_path*; return True if the result is a readable zip."""
    print(f"  Downloading {url} ...")
    tmp_path = zip_path + ".part"
    try:
        data = _http_get(url)
    except Exception as e:
        print(f"  Error downloading {url}: {e}", file=sys.stderr)
        return False
    with open(tmp_path, "wb") as f:
        f.write(data)
    if not zipfile.is_zipfile(tmp_path):
        os.unlink(tmp_path)
        print(f"  Error: {url} did not return a zip file", file=sys.stderr)
        return False
    os.replace(tmp_path, zip_path)
    print(f"  Saved {zip_path} ({os.path.getsize(zip_path):,} bytes)")
    return True


def _zip_url(source):
    return (source.get("reachable_from") or {}).get("source_ontology") or ""


def fetch_usda_fdc_source(key, source, config_file=MENU_CONFIG):
    """Re-download the FDC zip named in the config entry to sources/{key}.zip.

    Set ``reachable_from.source_ontology`` to the download page URL instead of a
    zip URL to always pick up the newest Foundation Foods CSV release.
    """
    url = _zip_url(source)
    if not url.lower().endswith(".zip"):
        try:
            latest = _latest_zip_url(url or FDC_DOWNLOAD_PAGE)
        except Exception as e:
            print(f"  Error reading {url or FDC_DOWNLOAD_PAGE}: {e}", file=sys.stderr)
            return
        if not latest:
            print(f"  No Foundation Foods CSV zip link found on {url}", file=sys.stderr)
            return
        url = latest
    if _download_zip(url, f"sources/{key}.zip"):
        fields = {"download_date": datetime.date.today().isoformat()}
        release = _release_date(url)
        if release:
            fields["version"] = release
        update_source_config(key, fields, config_file)
    if "CDNO_Nutrient" in (source.get("enums") or _ENUM_BUILDERS):
        _fetch_cdno(key, source)
    wanted = _wanted_enums(source)
    if any(e in wanted for e in _SHEET_ENUMS):
        _fetch_single_taxon(key, source)
    if "USDA_NRF" in (source.get("data_tables") or _DATA_TABLES):
        _fetch_retention(key, source)


# ---------------------------------------------------------------------------
# Reading FDC tables from the zip
# ---------------------------------------------------------------------------

def _read_fdc_table(zip_path, table_names):
    """Return (member_name, rows) for the first zip member named like a table.

    *table_names* are base names without extension (e.g. ``("nutrient",
    "nutrients")``).  Matching ignores folders and case; ``.csv`` and ``.tsv``
    are both accepted and the delimiter is detected from the header line.
    """
    wanted = {n.lower() for n in table_names}
    with zipfile.ZipFile(zip_path) as zf:
        for member in zf.namelist():
            base = os.path.basename(member)
            stem, ext = os.path.splitext(base)
            if stem.lower() in wanted and ext.lower() in (".csv", ".tsv", ".txt"):
                text = zf.read(member).decode("utf-8-sig", errors="replace")
                header = text.split("\n", 1)[0]
                delimiter = "\t" if header.count("\t") > header.count(",") else ","
                rows = list(csv.DictReader(io.StringIO(text), delimiter=delimiter))
                return member, rows
    return None, []


# ---------------------------------------------------------------------------
# USDA_FDC_Nutrient
# ---------------------------------------------------------------------------

_MACRO = "macronutrient"
_MICRO = "micronutrient"
_OTHER = "other food component"

# Top-level branches: key -> (title, meaning).  Every ChEBI id below was checked
# against the ChEBI import of CDNO (release 2026-11-17).
_NUTRIENT_BRANCHES = {
    _MACRO: ("Macronutrient", "CHEBI:33937"),
    _MICRO: ("Micronutrient", "CHEBI:27027"),
    _OTHER: ("Other food component", "CHEBI:78295"),   # ChEBI "food component"
}

# Second-level groups: key -> (branch, meaning or None, FDC header row ids, description)
_NUTRIENT_GROUPS = {
    "carbohydrate":  (_MACRO, "CHEBI:16646", ("2039",),
                      "Carbohydrates: totals, sugars, starches, dietary fibre, sugar alcohols and other saccharides."),
    "lipid":         (_MACRO, "CHEBI:18059", ("2044",),
                      "Lipids: total fat, fatty acids, cholesterol, phytosterols and other lipid classes."),
    "protein":       (_MACRO, "CHEBI:36080", (),
                      "Protein totals."),
    "amino acid":    (_MACRO, "CHEBI:33709", ("2042",),
                      "Amino acids."),
    "mineral":       (_MICRO, "CHEBI:167164", ("2043",),
                      "Minerals with a nutritional role, including their added and intrinsic forms."),
    "vitamin":       (_MICRO, "CHEBI:33229", ("2046", "2041"),
                      "Vitamins and vitamers, folate and choline forms, and provitamin A carotenoids (alpha-, beta- and gamma-carotene, alpha- and beta-cryptoxanthin)."),
    "composition measure": (_OTHER, None, ("2045", "2027"),
                      "Proximate and other whole-food measures: water, solids, energy, nitrogen, ash, pH, specific gravity and antioxidant capacity."),
    "organic acid":  (_OTHER, "CHEBI:64709", (),
                      "Organic acids."),
    "flavonoid":     (_OTHER, "CHEBI:47916", (),
                      "Flavonoids: isoflavones, anthocyanidins, flavan-3-ols and proanthocyanidins, theaflavins, flavanones, flavones and flavonols."),
    "carotenoid":    (_OTHER, "CHEBI:23044", ("2040",),
                      "Carotenoids without vitamin A activity."),
    "other bioactive compound": (_OTHER, None, (),
                      "Other bioactive food constituents: phenolic acids and polyphenols, alkaloids, betaine, taurine, ergothioneine, glutathione and similar."),
    "other element": (_OTHER, None, (),
                      "Elements with no established nutritional role, many of them contaminants."),
    "other compound": (_OTHER, None, (),
                      "Other measured compounds: ethyl alcohol, nitrates, nitrites, nitrosamines."),
}

# FDC header rows (group labels in the nutrient table, not nutrients themselves).
_HEADER_IDS = {hid for g in _NUTRIENT_GROUPS.values() for hid in g[2]}

_AMINO_ACIDS = {
    "alanine", "arginine", "asparagine", "aspartic acid", "cysteine", "cystine",
    "glutamic acid", "glutamine", "glycine", "histidine", "hydroxyproline",
    "isoleucine", "leucine", "lysine", "methionine", "phenylalanine", "proline",
    "serine", "threonine", "tryptophan", "tyrosine", "valine",
}
_CARBOHYDRATES = {
    "sucrose", "glucose", "fructose", "lactose", "maltose", "galactose", "mannose",
    "arabinose", "xylose", "ribose", "triose", "tetrose", "raffinose", "stachyose",
    "verbascose", "inulin", "beta-glucan", "beta-glucans", "oligosaccharides",
    "sorbitol", "xylitol", "mannitol", "inositol", "starch", "resistant starch",
    "amylose", "amylopectin", "pectin", "pentosan", "pentoses", "hemicellulose",
    "cellulose", "lignin", "glycogen", "nonstarch polysaccharides", "reducing sugars",
    "total sugar alcohols", "other saccharides", "total sugars",
}
# Element symbols of minerals with an established nutritional role.
_NUTRITIONAL_MINERALS = {
    "Ca", "Fe", "Mg", "P", "K", "Na", "Zn", "Cu", "Mn", "Se", "I", "F",
    "Mo", "Cr", "Co", "B", "Ni", "S", "Cl",
}
_VITAMIN_PREFIXES = (
    "vitamin", "thiamin", "riboflavin", "niacin", "pantothenic acid", "biotin",
    "folate", "folic acid", "choline", "retinol", "carotene",
    "cryptoxanthin", "tocopherol", "tocotrienol", "total tocopherols",
    "total tocotrienols", "menaquinone", "phylloquinone", "ergocalciferol",
    "cholecalciferol", "25-hydroxy", "10-formyl folic", "5-formyltetrahydrofolic",
    "5-methyl tetrahydrofolate", "tetrahydrofolic",
)
_PROVITAMIN_A = re.compile(r'^(cis|trans)-beta-carotene$', re.I)
_NON_PROVITAMIN_CAROTENOIDS = (
    "lycopene", "cis-lycopene", "trans-lycopene", "lutein", "zeaxanthin",
    "lutein + zeaxanthin", "cis-lutein/zeaxanthin", "phytoene", "phytofluene",
)
_FLAVONOID_WORDS = (
    "isoflavones", "daidzein", "genistein", "glycitein", "daidzin", "genistin",
    "glycitin", "biochanin a", "formononetin", "coumestrol", "anthocyanidins",
    "cyanidin", "delphinidin", "malvidin", "pelargonidin", "peonidin", "petunidin",
    "proanthocyanidin", "procyanidins", "flavans", "catechin", "epicatechin",
    "epigallocatechin", "gallo catechin", "gallocatechin", "theaflavin",
    "thearubigins", "theogallin", "flavanones", "eriodictyol", "hesperetin",
    "isosakuranetin", "liquiritigenin", "naringenin", "flavones", "apigenin",
    "chrysoeriol", "diosmetin", "luteolin", "nobiletin", "sinensetin", "tangeretin",
    "flavonols", "isorhamnetin", "kaempferol", "limocitrin", "myricetin", "quercetin",
    "flavonoids",
)
_ORGANIC_ACIDS = {
    "organic acids", "acetic acid", "aconitic acid", "benzoic acid", "chelidonic acid",
    "chlorogenic acid", "cinnamic acid", "citric acid", "fumaric acid",
    "galacturonic acid", "gallic acid", "glycolic acid", "isocitric acid", "lactic acid",
    "malic acid", "oxaloacetic acid", "oxalic acid", "phytic acid", "pyruvic acid",
    "quinic acid", "salicylic acid", "succinic acid", "tartaric acid", "ursolic acid",
}
_OTHER_BIOACTIVES = {
    "p-hydroxy benzoic acid", "caffeic acid", "p-coumaric acid", "ellagic acid",
    "ferrulic acid", "gentisic acid", "tyrosol", "vanillic acid", "phenolic acids, total",
    "polyphenols, total", "caffeine", "theobromine", "theophylline", "piperine",
    "betaine", "taurine", "ergothioneine", "glutathione", "inositol phosphate",
}
_COMPOSITION_MEASURES = (
    "water", "solids", "energy", "nitrogen", "adjusted nitrogen", "ash", "ph",
    "specific gravity", "orac", "total phenolics", "proximate",
)
_OTHER_COMPOUNDS = ("alcohol, ethyl", "nitrates", "nitrites", "nitrosamine")
_FATTY_ACID_RE = re.compile(r'^(SFA|MUFA|PUFA|TFA)\b|^fatty acids\b', re.I)
_LIPID_WORDS = (
    "total lipid", "total fat", "cholesterol", "phytosterol", "sterol", "stanol",
    "stigmastadiene", "stigmastenol", "ergosta", "glycerides", "phospholipids",
    "glycolipids", "unsaponifiable", "wax esters",
)
_ELEMENT_RE = re.compile(r',\s*([A-Z][a-z]?)$')
_DEPRECATED_RE = re.compile(r'DO NOT USE', re.I)


def classify_nutrient(name, nid=""):
    """Return (group, rule) for an FDC nutrient row; group is None if unplaced.

    Groups sit under three branches (see _NUTRIENT_GROUPS).  The rule follows
    FDC's own nutrient groups where the table has them (Carbohydrates, Lipids,
    Amino acids, Minerals, Vitamins, Proximates) and adds groups for the rest:
      macronutrient  carbohydrate, lipid, protein, amino acid
      micronutrient  mineral (elements with a nutritional role, incl. added /
                     intrinsic / heme forms and salt), vitamin (vitamins,
                     vitamers, folate and choline forms, provitamin A carotenoids)
      other          composition measure, organic acid, flavonoid, carotenoid
                     (no vitamin A activity), other bioactive compound, other
                     element (no nutritional role), other compound
    """
    n = (name or "").strip()
    low = re.sub(r'\s+', ' ', n.lower())
    head = low.split(",")[0].strip()

    if low in _NON_PROVITAMIN_CAROTENOIDS:
        return "carotenoid", "carotenoid without vitamin A activity"
    if _PROVITAMIN_A.match(low) or low.startswith(_VITAMIN_PREFIXES):
        return "vitamin", "vitamin / vitamer"
    if low.startswith(("protein", "adjusted protein")):
        return "protein", "protein"
    if head in _AMINO_ACIDS or low.endswith(" aa)") or "containig aa" in low:
        return "amino acid", "amino acid"
    if _FATTY_ACID_RE.search(n) or low.startswith(_LIPID_WORDS) or any(w in low for w in ("sterol", "stanol", "stigmast", "ergosta")):
        return "lipid", "lipid / fatty acid / sterol"
    if (low.startswith(("carbohydrate", "sugars", "fiber", "starch"))
            or "dietary fiber" in low or "dietary fibre" in low
            or head in _CARBOHYDRATES or low in _CARBOHYDRATES):
        return "carbohydrate", "carbohydrate"
    if low in _ORGANIC_ACIDS:
        return "organic acid", "organic acid"
    if low.startswith("salt, nacl") or low.startswith("fluoride") or low.startswith("iron, "):
        return "mineral", "mineral"
    m = _ELEMENT_RE.search(n)
    if m:
        if m.group(1) in _NUTRITIONAL_MINERALS:
            return "mineral", "mineral"
        return "other element", "element with no nutritional role"
    if low.startswith(("calcium, ",)):
        return "mineral", "mineral"
    if any(w in low for w in _FLAVONOID_WORDS):
        return "flavonoid", "flavonoid"
    if low in _OTHER_BIOACTIVES:
        return "other bioactive compound", "bioactive compound"
    if low.startswith(_COMPOSITION_MEASURES):
        return "composition measure", "composition measure"
    if low.startswith(_OTHER_COMPOUNDS):
        return "other compound", "other compound"
    return None, "unclassified"


# FDC unit_name -> (UCUM code, descriptive name).  Units FDC qualifies with an
# equivalence basis use a UCUM annotation in braces, which UCUM treats as a
# label on the base unit (ug{RE} is computed as ug).  Override with the config
# option ``ucum_codes: {FDC unit: UCUM code}``.
_FDC_UCUM = {
    "G":       ("g", None),
    "MG":      ("mg", None),
    "UG":      ("ug", None),
    "KCAL":    ("kcal", None),
    "KJ":      ("kJ", None),
    "IU":      ("[IU]", "international unit"),
    "MCG_RE":  ("ug{RE}", "microgram retinol equivalent"),
    "MG_ATE":  ("mg{ATE}", "milligram alpha-tocopherol equivalent"),
    "MG_GAE":  ("mg{GAE}", "milligram gallic acid equivalent"),
    "UMOL_TE": ("umol{TE}", "micromole Trolox equivalent"),
    "PH":      ("[pH]", "pH"),
    "SP_GR":   ("1", "specific gravity (dimensionless)"),
}


def _ucum_unit(unit_name, overrides=None):
    """Return a LinkML UnitOfMeasure dict for an FDC unit_name, or None."""
    u = (unit_name or "").strip()
    if not u:
        return None
    custom = {str(k).upper(): v for k, v in (overrides or {}).items()}
    if u.upper() in custom:
        return {"ucum_code": str(custom[u.upper()])}
    code, name = _FDC_UCUM.get(u.upper(), (None, None))
    if not code:
        print(f"  Warning: no UCUM code for FDC unit '{u}'; add it under ucum_codes",
              file=sys.stderr)
        return {"descriptive_name": u}
    unit = {"ucum_code": code}
    if name:
        unit["descriptive_name"] = name
    return unit


def _natural_key(text):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r'(\d+)', text or "")]


def _override_lookup(overrides):
    """Map str(id) / lower-cased name -> group (or 'omit') from config nutrient_classes."""
    lookup = {}
    for group, items in (overrides or {}).items():
        for item in items or []:
            lookup[str(item).strip().lower()] = group
    return lookup


def _build_usda_nutrient(key, source, zip_path):
    """Return (enum_key, enum_dict, review_rows) for the USDA_FDC_Nutrient enum."""
    member, rows = _read_fdc_table(zip_path, ("nutrient", "nutrients"))
    if not rows:
        print(f"  Warning: no nutrient table (nutrient.csv) found in {zip_path}",
              file=sys.stderr)
        return None, None, []

    overrides = _override_lookup(source.get("nutrient_classes"))
    branches = source.get("branches") or [_MACRO, _MICRO, _OTHER]

    placed, review = [], []
    for row in rows:
        name = re.sub(r'\s+', ' ', (row.get("name") or "").strip())
        if not name:
            continue
        nid = str(row.get("id") or "").strip()
        if nid in _HEADER_IDS:
            group, rule = None, "FDC group header row"
        else:
            group, rule = classify_nutrient(name, nid)
        forced = overrides.get(nid) or overrides.get(name.lower())
        if forced:
            if forced != "omit" and forced not in _NUTRIENT_GROUPS:
                print(f"  Warning: nutrient_classes group '{forced}' is not one of "
                      f"{', '.join(_NUTRIENT_GROUPS)}", file=sys.stderr)
            else:
                group, rule = (None, "omitted by config") if forced == "omit" \
                    else (forced, "config override")
        branch = _NUTRIENT_GROUPS[group][0] if group else None
        if branch and branch not in branches:
            rule += f"; branch '{branch}' not in config branches"
            group = None
        obsolete = bool(_DEPRECATED_RE.search(name))
        review.append({
            "id": nid, "name": name, "unit_name": row.get("unit_name", ""),
            "nutrient_nbr": row.get("nutrient_nbr", ""), "rank": row.get("rank", ""),
            "branch": branch or "", "group": group or ("" if rule.startswith("FDC") else "unplaced"),
            "rule": rule + ("; FDC marks it DO NOT USE (status obsolete)" if obsolete else ""),
        })
        if group:
            placed.append((group, name, row, obsolete))

    # PV keys are FDC nutrient ids; the nutrient name is the title.
    branch_order = {b: i for i, b in enumerate(_NUTRIENT_BRANCHES)}
    group_order = {g: i for i, g in enumerate(sorted(_NUTRIENT_GROUPS))}   # A-Z within a branch
    children = [(str(row.get("id") or "").strip(), group, row, obsolete, nm)
                for group, nm, row, obsolete in placed]
    children.sort(key=lambda c: (branch_order[_NUTRIENT_GROUPS[c[1]][0]],
                                 group_order[c[1]], _natural_key(c[4]),
                                 (c[2].get("unit_name") or "")))

    pvs = {}
    for pv_key, group, row, obsolete, nm in children:
        branch, g_meaning, header_ids, g_desc = _NUTRIENT_GROUPS[group]
        if branch not in pvs:
            title, b_meaning = _NUTRIENT_BRANCHES[branch]
            add_permissible_value(pvs, branch, title=title, meaning=b_meaning)
        if group not in pvs:
            add_permissible_value(pvs, group, description=g_desc, is_a=branch,
                                  meaning=g_meaning)
        nbr = (row.get("nutrient_nbr") or "").strip()
        if nbr.endswith(".0"):
            nbr = nbr[:-2]
        entry = add_permissible_value(pvs, pv_key, title=nm, is_a=group,
                                      status="obsolete" if obsolete else None,
                                      exact_mappings=[f"USDA_SR_Nutrient:{nbr}"] if nbr else None)
        unit = _ucum_unit(row.get("unit_name"), source.get("ucum_codes"))
        if unit:
            entry["unit"] = unit

    counts = {}
    for _k, group, _r, _o, _n in children:
        counts[group] = counts.get(group, 0) + 1
    unplaced = [r for r in review if r["group"] == "unplaced"]
    for b in _NUTRIENT_BRANCHES:
        gs = [f"{g} {counts[g]}" for g in sorted(_NUTRIENT_GROUPS) if _NUTRIENT_GROUPS[g][0] == b and g in counts]
        if gs:
            print(f"  USDA_FDC_Nutrient {b}: " + ", ".join(gs))
    if unplaced:
        print("    Unplaced: " + "; ".join(r["name"] for r in unplaced))

    enum_key = "USDA_FDC_Nutrient"
    enum = {
        "name": enum_key,
        "title": "USDA FDC nutrient",
        "description": (
            "Nutrients and other food components reported by USDA FoodData Central "
            "(nutrient table of the Foundation Foods CSV release), keyed by FDC nutrient id "
            "and grouped under macronutrient, micronutrient and other food component, "
            "alphabetical by name within each group."
        ),
        "enum_uri": "CHEBI:33284",
        "see_also": _zip_url(source) or FDC_DOWNLOAD_PAGE,
        "permissible_values": pvs,
    }
    log_extraction(enum_key, doc_detail=os.path.basename(member), count=len(pvs))
    return enum_key, enum, review


def _build_usda_sr_nutrient(key, source, zip_path):
    """Return (enum_key, enum_dict, None) for the USDA_SR_Nutrient enum.

    One permissible value per legacy SR (Standard Reference) nutrient number,
    the ``nutrient_nbr`` column of the FDC nutrient table.  The key is the
    number, the title the FDC nutrient name; values are listed in numeric
    order.  FDC group-header rows and rows without a number are skipped.
    """
    member, rows = _read_fdc_table(zip_path, ("nutrient", "nutrients"))
    if not rows:
        print(f"  Warning: no nutrient table (nutrient.csv) found in {zip_path}",
              file=sys.stderr)
        return None, None, None

    by_nbr, skipped, headers = {}, 0, 0
    for row in rows:
        if str(row.get("id") or "").strip() in _HEADER_IDS:
            headers += 1      # FDC group labels (Proximates, Minerals, ...), not nutrients
            continue
        nbr = (row.get("nutrient_nbr") or "").strip()
        name = re.sub(r'\s+', ' ', (row.get("name") or "").strip())
        if nbr.endswith(".0"):
            nbr = nbr[:-2]
        if not nbr or not name:
            skipped += 1
            continue
        if nbr in by_nbr:
            print(f"  Warning: SR nutrient number {nbr} is used by FDC ids "
                  f"{by_nbr[nbr]['id']} and {row.get('id')}; keeping the first",
                  file=sys.stderr)
            continue
        by_nbr[nbr] = dict(row, name=name)

    pvs = {}
    for nbr in sorted(by_nbr, key=_natural_key):
        row = by_nbr[nbr]
        entry = add_permissible_value(
            pvs, nbr, title=row["name"],
            exact_mappings=[f"USDA_FDC_Nutrient:{(row.get('id') or '').strip()}"],
            status="obsolete" if _DEPRECATED_RE.search(row["name"]) else None)
        unit = _ucum_unit(row.get("unit_name"), source.get("ucum_codes"))
        if unit:
            entry["unit"] = unit

    print(f"  USDA_SR_Nutrient: {len(pvs)} SR nutrient numbers ({skipped} rows without a "
          f"number and {headers} FDC group header rows skipped)")
    enum_key = "USDA_SR_Nutrient"
    enum = {
        "name": enum_key,
        "title": "USDA SR nutrient number",
        "description": (
            "Legacy USDA Standard Reference (SR) nutrient numbers, as carried in the "
            "nutrient_nbr column of the USDA FoodData Central nutrient table (Foundation "
            "Foods CSV release). Each value is the SR number; its title is the FDC "
            "nutrient name."
        ),
        "enum_uri": "CHEBI:33284",
        "see_also": _zip_url(source) or FDC_DOWNLOAD_PAGE,
        "permissible_values": pvs,
    }
    log_extraction(enum_key, doc_detail=os.path.basename(member), count=len(pvs))
    return enum_key, enum, None


# ---------------------------------------------------------------------------
# USDA_Food_Category
# ---------------------------------------------------------------------------

def _build_usda_food_category(key, source, zip_path):
    """Return (enum_key, enum_dict, None) for the USDA_Food_Category enum.

    One permissible value per row of the FDC food category table
    (``food_category.csv``: id, code, description).  The key is the 4-digit
    FDC food category code (the legacy SR food group code, e.g. 0100), the
    title the category description.  A row with no code is keyed by its
    numeric id.  Values are listed in code order.
    """
    member, rows = _read_fdc_table(zip_path, ("food_category", "food_categories"))
    if not rows:
        print(f"  Warning: no food category table (food_category.csv) found in "
              f"{zip_path}; USDA_Food_Category skipped", file=sys.stderr)
        return None, None, None

    by_id, skipped = {}, 0
    for row in rows:
        cid = str(row.get("id") or "").strip()
        if cid.endswith(".0"):
            cid = cid[:-2]
        title = re.sub(r'\s+', ' ', (row.get("description") or "").strip())
        if not cid or not title:
            skipped += 1
            continue
        if cid in by_id:
            print(f"  Warning: food category id {cid} appears twice; keeping the first",
                  file=sys.stderr)
            continue
        by_id[cid] = (title, (row.get("code") or "").strip())

    pvs = {}
    for cid in sorted(by_id, key=lambda c: (by_id[c][1] or c).zfill(4)):
        title, code = by_id[cid]
        if not code:
            print(f"  Warning: food category id {cid} has no code; keyed by its id",
                  file=sys.stderr)
        add_permissible_value(pvs, code or cid, title=title)

    print(f"  USDA_Food_Category: {len(pvs)} food categories"
          + (f" ({skipped} rows without an id or description skipped)" if skipped else ""))
    enum_key = "USDA_Food_Category"
    enum = {
        "name": enum_key,
        "title": "USDA food category",
        "description": (
            "Food categories from the USDA FoodData Central food category table "
            "(Foundation Foods CSV release). Each value is the 4-digit FDC food "
            "category code (the SR Legacy food group code, e.g. 0100); its title is "
            "the category name."
        ),
        "see_also": _zip_url(source) or FDC_DOWNLOAD_PAGE,
        "permissible_values": pvs,
    }
    if source.get("food_category_uri"):
        enum["enum_uri"] = source["food_category_uri"]
    log_extraction(enum_key, doc_detail=os.path.basename(member), count=len(pvs))
    return enum_key, enum, None


# ---------------------------------------------------------------------------
# USDA_FDC_Derivation (how a nutrient value was obtained)
# ---------------------------------------------------------------------------

def _lookup_rows(zip_path, source, table):
    """Rows of FDC table *table* from this zip, else from nutrient_value_zips
    (the Foundation Foods CSV release has no derivation tables; SR Legacy has)."""
    for path in [zip_path] + list(source.get("nutrient_value_zips") or []):
        if os.path.exists(path):
            _member, rows = _read_fdc_table(path, (table,))
            if rows:
                return path, rows
    return None, []


def _derivation_info(zip_path, source):
    """{FDC derivation id: (code, source code)} ({"49": ("NC", "4")}), or {}."""
    _path, rows = _lookup_rows(zip_path, source, "food_nutrient_derivation")
    _spath, srows = _lookup_rows(zip_path, source, "food_nutrient_source")
    scodes = {str(r.get("id") or "").strip(): (r.get("code") or "").strip() for r in srows}
    return {str(r.get("id") or "").strip(): ((r.get("code") or "").strip(),
                                             scodes.get(str(r.get("source_id") or "").strip(), ""))
            for r in rows if (r.get("code") or "").strip()}


def _build_usda_derivation(key, source, zip_path):
    """Return (enum_key, enum_dict, None) for the USDA_FDC_Derivation enum.

    FDC's ways of obtaining a nutrient value, from food_nutrient_derivation.csv
    (id, code, description, source_id) under the source they belong to, from
    food_nutrient_source.csv (id, code, description): source "1" is
    "Analytical or derived from analytical", "2" "Calculated or imputed" and
    so on.  A source's key is its code, a derivation's key its code ("A",
    "AS", "NC"), with is_a its source.  The derivation tables
    (USDA_FF_Derivation, USDA_SR_Derivation) give these codes, and a code's
    source decides whether its value is in an Analytic or a Derived table.
    """
    dpath, drows = _lookup_rows(zip_path, source, "food_nutrient_derivation")
    if not drows:
        print(f"  Warning: no food_nutrient_derivation.csv in {zip_path} or "
              f"nutrient_value_zips; USDA_FDC_Derivation skipped", file=sys.stderr)
        return None, None, None
    _spath, srows = _lookup_rows(zip_path, source, "food_nutrient_source")
    sources = {str(r.get("id") or "").strip(): ((r.get("code") or "").strip(),
                                                (r.get("description") or "").strip())
               for r in srows}
    by_source = {}
    for r in drows:
        code = (r.get("code") or "").strip()
        if code:
            sid = str(r.get("source_id") or "").strip()
            by_source.setdefault(sid, []).append(
                (code, re.sub(r"\s+", " ", (r.get("description") or "").strip())))
    pvs = {}
    for sid in sorted(by_source, key=lambda i: _natural_key(sources.get(i, (i,))[0])):
        scode, sdesc = sources.get(sid, ("", ""))
        if scode:
            add_permissible_value(pvs, scode, title=sdesc or scode)
        for code, desc in by_source[sid]:
            add_permissible_value(pvs, code, title=desc or code, is_a=scode or None)
    print(f"  USDA_FDC_Derivation: {len(drows)} derivations under {len(sources)} sources")
    enum_key = "USDA_FDC_Derivation"
    enum = {
        "name": enum_key,
        "title": "USDA FDC nutrient value derivation",
        "description": (
            "How a USDA FoodData Central nutrient value was obtained: FDC's "
            "derivation codes (food_nutrient_derivation, e.g. A Analytical, AS "
            "Summed, NC Calculated), each under its source (food_nutrient_source: "
            "1 Analytical or derived from analytical, 4 Calculated or imputed, and "
            "others). The cells of the USDA_FF_Derivation and USDA_SR_Derivation "
            "data tables are these codes; a value whose code's source is analytical "
            "is in an Analytic_Nutrients table, any other in a Derived_Nutrients table."
        ),
        "see_also": FDC_DOWNLOAD_PAGE,
        "permissible_values": pvs,
    }
    log_extraction(enum_key, doc_detail=os.path.basename(dpath), count=len(pvs))
    return enum_key, enum, None


# ---------------------------------------------------------------------------
# CDNO_Nutrient (CDNO / ChEBI view)
# ---------------------------------------------------------------------------

CDNO_OWL_URL = ("https://github.com/CompositionalDietaryNutritionOntology/cdno/"
                "raw/refs/heads/master/cdno.owl")
_CDNO_PREFIXES = {"CDNO": "http://purl.obolibrary.org/obo/CDNO_"}
_OBO_BASE = "http://purl.obolibrary.org/obo/"
_RDF = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}"
_OWL = "{http://www.w3.org/2002/07/owl#}"
_RDFS = "{http://www.w3.org/2000/01/rdf-schema#}"
_OIO = "{http://www.geneontology.org/formats/oboInOwl#}"

# FDC fatty acid rows -> CDNO concentration term.  CDNO carries no USDA xrefs for
# individual fatty acids, so this table was made by hand from the FDC lipid
# notation and the CDNO/ChEBI definitions (CDNO release 2026-11-17).
# "exact": same compound; "close": FDC row is broader or narrower (e.g. "18:1 c"
# counts all cis isomers, ChEBI's generic docosapentaenoic acid any isomer).
_FDC_CDNO_CROSSWALK = {
    "1261": ("CDNO:0200071", "exact"),   # SFA 8:0   octanoic acid
    "1263": ("CDNO:0200074", "exact"),   # SFA 12:0  dodecanoic acid
    "1264": ("CDNO:0200075", "exact"),   # SFA 14:0  tetradecanoic acid
    "1299": ("CDNO:0200072", "exact"),   # SFA 15:0  pentadecanoic acid
    "1265": ("CDNO:0200076", "exact"),   # SFA 16:0  hexadecanoic acid
    "1300": ("CDNO:0200077", "exact"),   # SFA 17:0  heptadecanoic acid
    "1266": ("CDNO:0200078", "exact"),   # SFA 18:0  octadecanoic acid
    "1267": ("CDNO:0200079", "exact"),   # SFA 20:0  icosanoic acid
    "1273": ("CDNO:0200080", "exact"),   # SFA 22:0  docosanoic acid
    "1301": ("CDNO:0200073", "exact"),   # SFA 24:0  tetracosanoic acid
    "2009": ("CDNO:0200083", "close"),   # MUFA 14:1 c        myristoleic acid (9Z)
    "1314": ("CDNO:0200084", "close"),   # MUFA 16:1 c        palmitoleic acid (9Z)
    "1315": ("CDNO:0200085", "close"),   # MUFA 18:1 c        oleic acid (9Z)
    "1413": ("CDNO:0200088", "close"),   # MUFA 18:1-11 c     vaccenic acid (cis or trans)
    "1412": ("CDNO:0200088", "close"),   # MUFA 18:1-11 t     vaccenic acid (cis or trans)
    "2012": ("CDNO:0200089", "close"),   # MUFA 20:1 c        (11Z)-icos-11-enoic acid
    "2014": ("CDNO:0200090", "exact"),   # MUFA 22:1 n-9      erucic acid
    "1312": ("CDNO:0200091", "close"),   # MUFA 24:1 c        (15Z)-tetracosenoic acid
    "1303": ("CDNO:0200086", "close"),   # TFA 16:1 t         palmitelaidic acid (9E)
    "1304": ("CDNO:0200087", "close"),   # TFA 18:1 t         elaidic acid (9E)
    "1316": ("CDNO:0200104", "exact"),   # PUFA 18:2 n-6 c,c  linoleic acid
    "1270": ("CDNO:0200102", "close"),   # PUFA 18:3          linolenic acid (alpha or gamma)
    "1404": ("CDNO:0200097", "exact"),   # PUFA 18:3 n-3 c,c,c (ALA)  alpha-linolenic acid
    "1321": ("CDNO:0200106", "exact"),   # PUFA 18:3 n-6 c,c,c  gamma-linolenic acid
    "1276": ("CDNO:0200093", "close"),   # PUFA 18:4          stearidonic acid (all-cis 6,9,12,15)
    "1313": ("CDNO:0200107", "close"),   # PUFA 20:2 n-6 c,c  icosadienoic acid
    "1405": ("CDNO:0200094", "exact"),   # PUFA 20:3 n-3      all-cis-icosa-11,14,17-trienoic acid
    "1406": ("CDNO:0200105", "exact"),   # PUFA 20:3 n-6      all-cis-icosa-8,11,14-trienoic acid
    "1271": ("CDNO:0200095", "exact"),   # PUFA 20:4          eicosatetraenoic acid
    "1408": ("CDNO:0200108", "exact"),   # PUFA 20:4 n-6      arachidonic acid
    "1278": ("CDNO:0200098", "close"),   # PUFA 20:5 n-3 (EPA)  icosapentaenoic acid
    "1334": ("CDNO:0200109", "exact"),   # PUFA 22:2          docosadienoic acid
    "1411": ("CDNO:0200110", "close"),   # PUFA 22:4          7,10,13,16-docosatetraenoic acid
    "1280": ("CDNO:0200099", "close"),   # PUFA 22:5 n-3 (DPA)  docosapentaenoic acid
    "1272": ("CDNO:0200100", "close"),   # PUFA 22:6 n-3 (DHA)  docosahexaenoic acid
}

# FDC rows that CDNO xrefs to several concentration terms, where the default pick
# (lowest CDNO id with a ChEBI chemical) is not the best fit.
_CDNO_PREFERRED = {
    "1167": "CDNO:0200528",   # Niacin -> vitamin B3 (not nicotinic acid)
    "1183": "CDNO:0200542",   # Vitamin K (Menaquinone-4) -> menaquinone (not vitamin K)
}

# Repair rules for errors in CDNO's own USDA_fdc_id xrefs.  Each rule blocks one
# xref (FDC nutrient id on one CDNO concentration term) as soon as cdno.owl is
# parsed, before any matching, so the link never reaches the source YAML.  The
# FDC nutrient then falls through to the next kind of evidence (crosswalk,
# label match) or is left unmatched.  A config entry's ``cdno_xref_repairs``
# list adds rules of the same shape.  A rule whose xref is no longer in
# cdno.owl (fixed upstream) is reported so it can be retired.
_CDNO_XREF_REPAIRS = [
    {"fdc_id": "1048", "cdno": "CDNO:0200438", "action": "block",
     "reason": "Ursolic acid is not tartaric acid; CDNO:0200438 is "
               "'concentration of tartaric acid in material entity'"},
    {"fdc_id": "1216", "cdno": "CDNO:0200051", "action": "block",
     "reason": "Cystine is the disulfide dimer of cysteine, not cysteine; "
               "CDNO:0200051 is 'concentration of cysteine in material entity'"},
]

_TAG_RE = re.compile(r'<[^>]+>')


def _obo_curie(iri):
    if iri and iri.startswith(_OBO_BASE):
        local = iri[len(_OBO_BASE):]
        if re.match(r'^[A-Za-z]+_\w+$', local):
            prefix, num = local.split("_", 1)
            return f"{prefix}:{num}"
    return iri


def _cdno_path(key):
    return f"sources/{key}_cdno.owl"


def _cdno_url(source):
    return source.get("cdno_url") or CDNO_OWL_URL


def _fetch_cdno(key, source):
    """Download (or copy, for a local path) CDNO's cdno.owl to sources/{key}_cdno.owl."""
    url, path = _cdno_url(source), _cdno_path(key)
    os.makedirs("sources", exist_ok=True)
    if os.path.exists(url):
        shutil.copyfile(url, path)
        print(f"  Copied {url} to {path}")
        return True
    print(f"  Downloading {url} ...")
    try:
        data = _http_get(url)
    except Exception as e:
        print(f"  Error downloading {url}: {e}", file=sys.stderr)
        return False
    if b"<rdf:RDF" not in data[:5000]:
        print(f"  Error: {url} did not return an RDF/XML ontology", file=sys.stderr)
        return False
    with open(path + ".part", "wb") as f:
        f.write(data)
    os.replace(path + ".part", path)
    print(f"  Saved {path} ({os.path.getsize(path):,} bytes)")
    return True


def _read_cdno(path):
    """Parse cdno.owl (RDF/XML) with the standard library.

    Returns (terms, version_iri).  terms maps CURIE -> dict with label,
    definition, xrefs, deprecated and, for CDNO concentration terms, the
    chemical (ChEBI or CDNO component class) named in their equivalentClass.
    """
    root = ET.parse(path).getroot()
    version = ""
    onto = root.find(f"{_OWL}Ontology")
    if onto is not None:
        v = onto.find(f"{_OWL}versionIRI")
        if v is not None:
            version = v.get(f"{_RDF}resource", "")
    terms = {}
    for cls in root.findall(f"{_OWL}Class"):
        curie = _obo_curie(cls.get(f"{_RDF}about"))
        if not curie:
            continue
        t = {"label": None, "definition": None, "xrefs": [], "deprecated": False, "chemical": None}
        for el in cls:
            if el.tag == f"{_RDFS}label" and t["label"] is None:
                t["label"] = (el.text or "").strip()
            elif el.tag == f"{{{_OBO_BASE}}}IAO_0000115" and not t["definition"]:
                t["definition"] = (el.text or "").strip()
            elif el.tag == f"{_OIO}hasDbXref":
                t["xrefs"].append((el.text or "").strip())
            elif el.tag == f"{_OWL}deprecated":
                t["deprecated"] = (el.text or "").strip().lower() == "true"
            elif el.tag == f"{_OWL}equivalentClass":
                for d in el.iter(f"{_RDF}Description"):
                    c = _obo_curie(d.get(f"{_RDF}about"))
                    if c and not c.startswith(("PATO:", "BFO:", "RO:")):
                        t["chemical"] = c
                        break
        terms[curie] = t
    return terms, version


def _repair_cdno_xrefs(terms, extra_rules=None):
    """Apply _CDNO_XREF_REPAIRS (plus a config's ``cdno_xref_repairs``) to the
    parsed CDNO terms in place.  Returns {fdc id: [blocked CDNO terms]}."""
    blocked = {}
    for rule in list(_CDNO_XREF_REPAIRS) + list(extra_rules or []):
        fdc_id, cdno = str(rule.get("fdc_id", "")).strip(), str(rule.get("cdno", "")).strip()
        action = rule.get("action", "block")
        if action != "block" or not fdc_id or not cdno:
            print(f"  Warning: skipping CDNO xref repair rule {rule} "
                  f"(needs fdc_id, cdno and action: block)", file=sys.stderr)
            continue
        xref = f"USDA_fdc_id:{fdc_id}"
        t = terms.get(cdno)
        if not t or xref not in t["xrefs"]:
            print(f"  Note: CDNO xref repair {cdno} -> {xref} no longer applies "
                  f"(not in this cdno.owl); the rule can be retired")
            continue
        t["xrefs"] = [x for x in t["xrefs"] if x != xref]
        blocked.setdefault(fdc_id, []).append(cdno)
        print(f"  Blocked CDNO xref {cdno} -> {xref}: {rule.get('reason', '')}")
    return blocked


def _clean_definition(text):
    text = _TAG_RE.sub("", text or "")
    return re.sub(r'\s+', ' ', text).strip()


def _group_code(group):
    """PV key for a USDA_FDC_Nutrient group/branch in the Nutrient enum: its ontology
    code where it has a meaning (CHEBI_33937), otherwise the group key itself."""
    meaning = (_NUTRIENT_BRANCHES.get(group) or (None, None))[1] if group in _NUTRIENT_BRANCHES \
        else _NUTRIENT_GROUPS[group][1]
    return meaning.replace(":", "_") if meaning else group


def _map_fdc_to_cdno(rows, terms, cdno_map=None):
    """Return {fdc id: (cdno term, match, other candidates)} for the FDC nutrient rows.

    Order of evidence: config ``cdno_map`` override; CDNO's own USDA_fdc_id xrefs
    (several candidates -> _CDNO_PREFERRED, else the lowest CDNO id whose
    chemical is ChEBI); the fatty acid crosswalk; and an exact match of the FDC
    name (or, as a close match, its part before the first comma) to the label of
    a chemical that has a CDNO concentration term.
    """
    conc = {c: t for c, t in terms.items() if c.startswith("CDNO:02") and t["chemical"]}
    by_fdc = {}
    for c, t in conc.items():
        for x in t["xrefs"]:
            if x.startswith("USDA_fdc_id:"):
                by_fdc.setdefault(x.split(":", 1)[1].strip(), []).append(c)
    by_label = {}
    for c in sorted(conc):
        chem = terms.get(conc[c]["chemical"]) or {}
        for lab in (chem.get("label"),):
            if lab:
                by_label.setdefault(lab.lower(), c)
    overrides = {str(k): str(v) for k, v in (cdno_map or {}).items()}

    result = {}
    for row in rows:
        nid = str(row.get("id") or "").strip()
        name = re.sub(r'\s+', ' ', (row.get("name") or "").strip())
        if nid in overrides:
            target = overrides[nid]
            result[nid] = (None if target == "omit" else target, "config", [])
            continue
        cands = sorted(set(by_fdc.get(nid, [])))
        if cands:
            if nid in _CDNO_PREFERRED and _CDNO_PREFERRED[nid] in cands:
                pick = _CDNO_PREFERRED[nid]
            else:
                chebi = [c for c in cands if (conc[c]["chemical"] or "").startswith("CHEBI:")]
                pick = (chebi or cands)[0]
            result[nid] = (pick, "CDNO xref", [c for c in cands if c != pick])
            continue
        if nid in _FDC_CDNO_CROSSWALK:
            term, how = _FDC_CDNO_CROSSWALK[nid]
            if term in conc:
                result[nid] = (term, f"fatty acid crosswalk ({how})", [])
                continue
        low = name.lower()
        head, _, rest = low.partition(",")
        if low in by_label:
            result[nid] = (by_label[low], "label (exact)", [])
        elif (rest and "other" not in rest and head.strip() in by_label
              and rest.strip() not in ("alpha", "beta", "gamma", "delta")):   # "Carotene, gamma" is an isomer
            result[nid] = (by_label[head.strip()], "label (close)", [])
    return result


# Where a close (not exact) FDC -> chemical match goes on a CDNO_Nutrient value.
# "broad": an FDC fatty acid isomer group (MUFA 18:1 c) broader than the chemical
# (oleic acid); "narrow": an FDC fraction (Vitamin C, added) narrower than it.
# A kind mapped to None stays in comments as "close match".
_CLOSE_MATCH_SLOTS = {
    "comments": {"broad": None, "narrow": None},
    "split": {"broad": "broad_mappings", "narrow": "narrow_mappings"},
    "close": {"broad": "close_mappings", "narrow": "close_mappings"},
    "exact": {"broad": "exact_mappings", "narrow": "exact_mappings"},
}
_CLOSE_MATCH_DEFAULT = "split"


def _build_cdno_nutrient(key, source, zip_path):
    """Return (enum_key, enum_dict, review_rows) for the CDNO/ChEBI CDNO_Nutrient enum.

    One permissible value per chemical (ChEBI, or a CDNO component class where
    CDNO has no ChEBI term) that some FDC nutrient maps to through CDNO.  Key is
    the ontology code (CHEBI_15756), title its label, meaning its CURIE; the
    CDNO "concentration of ..." term goes in related_mappings and the FDC
    nutrient(s) in exact_mappings as USDA_FDC_Nutrient CURIEs.  Close matches go
    where the config's ``close_match`` says (see _CLOSE_MATCH_SLOTS; default
    split into broad_mappings / narrow_mappings).  The tree
    reuses USDA_FDC_Nutrient's branches and groups.
    """
    owl_path = _cdno_path(key)
    if not os.path.exists(owl_path):
        print(f"  Warning: {owl_path} not found; run -f {key} to fetch CDNO "
              f"({_cdno_url(source)}). Skipping enum CDNO_Nutrient.", file=sys.stderr)
        return None, None, []
    member, rows = _read_fdc_table(zip_path, ("nutrient", "nutrients"))
    if not rows:
        return None, None, []
    terms, version = _read_cdno(owl_path)
    blocked = _repair_cdno_xrefs(terms, source.get("cdno_xref_repairs"))
    rows = [r for r in rows if str(r.get("id") or "").strip() not in _HEADER_IDS]
    mapping = _map_fdc_to_cdno(rows, terms, source.get("cdno_map"))

    overrides = _override_lookup(source.get("nutrient_classes"))
    branches = source.get("branches") or [_MACRO, _MICRO, _OTHER]
    close_mode = source.get("close_match") or _CLOSE_MATCH_DEFAULT
    if close_mode not in _CLOSE_MATCH_SLOTS:
        print(f"  Warning: close_match '{close_mode}' is not one of "
              f"{', '.join(_CLOSE_MATCH_SLOTS)}; using '{_CLOSE_MATCH_DEFAULT}'",
              file=sys.stderr)
        close_mode = _CLOSE_MATCH_DEFAULT
    close_slots = _CLOSE_MATCH_SLOTS[close_mode]

    chems, review = {}, []
    for row in rows:
        nid = str(row.get("id") or "").strip()
        name = re.sub(r'\s+', ' ', (row.get("name") or "").strip())
        group, _rule = classify_nutrient(name, nid)
        forced = overrides.get(nid) or overrides.get(name.lower())
        if forced in _NUTRIENT_GROUPS:
            group = forced
        elif forced == "omit":
            group = None
        term, how, others = mapping.get(nid, (None, "", []))
        chem = (terms.get(term) or {}).get("chemical") if term else None
        if group and _NUTRIENT_GROUPS[group][0] not in branches:
            group = None
        review.append({
            "fdc_id": nid, "name": name, "group": group or "",
            "match": how or "none", "cdno_term": term or "",
            "cdno_label": (terms.get(term) or {}).get("label") or "",
            "chemical": chem or "", "chemical_label": (terms.get(chem) or {}).get("label") or "",
            "other_cdno_candidates": "|".join(others),
            "blocked_cdno_xrefs": "|".join(blocked.get(nid, [])),
        })
        if not (chem and group):
            continue
        c = chems.setdefault(chem, {"group": group, "terms": [], "fdc": []})
        if term not in c["terms"]:
            c["terms"].append(term)
        if "close" not in how:
            kind = "exact"
        elif how.startswith("fatty acid crosswalk"):
            kind = "broad"    # FDC isomer group (MUFA 18:1 c) is broader than the chemical
        else:
            kind = "narrow"   # FDC fraction (Vitamin C, added) is narrower than the chemical
        c["fdc"].append((nid, name, kind))

    branch_order = {b: i for i, b in enumerate(_NUTRIENT_BRANCHES)}
    group_order = {g: i for i, g in enumerate(sorted(_NUTRIENT_GROUPS))}

    def _title(chem):
        return (terms.get(chem) or {}).get("label") or chem

    ordered = sorted(chems, key=lambda ch: (branch_order[_NUTRIENT_GROUPS[chems[ch]["group"]][0]],
                                            group_order[chems[ch]["group"]],
                                            _natural_key(_title(ch))))
    pvs = {}
    group_codes = {}
    for chem in ordered:
        info = chems[chem]
        group = info["group"]
        branch = _NUTRIENT_GROUPS[group][0]
        b_code = _group_code(branch)
        if b_code not in pvs:
            add_permissible_value(pvs, b_code, title=_NUTRIENT_BRANCHES[branch][0].lower(),
                                  meaning=_NUTRIENT_BRANCHES[branch][1])
        g_code = group_codes.get(group) or _group_code(group)
        group_codes[group] = g_code
        if g_code not in pvs:
            add_permissible_value(pvs, g_code, title=group, description=_NUTRIENT_GROUPS[group][3],
                                  is_a=b_code, meaning=_NUTRIENT_GROUPS[group][1])
        code = chem.replace(":", "_")
        if code not in pvs:
            t = terms.get(chem) or {}
            add_permissible_value(pvs, code, title=_title(chem),
                                  description=_clean_definition(t.get("definition")) or None,
                                  is_a=g_code, meaning=chem,
                                  status="obsolete" if t.get("deprecated") else None)
        entry = pvs[code]
        rel = entry.setdefault("related_mappings", [])
        rel.extend(x for x in info["terms"] if x not in rel)
        held = []
        for nid, name, kind in info["fdc"]:
            slot = "exact_mappings" if kind == "exact" else close_slots.get(kind)
            if slot:
                mapped = entry.setdefault(slot, [])
                curie = f"USDA_FDC_Nutrient:{nid}"
                if curie not in mapped:
                    mapped.append(curie)
            else:
                held.append(f"{nid} ({name}, close match)")
        if held:
            label = "nutrient" if len(held) == 1 else "nutrients"
            entry["comments"] = f"USDA FoodData Central {label} " + "; ".join(held) + "."

    n_rows = sum(1 for r in review if r["chemical"])
    by_how = {}
    for r in review:
        k = r["match"].split(" (")[0] if r["chemical"] else "none"
        by_how[k] = by_how.get(k, 0) + 1
    print(f"  CDNO_Nutrient: {n_rows} of {len(review)} FDC nutrients map to "
          f"{len(chems)} ChEBI/CDNO chemicals (" +
          ", ".join(f"{k} {v}" for k, v in sorted(by_how.items())) + ")")

    enum_key = "CDNO_Nutrient"
    enum = {
        "name": enum_key,
        "title": "CDNO nutrient",
        "description": (
            "Nutrients and food components as ChEBI chemicals (or CDNO component classes), "
            "for those USDA FoodData Central nutrients that the Compositional Dietary "
            "Nutrition Ontology (CDNO" + (f", release {m.group(1)}" if (m := re.search(r'releases/([^/]+)/', version)) else "") +
            ") maps to a chemical. Grouped as in USDA_FDC_Nutrient; "
            "each value lists its CDNO concentration term in related_mappings and its "
            "FDC nutrient(s) as USDA_FDC_Nutrient CURIEs in exact_mappings" + {
                "split": "; an FDC nutrient broader than the chemical goes in "
                         "broad_mappings, a narrower one in narrow_mappings.",
                "close": "; close matches go in close_mappings.",
                "exact": ", close matches included.",
                "comments": "; close matches are listed in comments.",
            }[close_mode]
        ),
        "enum_uri": "CHEBI:33284",
        "see_also": version or _cdno_url(source),
        "permissible_values": pvs,
    }
    log_extraction(enum_key, doc_detail=os.path.basename(owl_path), count=len(pvs))
    return enum_key, enum, review


def _write_cdno_review(key, review):
    path = f"sources/{key}_cdno_mapping.tsv"
    cols = ["fdc_id", "name", "group", "match", "cdno_term", "cdno_label",
            "chemical", "chemical_label", "other_cdno_candidates", "blocked_cdno_xrefs"]
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(sorted(review, key=lambda r: (r["match"] == "none", r["group"],
                                                  _natural_key(r["name"]))))
    print(f"  Wrote CDNO mapping review table {path}")


# ---------------------------------------------------------------------------
# USDA_Single_Taxon_Food (FoodOn mappings of single-taxon SR Legacy / Foundation foods)
# ---------------------------------------------------------------------------

# The "Complete Mappings" tab of the FoodOn / USDA SR Legacy mapping sheet,
# as CSV.  -f (and -a) save it to sources/{key}_single_taxon.csv; set
# single_taxon_url in the config entry to a local CSV/TSV export instead.
SINGLE_TAXON_SHEET = (
    "https://docs.google.com/spreadsheets/d/1K3kwFqRYzQxJHssfdq7vTPOlq3TphnnENieJrseU27U"
)
SINGLE_TAXON_URL = SINGLE_TAXON_SHEET + "/gviz/tq?tqx=out:csv&sheet=Complete%20Mappings"

_FOODON_PREFIXES = {
    "FOODON": "http://purl.obolibrary.org/obo/FOODON_",
    # USDA_Single_Taxon_Food's category values map to USDA_Food_Category values.
    "USDA_Food_Category":
        "https://github.com/ClimateSmartAgCollab/term-harvester/USDA_Food_Category/",
}

# Enums built from the FoodOn / USDA mapping sheet (fetched by -a / -f).
_SHEET_ENUMS = ("USDA_Single_Taxon_Food", "USDA_Multi_Component_Food")

def _wanted_enums(source):
    """The config entry's enums: list, else every enum."""
    return list(source.get("enums") or _ENUM_BUILDERS)


# ---------------------------------------------------------------------------
# Engineering ToolBox reference tables (ETB)
# ---------------------------------------------------------------------------
# Four Engineering ToolBox tables give physical values for foods: bulk density
# (kg/m3), specific heat above and below freezing (kJ/(kg K)), pH, and water
# content before and after drying (%).  The Engineers_Toolbox source
# (source_engineers_toolbox.py, config entries ETB, ETB_BD, ETB_SHC_Isobaric_Food, ETB_PH and
# ETB_WATER) downloads them into sources/ETB.zip as TSVs and builds an enum of
# each table's materials.  They have no ids of their own, so a CURIE's local
# id is the table's material name in lower case with runs of other characters
# turned into "_" ("Grain, Corn - shelled" is ETB_BD:grain_corn_shelled),
# under the table's key as prefix, because the same material name ("Apples")
# is a different row in each table.  This source maps USDA foods to them.
_ETB_TABLES = {k: {"page": t["page"], "what": t["what"]} for k, t in ETB_TABLES.items()}
_ETB_PREFIXES = dict(ETB_PREFIXES)
ETB_PAGE = _ETB_TABLES["ETB_BD"]["page"]

# Hand-checked matches of ETB bulk density materials to USDA foods: (ETB
# material, NDB number, mapping slot on the USDA food).  exact_mappings where the ETB
# material and the USDA food are the same food in the same state; any other
# slot reads from the USDA food's side (broad_mappings: the ETB material is
# broader).  Single taxon foods go in USDA_Single_Taxon_Food, multi-component
# foods (single taxon 0 in the sheet) in USDA_Multi_Component_Food.  A config
# entry's etb_mappings list (the same three fields, and a fourth, the table's
# prefix, for a table other than ETB_BD) adds to or replaces these by table,
# ETB material and NDB number.
# ETB materials with no matching USDA food: Beans (no generic USDA food),
# Brewers grain and Grain, distillery spent (not in SR Legacy), Coffee beans,
# Coffee ground and roasted (only brewed and instant coffee in SR Legacy),
# Corn syrup (USDA has dark and light), Grain, Corn - ear, Grain, Rice rough,
# Grain, Rice, hulled and Rice, clean (state unclear), Mustard seed (USDA has
# only ground), Oil, vegetable (a class, not one oil), Peanuts in shells,
# Rapeseed, Soybeans, cracked, Sugar, raw cane, Sugar, sucrose (crystal
# density of the chemical), Walnut shells, crushed, Wheat and Grain, Wheat
# (USDA has six wheat classes, no generic wheat).
_ETB_MAPPINGS = [
    ("Barley", "20004", "exact_mappings"),
    ("Grain, Barley", "20004", "exact_mappings"),
    ("Beets, whole", "11080", "exact_mappings"),
    ("Butter", "1001", "exact_mappings"),
    ("Cashew nuts", "12087", "exact_mappings"),
    ("Corn, shelled", "20014", "exact_mappings"),
    ("Grain, Corn - shelled", "20014", "exact_mappings"),
    ("Corn starch, loosely packed", "20027", "exact_mappings"),
    ("Corn starch, tightly packed", "20027", "exact_mappings"),
    ("Flour, wheat", "20081", "exact_mappings"),
    ("Grain, Flax", "12220", "exact_mappings"),
    ("Grain, Millet", "20031", "exact_mappings"),
    ("Oats", "20038", "exact_mappings"),
    ("Grain, Oats", "20038", "exact_mappings"),
    ("Rye", "20062", "exact_mappings"),
    ("Grain, Rye", "20062", "exact_mappings"),
    ("Honey", "19296", "exact_mappings"),
    ("Milk, whole dried", "1212", "exact_mappings"),
    ("Peanuts, shelled", "16087", "exact_mappings"),
    ("Peas, dried", "16085", "exact_mappings"),
    ("Salt, Sodium Chloride", "2047", "exact_mappings"),
    ("Soybeans, whole", "16108", "exact_mappings"),
    ("Sugar, granulated", "19335", "exact_mappings"),
    # Multi-component foods
    ("Mayonnaise", "4025", "exact_mappings"),
    ("Mayonnaise, light", "4641", "exact_mappings"),
    ("Coconut, shredded", "12179", "broad_mappings"),   # USDA's is sweetened
]

# The specific heat, pH and water content tables matched the same way.  Only
# exact_mappings say the ETB values hold for the USDA food; close_mappings
# name a near match (another variety, a cooked or canned form, a related
# animal) that should not lend its values.
# ETB_SHC_Isobaric_Food materials with no USDA food: cuts and carcasses that USDA splits
# by grade and trim (Beef cuts, Beef, hamburger, Lamb, carcass, Veal, carcass,
# flank and quarter), organs and fish named without a species (Brains,
# Kidneys, Gizzards, Crabs, Cod Roe, Fish, canned / fresh, Perch, Pickerel,
# Porgy, Reindeer, Salmon, Sand dab, Sardines, Terrapin, Trout, Whitefish),
# mixed foods with no single USDA match (Candy, Chocolate, Cream, Cheese,
# cottage, Ice cream, Figs, candied, Pickles, mixed and sour and dill, Pig's
# feet, pickled, Sausages but frankfurter, Tomato soup, concentrate, Tripe,
# pickled), juices USDA does not list fresh (Grape, Loganberry, Peach,
# Raspberry, Strawberry juice), and Coconut, Currants, Dates, Flour, Lettuce,
# Mushrooms, dried, Persimmons, Raspberries, black, Rice, 10% moisture,
# Starch (more than one USDA food each, or the state is unclear).
_ETB_SHC_MAPPINGS = [
    ("Apples", "9003", "exact_mappings"),
    ("Apricots, fresh", "9021", "exact_mappings"),
    ("Artichokes", "11007", "exact_mappings"),
    ("Asparagus", "11011", "exact_mappings"),
    ("Asparagus beans", "11199", "exact_mappings"),     # yardlong bean
    ("Avocados", "9037", "exact_mappings"),
    ("Bacon", "10123", "exact_mappings"),
    ("Bananas", "9040", "exact_mappings"),
    ("Bass", "15003", "broad_mappings"),
    ("Beef, corned", "13346", "exact_mappings"),
    ("Beets", "11080", "exact_mappings"),
    ("Blackberry", "9042", "exact_mappings"),
    ("Blueberries", "9050", "exact_mappings"),
    ("Broccoli", "11090", "exact_mappings"),
    ("Brussels sprouts", "11098", "exact_mappings"),
    ("Butter", "1001", "exact_mappings"),
    ("Butter-fish", "15007", "exact_mappings"),
    ("Cabbage", "11109", "exact_mappings"),
    ("Carp", "15008", "exact_mappings"),
    ("Carrots", "11124", "exact_mappings"),
    ("Cauliflower", "11135", "exact_mappings"),
    ("Celery", "11143", "exact_mappings"),
    ("Chard", "11147", "exact_mappings"),
    ("Cherries, sour", "9063", "exact_mappings"),
    ("Cherries, sweet", "9070", "exact_mappings"),
    ("Chicken, squab", "5160", "close_mappings"),      # squab is pigeon
    ("Chicken, broilers", "5006", "exact_mappings"),
    ("Chicken, fryers", "5006", "exact_mappings"),
    ("Chicken, hens", "5123", "close_mappings"),       # USDA: stewing chicken
    ("Chicken, capons", "5135", "exact_mappings"),
    ("Clams, meat only", "15157", "exact_mappings"),
    ("Codfish", "15015", "exact_mappings"),
    ("Cow-peas, fresh", "11191", "exact_mappings"),
    ("Cow-peas, dry", "16062", "exact_mappings"),
    ("Crab apples", "9077", "exact_mappings"),
    ("Cranberries", "9078", "exact_mappings"),
    ("Cucumber", "11205", "exact_mappings"),
    ("Dandelion greens", "11207", "exact_mappings"),
    ("Eels", "15025", "exact_mappings"),
    ("Eggs", "1123", "exact_mappings"),
    ("Eggplant", "11209", "exact_mappings"),
    ("Endive", "11213", "exact_mappings"),
    ("Figs, fresh", "9089", "exact_mappings"),
    ("Figs, dried", "9094", "exact_mappings"),
    ("Flounders", "15028", "exact_mappings"),
    ("Frogs, legs", "80200", "exact_mappings"),
    ("Garlic", "11215", "exact_mappings"),
    ("Goose", "5146", "exact_mappings"),
    ("Gooseberry", "9107", "exact_mappings"),
    ("Granadilla", "9231", "close_mappings"),          # USDA: purple passion-fruit
    ("Grapefruit", "9111", "exact_mappings"),
    ("Grapes", "9132", "close_mappings"),              # USDA: European type
    ("Guavas", "9139", "exact_mappings"),
    ("Guinea hen", "5151", "exact_mappings"),
    ("Haddock", "15033", "exact_mappings"),
    ("Halibut", "15036", "exact_mappings"),
    ("Herring, smoked", "15042", "close_mappings"),    # USDA: kippered
    ("Horseradish, prepared", "2055", "exact_mappings"),
    ("Kale", "11233", "exact_mappings"),
    ("Kidney beans, dried", "16027", "exact_mappings"),
    ("Kohlrabi", "11241", "exact_mappings"),
    ("Kumquats", "9149", "exact_mappings"),
    ("Lamb, leg", "17011", "exact_mappings"),
    ("Lamb, rib cut", "17029", "exact_mappings"),
    ("Lamb, shoulder", "17035", "exact_mappings"),
    ("Lard", "4002", "exact_mappings"),
    ("Leeks", "11246", "exact_mappings"),
    ("Lemons", "9150", "close_mappings"),              # USDA: without peel
    ("Lemon juice", "9152", "exact_mappings"),
    ("Lima beans", "11031", "exact_mappings"),
    ("Limes", "9159", "exact_mappings"),
    ("Lime juice", "9160", "exact_mappings"),
    ("Litchi fruits, dried", "9165", "exact_mappings"),
    ("Liver, raw beef", "13325", "exact_mappings"),
    ("Lobsters", "15147", "exact_mappings"),
    ("Loganberries", "9167", "close_mappings"),        # USDA: frozen
    ("Milk, cow - whole pasteurized", "1211", "exact_mappings"),
    ("Milk, dry no fat", "1091", "exact_mappings"),
    ("Milk, skim", "1151", "exact_mappings"),
    ("Skim milk", "1151", "exact_mappings"),
    ("Mushrooms, fresh", "11260", "close_mappings"),   # USDA: white mushrooms
    ("Muskmelons", "9181", "exact_mappings"),          # cantaloupe
    ("Nectarines", "9191", "exact_mappings"),
    ("Nuts, Almonds", "12061", "exact_mappings"),
    ("Nuts, Peanuts raw", "16087", "exact_mappings"),
    ("Nuts, Peanuts roasted salted", "16090", "close_mappings"),
    ("Nuts, Pecans", "12142", "exact_mappings"),
    ("Nuts, Walnuts", "12155", "exact_mappings"),
    ("Olives, green", "9195", "exact_mappings"),
    ("Onions", "11282", "exact_mappings"),
    ("Onion, Welsh", "11293", "exact_mappings"),
    ("Oranges, fresh", "9200", "exact_mappings"),
    ("Orange juice", "9206", "exact_mappings"),
    ("Oysters", "15167", "close_mappings"),            # USDA: eastern, wild
    ("Peaches, Georgina", "9236", "exact_mappings"),   # origin only
    ("Peaches, North Carolina", "9236", "exact_mappings"),
    ("Peaches, Maryland", "9236", "exact_mappings"),
    ("Peaches, New Jersey", "9236", "exact_mappings"),
    ("Pears, Bartlet", "9252", "narrow_mappings"),
    ("Pears, Beurre Bosc", "9414", "exact_mappings"),
    ("Pears. dried", "9259", "exact_mappings"),
    ("Peas, young", "11304", "narrow_mappings"),
    ("Peas, medium", "11304", "narrow_mappings"),
    ("Peas, old", "11304", "narrow_mappings"),
    ("Peas, split", "16085", "exact_mappings"),
    ("Peppers, ripe", "11821", "close_mappings"),      # USDA: sweet red
    ("Pheasant", "5153", "exact_mappings"),
    ("Pickles, sweet", "11940", "exact_mappings"),
    ("Pike", "15062", "broad_mappings"),
    ("Pineapple, fresh", "9266", "exact_mappings"),
    ("Pineapple, juice", "9273", "close_mappings"),
    ("Plums", "9279", "exact_mappings"),
    ("Pomegranate", "9286", "exact_mappings"),
    ("Pompano", "15068", "exact_mappings"),
    ("Pork, bacon", "10123", "exact_mappings"),
    ("Pork, ham", "10008", "exact_mappings"),
    ("Pork, loin", "10020", "exact_mappings"),
    ("Pork, shoulder", "10070", "exact_mappings"),
    ("Pork, spareribs", "10088", "exact_mappings"),
    ("Pork, salted", "10165", "exact_mappings"),
    ("Potato", "11352", "exact_mappings"),
    ("Prickly pears", "9287", "exact_mappings"),
    ("Prunes", "9291", "exact_mappings"),
    ("Pumpkin", "11422", "exact_mappings"),
    ("Quinces", "9296", "exact_mappings"),
    ("Rabbit", "17177", "close_mappings"),
    ("Radishes", "11429", "exact_mappings"),
    ("Raisins", "9298", "close_mappings"),             # USDA: dark, seedless
    ("Raspberries, red", "9302", "exact_mappings"),
    ("Rhubarb", "9307", "exact_mappings"),
    ("Rose Apple", "9312", "exact_mappings"),
    ("Rutabagas", "11435", "exact_mappings"),
    ("Sapodilla", "9313", "exact_mappings"),
    ("Sapote", "9314", "close_mappings"),              # USDA: mamey sapote
    ("Sauerkraut", "11439", "exact_mappings"),
    ("Sausage, Frankfurter", "7950", "exact_mappings"),
    ("Shad", "15094", "exact_mappings"),
    ("Shrimp", "15270", "exact_mappings"),
    ("Spanish mackerel", "15051", "exact_mappings"),
    ("Strawberries", "9316", "exact_mappings"),
    ("String beans", "11052", "exact_mappings"),
    ("Sturgeon, raw", "15104", "exact_mappings"),
    ("Sturgeon, smoked", "15106", "exact_mappings"),
    ("Sugar apple, fresh", "9321", "exact_mappings"),
    ("Sweet potatoes", "11507", "exact_mappings"),
    ("Swordfish", "15110", "exact_mappings"),
    ("Tomatoes, red", "11529", "exact_mappings"),
    ("Tomatoes, green", "11527", "exact_mappings"),
    ("Tomato, juice", "11886", "close_mappings"),      # USDA: canned
    ("Tongue, beef", "13339", "exact_mappings"),
    ("Tongue, calf", "17222", "exact_mappings"),
    ("Tongue, lamb", "17220", "exact_mappings"),
    ("Tongue, pork", "10121", "exact_mappings"),
    ("Tongue, sheep", "17220", "close_mappings"),
    ("Tripe, beef", "13341", "exact_mappings"),
    ("Turkey", "5165", "exact_mappings"),
    ("Turnips", "11564", "exact_mappings"),
    ("Turtle", "93600", "broad_mappings"),
    ("Veal, loin", "17104", "exact_mappings"),
    ("Veal, rib", "17110", "exact_mappings"),
    ("Veal, shank", "17435", "exact_mappings"),
    ("Venison", "17164", "exact_mappings"),
    ("Watercress", "11591", "exact_mappings"),
    ("Watermelon", "9326", "exact_mappings"),
    ("Yams", "11601", "exact_mappings"),
]

# ETB_PH materials with no USDA food: Aloe Vera, Apricots, canned, Bass, sea,
# broiled, Beans, Beers, Cheese, Cherries, Chili sauce, Cider, Cod liver,
# Crab meat, Crackers, Cranberry juice, Curry sauce, Dates, Fruit cocktail,
# Jams, Jellies, Strawberry jam, Melons, Salmon, Sardines, Sherry, Soft
# drinks, Soybean milk, Squash, Tea, Tuna, Vegetable juice, Vinegar, Wines.
_ETB_PH_MAPPINGS = [
    ("Abalone", "15155", "exact_mappings"),
    ("Apples", "9003", "exact_mappings"),
    ("Apricots", "9021", "exact_mappings"),
    ("Apricots, nectar", "9036", "close_mappings"),    # USDA: added vitamin C
    ("Artichokes", "11007", "exact_mappings"),
    ("Asparagus", "11011", "exact_mappings"),
    ("Avocados", "9037", "exact_mappings"),
    ("Bananas", "9040", "exact_mappings"),
    ("Beets", "11080", "exact_mappings"),
    ("Beets, canned", "11082", "close_mappings"),
    ("Blackberries", "9042", "exact_mappings"),
    ("Blueberries", "9050", "exact_mappings"),
    ("Bread, white", "18069", "exact_mappings"),
    ("Broccoli, cooked", "11091", "exact_mappings"),
    ("Butter", "1001", "exact_mappings"),
    ("Buttermilk", "1230", "close_mappings"),
    ("Cabbage", "11109", "exact_mappings"),
    ("Cactus", "11963", "close_mappings"),             # USDA: nopales
    ("Calamari (squid)", "15175", "exact_mappings"),
    ("Capers", "2054", "exact_mappings"),
    ("Carp", "15008", "exact_mappings"),
    ("Carrots", "11124", "exact_mappings"),
    ("Celery", "11143", "exact_mappings"),
    ("Coconut", "12104", "exact_mappings"),
    ("Coconut milk", "12117", "exact_mappings"),
    ("Corn", "11167", "close_mappings"),               # USDA: sweet, yellow
    ("Cuttlefish", "15163", "exact_mappings"),
    ("Eel", "15025", "exact_mappings"),
    ("Eggs, fresh", "1123", "exact_mappings"),
    ("Flour, wheat", "20081", "exact_mappings"),
    ("Gooseberries", "9107", "exact_mappings"),
    ("Grapefruit", "9111", "exact_mappings"),
    ("Grapes", "9132", "close_mappings"),
    ("Herring", "15039", "broad_mappings"),
    ("Hominy (lye)", "20030", "close_mappings"),
    ("Horseradish", "2055", "close_mappings"),
    ("Ketchup", "11935", "exact_mappings"),
    ("Leeks", "11246", "exact_mappings"),
    ("Lemons", "9150", "close_mappings"),
    ("Lemon juice", "9152", "exact_mappings"),
    ("Limes", "9159", "exact_mappings"),
    ("Lime juice", "9160", "exact_mappings"),
    ("Mango", "9176", "exact_mappings"),
    ("Maple syrup", "19353", "exact_mappings"),
    ("Milk, cows", "1211", "close_mappings"),
    ("Molasses", "19304", "exact_mappings"),
    ("Mustard", "2046", "close_mappings"),             # USDA: prepared, yellow
    ("Nectarines", "9191", "exact_mappings"),
    ("Olives, green, fermented", "9195", "exact_mappings"),
    ("Olives, black", "9193", "close_mappings"),
    ("Oranges", "9200", "exact_mappings"),
    ("Oysters", "15167", "close_mappings"),
    ("Peaches", "9236", "exact_mappings"),
    ("Peanut butter", "16398", "close_mappings"),
    ("Pears", "9252", "exact_mappings"),
    ("Peas", "11304", "close_mappings"),
    ("Pickles, sour", "11941", "exact_mappings"),
    ("Pickles, dill", "11937", "exact_mappings"),
    ("Pimento", "11943", "exact_mappings"),
    ("Plums", "9279", "exact_mappings"),
    ("Potatoes", "11352", "exact_mappings"),
    ("Pumpkin", "11422", "exact_mappings"),
    ("Raspberries", "9302", "exact_mappings"),
    ("Rhubarb", "9307", "exact_mappings"),
    ("Sauerkraut", "11439", "exact_mappings"),
    ("Shrimp", "15270", "exact_mappings"),
    ("Soy sauce", "16123", "close_mappings"),
    ("Spinach", "11457", "exact_mappings"),
    ("Strawberries", "9316", "exact_mappings"),
    ("Sweet potatoes", "11507", "exact_mappings"),
    ("Tomatoes", "11529", "exact_mappings"),
    ("Tomatoes, juice", "11886", "close_mappings"),
    ("Tomatoes, puree", "11547", "close_mappings"),
    ("Turnips", "11564", "exact_mappings"),
    ("Vinegar, cider", "2048", "exact_mappings"),
    ("Water, drinking", "14411", "exact_mappings"),
    ("Watermelon", "9326", "exact_mappings"),
    ("Yams cooked", "11602", "exact_mappings"),
]

# ETB_WATER materials with no USDA food: Cherries, Grain, Macaroni, Pasta,
# Starch, and the materials that are not food (coal, cork, earth, glue,
# hides, peat, rubber, soap, wood, yarn).
_ETB_WATER_MAPPINGS = [
    ("Apple", "9003", "exact_mappings"),
    ("Apricot", "9021", "exact_mappings"),
    ("Banana", "9040", "exact_mappings"),
    ("Blueberries", "9050", "exact_mappings"),
    ("Broccoli", "11090", "exact_mappings"),
    ("Cabbage (green)", "11109", "exact_mappings"),
    ("Cabbage (red)", "11112", "exact_mappings"),
    ("Cantaloupe", "9181", "exact_mappings"),
    ("Carrots", "11124", "exact_mappings"),
    ("Cauliflower", "11135", "exact_mappings"),
    ("Celery", "11143", "exact_mappings"),
    ("Cranberries", "9078", "exact_mappings"),
    ("Cucumber", "11205", "exact_mappings"),
    ("Eggplant", "11209", "exact_mappings"),
    ("Grapefruit", "9111", "exact_mappings"),
    ("Grapes", "9132", "close_mappings"),
    ("Lettuce (iceberg)", "11252", "exact_mappings"),
    ("Orange", "9200", "exact_mappings"),
    ("Peach", "9236", "exact_mappings"),
    ("Pear", "9252", "exact_mappings"),
    ("Peas (green)", "11304", "exact_mappings"),
    ("Peppers (sweet)", "11333", "broad_mappings"),
    ("Pineapple", "9266", "exact_mappings"),
    ("Plum", "9279", "exact_mappings"),
    ("Potato (white)", "11354", "exact_mappings"),
    ("Radish", "11429", "exact_mappings"),
    ("Raspberries", "9302", "exact_mappings"),
    ("Spinach", "11457", "exact_mappings"),
    ("Strawberries", "9316", "exact_mappings"),
    ("Tomato (green)", "11527", "exact_mappings"),
    ("Tomato (red)", "11529", "exact_mappings"),
    ("Watermelon", "9326", "exact_mappings"),
    ("Zucchini", "11477", "exact_mappings"),
]

_ETB_ALL_MAPPINGS = (
    [("ETB_BD",) + m for m in _ETB_MAPPINGS]
    + [("ETB_SHC_Isobaric_Food",) + m for m in _ETB_SHC_MAPPINGS]
    + [("ETB_PH",) + m for m in _ETB_PH_MAPPINGS]
    + [("ETB_WATER",) + m for m in _ETB_WATER_MAPPINGS])


def _etb_id(material, prefix="ETB_BD"):
    return etb_id(material, prefix)


def _etb_rules(source):
    """{(prefix, material lower case, ndb): (material, slot)} from the lists above
    and the config's etb_mappings ([material, ndb, slot] or [material, ndb,
    slot, prefix]; the prefix defaults to ETB_BD)."""
    rules = {}
    extra = [(str(x[3]) if len(x) > 3 else "ETB_BD",) + tuple(x[:3])
             for x in (source.get("etb_mappings") or [])]
    for item in _ETB_ALL_MAPPINGS + extra:
        prefix, material, ndb, slot = (str(x).strip() for x in item[:4])
        if prefix not in _ETB_TABLES:
            print(f"  Warning: etb_mappings prefix '{prefix}' for '{material}' is not "
                  f"one of {', '.join(_ETB_TABLES)}; skipped", file=sys.stderr)
            continue
        if slot not in _SINGLE_TAXON_SLOTS:
            print(f"  Warning: etb_mappings slot '{slot}' for '{material}' is not a "
                  f"mapping slot; skipped", file=sys.stderr)
            continue
        rules[(prefix, material.lower(), _ndb_key(ndb))] = (material, slot)
    return rules


def _etb_mappings(source):
    """{ndb: [(slot, ETB CURIE), ...]} for every ETB table."""
    out = {}
    for (prefix, _m, ndb), (material, slot) in _etb_rules(source).items():
        out.setdefault(ndb, []).append((slot, _etb_id(material, prefix)))
    return out


def _add_etb(foods, etb):
    """Add each food's ETB CURIEs to its mapping lists; return the number added."""
    n = 0
    for ndb, maps in etb.items():
        if ndb in foods:
            for slot, curie in maps:
                if curie not in foods[ndb]["maps"][slot]:
                    foods[ndb]["maps"][slot].append(curie)
                    n += 1
    return n


# ---------------------------------------------------------------------------
# USDA_Multi_Component_Food: multi-component foods (single taxon 0) that a
# reference table such as ETB names, with FoodOn mappings checked by hand.
# ---------------------------------------------------------------------------
# NDB number -> {mapping slot: [(FoodOn CURIE, FoodOn label)]}, seen from the
# USDA food (broad_mappings: the FoodOn term is broader).  The sheet gives no
# FoodOn term for these foods; the terms were found by searching FoodOn on OLS
# (December 2026).  A config entry's multi_component_foods (same shape) adds
# foods or replaces one's mappings.
_MULTI_COMPONENT_FOODS = {
    # Salad dressing, mayonnaise, regular
    "4025": {"exact_mappings": [("FOODON:03301440", "mayonnaise")]},
    # Salad dressing, mayonnaise, light: "light" is reduced calorie and fat
    "4641": {"close_mappings": [("FOODON:03311842",
                                 "mayonnaise (reduced calorie, reduced fat)")]},
    # Nuts, coconut meat, dried (desiccated), sweetened, shredded
    "12179": {"broad_mappings": [("FOODON:03303087", "coconut (sweetened, dried)"),
                                 ("FOODON:03315780", "coconut (shredded)")]},
    # Named by the ETB specific heat and pH tables (the sheet has no FoodOn term).
    # Milk, buttermilk, fluid, whole
    "1230": {"close_mappings": [("FOODON:03301501", "cow buttermilk (cultured)")]},
    # Frankfurter, meat
    "7950": {"broad_mappings": [("FOODON:03302012", "frankfurter")]},
    # Catsup
    "11935": {"exact_mappings": [("FOODON:03301460", "tomato catsup")]},
    # Pickles, cucumber, sweet (includes bread and butter pickles)
    "11940": {"broad_mappings": [("FOODON:03306940", "sweet pickle")]},
    # Pickles, cucumber, sour
    "11941": {"broad_mappings": [("FOODON:03301146", "cucumber pickle")]},
    # Peanuts, all types, dry-roasted, with salt
    "16090": {"close_mappings": [("FOODON:03306859", "peanut (whole, dry roasted)")]},
    # Soy sauce made from soy and wheat (shoyu)
    "16123": {"broad_mappings": [("FOODON:03301115", "soy sauce")]},
}

# The single taxon scale, from the top of the sheet's Stats tab.  0 (multi-taxon)
# and "?" (uncertain) rows are left out of the enum.
_SINGLE_TAXON_LEVELS = {
    1: ("Single taxon / varietal / cultivar, raw",
        "Includes organism parts (possibly chilled)."),
    2: ("Single taxon & dried / frozen / blanched + frozen",
        "Material preserved without fermentation or preservatives; gross mechanical "
        "operations like chopping."),
    3: ("Single taxon & slight processing",
        "Includes simple extraction and processing of body fluids: milk (without added "
        "ingredients and additives), light pasteurization of milk, eggs, blood."),
    4: ("Essentially single taxon & some processing",
        "Includes more significant physical transformations, and additives: milled "
        "material, mashed, cooked, boiled, drained, ground beef, milk with additives, "
        "fortifications."),
    5: ("Essentially single taxon & more processing",
        "Includes the above plus further transformation or addition of secondary "
        "derivatives like syrup: e.g. canned, material in heavy syrup."),
    6: ("Fermented", "Material subject to microorganism activity."),
    7: ("Organism extract",
        "Extracts that are no longer representative of organism part material: oil, "
        "juice, refined product."),
}


# Sheet match_type -> PV mapping slot.  The sheet reads FoodOn term (subject)
# <predicate> USDA food (object), with SKOS meaning: "subject broadMatch object"
# says the USDA food is the broader one, so on the USDA value FoodOn goes in
# narrow_mappings.  closeMatch and blank rows are re-judged (_judge_close).
_SINGLE_TAXON_GIVEN = {
    "skos:exactmatch": "exact_mappings",
    "skos:broadmatch": "narrow_mappings",
    "skos:narrowmatch": "broad_mappings",
    "skos:relatedmatch": "related_mappings",
}
_SINGLE_TAXON_SLOTS = ("exact_mappings", "broad_mappings", "narrow_mappings",
                       "close_mappings", "related_mappings")

_ST_STOP = {"and", "or", "with", "without", "of", "in", "the", "a", "an", "to", "for",
            "from", "by", "on", "as", "s"}
# Words a FoodOn label may carry that the USDA name only implies; ignored when
# the USDA name lacks them ("garden cress leaf" vs "Cress, garden, raw").
_ST_FOODON_ONLY = {"food", "product", "material", "piece", "bunch", "cut", "part",
                   "leaf", "fruit", "root", "tuber", "bulb", "seed", "stem", "plant",
                   "head", "whole", "meat", "pod", "floret", "stalk", "spear", "kernel"}
_ST_SYNONYMS = {"dehydrated": "dried", "dry": "dried", "frz": "frozen", "salted": "salt",
                "uncooked": "raw", "fat-free": "nonfat", "skim": "nonfat", "pig": "pork"}
# Beef cut names.  FoodOn follows the USDA Institutional Meat Purchase
# Specifications (IMPS) 100 series (USDA AMS, draft 2020,
# https://www.ams.usda.gov/sites/default/files/media/IMPS100SeriesDraft2020.pdf)
# while the USDA SR names often use the older retail names.  Before comparing
# words, each phrase is rewritten (in both labels) to add the IMPS name; the
# original words stay so nothing is lost.
_ST_CUT_PHRASES = [
    (re.compile(r"\btop loin\b", re.I), "strip loin"),        # IMPS 175/180 Strip Loin
    (re.compile(r"\brib,?\s+eye\b", re.I), "rib ribeye"),      # IMPS 112 Ribeye Roll
    (re.compile(r"\b(?:tip round|round tip)\b", re.I),
     "sirloin tip"),                                            # IMPS 167 Sirloin Tip (Knuckle)
    (re.compile(r"\bknuckle\b", re.I), "knuckle sirloin tip"),
    (re.compile(r"\bgooseneck\b", re.I), "gooseneck bottom round"),  # IMPS 170
    (re.compile(r"\bflat iron\b", re.I), "flat iron top blade"),     # IMPS 114D
    (re.compile(r"\bhanger\b", re.I), "hanger hanging tender"),      # IMPS 140
    (re.compile(r"\bmock tender\b", re.I), "mock chuck tender"),     # IMPS 116B
    (re.compile(r"\bshoulder tender\b", re.I), "shoulder petite tender"),  # IMPS 114F
    (re.compile(r"\bclod\b", re.I), "clod shoulder"),              # IMPS 114 Shoulder (Clod)
    (re.compile(r"\bstriploin\b", re.I), "strip loin"),
    (re.compile(r"\bcube roll\b", re.I), "cube ribeye roll"),  # AUS-MEAT name for IMPS 112
    (re.compile(r"\bshortribs?\b", re.I), "short ribs"),
    (re.compile(r"\bcross-?cuts?\b", re.I), "crosscut"),
]


def _st_cut_names(text):
    for pat, rep in _ST_CUT_PHRASES:
        text = pat.sub(rep, text or "")
    return text


_ST_USDA_NOTE_RE = re.compile(r"\((?:includes|formerly|nfs)[^)]*\)", re.I)
# Country-of-origin parts of a USDA name ("Beef, New Zealand, imported, ...")
# don't set the food apart from a FoodOn term, so they are not compared.  Only
# whole comma-separated parts count: "New Zealand spinach" is a plant.
_ST_USDA_ORIGIN = {"new zealand", "australian", "imported"}


def _st_stem(w):
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 4 and w.endswith("oes"):
        return w[:-2]
    if len(w) > 4 and w.endswith("ves"):
        return w[:-3] + "f"
    if len(w) > 4 and w.endswith("es") and w[-3] in "hxsz":
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
        return w[:-1]
    return w


def _st_tokens(text):
    text = _ST_USDA_NOTE_RE.sub(" ", text or "").lower()
    words = re.findall(r"[a-z][a-z'\-]*", text)
    out = set()
    for w in words:
        w = w.strip("'-")
        w = _ST_SYNONYMS.get(w, w)
        if w and w not in _ST_STOP:
            out.add(_ST_SYNONYMS.get(_st_stem(w), _st_stem(w)))
    return out


def _st_match_type(text):
    """Normalise a sheet match_type: "skos: closeMatch", "skos:BroadMatch" and
    the "skos:exatMatch" typo read as the SKOS predicate."""
    t = re.sub(r"\s+", "", text or "")
    if not t:
        return ""
    low = t.lower().replace("exatmatch", "exactmatch")
    for pred in ("exactMatch", "broadMatch", "narrowMatch", "relatedMatch", "closeMatch"):
        if low == "skos:" + pred.lower():
            return "skos:" + pred
    return t


def _st_alternatives(text):
    """Word pairs the USDA name offers as alternatives ("chops or roasts")."""
    return [(_st_stem(a), _st_stem(b)) for a, b in
            re.findall(r"([a-z]+)\s+or\s+([a-z]+)", (text or "").lower())]


def _st_pairs(text):
    """Word pairs joined by "and" or "or" in the USDA name ("crookneck and
    straightneck")."""
    return [(_st_stem(a), _st_stem(b)) for a, b in
            re.findall(r"([a-z]+)\s+(?:and|or)\s+([a-z]+)", (text or "").lower())]


def _judge_close(foodon_label, usda_label):
    """Re-judge a closeMatch (or untyped) FoodOn match.

    Returns (slot, reason).  broad: every word of the FoodOn label is in the
    USDA name, which adds qualifiers (FoodOn "potato (raw)" for "Potatoes,
    flesh and skin, raw").  narrow: the USDA name's words are all in the FoodOn
    label, which adds some, or the USDA name offers alternatives ("chops or
    roasts") of which the FoodOn label names one.  Same words, or neither
    pattern, or both: kept as close.
    """
    # A one-word aside in the USDA name is a synonym: "Coriander (cilantro) leaves".
    usda_label = re.sub(r"\(\s*[A-Za-z\-]+\s*\)", " ", usda_label or "")
    usda_label = ",".join(p for p in usda_label.split(",")
                          if p.strip().lower() not in _ST_USDA_ORIGIN)
    usda_label, foodon_label = _st_cut_names(usda_label), _st_cut_names(foodon_label)
    f, o = _st_tokens(foodon_label), _st_tokens(usda_label)
    f -= {w for w in f - o if w in _ST_FOODON_ONLY}
    if not f or not o:
        return "close_mappings", "no words to compare"
    alt_narrow = any((a in f) != (b in f) for a, b in _st_alternatives(usda_label))
    if f == o:
        return "close_mappings", "same words (likely exact)"
    broad = f < o
    narrow = (o < f) or alt_narrow
    if broad and not narrow:
        return "broad_mappings", "FoodOn label words all in USDA name, which adds " + \
            ", ".join(sorted(o - f))
    if narrow and not broad:
        if o < f:
            return "narrow_mappings", "USDA name words all in FoodOn label, which adds " + \
                ", ".join(sorted(f - o))
        return "narrow_mappings", "USDA name gives alternatives; FoodOn label names one"
    if broad and narrow:
        return "close_mappings", "ambiguous: FoodOn label within USDA name, but names one of its alternatives"
    return "close_mappings", "ambiguous: each label has words the other lacks (" + \
        ", ".join(sorted(f - o)) + " / " + ", ".join(sorted(o - f)) + ")"


def _single_taxon_path(key):
    return f"sources/{key}_single_taxon.csv"


def _single_taxon_url(source):
    return source.get("single_taxon_url") or SINGLE_TAXON_URL


def _fetch_single_taxon(key, source):
    """Download (or copy, for a local path) the Complete Mappings tab as CSV."""
    url, path = _single_taxon_url(source), _single_taxon_path(key)
    os.makedirs("sources", exist_ok=True)
    if os.path.exists(url):
        shutil.copyfile(url, path)
        print(f"  Copied {url} to {path}")
        return True
    print(f"  Downloading {url} ...")
    try:
        data = _http_get(url)
    except Exception as e:
        print(f"  Error downloading {url}: {e}", file=sys.stderr)
        return False
    head = data[:4000].decode("utf-8", "replace").lower()
    if "ndb_id" not in head or "single taxon" not in head:
        print(f"  Error: {url} did not return the Complete Mappings table "
              f"(no ndb_id / single taxon header)", file=sys.stderr)
        return False
    with open(path + ".part", "wb") as f:
        f.write(data)
    os.replace(path + ".part", path)
    print(f"  Saved {path} ({os.path.getsize(path):,} bytes)")
    return True


def _read_single_taxon_rows(path):
    """Read the Complete Mappings CSV or TSV; return a list of dicts."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        text = f.read()
    first = text.split("\n", 1)[0]
    delim = "\t" if first.count("\t") > first.count(",") else ","
    rows = list(csv.reader(io.StringIO(text), delimiter=delim))
    hi = next((i for i, r in enumerate(rows[:20])
               if "ndb_id" in [c.strip() for c in r]), None)
    if hi is None:
        return []
    header = [c.strip() for c in rows[hi]]
    out = []
    for r in rows[hi + 1:]:
        if not any(c.strip() for c in r):
            continue
        out.append({h: (r[i].strip() if i < len(r) else "") for i, h in enumerate(header) if h})
    return out


def _st_col(row, *names):
    for n in names:
        for k, v in row.items():
            if k.lower().startswith(n):
                return v
    return ""


def _ndb_key(raw):
    k = re.sub(r"^(?:FOOD|NDB)\s*:\s*", "", (raw or "").strip(), flags=re.I)
    k = re.sub(r"\.0+$", "", k)
    return k if re.fullmatch(r"\d+", k) else ""


def _st_level(raw):
    raw = (raw or "").strip()
    m = re.fullmatch(r"(\d+)(?:\.0+)?", raw)
    return int(m.group(1)) if m else None


def _foodon_ids(raw):
    ids = []
    for m in re.finditer(r"FOODON[:_](\d{6,})", raw or "", re.I):
        c = f"FOODON:{m.group(1)}"
        if c not in ids:
            ids.append(c)
    return ids


# Curated fixes to the sheet's FoodOn mappings, applied after re-judging.
# action "block" drops the FoodOn term from the food; "set" puts it in the
# given list (adding it if the sheet lacks it).  Config key
# single_taxon_repairs adds rules of the same shape.
_SINGLE_TAXON_REPAIRS = [
    {"ndb_id": "11143", "foodon": "FOODON:03311166", "action": "block",
     "reason": "USDA celery is the stalk; FoodOn maps Celery, raw to celery stalk only"},
    {"ndb_id": "11143", "foodon": "FOODON:03301727", "action": "set",
     "slot": "exact_mappings", "label": "celery stalk (raw)",
     "reason": "USDA celery is the stalk; FoodOn maps Celery, raw to celery stalk only"},
    {"ndb_id": "11144", "foodon": "FOODON:00003635", "action": "block",
     "reason": "USDA celery is the stalk, not celery leaf"},
    {"ndb_id": "11764", "foodon": "FOODON:00003635", "action": "block",
     "reason": "USDA celery is the stalk, not celery leaf"},
    {"ndb_id": "11764", "foodon": "FOODON:00003411", "action": "set",
     "slot": "broad_mappings", "label": "celery stalk",
     "reason": "USDA celery is the stalk; as on 11144 (cooked, without salt)"},
    # USDA has its own taro leaf (11520) and shoot (11522) foods, so plain
    # "Taro" is the root (corm).
    {"ndb_id": "11518", "foodon": "FOODON:03309801", "action": "set",
     "slot": "exact_mappings", "label": "taro root (raw)",
     "reason": "USDA taro is the root; leaves and shoots are separate USDA foods"},
    {"ndb_id": "11518", "foodon": "FOODON:03309835", "action": "block",
     "reason": "USDA taro is the root; Taro leaves, raw is 11520"},
    {"ndb_id": "11518", "foodon": "FOODON:03000139", "action": "block",
     "reason": "USDA taro is the root; Taro shoots, raw is 11522"},
    {"ndb_id": "11519", "foodon": "FOODON:00003649", "action": "block",
     "reason": "USDA taro is the root; taro leaves are 11521"},
    {"ndb_id": "11519", "foodon": "FOODON:03000138", "action": "block",
     "reason": "USDA taro is the root; taro shoots are 11523"},
]

# Foods from American Indian / Alaska Native food sources, or with a regional
# note in their USDA name ("(Navajo)", "(Southwest)"), are never an exact match
# to a FoodOn class, which does not mark them as such: their varieties and
# growing practices can set their nutrient profile apart.  FoodOn is broader.
_ST_REGIONAL_CATEGORY = "american indian/alaska native foods"
_ST_REGIONAL_RE = re.compile(
    r"\((?:[^)]*\b)?(navajo|southwest|hopi|apache|alaska native|shoshone|bannock|"
    r"plains indians?|tribal|native american)\b[^)]*\)", re.I)


def _st_is_regional(food):
    return (food["category"].lower() == _ST_REGIONAL_CATEGORY
            or bool(_ST_REGIONAL_RE.search(food["title"])))


def _apply_single_taxon_repairs(foods, review, rules):
    """Apply block / set rules to the foods' FoodOn matches, in place."""
    for rule in rules:
        nkey = _ndb_key(str(rule.get("ndb_id", "")))
        fid = str(rule.get("foodon", "")).replace("_", ":")
        food = foods.get(nkey)
        if not food or not fid:
            print(f"  Note: single taxon repair for {nkey} {fid} no longer applies")
            continue
        reason = rule.get("reason") or "repair rule"
        hit = next((m for m in food["matches"] if m["foodon_id"] == fid), None)
        if rule.get("action") == "block":
            if hit:
                food["matches"].remove(hit)
                hit["slot"], hit["reason"] = "", f"blocked: {reason}"
                print(f"  Blocked {fid} on {nkey} {food['title']}")
            else:
                print(f"  Note: single taxon repair: {fid} is not on {nkey}; nothing to block")
        elif rule.get("action") == "set":
            slot = rule.get("slot") or "exact_mappings"
            if hit:
                hit["slot"], hit["reason"] = slot, f"repair: {reason}"
            else:
                m = {"ndb_id": nkey, "object_label": food["title"], "foodon_id": fid,
                     "subject_label": rule.get("label", ""), "match_type": "(repair)",
                     "slot": slot, "reason": f"repair: {reason}", "judged": False}
                food["matches"].append(m)
                review.append(m)


def _food_category_lookup(zip_path):
    """Return {lower-case category name: (FDC category code, name)} from the
    FDC food category table, or {} when the zip has none.  A row with no code
    gives its numeric id instead."""
    _member, rows = _read_fdc_table(zip_path, ("food_category", "food_categories"))
    out = {}
    for row in rows or []:
        cid = (str(row.get("code") or "").strip()
               or re.sub(r"\.0$", "", str(row.get("id") or "").strip()))
        title = re.sub(r"\s+", " ", (row.get("description") or "").strip())
        if cid and title:
            out.setdefault(title.lower(), (cid, title))
    return out


def _category_tree(foods, zip_path, food_pv, what):
    """Permissible values for *foods* grouped under their USDA food category.

    The sheet's object_category is the FDC food category name, so each
    category value takes the FDC category code (0100) as its key (as in
    USDA_Food_Category) and maps to it exactly; its foods follow it with
    ``is_a`` the code.  *food_pv(ndb, parent)* builds one food's value.
    """
    cats = _food_category_lookup(zip_path)
    groups, case_only, unknown, no_cat = {}, {}, {}, []
    for k, v in foods.items():
        name = v["category"]
        hit = cats.get(name.lower()) if name else None
        if hit:
            cid, ctitle = hit
            if name != ctitle:
                case_only[name] = case_only.get(name, 0) + 1
        elif name:
            cid, ctitle = name, name          # not an FDC category: keyed by its name
            unknown[name] = unknown.get(name, 0) + 1
        else:
            no_cat.append(k)
            continue
        groups.setdefault(cid, (ctitle, bool(hit), []))[2].append(k)

    pvs = {}
    for cid in sorted(groups, key=lambda c: (not groups[c][1], _natural_key(c))):
        ctitle, is_fdc, members = groups[cid]
        cpv = {"title": ctitle}
        if is_fdc:
            cpv["exact_mappings"] = [f"USDA_Food_Category:{cid}"]
        pvs[cid] = cpv
        for k in sorted(members, key=_natural_key):
            pvs[k] = food_pv(k, cid)
    for k in sorted(no_cat, key=_natural_key):
        pvs[k] = food_pv(k, None)
    for name, n in sorted(case_only.items()):
        print(f"  Note: object_category '{name}' ({n} foods) read as FDC category "
              f"'{cats[name.lower()][1]}'")
    for name, n in sorted(unknown.items()):
        print(f"  Warning: object_category '{name}' ({n} foods) is not an FDC food "
              f"category", file=sys.stderr)
    if no_cat:
        print(f"  Warning: {len(no_cat)} {what} foods have no object_category "
              f"({', '.join(no_cat[:5])}); listed without a parent", file=sys.stderr)
    return pvs


def _build_usda_single_taxon(key, source, zip_path):
    """Return (enum_key, enum_dict, review_rows) for the USDA_Single_Taxon_Food enum.

    One permissible value per SR Legacy / Foundation Foods item that the FoodOn
    mapping sheet rates single taxon 1 to 7, keyed by its NDB number.  Each
    value sits (is_a) under its single taxon level, has the sheet's curated
    object_label as title, and its FoodOn term(s) in exact, broad, narrow,
    close or related mappings.
    """
    path = _single_taxon_path(key)
    if not os.path.exists(path):
        print(f"  Warning: {path} not found; run -f {key} to fetch it "
              f"({_single_taxon_url(source)}). Skipping enum USDA_Single_Taxon_Food.",
              file=sys.stderr)
        return None, None, []
    rows = _read_single_taxon_rows(path)
    if not rows:
        print(f"  Warning: {path} has no ndb_id column; USDA_Single_Taxon_Food skipped",
              file=sys.stderr)
        return None, None, []

    foods, other, review = {}, {}, []
    counts = {"multi": 0, "uncertain": 0, "no_level": 0, "no_ndb": 0}
    for row in rows:
        level_raw = _st_col(row, "single taxon")
        level = _st_level(level_raw)
        nkey = _ndb_key(_st_col(row, "ndb_id"))
        if level == 0:
            counts["multi"] += 1
            continue
        if level is None:
            counts["uncertain" if level_raw.strip() == "?" else "no_level"] += 1
            continue
        if level not in _SINGLE_TAXON_LEVELS:
            counts["no_level"] += 1
            continue
        if not nkey:
            counts["no_ndb"] += 1
            continue
        title = re.sub(r"\s+", " ", _st_col(row, "object_label"))
        category = re.sub(r"\s+", " ", _st_col(row, "object_category")).strip()
        db = "Foundation Foods" if _st_col(row, "db").startswith("1") else "SR Legacy"
        food = foods.get(nkey)
        if food is None:
            food = foods[nkey] = {"title": title, "level": level, "db": db, "matches": [],
                                  "category": category,
                                  "pending": [],
                                  "maps": {s: [] for s in _SINGLE_TAXON_SLOTS}}
        elif (food["level"] != level or food["title"] != title
              or food["category"].lower() != category.lower()):
            review.append({"ndb_id": nkey, "object_label": title, "foodon_id": "",
                           "subject_label": "", "match_type": "",
                           "slot": "", "reason": f"duplicate ndb_id row ({db}, single taxon "
                           f"{level}, {category or 'no category'}); kept {food['db']} row, "
                           f"single taxon {food['level']}, {food['category'] or 'no category'}: "
                           f"{food['title']}"
                           + ("" if food["title"] == title else
                              f"; a different food, so its FoodOn term "
                              f"{_st_col(row, 'subject:id', 'subject_id').strip() or '(none)'} "
                              f"is left out of this enum (FOODON_Reference_Food keeps it "
                              f"for the {db} food)")})
            if food["title"] != title:
                if db == food["db"]:
                    continue
                food = other.get(nkey)
                if food is None:
                    food = other[nkey] = {"title": title, "level": level, "db": db,
                                          "matches": [], "category": category,
                                          "pending": [],
                                          "maps": {s: [] for s in _SINGLE_TAXON_SLOTS}}
        raw_id = _st_col(row, "subject:id", "subject_id")
        ids = _foodon_ids(raw_id)
        labels = [s.strip() for s in _st_col(row, "subject_label").split("|")]
        mtype = _st_match_type(_st_col(row, "match_type"))
        if not ids and raw_id.strip():
            # "New FoodOn ID" (a term FoodOn has yet to add) or another
            # ontology's id (ENVO, UBERON, CHEBI): no FoodOn mapping.
            new = "new foodon" in raw_id.lower() or "new fodoon" in raw_id.lower()
            label = labels[0] if labels and labels[0] else ""
            if new and label and label not in food["pending"]:
                food["pending"].append(label)
            review.append({"ndb_id": nkey, "object_label": title,
                           "foodon_id": raw_id.strip(), "subject_label": label,
                           "match_type": mtype or "(none)", "slot": "",
                           "reason": "awaiting a new FoodOn term" if new
                           else "not a FoodOn id; left out"})
        for i, fid in enumerate(ids):
            flabel = labels[i] if i < len(labels) and labels[i] else labels[0]
            given = _SINGLE_TAXON_GIVEN.get(mtype.lower())
            if given:
                slot, reason = given, f"as given ({mtype})"
            else:
                slot, reason = _judge_close(flabel, title)
            if any(fid == m["foodon_id"] for m in food["matches"]):
                continue
            m = {"ndb_id": nkey, "object_label": title, "foodon_id": fid,
                 "subject_label": flabel, "match_type": mtype or "(none)",
                 "slot": slot, "reason": reason, "judged": not given}
            food["matches"].append(m)
            if food is foods.get(nkey):
                review.append(m)

    # A USDA food that names two kinds ("crookneck and straightneck") and maps
    # to a FoodOn term for each: every such FoodOn term is narrower.
    for food in [*foods.values(), *other.values()]:
        judged = [m for m in food["matches"] if m["judged"]]
        if len(judged) < 2:
            continue
        toks = {m["foodon_id"]: _st_tokens(m["subject_label"]) for m in judged}
        for a, b in _st_pairs(food["title"]):
            with_a = [m for m in judged if a in toks[m["foodon_id"]] and b not in toks[m["foodon_id"]]]
            with_b = [m for m in judged if b in toks[m["foodon_id"]] and a not in toks[m["foodon_id"]]]
            if with_a and with_b:
                for m in with_a + with_b:
                    m["slot"] = "narrow_mappings"
                    m["reason"] = (f"USDA name covers {a} and {b}, each a FoodOn term; "
                                   f"FoodOn label names one")
    # Labels with the same words are exact matches, except for regional foods,
    # which are never exact (see _ST_REGIONAL_RE): FoodOn is broader there.
    for food in [*foods.values(), *other.values()]:
        regional = _st_is_regional(food)
        same = [m for m in food["matches"] if m["reason"].startswith("same words")]
        for m in same:
            if len(same) == 1:
                m["slot"], m["reason"] = "exact_mappings", "same words"
            else:   # e.g. one USDA food, two FoodOn plant parts
                m["reason"] = (f"same words, but {len(same)} FoodOn terms match "
                               f"the USDA name this way; left as close")
        for m in food["matches"]:
            if regional and m["slot"] == "exact_mappings":
                m["slot"] = "broad_mappings"
                m["reason"] += ("; regional food (American Indian / Alaska Native or a "
                                "regional note), so not exact: FoodOn is broader")
    _apply_single_taxon_repairs(
        foods, review, _SINGLE_TAXON_REPAIRS + list(source.get("single_taxon_repairs") or []))
    for food in [*foods.values(), *other.values()]:
        for m in food["matches"]:
            food["maps"][m["slot"]].append(m["foodon_id"])
    _ST_FOODS[key] = foods
    _ST_OTHER_FOODS[key] = other
    n_etb = _add_etb(foods, _etb_mappings(source))

    def _food_pv(k, parent):
        v = foods[k]
        pv = {"title": v["title"]}
        if parent:
            pv["is_a"] = parent
        for slot in _SINGLE_TAXON_SLOTS:
            if v["maps"][slot]:
                pv[slot] = v["maps"][slot]
        if v["pending"]:
            pv["comments"] = "Awaiting a new FoodOn term: " + "; ".join(v["pending"])
        pv["annotations"] = {"single_taxon": v["level"]}
        return pv

    pvs = _category_tree(foods, zip_path, _food_pv, "single taxon")

    n_food = len(foods)
    skipped = ", ".join(f"{n} {what}" for what, n in (
        ("multi-taxon (0)", counts["multi"]), ("uncertain (?)", counts["uncertain"]),
        ("without a level", counts["no_level"]), ("without an ndb_id", counts["no_ndb"])) if n)
    print(f"  USDA_Single_Taxon_Food: {n_food} single taxon foods from {len(rows)} rows"
          + (f" (left out: {skipped})" if skipped else "")
          + f"; {n_etb} ETB mappings")
    enum_key = "USDA_Single_Taxon_Food"
    enum = {
        "name": enum_key,
        "title": "USDA Single Taxon Food",
        "description": (
            "USDA SR Legacy and Foundation Foods items made from a single organism "
            "(single taxon levels 1 to 7 of the FoodOn / USDA SR Legacy mapping sheet), "
            "keyed by NDB number and grouped under their USDA food category, with "
            "their FoodOn terms in exact, broad, narrow, close or related mappings, "
            "and Engineering ToolBox (ETB) bulk density materials where one matches. "
            "Each food's single_taxon annotation gives its level: "
            + "; ".join(f"{n} {t}" for n, (t, _d) in _SINGLE_TAXON_LEVELS.items())
            + "."
        ),
        "see_also": SINGLE_TAXON_SHEET,
        "permissible_values": pvs,
    }
    if source.get("single_taxon_uri"):
        enum["enum_uri"] = source["single_taxon_uri"]
    log_extraction(enum_key, doc_detail=os.path.basename(path), count=n_food)
    return enum_key, enum, review


def _build_usda_multi_component(key, source, zip_path):
    """Return (enum_key, enum_dict, None) for the USDA_Multi_Component_Food enum.

    Multi-component SR Legacy / Foundation Foods items (single taxon 0 in the
    FoodOn mapping sheet) that a reference table names: so far the ETB bulk
    density table's mayonnaise and shredded coconut.  The foods are listed in
    _MULTI_COMPONENT_FOODS (plus the config's multi_component_foods), keyed by
    NDB number, titled with the sheet's object_label and grouped under their
    USDA food category like USDA_Single_Taxon_Food.  FoodOn terms come from the
    sheet's subject:id where it gives one (as given, else as a close match),
    and otherwise from _MULTI_COMPONENT_FOODS; ETB materials from _ETB_MAPPINGS.
    """
    path = _single_taxon_path(key)
    if not os.path.exists(path):
        print(f"  Warning: {path} not found; run -f {key} to fetch it "
              f"({_single_taxon_url(source)}). Skipping enum USDA_Multi_Component_Food.",
              file=sys.stderr)
        return None, None, None
    wanted = dict(_MULTI_COMPONENT_FOODS)
    for ndb, maps in (source.get("multi_component_foods") or {}).items():
        wanted[_ndb_key(str(ndb))] = {
            slot: [tuple(x) if isinstance(x, (list, tuple)) else (str(x), "")
                   for x in (ids or [])]
            for slot, ids in (maps or {}).items() if slot in _SINGLE_TAXON_SLOTS}

    # Every food an ETB table names joins when the sheet rates it single
    # taxon 0 (and on no row 1 to 7); the others are single taxon foods, so
    # they are passed over here without a warning.
    etb_named = set(_etb_mappings(source)) - set(wanted)
    rows = _read_single_taxon_rows(path)
    level0 = {_ndb_key(_st_col(r, "ndb_id")) for r in rows
              if _st_level(_st_col(r, "single taxon")) == 0}
    single = {_ndb_key(_st_col(r, "ndb_id")) for r in rows
              if _st_level(_st_col(r, "single taxon")) in _SINGLE_TAXON_LEVELS}
    for nkey in (etb_named & level0) - single:   # a food rated both stays single taxon
        wanted[nkey] = {}

    foods = {}
    for row in rows:
        nkey = _ndb_key(_st_col(row, "ndb_id"))
        if nkey not in wanted or nkey in foods:
            continue
        if _st_level(_st_col(row, "single taxon")) != 0:
            if nkey not in level0:
                print(f"  Warning: {nkey} is not single taxon 0 in the sheet; left out "
                      f"of USDA_Multi_Component_Food", file=sys.stderr)
            continue
        food = foods[nkey] = {
            "db": "Foundation Foods" if _st_col(row, "db").startswith("1") else "SR Legacy",
            "title": re.sub(r"\s+", " ", _st_col(row, "object_label")),
            "category": re.sub(r"\s+", " ", _st_col(row, "object_category")).strip(),
            "maps": {s: [] for s in _SINGLE_TAXON_SLOTS}, "labels": {}}
        ids = _foodon_ids(_st_col(row, "subject:id", "subject_id"))
        labels = [x.strip() for x in _st_col(row, "subject_label").split("|")]
        slot = _SINGLE_TAXON_GIVEN.get(_st_match_type(_st_col(row, "match_type")).lower(),
                                       "close_mappings")
        for i, fid in enumerate(ids):
            food["maps"][slot].append(fid)
            food["labels"][fid] = labels[i] if i < len(labels) else ""
        for mslot, terms in wanted[nkey].items():
            for fid, label in terms:
                if not any(fid in v for v in food["maps"].values()):
                    food["maps"][mslot].append(fid)
                    food["labels"][fid] = label
    no_foodon = sorted((k for k, v in foods.items()
                        if not any(x.startswith("FOODON:") for l in v["maps"].values() for x in l)),
                       key=_natural_key)
    if no_foodon:
        print(f"  Note: multi-component foods with no FoodOn term yet: "
              f"{', '.join(no_foodon)}")
    missing = sorted(set(wanted) - set(foods), key=_natural_key)
    if missing:
        print(f"  Warning: multi-component foods not in the sheet: {', '.join(missing)}",
              file=sys.stderr)
    _MC_FOODS[key] = foods
    n_etb = _add_etb(foods, _etb_mappings(source))

    def _food_pv(k, parent):
        v = foods[k]
        pv = {"title": v["title"]}
        if parent:
            pv["is_a"] = parent
        for slot in _SINGLE_TAXON_SLOTS:
            if v["maps"][slot]:
                pv[slot] = v["maps"][slot]
        pv["annotations"] = {"single_taxon": 0}
        return pv

    pvs = _category_tree(foods, zip_path, _food_pv, "multi-component")
    print(f"  USDA_Multi_Component_Food: {len(foods)} multi-component foods; "
          f"{n_etb} ETB mappings")
    enum_key = "USDA_Multi_Component_Food"
    enum = {
        "name": enum_key,
        "title": "USDA Multi-Component Food",
        "description": (
            "USDA SR Legacy and Foundation Foods items made from more than one "
            "organism or ingredient (single taxon 0 in the FoodOn / USDA SR Legacy "
            "mapping sheet) that a reference table such as the Engineering ToolBox "
            "(ETB) bulk density table names, keyed by NDB number and grouped under "
            "their USDA food category, with their FoodOn terms and ETB materials in "
            "exact, broad, narrow or close mappings."
        ),
        "see_also": [SINGLE_TAXON_SHEET, ETB_PAGE],
        "permissible_values": pvs,
    }
    if source.get("multi_component_uri"):
        enum["enum_uri"] = source["multi_component_uri"]
    log_extraction(enum_key, doc_detail=os.path.basename(path), count=len(foods))
    return enum_key, enum, None


# Foods built by _build_usda_multi_component, by source key (read by the
# FOODON_Reference_Ingredient source).
_MC_FOODS = {}


# Foods built by _build_usda_single_taxon, by source key (read by the
# FOODON_Reference_Ingredient source).
_ST_FOODS = {}

# Rows that reuse a USDA_Single_Taxon_Food NDB number for a different food in
# the other dataset (9501 is "Apples, raw, golden delicious" in SR Legacy and
# "Apples, honeycrisp" in Foundation Foods), by source key and NDB number.
# The enum keeps the first row; these keep their own FoodOn terms for
# FOODON_Reference_Food, which names foods by dataset (USDA_FF_Food:9501).
_ST_OTHER_FOODS = {}

# A USDA food's mapping list turned around for the FoodOn term: a FoodOn term
# broader than the USDA food has that food as a narrower match, and so on
# (used by the FOODON_Reference_Ingredient source).
_FDC_MAP_REVERSE = {
    "exact_mappings": "exact_mappings",
    "broad_mappings": "narrow_mappings",
    "narrow_mappings": "broad_mappings",
    "close_mappings": "close_mappings",
    "related_mappings": "related_mappings",
}


def _write_single_taxon_review(key, review):
    path = f"sources/{key}_single_taxon_mapping.tsv"
    cols = ["ndb_id", "object_label", "foodon_id", "subject_label", "match_type",
            "slot", "reason"]
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, delimiter="\t", lineterminator="\n",
                           extrasaction="ignore")
        w.writeheader()
        w.writerows(review)
    print(f"  Wrote single taxon mapping review table {path}")


# ---------------------------------------------------------------------------
# Reference_Enumeration: the physical variables a food's reference values are
# given in, each with its UCUM unit, and the combined reference table.
# ---------------------------------------------------------------------------
_REFERENCE_PREFIXES = {
    "AGROVOC": "http://aims.fao.org/aos/agrovoc/",
    "NCIT": "http://purl.obolibrary.org/obo/NCIT_",
    "FOODON": "http://purl.obolibrary.org/obo/FOODON_",
}

# key -> value.  Group values (no unit) group the others.  "etb" names the
# ETB table and its min / max columns (in sources/ETB.zip) that give the
# variable's values; meaning is an ontology term
# for the variable where one was found on OLS (December 2026): no OBO
# ontology there has a specific heat capacity class, so the specific heat
# group takes AGROVOC's "specific heat", and its three columns none.
_REFERENCE_VARIABLES = {
    "specific_heat_capacity": {
        "title": "specific heat capacity",
        "meaning": "AGROVOC:c_7282",
        "description": "Heat needed to raise the temperature of a unit mass of the "
                       "food by one kelvin."},
    "specific_heat_capacity_ambient": {
        "title": "specific heat capacity at ambient room temperature",
        "is_a": "specific_heat_capacity", "ucum": "kJ/(kg.K)",
        "description": "Specific heat capacity of the food at room temperature. "
                       "Filled from the ETB table's value above freezing, which "
                       "names no temperature.",
        "etb": ("ETB_SHC_Isobaric_Food", "specific_heat_above_freezing_min_kJ_per_kg_K",
                "specific_heat_above_freezing_max_kJ_per_kg_K")},
    "specific_heat_capacity_below_freezing": {
        "title": "specific heat capacity just below freezing",
        "is_a": "specific_heat_capacity", "ucum": "kJ/(kg.K)",
        "description": "Specific heat capacity of the frozen food just below its "
                       "freezing point (the ETB table's value below freezing).",
        "etb": ("ETB_SHC_Isobaric_Food", "specific_heat_below_freezing_min_kJ_per_kg_K",
                "specific_heat_below_freezing_max_kJ_per_kg_K")},
    "specific_heat_capacity_boiling": {
        "title": "specific heat capacity at boiling point",
        "is_a": "specific_heat_capacity", "ucum": "kJ/(kg.K)",
        "description": "Specific heat capacity of the food at the boiling point "
                       "of water. No source yet."},
    "bulk_density": {
        "title": "bulk density",
        "meaning": "NCIT:C134260", "ucum": "kg/m3",
        "description": "Mass of a powdered, milled or granular food divided by the "
                       "volume it fills, spaces between particles included.",
        "etb": ("ETB_BD", "bulk_density_min_kg_per_m3", "bulk_density_max_kg_per_m3")},
    "household_density": {
        "title": "household measure density",
        "ucum": "g/mL",
        "description": "Gram weight of a household volume measure of the food (a cup, "
                       "tablespoon, fluid ounce ...) divided by that volume: pieces or "
                       "powder loose in the measure, so a bulk density for solids and a "
                       "mass density for liquids. From the FDC portion tables "
                       "(USDA_FF_Portions, USDA_SR_Portions)."},
    "ph": {
        "title": "pH",
        "meaning": "NCIT:C45997", "ucum": "[pH]",
        "description": "Acidity of the food (approximate values in the ETB table).",
        "etb": ("ETB_PH", "ph_min", "ph_max")},
    "water_content": {
        "title": "water content",
        "meaning": "AGROVOC:c_4886",
        "description": "Water in the food as a percentage of its mass."},
    "water_content_before_drying": {
        "title": "water content before drying",
        "is_a": "water_content", "ucum": "%",
        "description": "Water content of the fresh food.",
        "etb": ("ETB_WATER", "water_before_drying_min_percent",
                "water_before_drying_max_percent")},
    "water_content_after_drying": {
        "title": "water content after drying",
        "is_a": "water_content", "ucum": "%",
        "description": "Water content of the food once dried.",
        "etb": ("ETB_WATER", "water_after_drying_min_percent",
                "water_after_drying_max_percent")},
    "true_nutrient_retention_factor": {
        "title": "true nutrient retention factor",
        "meaning": "FOODON:00003843", "ucum": "%",
        "description": "Share of a nutrient in the raw food that remains after "
                       "cooking (USDA Table of Nutrient Retention Factors, "
                       "Release 6), one value per retention code and nutrient "
                       "in the retention factor table."},
}


def _build_reference_enumeration(key, source, zip_path):
    """Return (enum_key, enum_dict, None) for the Reference_Enumeration enum."""
    pvs = {}
    for k, v in _REFERENCE_VARIABLES.items():
        pv = {"title": v["title"]}
        if v.get("is_a"):
            pv["is_a"] = v["is_a"]
        if v.get("meaning"):
            pv["meaning"] = v["meaning"]
        pv["description"] = v["description"]
        if v.get("ucum"):
            pv["unit"] = {"ucum_code": v["ucum"]}
        if v.get("etb"):
            pv["see_also"] = [_ETB_TABLES[v["etb"][0]]["page"]]
        pvs[k] = pv
    enum_key = "Reference_Enumeration"
    enum = {
        "name": enum_key,
        "title": "Reference Enumeration",
        "description": (
            "Physical variables that reference values for USDA foods are given in "
            "(specific heat capacity, bulk density, household measure density, pH, "
            "water content, nutrient retention), each with its unit as a UCUM code: "
            "the columns of the Engineering ToolBox tables in sources/ETB.zip and of "
            f"the retention factor and portion tables in sources/{key}.zip."),
        "permissible_values": pvs,
    }
    log_extraction(enum_key, doc_detail="hand-built", count=len(pvs))
    return enum_key, enum, None


# ---------------------------------------------------------------------------
# Data tables: FDC analytic nutrient values and USDA nutrient retention factors
# ---------------------------------------------------------------------------
# -c writes these into sources/{key}.zip, one TSV each, when their inputs are
# at hand; the config's data_tables: list picks some (default: all).  The
# nutrient and derivation tables have four header rows (USDA_NRF has no group
# row): the column's group, its title (rdfs:label), its ontology
# id (the nutrient's ChEBI meaning in USDA_FDC_Nutrient where it has one, else
# its USDA_FDC_Nutrient CURIE), and its UCUM unit (mg/(100.g); empty in a
# derivation table).
#   USDA_FF_Analytic_Nutrients.tsv  one row per Foundation Foods food (by NDB
#                           number), one column per nutrient: its mean amount
#                           per 100 g where that value is analytic
#   USDA_FF_Derived_Nutrients.tsv   the same rows and columns, the values that
#                           are not (calculated, imputed, or no derivation)
#   USDA_FF_Derivation.tsv  the same rows and columns; a cell is the
#                           USDA_FDC_Derivation code of that value (how it was
#                           obtained), from food_nutrient.csv's derivation_id
#   USDA_SR_Analytic_Nutrients.tsv, USDA_SR_Derived_Nutrients.tsv,
#   USDA_SR_Derivation.tsv  the same for SR Legacy
#   USDA_NRF.tsv            USDA Nutrient Retention Factors: one row per
#                           retention code (food and cooking method), one
#                           column per nutrient
#   USDA_FF_Portions.tsv, USDA_SR_Portions.tsv
#                           FDC household measures (food_portion.csv): one
#                           row per portion, with the volume and household
#                           density (g/mL) of a volume measure
#   USDA_FF_Household_Density.tsv, USDA_SR_Household_Density.tsv
#                           one household density per food: the median of
#                           its cup measures (else other volume measures)
# The nutrient tables read food.csv, foundation_food.csv / sr_legacy_food.csv,
# food_nutrient.csv and food_category.csv from this source's zip and the
# config's nutrient_value_zips (the SR Legacy CSV download, and a Foundation
# Foods one if this zip lacks food_nutrient.csv).  Each value goes in the
# Analytic or the Derived table by its derivation's source (_ANALYTIC_SOURCES); a
# Foundation Foods value is the mean of the samples listed for it in
# input_food.csv.  A value with no derivation id has an empty derivation cell.
# SR Legacy is large: its rows are only the USDA_Single_Taxon_Food foods that
# carry a FoodOn term, unless sr_legacy_foods: all.
# The retention factor table reads retn06.txt (USDA Table of Nutrient
# Retention Factors, Release 6: no header, fields in ~ joined by ^: retention
# code, food group code, description, SR nutrient number, nutrient name,
# retention %, date) from this zip, or retention_factors_file, and links each
# SR nutrient number to its FDC nutrient through nutrient.csv's nutrient_nbr.

# (table name prefix, FDC database, the database's food list); each writes
# {prefix}_Analytic_Nutrients, {prefix}_Derived_Nutrients and {prefix}_Derivation.
_NUTRIENT_TABLES = (("USDA_FF", "Foundation Foods", "foundation_food.csv"),
                    ("USDA_SR", "SR Legacy", "sr_legacy_food.csv"))
_NUTRIENT_PARTS = ("Analytic_Nutrients", "Derived_Nutrients", "Derivation")
_NUTRIENT_DATA_TABLES = tuple(f"{p}_{part}" for p, _db, _f in _NUTRIENT_TABLES
                              for part in _NUTRIENT_PARTS)
# {prefix}_Portions: the database's household measures (food_portion.csv).
_PORTION_DATA_TABLES = tuple(f"{p}_{part}" for p, _db, _f in _NUTRIENT_TABLES
                             for part in ("Portions", "Household_Density"))
_DATA_TABLES = _NUTRIENT_DATA_TABLES + ("USDA_NRF",) + _PORTION_DATA_TABLES
# FDC food_nutrient_source codes of analytical values: 1 Analytical or derived
# from analytical, 6 aggregated from codes 1, 6, 12 and 13, 12 manufacturer's
# analytical, 13 analytical data from the literature.  analytic_sources:
# overrides.
_ANALYTIC_SOURCES = ("1", "6", "12", "13")
RETENTION_URL = "https://www.ars.usda.gov/ARSUserFiles/80400535/Data/retn/retn06.txt"
_RETENTION_MEMBER = "retn06.txt"


def _zip_rows(z, names, name):
    """csv.DictReader over member *name* (any folder) of open zip *z*, or []."""
    if name not in names:
        return []
    return csv.DictReader(io.TextIOWrapper(z.open(names[name]), encoding="utf-8-sig"))


def _zip_foods(z, names, out, part):
    """Add the foods of each FDC database list in open zip *z* to *out*.

    out[database]["foods"][fdc_id] = {ndb, description, category}; also sets
    out[database][part] to {} when new.  Returns {fdc_id: database}."""
    cats = {r["id"]: (r.get("code", ""), r.get("description", ""))
            for r in _zip_rows(z, names, "food_category.csv")}
    food = {r["fdc_id"]: r for r in _zip_rows(z, names, "food.csv")}
    which = {}
    for _p, db, name in _NUTRIENT_TABLES:
        for r in _zip_rows(z, names, name):
            f = food.get(r["fdc_id"], {})
            code, cdesc = cats.get(f.get("food_category_id") or "", ("", ""))
            which[r["fdc_id"]] = db
            out.setdefault(db, {"foods": {}, part: {}})["foods"][r["fdc_id"]] = {
                "ndb": _ndb_key(r.get("NDB_number") or ""),
                "description": f.get("description", ""),
                "category": code or cdesc}
    return which


def _read_fdc_values(key, source):
    """{database: {"foods": {fdc_id: info}, "values": {fdc_id: {nutrient id:
    (amount, derivation id)}}}}.

    database is "Foundation Foods" or "SR Legacy"; info holds ndb,
    description and category (code and description).
    """
    out = {}
    paths = [f"sources/{key}.zip"] + list(source.get("nutrient_value_zips") or [])
    for path in paths:
        if not os.path.exists(path):
            print(f"  Warning: nutrient value zip {path} not found", file=sys.stderr)
            continue
        with zipfile.ZipFile(path) as z:
            names = {os.path.basename(n): n for n in z.namelist()
                     if not os.path.basename(n).startswith(".")}
            if "food_nutrient.csv" not in names:
                continue
            which = _zip_foods(z, names, out, "values")
            kept = 0
            for r in _zip_rows(z, names, "food_nutrient.csv"):
                db = which.get(r.get("fdc_id"))
                if not db or (r.get("amount") or "") == "":
                    continue
                out[db]["values"].setdefault(r["fdc_id"], {})[r["nutrient_id"]] = (
                    r["amount"], (r.get("derivation_id") or "").strip())
                kept += 1
            print(f"  Read {kept} nutrient values for {len(which)} foods from {path}")
    return out


def _nutrient_columns(zip_path, enums, wanted_ids):
    """[(group, title, id, fdc nutrient id, UCUM unit)] for *wanted_ids*, in
    USDA_FDC_Nutrient order."""
    npvs = (enums.get("USDA_FDC_Nutrient") or {}).get("permissible_values") or {}
    cols, seen = [], set()
    for nid, pv in npvs.items():
        if nid in wanted_ids and pv.get("is_a") and "title" in pv:
            group = (npvs.get(pv["is_a"]) or {}).get("title") or pv["is_a"]
            cols.append((group, pv["title"], pv.get("meaning") or f"USDA_FDC_Nutrient:{nid}", nid,
                         (pv.get("unit") or {}).get("ucum_code", "")))
            seen.add(nid)
    rest = sorted(set(wanted_ids) - seen, key=_natural_key)
    if rest:
        names = {r["id"]: r.get("name", "") for r in _read_fdc_table(zip_path, ("nutrient",))[1]}
        cols += [("nutrient", names.get(n, n), f"USDA_FDC_Nutrient:{n}", n, "") for n in rest]
    return cols


# Units that are not an amount in the food, so not per 100 g (pH, specific gravity).
_NOT_PER_100G = {"[pH]", "1"}


def _per_100g(unit):
    """UCUM unit of an amount per 100 g of food ("mg" -> "mg/(100.g)")."""
    if not unit or unit in _NOT_PER_100G:
        return unit
    return f"{unit}/(100.g)"


def _table_text(head_groups, head_titles, head_ids, head_units, rows):
    buf = io.StringIO()
    w = csv.writer(buf, delimiter="\t", lineterminator="\n")
    for head in (head_groups, head_titles, head_ids, head_units):
        if head is not None:
            w.writerow(head)
    w.writerows(rows)
    return buf.getvalue()


def _foodon_ndbs(enums):
    """NDB numbers of USDA_Single_Taxon_Food foods that carry a FoodOn term, or None."""
    pvs = (enums.get("USDA_Single_Taxon_Food") or {}).get("permissible_values")
    if not pvs:
        return None
    slots = ("exact_mappings", "close_mappings", "broad_mappings", "narrow_mappings",
             "related_mappings")
    return {k for k, pv in pvs.items()
            if any(str(m).startswith("FOODON:") for s in slots for m in pv.get(s) or [])}


def _nutrient_tables(db, data, zip_path, enums, info, analytic, keep=None):
    """{part: table text} for *db* (parts: _NUTRIENT_PARTS), foods, nutrients.

    *info* gives a derivation id's code and source code; a value is analytic
    when its source code is in *analytic*, else derived (also when FDC gives
    it no derivation).  All three tables have the same rows and columns.
    *keep*, if given, is the set of NDB numbers whose rows are kept."""
    foods, values = data["foods"], data["values"]
    if keep is not None:
        values = {f: v for f, v in values.items() if foods[f]["ndb"] in keep}
    have = {nid for v in values.values() for nid in v}
    cols = _nutrient_columns(zip_path, enums, have)
    order = sorted((f for f in foods if f in values),
                   key=lambda f: (_natural_key(foods[f]["category"]),
                                  foods[f]["description"].lower()))
    food = lambda f: [foods[f]["ndb"], f, foods[f]["description"], foods[f]["category"]]
    titles = ["NDB_number", "fdc_id", "description", "food category"] + [c[1] for c in cols]
    ids = ["", "", "rdfs:label", ""] + [c[2] for c in cols]
    unknown = set()
    counts = collections.Counter()

    def is_analytic(v):
        return info.get(v[1], ("", ""))[1] in analytic

    def cell(v, part):
        if not v:
            return ""
        if part == "Derivation":
            if v[1] and v[1] not in info:
                unknown.add(v[1])
            return info.get(v[1], (v[1],))[0]
        return v[0] if is_analytic(v) == (part == "Analytic_Nutrients") else ""

    texts = {}
    for part in _NUTRIENT_PARTS:
        label = "derivation" if part == "Derivation" else "nutrient"
        rows = [food(f) + [cell(values[f].get(c[3]), part) for c in cols] for f in order]
        units = [""] * 4 + [_per_100g(c[4]) if label == "nutrient" else "" for c in cols]
        texts[part] = _table_text(["food"] * 4 + [f"{label}: {c[0]}" for c in cols],
                                  titles, ids, units, rows)
    for vs in values.values():
        for v in vs.values():
            counts["analytic" if is_analytic(v) else
                   "derived" if v[1] else "derived (no derivation given)"] += 1
    derivs = collections.Counter(info.get(v[1], (v[1],))[0] or "(none)"
                                 for vs in values.values() for v in vs.values())
    print(f"  {db} values: " + ", ".join(f"{n} {k}" for k, n in counts.items())
          + "; derivations: " + ", ".join(f"{d} ({n})" for d, n in
                                         sorted(derivs.items(), key=lambda x: _natural_key(x[0]))))
    if unknown:
        print(f"  Warning: {db} derivation ids with no code (no food_nutrient_derivation.csv "
              f"in this zip or nutrient_value_zips?), written as ids and counted derived: "
              f"{', '.join(sorted(unknown, key=_natural_key))}", file=sys.stderr)
    unnamed = sorted({c[3] for c in cols if c[1] == c[3]}, key=_natural_key)
    if unnamed:
        print(f"  Warning: {db} nutrient ids not in nutrient.csv, titled by id: "
              f"{', '.join(unnamed)}", file=sys.stderr)
    return texts, len(order), len(cols)


def _retention_lines(key, source, zip_path):
    """Lines of retn06.txt from retention_factors_file or this zip, or None."""
    path = source.get("retention_factors_file")
    if path:
        if os.path.exists(path):
            with open(path, encoding="latin-1") as f:
                return f.read().splitlines()
        print(f"  Warning: retention_factors_file {path} not found", file=sys.stderr)
    if os.path.exists(zip_path):
        with zipfile.ZipFile(zip_path) as z:
            for n in z.namelist():
                if os.path.basename(n).lower() == _RETENTION_MEMBER:
                    return z.read(n).decode("latin-1").splitlines()
    return None


def _retention_table(key, source, zip_path, enums):
    lines = _retention_lines(key, source, zip_path)
    if lines is None:
        print(f"  Note: no {_RETENTION_MEMBER} in {zip_path} or retention_factors_file; "
              f"retention factor table skipped (-f {key} downloads it from "
              f"{source.get('retention_factors_url') or RETENTION_URL})")
        return None, 0, 0
    by_nbr = {}
    for r in _read_fdc_table(zip_path, ("nutrient",))[1]:
        nbr = (r.get("nutrient_nbr") or "").strip()
        if nbr:
            nbr = nbr.split(".")[0] if nbr.endswith(".0") else nbr
            by_nbr.setdefault(nbr, r["id"])
    # retn06.txt gives the SR food group as two digits ("01"); the FDC food
    # category code, which keys USDA_Food_Category, is the same with "00"
    # added ("0100").
    codes, values, unlinked = {}, {}, set()
    for line in lines:
        if not line.strip():
            continue
        f = [x.strip().strip("~").strip() for x in line.split("^")]
        if len(f) < 6:
            continue
        code, group, desc, nbr, _nname, value = f[:6]
        nid = by_nbr.get(nbr)
        if not nid:
            unlinked.add(nbr)
            continue
        codes.setdefault(code, (group.zfill(2) + "00" if group.isdigit() else group, desc))
        values.setdefault(code, {})[nid] = value
    if unlinked:
        print(f"  Warning: retention factors for SR nutrient numbers with no FDC "
              f"nutrient left out: {', '.join(sorted(unlinked, key=_natural_key))}",
              file=sys.stderr)
    cols = _nutrient_columns(zip_path, enums, {n for v in values.values() for n in v})
    rows = [[c, codes[c][0], codes[c][1]] + [values[c].get(col[3], "") for col in cols]
            for c in sorted(codes, key=_natural_key)]
    # No group row: every nutrient column is a true retention factor, so the
    # title says "%" and carries the FDC nutrient id ("Calcium, Ca %, ID:1087").
    text = _table_text(None,
                       ["retention_code", "food category", "description"]
                       + [f"{c[1]} %, ID:{c[3]}" for c in cols],
                       ["", "", "rdfs:label"] + [c[2] for c in cols],
                       ["", "", ""] + ["%"] * len(cols), rows)
    return text, len(rows), len(cols)


# Household measures that are volumes: FDC measure unit name -> (UCUM code,
# millilitres).  US customary measures, as FDC and SR Legacy use them (a cup
# is 8 US fluid ounces, 236.59 mL, not the 240 mL nutrition labelling cup).
_VOLUME_MEASURES = {
    "cup": ("[cup_us]", 236.5882365),
    "tablespoon": ("[tbs_us]", 14.78676478125),
    "teaspoon": ("[tsp_us]", 4.92892159375),
    "fl oz": ("[foz_us]", 29.5735295625),
    "pint": ("[pt_us]", 473.176473),
    "quart": ("[qt_us]", 946.352946),
    "gallon": ("[gal_us]", 3785.411784),
    "liter": ("L", 1000.0),
    "milliliter": ("mL", 1.0),
    "cubic inch": ("[cin_i]", 16.387064),
    "cubic centimeter": ("cm3", 1.0),
}
# Other spellings of those measures, as SR Legacy writes them in a portion's
# modifier ("tbsp", "cups, chopped").
_VOLUME_ALIASES = {
    "cups": "cup", "tbsp": "tablespoon", "tablespoons": "tablespoon",
    "tsp": "teaspoon", "teaspoons": "teaspoon", "fluid ounce": "fl oz",
    "fluid ounces": "fl oz", "pints": "pint", "quarts": "quart", "gallons": "gallon",
    "liters": "liter", "litre": "liter", "litres": "liter", "l": "liter",
    "ml": "milliliter", "milliliters": "milliliter", "cubic inches": "cubic inch",
    "cc": "cubic centimeter", "cubic centimeters": "cubic centimeter",
}
_VOLUME_RE = re.compile(
    r"^\s*(" + "|".join(sorted((re.escape(n) for n in list(_VOLUME_MEASURES)
                                 + list(_VOLUME_ALIASES)), key=len, reverse=True))
    + r")\b", re.I)
# A modifier that says the measure holds something other than the food
# weighed gives no household density: what the food makes ("cup (makes 1 cup
# reconstituted milk)", "cup, dry, yields": cooked weight from a cup of dry),
# or the food with its refuse ("cup, with pits, yields", "cup, in shell, edible
# yield").  "cup, fluid (yields 2 cups whipped)" weighs the measured fluid, so
# it keeps its density.
_NOT_DENSITY_RE = re.compile(
    r"\b(makes|to make|reconstitut\w*|yields?|in shells?|with (pits|hulls|refuse|shells?))\b",
    re.I)
_DENSITY_ANYWAY_RE = re.compile(r"\bfluid \(yields\b", re.I)


def _volume_measure(unit_name, modifier):
    """(measure name, UCUM code, mL) of a portion's volume measure, or None.

    The FDC measure unit names it (Foundation Foods); where FDC gives none
    ("undetermined", as for every SR Legacy portion), the modifier's first
    words do ("cup, chopped", "tbsp")."""
    name = (unit_name or "").strip().lower()
    name = _VOLUME_ALIASES.get(name, name)
    if name not in _VOLUME_MEASURES:
        m = _VOLUME_RE.match(modifier or "")
        if not m:
            return None
        name = m.group(1).lower()
        name = _VOLUME_ALIASES.get(name, name)
    return (name,) + _VOLUME_MEASURES[name]


def _number(value, places):
    """*value* rounded to *places* decimals, written without trailing zeros."""
    text = f"{value:.{places}f}".rstrip("0").rstrip(".")
    return text or "0"


def _read_fdc_portions(key, source):
    """{database: {"foods": {fdc_id: info}, "portions": {portion id: row}}}
    from food_portion.csv in this zip and nutrient_value_zips; a row is
    food_portion.csv's with "unit" set to its measure unit name."""
    out = {}
    paths = [f"sources/{key}.zip"] + list(source.get("nutrient_value_zips") or [])
    for path in paths:
        if not os.path.exists(path):
            continue
        with zipfile.ZipFile(path) as z:
            names = {os.path.basename(n): n for n in z.namelist()
                     if not os.path.basename(n).startswith(".")}
            if "food_portion.csv" not in names:
                continue
            units = {r["id"]: r.get("name", "") for r in _zip_rows(z, names, "measure_unit.csv")}
            which = _zip_foods(z, names, out, "portions")
            kept = 0
            for r in _zip_rows(z, names, "food_portion.csv"):
                db = which.get(r.get("fdc_id"))
                if not db:
                    continue
                r = dict(r)
                r["unit"] = units.get(r.get("measure_unit_id") or "", "")
                out[db]["portions"][r.get("id") or str(len(out[db]["portions"]))] = r
                kept += 1
            print(f"  Read {kept} portions for {len(which)} foods from {path}")
    return out


_PORTION_TITLES = ["NDB_number", "fdc_id", "description", "food category", "seq_num",
                   "amount", "measure unit", "measure unit UCUM", "modifier",
                   "portion description", "gram weight", "measure volume",
                   "household density", "data points", "footnote"]


def _portion_table(db, data, keep=None):
    """(table text, rows, foods, rows with a household density) for *db*.

    One row per FDC portion (household measure) of a food: its amount, measure
    unit and modifier as FDC gives them, its gram weight, and, where the
    measure is a volume (cup, tablespoon, fl oz ...), that volume in mL and
    the household density gram weight / volume in g/mL.  *keep*, if given,
    is the set of NDB numbers whose rows are kept."""
    foods = data["foods"]
    rows, dense, fed = [], 0, set()
    portions = sorted(data["portions"].values(),
                      key=lambda r: (_natural_key(foods[r["fdc_id"]]["category"]),
                                     foods[r["fdc_id"]]["description"].lower(),
                                     _natural_key(r.get("seq_num") or ""),
                                     _natural_key(r.get("id") or "")))
    for r in portions:
        f = foods[r["fdc_id"]]
        if keep is not None and f["ndb"] not in keep:
            continue
        unit = r.get("unit") or ""
        modifier = (r.get("modifier") or "").strip()
        ucum = volume = density = ""
        measure = _volume_measure(unit, modifier)
        if measure:
            unit, ucum, ml = measure
            try:
                amount = float(r.get("amount") or 1)
                grams = float(r.get("gram_weight") or "")
            except ValueError:
                amount = grams = 0
            if amount > 0:
                volume = _number(amount * ml, 2)
                if grams > 0 and (not _NOT_DENSITY_RE.search(modifier)
                                  or _DENSITY_ANYWAY_RE.search(modifier)):
                    density = _number(grams / (amount * ml), 3)
                    dense += 1
        elif unit.lower() == "undetermined":
            unit = ""
        fed.add(r["fdc_id"])
        rows.append([f["ndb"], r["fdc_id"], f["description"], f["category"],
                     r.get("seq_num") or "", r.get("amount") or "", unit, ucum, modifier,
                     (r.get("portion_description") or "").strip(), r.get("gram_weight") or "",
                     volume, density, r.get("data_points") or "",
                     (r.get("footnote") or "").strip()])
    ids = [""] * len(_PORTION_TITLES)
    ids[2] = "rdfs:label"
    units = [""] * len(_PORTION_TITLES)
    units[_PORTION_TITLES.index("gram weight")] = "g"
    units[_PORTION_TITLES.index("measure volume")] = "mL"
    units[_PORTION_TITLES.index("household density")] = "g/mL"
    return (_table_text(None, _PORTION_TITLES, ids, units, rows), len(rows), len(fed), dense,
            rows)


_DENSITY_TITLES = ["NDB_number", "fdc_id", "description", "food category",
                   "household density", "household density min", "household density max",
                   "measures", "measure basis", "measured as"]


def _household_density_table(portion_rows):
    """(table text, foods) with one household density per food: the median of
    the densities of its cup measures, else of its other volume measures
    (tablespoon, fl oz ...), with their min, max and count, the basis (cup or
    the other measure names) and the modifiers they were measured as."""
    col = {t: i for i, t in enumerate(_PORTION_TITLES)}
    by_food = {}
    for r in portion_rows:
        if r[col["household density"]]:
            by_food.setdefault(r[col["fdc_id"]], []).append(r)
    rows = []
    for fdc_id, rs in by_food.items():
        cups = [r for r in rs if r[col["measure unit"]] == "cup"]
        use = cups or rs
        values = sorted(float(r[col["household density"]]) for r in use)
        basis = "cup" if cups else ", ".join(sorted({r[col["measure unit"]] for r in use}))
        how = "; ".join(dict.fromkeys(r[col["modifier"]] or r[col["measure unit"]]
                                      for r in use))
        first = rs[0]
        rows.append(first[:4] + [_number(_median(values), 3), _number(values[0], 3),
                                 _number(values[-1], 3), str(len(values)), basis, how])
    ids = [""] * len(_DENSITY_TITLES)
    ids[2] = "rdfs:label"
    units = [""] * 4 + ["g/mL"] * 3 + [""] * 3
    return _table_text(None, _DENSITY_TITLES, ids, units, rows), len(rows)


def _median(values):
    """Median of sorted *values*."""
    n = len(values)
    return values[n // 2] if n % 2 else (values[n // 2 - 1] + values[n // 2]) / 2


def _write_data_tables(key, source, enums):
    """Write the data tables listed in data_tables: into sources/{key}.zip."""
    wanted = list(source.get("data_tables") or _DATA_TABLES)
    zip_path = f"sources/{key}.zip"
    members = {}
    if set(_NUTRIENT_DATA_TABLES) & set(wanted):
        data = _read_fdc_values(key, source)
        info = _derivation_info(zip_path, source)
        analytic = {str(x) for x in (source.get("analytic_sources") or _ANALYTIC_SOURCES)}
        for prefix, db, _list in _NUTRIENT_TABLES:
            names = [f"{prefix}_{part}" for part in _NUTRIENT_PARTS
                     if f"{prefix}_{part}" in wanted]
            if not names:
                continue
            if not (data.get(db) or {}).get("values"):
                print(f"  Note: no {db} nutrient values (food_nutrient.csv); "
                      f"{', '.join(n + '.tsv' for n in names)} skipped. Add that CSV "
                      f"download to nutrient_value_zips.")
                continue
            keep = None
            if db == "SR Legacy" and str(source.get("sr_legacy_foods") or "foodon") != "all":
                keep = _foodon_ndbs(enums)
                if keep is None:
                    print("  Note: USDA_Single_Taxon_Food not built, so every SR Legacy "
                          "food is kept (sr_legacy_foods: foodon needs it)")
                else:
                    print("  SR Legacy: keeping the foods of USDA_Single_Taxon_Food that "
                          "carry a FoodOn term (sr_legacy_foods: all keeps every food)")
            texts, n, c = _nutrient_tables(db, data[db], zip_path, enums, info, analytic, keep)
            for part in _NUTRIENT_PARTS:
                name = f"{prefix}_{part}"
                if name in wanted:
                    members[f"{name}.tsv"] = texts[part]
                    print(f"  {name}.tsv ({db}): {n} foods, {c} nutrients")
    portion_names = [n for n in _PORTION_DATA_TABLES if n in wanted]
    if portion_names:
        portions = _read_fdc_portions(key, source)
        for prefix, db, _list in _NUTRIENT_TABLES:
            names = [n for n in (f"{prefix}_Portions", f"{prefix}_Household_Density")
                     if n in portion_names]
            if not names:
                continue
            if not (portions.get(db) or {}).get("portions"):
                print(f"  Note: no {db} portions (food_portion.csv); "
                      f"{', '.join(n + '.tsv' for n in names)} skipped. "
                      f"Add that CSV download to nutrient_value_zips.")
                continue
            keep = None
            if db == "SR Legacy" and str(source.get("sr_legacy_foods") or "foodon") != "all":
                keep = _foodon_ndbs(enums)
            text, n, nf, dense, prows = _portion_table(db, portions[db], keep)
            name = f"{prefix}_Portions"
            if name in names:
                members[f"{name}.tsv"] = text
                print(f"  {name}.tsv ({db}): {n} portions of {nf} foods, {dense} with a "
                      f"household density")
            name = f"{prefix}_Household_Density"
            if name in names:
                dtext, nd = _household_density_table(prows)
                members[f"{name}.tsv"] = dtext
                print(f"  {name}.tsv ({db}): {nd} foods with a household density, "
                      f"of {nf} with portions")
    if "USDA_NRF" in wanted:
        text, n, c = _retention_table(key, source, zip_path, enums)
        if text:
            members["USDA_NRF.tsv"] = text
            print(f"  USDA_NRF.tsv (USDA nutrient retention factors): {n} retention "
                  f"codes, {c} nutrients")
    for name in wanted:
        if name not in _DATA_TABLES:
            print(f"  Warning: data_tables: '{name}' is not one of {', '.join(_DATA_TABLES)}",
                  file=sys.stderr)
    if members:
        write_zip_members(members, zip_path)
        print(f"  Wrote {', '.join(members)} into {zip_path}")


def _fetch_retention(key, source):
    """Download retn06.txt into sources/{key}.zip; keep the copy there on failure."""
    url = source.get("retention_factors_url") or RETENTION_URL
    try:
        data = _http_get(url, timeout=120)
    except Exception as e:
        print(f"  Error fetching {url}: {e}\n  Manual workaround: download it and set "
              f"retention_factors_file: path/to/retn06.txt", file=sys.stderr)
        return
    write_zip_members({_RETENTION_MEMBER: data.decode("latin-1")}, f"sources/{key}.zip")
    print(f"  Saved {_RETENTION_MEMBER} into sources/{key}.zip")


# Enum builders available to this source, in output order.
_ENUM_BUILDERS = {
    "USDA_FDC_Nutrient": _build_usda_nutrient,
    "USDA_SR_Nutrient": _build_usda_sr_nutrient,
    "CDNO_Nutrient": _build_cdno_nutrient,
    "USDA_Food_Category": _build_usda_food_category,
    "USDA_FDC_Derivation": _build_usda_derivation,
    "USDA_Single_Taxon_Food": _build_usda_single_taxon,
    "USDA_Multi_Component_Food": _build_usda_multi_component,
    "Reference_Enumeration": _build_reference_enumeration,
}


def _write_review(key, review):
    path = f"sources/{key}_nutrient_classification.tsv"
    cols = ["id", "name", "unit_name", "nutrient_nbr", "rank", "branch", "group", "rule"]
    border = {b: i for i, b in enumerate(_NUTRIENT_BRANCHES)}
    gorder = {g: i for i, g in enumerate(sorted(_NUTRIENT_GROUPS))}
    review = sorted(review, key=lambda r: (border.get(r["branch"], 9), gorder.get(r["group"], 99),
                                           _natural_key(r["name"])))
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(review)
    print(f"  Wrote classification review table {path}")


_CLASS_NAME = "USDAFDCReferenceTerms"
_CLASS_TITLE = "USDA FDC Reference Terms"


def _slots_mode(source, config_file):
    """The entry's slots: directive, else the top-level one ("automatic" = "all")."""
    mode = source.get("slots")
    if not mode:
        try:
            with open(config_file) as f:
                mode = (yaml.safe_load(f) or {}).get("slots")
        except OSError:
            mode = None
    return "all" if mode == "automatic" else mode


def process_usda_fdc_source(key, source, config_file=MENU_CONFIG, locales=None):
    """Build sources/{key}.yaml from the FDC tables in sources/{key}.zip."""
    zip_path = f"sources/{key}.zip"
    if not os.path.exists(zip_path):
        print(f"Skipping {key}: {zip_path} not found — run -f {key} to fetch first",
              file=sys.stderr)
        return

    wanted = _wanted_enums(source)
    enums = {}
    for enum_name in wanted:
        builder = _ENUM_BUILDERS.get(enum_name)
        if not builder:
            print(f"  Warning: {key} has no builder for enum '{enum_name}'", file=sys.stderr)
            continue
        enum_key, enum, review = builder(key, source, zip_path)
        if enum_key:
            enums[enum_key] = enum
        if enum_name == "USDA_FDC_Nutrient" and review:
            _write_review(key, review)
        if enum_name == "CDNO_Nutrient" and review:
            _write_cdno_review(key, review)
        if enum_name == "USDA_Single_Taxon_Food" and review:
            _write_single_taxon_review(key, review)

    _write_data_tables(key, source, enums)

    schema = make_config_schema(
        id=_zip_url(source) or FDC_DOWNLOAD_PAGE,
        name=key,
        title=source.get("title") or _SOURCE_TITLE,
        description=source.get("description") or _SOURCE_DESCRIPTION,
        version=source.get("version") or "",
        prefixes={**_CHEBI_PREFIXES,
                  **({"USDA_SR_Nutrient": _FDC_PREFIXES["USDA_SR_Nutrient"]}
                     if "USDA_FDC_Nutrient" in enums else {}),
                  **({"USDA_FDC_Nutrient": _FDC_PREFIXES["USDA_FDC_Nutrient"]}
                     if "USDA_SR_Nutrient" in enums or "CDNO_Nutrient" in enums else {}),
                  **(_CDNO_PREFIXES if "CDNO_Nutrient" in enums else {}),
                  **(_FOODON_PREFIXES if ("USDA_Single_Taxon_Food" in enums
                                          or "USDA_Multi_Component_Food" in enums) else {}),
                  **(_ETB_PREFIXES if ("USDA_Single_Taxon_Food" in enums
                                       or "USDA_Multi_Component_Food" in enums) else {}),
                  **(_REFERENCE_PREFIXES if "Reference_Enumeration" in enums else {}),
                  **{k: v for k, v in (source.get("prefix_dict") or {}).items()
                     if k in _FDC_PREFIXES and (
                         (k == "USDA_SR_Nutrient" and "USDA_FDC_Nutrient" in enums)
                         or (k == "USDA_FDC_Nutrient" and ("USDA_SR_Nutrient" in enums
                                                      or "CDNO_Nutrient" in enums)))}},
        enums=enums,
    )
    # Meanings and mappings can name OBO terms the prefix lists above leave
    # out (CDNO's ash is ENVO:02000090); declare each such OBO prefix.
    for p_ in sorted(_curie_prefixes(enums) - set(schema["prefixes"])):
        if p_ in _OBO_PREFIXES:
            schema["prefixes"][p_] = f"http://purl.obolibrary.org/obo/{p_}_"
    if _slots_mode(source, config_file) in ("all", "enums"):
        # Name the source class here so "USDA" keeps its capitals; the generic
        # name derived from the key would be UsdaFdcReferenceTerms.  -c's
        # auto-slots step keeps this tree_root class and fills in its slots.
        schema["classes"] = {_CLASS_NAME: {
            "name": _CLASS_NAME,
            "title": source.get("class_title") or _CLASS_TITLE,
            "description": schema.get("description") or "",
            "tree_root": True,
            "slots": [],
        }}
    yaml_path = f"sources/{key}.yaml"
    with open(yaml_path, "w", encoding="utf-8") as f:
        yaml.dump(schema, f, Dumper=IndentedDumper, default_flow_style=False, sort_keys=False)
    print(f"  Written {len(enums)} enum(s) to {yaml_path}")
    # -b only syncs prefixes named in PV meanings or in the config entry's
    # prefixes: key, so record them there; mapping CURIEs such as
    # USDA_SR_Nutrient:513 in exact_mappings then resolve in schema.yaml.
    update_source_config(key, {"prefixes": dict(schema["prefixes"])}, config_file)


# ---------------------------------------------------------------------------
# -a detection
# ---------------------------------------------------------------------------

def _is_fdc_url(url):
    return bool(
        re.search(r'fdc\.nal\.usda\.gov/(download-datasets|fdc-datasets/)', url, re.I)
        or (_ZIP_NAME_RE.search(url) and url.lower().endswith(".zip"))
    )


def match_usda_fdc(url, config_file=MENU_CONFIG):
    """Return True if *url* is an FDC Foundation Foods source and was handled.

    Accepts:
        https://fdc.nal.usda.gov/download-datasets            (picks the newest CSV release)
        https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_foundation_food_csv_2026-10-29.zip
        path/to/FoodData_Central_foundation_food_csv_2026-10-29.zip   (a zip downloaded by hand)
    """
    if not _is_fdc_url(url):
        return False

    with open(config_file) as f:
        config = yaml.safe_load(f) or {}
    if SOURCE_KEY in config.get("sources", {}):
        print(f"  Skipping {url}: source key '{SOURCE_KEY}' already exists in {config_file}",
              flush=True)
        return True

    os.makedirs("sources", exist_ok=True)
    zip_path = f"sources/{SOURCE_KEY}.zip"

    if os.path.exists(url):                       # local zip downloaded by hand
        if not zipfile.is_zipfile(url):
            print(f"  Error: {url} is not a zip file", file=sys.stderr)
            return True
        shutil.copyfile(url, zip_path)
        zip_url = f"{_FDC_DATASET_BASE}{os.path.basename(url)}"
    else:
        zip_url = url
        if not url.lower().endswith(".zip"):
            try:
                zip_url = _latest_zip_url(url)
            except Exception as e:
                print(f"  Error reading {url}: {e}", file=sys.stderr)
                return True
            if not zip_url:
                print(f"  No Foundation Foods CSV zip link found on {url}", file=sys.stderr)
                return True
        if not _download_zip(zip_url, zip_path):
            print(
                "  Manual workaround: download the Foundation Foods CSV zip from\n"
                f"    {FDC_DOWNLOAD_PAGE}\n"
                "  and run:  python term_harvester.py -a path/to/that.zip",
                file=sys.stderr,
            )
            return True

    entry = make_source_entry(
        SOURCE_KEY, zip_url, CONTENT_TYPE, "zip",
        title=_SOURCE_TITLE,
        version=_release_date(zip_url),
        description=_SOURCE_DESCRIPTION,
    )
    entry["see_also"] = FDC_DOWNLOAD_PAGE
    entry["enums"] = list(_ENUM_BUILDERS)
    entry["branches"] = list(_NUTRIENT_BRANCHES)
    entry["cdno_url"] = CDNO_OWL_URL
    entry["single_taxon_url"] = SINGLE_TAXON_URL
    # slots: all makes -c add one menu slot per enum (and a source class), and
    # -b gather them into the demo SlotLibrary class.
    entry["slots"] = "all"
    entry["prefix_dict"] = {**_CHEBI_PREFIXES, **_FDC_PREFIXES, **_CDNO_PREFIXES,
                            **_FOODON_PREFIXES, **_ETB_PREFIXES,
                            **_REFERENCE_PREFIXES}

    _fetch_cdno(SOURCE_KEY, entry)        # for the CDNO_Nutrient enum; -f retries on failure
    _fetch_single_taxon(SOURCE_KEY, entry)    # for the mapping sheet enums

    config.setdefault("sources", {})[SOURCE_KEY] = entry
    write_config(config, config_file)
    print(f"  Added '{SOURCE_KEY}' to {config_file}")

    process_usda_fdc_source(SOURCE_KEY, entry)
    return True
