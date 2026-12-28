"""FAO ASFIS List of Species for Fishery Statistics Purposes (ASFIS) source for
term_harvester.py.

ASFIS is FAO's list of the ~14,000 aquatic species items (fishes,
crustaceans, molluscs, aquatic mammals, other aquatic animals and plants) that
fishery and aquaculture statistics are reported for.  FAO's folder of ASFIS files,
https://www.fao.org/fishery/static/ASFIS/, holds the current list,
ASFIS_sp.zip (a CSV and an Excel copy of the same table,
ASFIS_sp_<year>.<n>.csv), each release's own zip (ASFIS_sp_2025.zip,
ASFIS_sp_2026.1.zip, ...) and the reference PDFs.

-a takes the word ASFIS, the folder URL or ASFIS_sp.zip's URL (source key
ASFIS), a release's zip URL (key ASFIS_<release>: ASFIS_2025, ASFIS_2026_1,
so releases sit side by side), or a saved copy of any of these.  The
hierarchy below follows the 12-digit taxonomic code of the 2024 and later
releases; -c warns when a table's codes are laid out otherwise.  Its columns:

  ISSCAAP_Group      ISSCAAP group code (11 .. 94), a commercial grouping
  Taxonomic_Code     12-digit code, a few with 3 more digits (see below)
  Alpha3_Code        the item's permanent 3-letter code (COD), unique
  Scientific_Name    species, "Genus spp", family, order or aggregate name
  English_name ... Russian_name   common names in six languages
  Author, Family, Order or higher taxa, FishStat_Data (YES/NO)

Hierarchy
---------
ASFIS's own hierarchy is its taxonomic code: digit 1 the functional group
(1 Pisces, 2 Crustacea, 3 Mollusca, 4 Mammalia, 5 Amphibia, Reptilia, Aves,
6 Invertebrata aquatica, 7 Plantae aquaticae), digits 2-4 the order or other
higher taxon, 5-7 the family, 8-10 the genus, 11-12 the species.  An item at
a higher level has X in the lower places (1400021042XX "Ictiobus spp",
1400021XXXXX "Catostomidae", 1410XXXXXXXX "Siluriformes").  A few items
(hybrids, multi-taxon aggregates, items split across ISSCAAP groups) carry
three more digits after their 12-digit position (1601021514XX001
"Oreochromis aureus x O. niloticus") and sit under the item or group at
that position.

-c writes one enum.  Each ASFIS item is keyed by its 3-alpha code as a
CURIE, asfis:COD (prefix asfis: https://www.fao.org/fishery/species/, FAO's
pages for the items, which want the code in lower case), with
every item `is_a` the group above it: species > genus > family > order >
functional group.  Where ASFIS
has no item of its own for a genus, family, order or group, that level is
added keyed by its name (Carpiodes, Gadidae; an order by its most specific
taxon, Brachyura, or its whole ASFIS name, Pisces_Miscellanea; a group by
its Latin name, Pisces) so the tree is complete.  An added level has no
3-alpha code and carries annotation asfis_level "<level> (no ASFIS item)"
and its padded taxonomic code (1480051XXXXX); a name used twice gets
"_<code>" added.
ISSCAAP groups (ISSCAAP_32 "Cods, hakes, haddocks") under their divisions
(ISSCAAP_3 "Marine fishes") are a second, commercial grouping: each item
lists its ISSCAAP group in `mixins`.

include.concepts / minus.concepts name branches by value key (asfis:GAD, the
name key of an added level such as Pisces for all fishes,
or ISSCAAP_3 for the marine fishes); each keeps or drops everything under it
by is_a or mixins (and include keeps the groups above).  Like US_CFR's, these
are applied at -c, not at -b.

Each item: title = scientific name; aliases = its English common name (the
default language); annotations taxonomic_code, asfis_level, fishstat_data
(true / false: whether FAO's FishStat holds statistics for the item) and,
only where no NCBITaxon term names it, author; meaning = its NCBITaxon term
where the scientific name matches one (see below), otherwise broad_mappings
to the NCBITaxon term of the nearest group above that has one.

Other languages: for each language in the entry's locales: (else the config
file's top-level locales:) that ASFIS has names for (fr, es, ar, zh, ru),
-c (also run by -a and -f) writes extensions.locales.<lang>, giving each
item's common name in that language as its aliases.

NCBITaxon matching
------------------
The ASFIS to NCBITaxon mappings come from an SSSOM file,
source_asfis_ncbitaxon.sssom.tsv beside this module (config
`ncbitaxon_mapping:` names another).  `build_ncbitaxon_mappings` makes it
from an NCBITaxon OBO file (the OBO Foundry build, ncbitaxon.obo or
ncbitaxon.obo.gz from https://github.com/obophenotype/ncbitaxon/releases):
the cleaned scientific name (subgenus, "spp" and "(=...)" notes dropped) is
looked up among NCBITaxon names, then among NCBITaxon scientific synonyms; a
hit must lie in the functional group's clade (Chordata, Arthropoda,
Mollusca, Metazoa; plants not in Metazoa) and, for species and genera, have
a fitting rank.  Hybrids and multi-taxon aggregates get no exact match.  A
config `ncbitaxon:` (path or URL of the OBO file) makes -f rebuild the
mapping into sources/{key}_ncbitaxon.sssom.tsv, which -c then prefers.

From the command line (from the term-harvester folder):

  python sources/source_asfis.py --asfis ASFIS_sp.zip \\
      --ncbitaxon ncbitaxon.obo.gz --out sources/source_asfis_ncbitaxon.sssom.tsv

  python sources/source_asfis.py --asfis ASFIS_sp.zip \\
      --ncbitaxon-mapping sources/source_asfis_ncbitaxon.sssom.tsv \\
      --foodon FOODON_Reference_Ingredient.zip \\
      --foodon-out sources/source_asfis_foodon.sssom.tsv

The second writes a comparison of ASFIS items and groups with FoodOn classes
(FoodOn's own ASFIS cross-references, shared NCBITaxon taxa, and FoodOn
category labels or synonyms that equal an ASFIS family, genus or order
name).  It is a review file; the enum does not use it.

Public API used by term_harvester.py:
    process_asfis_source(key, source, config_file=MENU_CONFIG, locales=None)
    fetch_asfis_source(key, source, config_file)
    match_asfis(url, config_file)
"""

import collections
import csv
import datetime
import gzip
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

CONTENT_TYPE = "ASFIS"
DEFAULT_KEY = "ASFIS"
# FAO's folder of ASFIS files: the current list (ASFIS_sp.zip), each release
# (ASFIS_sp_2025.zip, ASFIS_sp_2026.1.zip, ASFIS_sp_2022_Rev1.zip, ...) and
# the reference and structure PDFs.
FOLDER_URL = "https://www.fao.org/fishery/static/ASFIS/"
DEFAULT_URL = FOLDER_URL + "ASFIS_sp.zip"
HOME_PAGE = "https://www.fao.org/fishery/collection/asfis/en"
_MODULE_DIR = os.path.dirname(os.path.abspath(__file__))
NCBITAXON_MAPPING = os.path.join(_MODULE_DIR, "source_asfis_ncbitaxon.sssom.tsv")
_URL_RE = re.compile(r"^https?://(?:www\.)?fao\.org/fishery/static/ASFIS/[^/]*\.zip$",
                     re.IGNORECASE)
_FOLDER_RE = re.compile(r"^https?://(?:www\.)?fao\.org/fishery/static/ASFIS/?$", re.IGNORECASE)
_RELEASE_ZIP_RE = re.compile(r"ASFIS_sp_([\w.\-]+)\.zip$", re.IGNORECASE)
_CSV_RE = re.compile(r"ASFIS_sp_(\d{4}(?:\.\d+)?)\.(?:csv|txt)$", re.IGNORECASE)

# FAO's Species pages are addressed by the 3-alpha code:
# https://www.fao.org/fishery/species/cod (opens .../cod/en).  ASFIS items
# are keyed by the code as ASFIS writes it, asfis:COD (Damion's choice); FAO's
# site wants it in lower case (/COD is not found), so a link built from the
# CURIE needs the local part lower-cased.
SPECIES_PAGE = "https://www.fao.org/fishery/species/"
PREFIXES = {
    "asfis": SPECIES_PAGE,
    "NCBITaxon": "http://purl.obolibrary.org/obo/NCBITaxon_",
}
# Added levels (no ASFIS item, keyed by name) have no FAO page; in the SSSOM
# files their subject is asfis_group:<key>, which expands to FAO's species
# search for that name.
ASFIS_PREFIX = {"asfis": SPECIES_PAGE, "asfis_group": SPECIES_PAGE + "en?q="}


def item_key(code):
    """asfis:COD for 3-alpha code COD."""
    return f"asfis:{code.strip().upper()}"


def sssom_id(key):
    """SSSOM subject id of an enum key: asfis:COD as is, an added level's
    name as asfis_group:Gadidae."""
    return key if key.startswith("asfis:") else f"asfis_group:{key}"


def key_of(subject_id):
    """The enum key an SSSOM subject id stands for (inverse of sssom_id)."""
    return subject_id[12:] if subject_id.startswith("asfis_group:") else subject_id

# Functional groups, digit 1 of the taxonomic code.
GROUPS = {
    "1": "Pisces (fishes)",
    "2": "Crustacea (crustaceans)",
    "3": "Mollusca (molluscs)",
    "4": "Mammalia (aquatic mammals)",
    "5": "Amphibia, Reptilia, Aves (amphibians, reptiles and birds)",
    "6": "Invertebrata aquatica (aquatic invertebrates)",
    "7": "Plantae aquaticae (aquatic plants)",
}
# NCBITaxon clade an item of each functional group must lie in; "!" = not in.
_GROUP_CLADES = {
    "1": ("7711",), "4": ("7711",), "5": ("7711",),   # Chordata
    "2": ("6656",),                                   # Arthropoda
    "3": ("6447",),                                   # Mollusca
    "6": ("33208",),                                  # Metazoa
    "7": ("!33208",),                                 # anything but Metazoa
}

# ISSCAAP (International Standard Statistical Classification of Aquatic
# Animals and Plants), FAO ASFIS/ISSCAAP.pdf; division 9 group names checked
# against the ASFIS items in each group (91 Phaeophyceae ... 94 others).
ISSCAAP_DIVISIONS = {
    "1": "Freshwater fishes", "2": "Diadromous fishes", "3": "Marine fishes",
    "4": "Crustaceans", "5": "Molluscs",
    "6": "Whales, seals and other aquatic mammals",
    "7": "Miscellaneous aquatic animals",
    "8": "Miscellaneous aquatic animal products", "9": "Aquatic plants",
}
ISSCAAP_GROUPS = {
    "11": "Carps, barbels and other cyprinids", "12": "Tilapias and other cichlids",
    "13": "Miscellaneous freshwater fishes", "21": "Sturgeons, paddlefishes",
    "22": "River eels", "23": "Salmons, trouts, smelts", "24": "Shads",
    "25": "Miscellaneous diadromous fishes", "31": "Flounders, halibuts, soles",
    "32": "Cods, hakes, haddocks", "33": "Miscellaneous coastal fishes",
    "34": "Miscellaneous demersal fishes", "35": "Herrings, sardines, anchovies",
    "36": "Tunas, bonitos, billfishes", "37": "Miscellaneous pelagic fishes",
    "38": "Sharks, rays, chimaeras", "39": "Marine fishes not identified",
    "41": "Freshwater crustaceans", "42": "Crabs, sea-spiders",
    "43": "Lobsters, spiny-rock lobsters", "44": "King crabs, squat-lobsters",
    "45": "Shrimps, prawns", "46": "Krill, planktonic crustaceans",
    "47": "Miscellaneous marine crustaceans", "51": "Freshwater molluscs",
    "52": "Abalones, winkles, conchs", "53": "Oysters", "54": "Mussels",
    "55": "Scallops, pectens", "56": "Clams, cockles, arkshells",
    "57": "Squids, cuttlefishes, octopuses", "58": "Miscellaneous marine molluscs",
    "61": "Blue-whales, fin-whales", "62": "Sperm-whales, pilot-whales",
    "63": "Eared seals, hair seals, walruses", "64": "Miscellaneous aquatic mammals",
    "71": "Frogs and other amphibians", "72": "Turtles",
    "73": "Crocodiles and alligators", "74": "Sea-squirts and other tunicates",
    "75": "Horseshoe crabs and other arachnoids",
    "76": "Sea-urchins and other echinoderms", "77": "Miscellaneous aquatic invertebrates",
    "81": "Pearls, mother-of-pearl, shells", "82": "Corals", "83": "Sponges",
    "91": "Brown seaweeds", "92": "Red seaweeds", "93": "Green seaweeds",
    "94": "Miscellaneous aquatic plants",
}

_LANG_COLUMNS = (("English_name", "en"), ("French_name", "fr"),
                 ("Spanish_name", "es"), ("Arabic_name", "ar"),
                 ("Chinese_name", "zh"), ("Russian_name", "ru"))
_ORDER_COL = "Order or higher taxa"


# ---------------------------------------------------------------------------
# Reading the ASFIS table
# ---------------------------------------------------------------------------

def _clean_row(r):
    """Strip header and cell whitespace ("ISSCAAP_Group " has a trailing space);
    older releases' column names are mapped to the current ones."""
    out = {(k or "").strip(): (v or "").strip() for k, v in r.items()}
    for old, new in (("ISSCAAP", "ISSCAAP_Group"), ("TAXOCODE", "Taxonomic_Code"),
                     ("3A_CODE", "Alpha3_Code"), ("Scientific_name", "Scientific_Name"),
                     ("Order", _ORDER_COL), ("Stats_data", "FishStat_Data")):
        if old in out and new not in out:
            out[new] = out.pop(old)
    return out


def _find_table(names):
    """The ASFIS table's member name among *names* (CSV preferred), or None."""
    for ext in (".csv", ".txt"):
        hits = sorted(n for n in names if n.lower().endswith(ext)
                      and "asfis" in os.path.basename(n).lower())
        if hits:
            return hits[-1]
    return None


def read_asfis(path):
    """(rows, version) from an ASFIS zip, CSV or TXT file.  Version is the
    release in the table's file name ("2026.1"), or ""."""
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            name = _find_table(z.namelist())
            if not name:
                raise ValueError(f"{path} holds no ASFIS_sp_*.csv table")
            data = z.read(name)
    else:
        name = path
        with open(path, "rb") as f:
            data = f.read()
    text = data.decode("utf-8-sig", errors="replace")
    first = text.split("\n", 1)[0]
    delim = "\t" if first.count("\t") > first.count(",") else ","
    rows = [_clean_row(r) for r in csv.DictReader(io.StringIO(text), delimiter=delim)]
    rows = [r for r in rows if r.get("Alpha3_Code") and r.get("Taxonomic_Code")]
    m = _CSV_RE.search(os.path.basename(name))
    return rows, (m.group(1) if m else "")


def _is_asfis_table(path):
    try:
        rows, _ = read_asfis(path)
    except Exception:
        return False
    return bool(rows)


# ---------------------------------------------------------------------------
# Taxonomic code levels
# ---------------------------------------------------------------------------

_LEVEL_WIDTH = {"group": 1, "order": 4, "family": 7, "genus": 10, "species": 12}
_PARENT_LEVEL = {"species": "genus", "genus": "family", "family": "order",
                 "order": "group"}


def code_level(code):
    """Level of a 12-digit position: species, genus, family, order or group."""
    c = code[:12]
    for level, width in (("group", 1), ("order", 4), ("family", 7), ("genus", 10)):
        if "X" not in c[:width] and set(c[width:]) == {"X"}:
            return level
    return "species"


def pad(prefix):
    """1400021 -> 1400021XXXXX (the taxonomic code of a level's own item)."""
    return prefix + "X" * (12 - len(prefix))


def _title_case(name):
    """CYPRINIFORMES -> Cypriniformes; DECAPODA (PLEOCYEMATA) BRACHYURA ->
    Decapoda (Pleocyemata) Brachyura."""
    return re.sub(r"[A-Za-z]+", lambda m: m.group(0).capitalize(), name)


def taxon_name(sci):
    """The one taxon name an ASFIS scientific name stands for, or None for a
    hybrid or multi-taxon aggregate.

    Gadus morhua -> Gadus morhua; Penaeus (Melicertus) kerathurus ->
    Penaeus kerathurus; Ictiobus spp -> Ictiobus; Siluriformes (=Siluroidei)
    -> Siluriformes; Plectorhinchus pica (formerly P. picus) -> Plectorhinchus
    pica; Alosa alosa, A. fallax -> None; Morone chrysops x M. saxatilis -> None.
    """
    s = re.sub(r"\s+\((?:=|ex |formerly ).*?\)", "", sci).strip()
    s = re.sub(r"^([A-Z][a-z]+) \([A-Z][a-z]+\) ", r"\1 ", s)       # subgenus
    if re.search(r",| x | × | or |\band\b", s):
        return None
    s = re.sub(r"\s+\(.*\)$", "", s)                                 # "Percoidei (Perciformes)"
    s = re.sub(r"\s+spp\.?$", "", s)
    if re.fullmatch(r"[A-Z][a-z]+(?: [a-z][a-z\-]+){0,2}", s):
        return s
    return None


def order_taxon(order_name):
    """The most specific taxon an "Order or higher taxa" value names:
    DECAPODA (PLEOCYEMATA) BRACHYURA -> Brachyura, CARANGIFORMES
    (PLEURONECTOIDEI) -> Pleuronectoidei, BIVALVIA -> Bivalvia; None for
    miscellanea, "others" and English groupings (CEPHALOPODA (SQUIDS)), which
    are only part of a taxon."""
    o = order_name.strip()
    if re.search(r"\b(?:MISCELLANEA|MISCELL|OTHERS)\b", o):
        return None
    m = re.fullmatch(r"([A-Z]+)(?: \(([A-Z ]+)\))?(?: ([A-Z]+))?", o)
    if not m:
        return None
    if m.group(2) and (" " in m.group(2) or _ENGLISH_GROUP_RE.search(m.group(2))):
        return None
    for part in (m.group(3), m.group(2), m.group(1)):
        if part:
            return part.capitalize()
    return None


_ENGLISH_GROUP_RE = re.compile(r"(?:FISHES|SQUIDS|OCTOPODS|NAUTILUSES)$")


def name_key(text):
    """A key from a name: Gadidae -> Gadidae; Pisces Miscellanea ->
    Pisces_Miscellanea; Amphibia, Reptilia, Aves -> Amphibia_Reptilia_Aves."""
    return re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_")


class Node:
    __slots__ = ("key", "code", "level", "title", "row", "parent", "taxon")

    def __init__(self, key, code, level, title, row=None, taxon=None):
        self.key, self.code, self.level, self.title = key, code, level, title
        self.row, self.parent, self.taxon = row, None, taxon


def build_tree(rows):
    """{key: Node} for every ASFIS item and every group level above it; items
    keyed by Alpha3_Code, added levels by name (see name_key)."""
    by12 = {r["Taxonomic_Code"]: r for r in rows if len(r["Taxonomic_Code"]) == 12}
    genus_names = collections.defaultdict(collections.Counter)
    family_names, order_names = {}, {}
    for r in rows:
        c = r["Taxonomic_Code"]
        if r.get("Family") and "X" not in c[:7]:
            family_names.setdefault(c[:7], r["Family"])
        if r.get(_ORDER_COL):
            order_names.setdefault(c[:4], r[_ORDER_COL])
        if len(c) == 12 and code_level(c) == "species":
            t = taxon_name(r["Scientific_Name"])
            if t:
                genus_names[c[:10]][t.split()[0]] += 1

    nodes = {}
    at_code = {}                       # padded 12-digit code -> node key

    def level_node(prefix, level):
        code = pad(prefix)
        if code in at_code:
            return at_code[code]
        if code in by12:               # ASFIS has its own item there
            r = by12[code]
            key = item_key(r["Alpha3_Code"])
            nodes[key] = Node(key, code, level, r["Scientific_Name"], r,
                              taxon_name(r["Scientific_Name"]))
        else:
            if level == "group":
                title, taxon = GROUPS.get(prefix, f"Group {prefix}"), None
                key = name_key(title.split(" (")[0])
            elif level == "order":
                o = order_names.get(prefix, "")
                title, taxon = (_title_case(o) or code), order_taxon(o)
                key = taxon or name_key(title)
            elif level == "family":
                f = family_names.get(prefix, "")
                title = taxon = (f.capitalize() if f else None)
                title = key = title or code
            else:
                names = genus_names.get(prefix)
                taxon = names.most_common(1)[0][0] if names else None
                title = key = taxon or code
            if not key or key in nodes:          # a name used twice: add the code
                key = f"{key}_{code}" if key else code
            nodes[key] = Node(key, code, level, title, None, taxon)
        at_code[code] = key
        if level != "group":
            plevel = _PARENT_LEVEL[level]
            nodes[key].parent = level_node(prefix[:_LEVEL_WIDTH[plevel]], plevel)
        return key

    for r in rows:
        c = r["Taxonomic_Code"]
        lvl = code_level(c)
        if len(c) == 12:
            level_node(c[:_LEVEL_WIDTH[lvl]], lvl)
        else:                           # 15 digits: under the node at its position
            key = item_key(r["Alpha3_Code"])
            node = Node(key, c, "aggregate", r["Scientific_Name"], r,
                        taxon_name(r["Scientific_Name"]))
            node.parent = level_node(c[:_LEVEL_WIDTH[lvl]], lvl)
            nodes[key] = node
    # Species items whose names are hybrids or aggregates
    for n in nodes.values():
        if n.row and n.level == "species" and not n.taxon:
            n.level = "aggregate"
    return nodes


# ---------------------------------------------------------------------------
# NCBITaxon
# ---------------------------------------------------------------------------

_NCBI_SYNONYM_TYPES = {"synonym", "equivalent_name", "genbank_synonym",
                       "anamorph", "genbank_anamorph", "teleomorph"}
_RANKS_OK = {
    "species": {"species", "subspecies", "varietas", "forma", "species group"},
    "genus": {"genus", "subgenus"},
}


def _open_text(path_or_url):
    if re.match(r"^https?://", path_or_url):
        req = urllib.request.Request(path_or_url, headers=BROWSER_HEADERS)
        data = urllib.request.urlopen(req, timeout=600).read()
        raw = io.BytesIO(data)
        if path_or_url.endswith(".gz"):
            return io.TextIOWrapper(gzip.GzipFile(fileobj=raw), encoding="utf-8")
        return io.TextIOWrapper(raw, encoding="utf-8")
    if path_or_url.endswith(".gz"):
        return gzip.open(path_or_url, "rt", encoding="utf-8")
    return open(path_or_url, encoding="utf-8")


class NCBITaxon:
    """Names, synonyms, ranks and parents read from an NCBITaxon OBO file,
    keeping names only for the taxon names asked for."""

    _SYN_RE = re.compile(r'^synonym: "((?:[^"\\]|\\.)*)" \w+ (\S+)')

    def __init__(self, path, wanted):
        wanted = {w.lower() for w in wanted}
        self.parent, self.rank, self.name = {}, {}, {}
        self.by_name = collections.defaultdict(list)
        self.by_synonym = collections.defaultdict(list)
        self.version = ""
        tid = None
        with _open_text(path) as f:
            for line in f:
                if line.startswith("data-version:"):
                    self.version = line.split(":", 1)[1].strip()
                elif line.startswith("id: NCBITaxon:"):
                    tid = line[14:].strip()
                elif tid is None:
                    continue
                elif line.startswith("name: "):
                    n = line[6:].strip()
                    if n.lower() in wanted:
                        self.name[tid] = n
                        self.by_name[n.lower()].append(tid)
                elif line.startswith("is_a: NCBITaxon:"):
                    self.parent[tid] = line[16:].split()[0]
                elif line.startswith("property_value: has_rank NCBITaxon:"):
                    self.rank[tid] = sys.intern(line[35:].strip())
                elif line.startswith("synonym: "):
                    m = self._SYN_RE.match(line)
                    if m and m.group(2) in _NCBI_SYNONYM_TYPES \
                            and m.group(1).lower() in wanted:
                        self.by_synonym[m.group(1).lower()].append((tid, m.group(2)))
                elif line.startswith("[Typedef]"):
                    tid = None

    def ancestors(self, tid):
        seen = []
        while tid in self.parent and len(seen) < 100:
            tid = self.parent[tid]
            seen.append(tid)
        return seen

    def in_clade(self, tid, clades):
        anc = set(self.ancestors(tid)) | {tid}
        for c in clades:
            if c.startswith("!"):
                if c[1:] in anc:
                    return False
            elif c not in anc:
                return False
        return True


def _match(ncbi, name, group, level):
    """(taxon id, how) for one taxon name, or (None, reason)."""
    clades = _GROUP_CLADES.get(group, ())
    ranks = _RANKS_OK.get(level)
    for how, hits in (("scientific name", [(t, "name") for t in ncbi.by_name.get(name.lower(), [])]),
                      ("synonym", ncbi.by_synonym.get(name.lower(), []))):
        hits = [(t, k) for t, k in hits if ncbi.in_clade(t, clades)]
        if ranks:
            fit = [(t, k) for t, k in hits if ncbi.rank.get(t) in ranks]
            hits = fit or ([] if len(name.split()) > 1 else hits)
        ids = sorted({t for t, _ in hits}, key=int)
        if len(ids) == 1:
            kind = next(k for t, k in hits if t == ids[0])
            return ids[0], (how if how == "scientific name" else f"synonym ({kind})")
        if len(ids) > 1:
            return None, "ambiguous: " + " ".join(f"NCBITaxon:{t}" for t in ids)
    return None, "not found"


SSSOM_COLUMNS = ["subject_id", "subject_label", "predicate_id", "object_id",
                 "object_label", "mapping_justification", "subject_category",
                 "comment"]


def _sssom_header(title, extra_prefixes, version_line):
    lines = [f"# {title}", "# curie_map:"]
    for p, u in {**ASFIS_PREFIX, **extra_prefixes,
                 "semapv": "https://w3id.org/semapv/vocab/",
                 "skos": "http://www.w3.org/2004/02/skos/core#"}.items():
        lines.append(f"#   {p}: {u}")
    if version_line:
        lines.append(f"# comment: {version_line}")
    return "\n".join(lines) + "\n"


def _write_sssom(path, header, rows):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(header)
        w = csv.DictWriter(f, fieldnames=SSSOM_COLUMNS, delimiter="\t",
                           lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def read_sssom(path):
    """SSSOM rows (comment lines skipped), [] when the file is missing."""
    if not path or not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        lines = [ln for ln in f if not ln.startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t"))


def build_ncbitaxon_mappings(nodes, ncbi_path, asfis_version=""):
    """(SSSOM rows, report) mapping every node with a taxon name to NCBITaxon.

    skos:exactMatch for a name (or NCBITaxon scientific synonym) hit in the
    right clade and rank; skos:broadMatch to the nearest group above with an
    exact match, for items with none of their own."""
    wanted = {n.taxon for n in nodes.values() if n.taxon}
    ncbi = NCBITaxon(ncbi_path, wanted)
    exact, why = {}, {}
    for key, n in nodes.items():
        if not n.taxon:
            why[key] = "hybrid or aggregate" if n.row else "no taxon name"
            continue
        tid, how = _match(ncbi, n.taxon, n.code[0], n.level)
        if tid:
            exact[key] = (tid, how)
        else:
            why[key] = how
    rows = []
    for key, n in sorted(nodes.items(), key=lambda kv: kv[1].code):
        subj = sssom_id(key)
        cat = n.level if n.row else f"{n.level} (no ASFIS item)"
        if key in exact:
            tid, how = exact[key]
            note = "" if how == "scientific name" else f"{n.taxon} is an NCBITaxon {how}"
            rows.append({"subject_id": subj, "subject_label": n.title,
                         "predicate_id": "skos:exactMatch",
                         "object_id": f"NCBITaxon:{tid}",
                         "object_label": ncbi.name.get(tid) or n.taxon,
                         "mapping_justification": "semapv:LexicalMatching",
                         "subject_category": cat, "comment": note})
            continue
        p = n.parent
        while p and p not in exact:
            p = nodes[p].parent
        if p:
            tid = exact[p][0]
            rows.append({"subject_id": subj, "subject_label": n.title,
                         "predicate_id": "skos:broadMatch",
                         "object_id": f"NCBITaxon:{tid}",
                         "object_label": ncbi.name.get(tid) or nodes[p].taxon,
                         "mapping_justification": "semapv:MappingChaining",
                         "subject_category": cat,
                         "comment": f"{why.get(key, '')}; via {sssom_id(p)}".lstrip("; ")})
    report = {"ncbitaxon_version": ncbi.version, "exact": exact, "why": why}
    return rows, report


def ncbitaxon_header(ncbi_version, asfis_version):
    return _sssom_header(
        "ASFIS to NCBITaxon mappings (term_harvester source_asfis.py)",
        {"NCBITaxon": PREFIXES["NCBITaxon"]},
        f"ASFIS {asfis_version or '?'}; NCBITaxon {ncbi_version or '?'}; "
        "exact = scientific name or NCBITaxon scientific synonym in the "
        "functional group's clade; broad = nearest ASFIS group above with an "
        "exact match")


def coverage(nodes, rows):
    """{level: (items, exact, broad, none)} for ASFIS items, by level."""
    pred = {key_of(r["subject_id"]): r["predicate_id"] for r in rows}
    out = {}
    for level in ("species", "aggregate", "genus", "family", "order"):
        items = [k for k, n in nodes.items() if n.row and n.level == level]
        ex = sum(1 for k in items if pred.get(k) == "skos:exactMatch")
        br = sum(1 for k in items if pred.get(k) == "skos:broadMatch")
        out[level] = (len(items), ex, br, len(items) - ex - br)
    return out


# ---------------------------------------------------------------------------
# FoodOn comparison
# ---------------------------------------------------------------------------

# FoodOn branches searched for categories named like an ASFIS group: fish,
# crustacean, mollusc and aquatic invertebrate material.
AQUATIC_FOODON_ROOTS = ("FOODON:03000165", "FOODON:00005704", "FOODON:00005702",
                        "FOODON:00005683")
_RANK_SUFFIX_RE = re.compile(r"(?:idae|inae|ini|iformes|oidei|oidea|acea|aceae|ales)$")
_IRI = r"(?:obo:|<http://purl\.obolibrary\.org/obo/)"
_IN_TAXON_RE = re.compile(
    r"^(?:EquivalentClasses|SubClassOf)\(" + _IRI + r"(FOODON_\d+)>? "
    r"(?:ObjectIntersectionOf\(.*?)?ObjectSomeValuesFrom\(" + _IRI +
    r"RO_0002162>? " + _IRI + r"NCBITaxon_(\d+)")
_ASFIS_XREF_RE = re.compile(
    r"hasDbXref>? " + _IRI + r"(FOODON_\d+)>? "
    r"(?:asfis:|<https?://www\.fao\.org/fishery/en/aqspecies/)(\w+)>?\)")


def read_foodon_fish(path):
    """(FoodOn object, {FOODON id: {NCBITaxon id}}, {FOODON id: {ASFIS code}})
    from a FOODON_Reference_Ingredient zip or a folder of FoodOn OFN files."""
    from source_foodon_reference import FoodOn
    fo = FoodOn()
    in_taxon = collections.defaultdict(set)
    xref = collections.defaultdict(set)

    def read(name, text):
        if not text.lstrip().startswith("Prefix("):
            return
        fo.read(name, text)
        for line in text.splitlines():
            m = _IN_TAXON_RE.match(line)
            if m:
                in_taxon["FOODON:" + m.group(1)[7:]].add(m.group(2))
            m = _ASFIS_XREF_RE.search(line)
            if m:
                xref["FOODON:" + m.group(1)[7:]].add(m.group(2).upper())

    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                if n.lower().endswith((".ofn", ".owl")):
                    read(n, z.read(n).decode("utf-8", errors="replace"))
    else:
        for dirpath, dirs, files in os.walk(path):
            dirs[:] = [d for d in dirs if d not in ("tmp", ".git")]
            for fn in files:
                if fn.lower().endswith((".ofn", ".owl")):
                    with open(os.path.join(dirpath, fn), encoding="utf-8",
                              errors="replace") as f:
                        read(fn, f.read())
    return fo, in_taxon, xref


def build_foodon_comparison(nodes, ncbi_rows, foodon_path):
    """(SSSOM rows, report) comparing ASFIS items and groups with FoodOn."""
    fo, in_taxon, xref = read_foodon_fish(foodon_path)
    meaning = {key_of(r["subject_id"]): r["object_id"][10:] for r in ncbi_rows
               if r["predicate_id"] == "skos:exactMatch"}
    by_taxon = collections.defaultdict(set)
    for c, ts in in_taxon.items():
        if c not in fo.deprecated:
            for t in ts:
                by_taxon[t].add(c)
    names = collections.defaultdict(set)              # lower label/synonym -> classes
    for c, lab in fo.label.items():
        if c.startswith("FOODON:") and c not in fo.deprecated:
            names[lab.lower()].add(c)
    for c, syns in fo.synonyms.items():
        if c.startswith("FOODON:") and c not in fo.deprecated:
            for s in syns:
                names[s.lower()].add(c)
    aquatic = set()
    for root in AQUATIC_FOODON_ROOTS:
        aquatic |= fo.descendants(root)

    rows, seen = [], set()

    def add(key, c, pred, just, comment):
        if (key, c) in seen:
            return
        seen.add((key, c))
        n = nodes[key]
        rows.append({"subject_id": sssom_id(key), "subject_label": n.title,
                     "predicate_id": pred, "object_id": c,
                     "object_label": fo.label.get(c, ""),
                     "mapping_justification": just,
                     "subject_category": n.level if n.row else f"{n.level} (no ASFIS item)",
                     "comment": comment})

    code_key = {n.row["Alpha3_Code"].upper(): k for k, n in nodes.items() if n.row}
    xref_unknown, disagree = [], []
    for c, codes in sorted(xref.items()):
        for code in sorted(codes):
            if code in code_key:
                note = "FoodOn hasDbXref to this ASFIS code"
                tid, ft = meaning.get(code_key[code]), in_taxon.get(c)
                if tid and ft and tid not in ft:
                    note += ("; review: FoodOn class is in taxon " +
                             ", ".join(f"NCBITaxon:{t}" for t in sorted(ft)) +
                             f", the ASFIS name matches NCBITaxon:{tid}")
                    disagree.append(code)
                add(code_key[code], c, "skos:exactMatch", "semapv:ManualMappingCuration", note)
            else:
                xref_unknown.append((c, code))

    for key, n in sorted(nodes.items(), key=lambda kv: kv[1].code):
        common = {(n.row or {}).get("English_name", "").lower(), (n.taxon or "").lower(),
                  n.title.lower()} - {""}
        tid = meaning.get(key)
        for c in sorted(by_taxon.get(tid, ())) if tid else ():
            lab = fo.label.get(c, "").lower()
            same = lab in common or bool({s.lower() for s in fo.synonyms.get(c, ())} & common)
            add(key, c, "skos:exactMatch" if same else "skos:relatedMatch",
                "semapv:MappingChaining",
                f"FoodOn class is in taxon NCBITaxon:{tid}, {key}'s NCBITaxon term"
                + ("" if same else "; FoodOn class is a material or part from the taxon"))
        if n.level in ("genus", "family", "order", "group") and n.taxon:
            for c in sorted(names.get(n.taxon.lower(), ())):
                if c not in aquatic:
                    continue
                by_label = fo.label.get(c, "").lower() == n.taxon.lower()
                # A genus name can also be a common word or name ("chela",
                # "ilisha"), so a synonym counts only for names with a rank
                # suffix (Cyprinidae, Cypriniformes, Penaeoidea, ...).
                if not by_label and not _RANK_SUFFIX_RE.search(n.taxon):
                    continue
                if tid and in_taxon.get(c) and tid not in in_taxon[c]:
                    continue
                add(key, c, "skos:exactMatch", "semapv:LexicalMatching",
                    f"FoodOn {'label' if by_label else 'synonym'} equals the "
                    f"{n.level} name {n.taxon}")
    # FoodOn categories against ASFIS groups by membership: the smallest ASFIS
    # group holding every ASFIS item mapped (exactMatch) under the category.
    lexical = {r["object_id"] for r in rows if r["mapping_justification"] == "semapv:LexicalMatching"}
    members = collections.defaultdict(set)
    for r in rows:
        if r["predicate_id"] != "skos:exactMatch" or r["subject_category"] not in ("species", "aggregate"):
            continue
        for a in fo.ancestors(r["object_id"]):
            if a in aquatic and a not in lexical:
                members[a].add(key_of(r["subject_id"]))

    def chain(k):
        out = []
        while k:
            out.append(k)
            k = nodes[k].parent
        return out

    under = collections.Counter()
    for k, n in nodes.items():
        if n.row and n.level in ("species", "aggregate"):
            for a in chain(n.parent):
                under[a] += 1
    for c, keys in sorted(members.items()):
        if len(keys) < 2:
            continue
        chains = [chain(k) for k in keys]
        common = set(chains[0]).intersection(*map(set, chains[1:]))
        lca = next((k for k in chains[0] if k in common), None)
        if not lca or nodes[lca].level == "group":
            continue
        add(lca, c, "skos:narrowMatch", "semapv:MappingChaining",
            f"smallest ASFIS group holding the {len(keys)} ASFIS items mapped "
            f"under this FoodOn class; the group has {under[lca]} species items")
    report = {"xref_classes": len(xref), "xref_unknown": xref_unknown,
              "disagree": disagree,
              "foodon_taxon_classes": len(in_taxon)}
    return rows, report


def foodon_header(asfis_version, foodon_version=""):
    return _sssom_header(
        "ASFIS compared with FoodOn (term_harvester source_asfis.py; review file)",
        {"FOODON": "http://purl.obolibrary.org/obo/FOODON_"},
        f"ASFIS {asfis_version or '?'}; FoodOn {foodon_version or '?'}; exactMatch from FoodOn's own ASFIS "
        "cross-references, FoodOn classes in the same NCBITaxon taxon with the "
        "same name, and FoodOn categories named by an ASFIS group's scientific "
        "name; relatedMatch for FoodOn materials and parts in the same taxon; "
        "narrowMatch from the smallest ASFIS group holding all ASFIS items "
        "mapped under a FoodOn category")


# ---------------------------------------------------------------------------
# Enum
# ---------------------------------------------------------------------------

def _mapping_path(key, source):
    if source.get("ncbitaxon_mapping"):
        return source["ncbitaxon_mapping"]
    local = f"sources/{key}_ncbitaxon.sssom.tsv"
    return local if os.path.exists(local) else NCBITAXON_MAPPING


def build_enum(nodes, mapping_rows):
    """Permissible values for the ASFIS enum."""
    exact = {key_of(r["subject_id"]): r["object_id"] for r in mapping_rows
             if r.get("predicate_id") == "skos:exactMatch"}
    broad = {key_of(r["subject_id"]): r["object_id"] for r in mapping_rows
             if r.get("predicate_id") == "skos:broadMatch"}
    pvs = {}
    for div, title in ISSCAAP_DIVISIONS.items():
        pvs[f"ISSCAAP_{div}"] = {"title": f"ISSCAAP division {div}: {title}",
                                 "annotations": {"asfis_level": "ISSCAAP division"}}
    for grp, title in ISSCAAP_GROUPS.items():
        pvs[f"ISSCAAP_{grp}"] = {"title": f"ISSCAAP group {grp}: {title}",
                                 "is_a": f"ISSCAAP_{grp[0]}",
                                 "annotations": {"asfis_level": "ISSCAAP group"}}

    def depth_key(kv):
        n = kv[1]
        return (n.code, 0 if not n.row else 1)

    node_pvs = {}
    children = {}   # parent_key -> [child_keys], accumulated in code order
    roots = []
    for key, n in sorted(nodes.items(), key=depth_key):
        pv = {"title": n.title}
        if n.parent:
            pv["is_a"] = n.parent
            children.setdefault(n.parent, []).append(key)
        else:
            roots.append(key)
        r = n.row
        if r:
            g = r.get("ISSCAAP_Group", "")
            if g in ISSCAAP_GROUPS:
                pv["mixins"] = [f"ISSCAAP_{g}"]
            if r.get("English_name"):          # the default language, en
                pv["aliases"] = [r["English_name"]]
        if key in exact:
            pv["meaning"] = exact[key]
        elif key in broad:
            pv["broad_mappings"] = [broad[key]]
        ann = {"asfis_level": n.level if r else f"{n.level} (no ASFIS item)",
               "taxonomic_code": n.code}
        if r:
            if r.get("Author") and "meaning" not in pv:   # NCBITaxon names it otherwise
                ann["author"] = r["Author"]
            if r.get("FishStat_Data", "").upper() in ("YES", "NO"):
                ann["fishstat_data"] = r["FishStat_Data"].upper() == "YES"
        pv["annotations"] = ann
        node_pvs[key] = pv

    def _visit(key):
        pvs[key] = node_pvs[key]
        for child in sorted(children.get(key, []),
                            key=lambda k: node_pvs[k]["title"].casefold()):
            _visit(child)

    for key in sorted(roots, key=lambda k: node_pvs[k]["title"].casefold()):
        _visit(key)

    return pvs


def locale_extensions(nodes, pvs, langs, key, source_id, version):
    """extensions.locales for the languages asked for (other than en): each
    ASFIS item's common name in that language as its aliases, under the same
    value key."""
    by_lang = {lang: col for col, lang in _LANG_COLUMNS}
    value = {}
    for lang in langs:
        col = by_lang.get(lang)
        if not col or lang == "en":
            continue
        lang_pvs = {k: {"aliases": [n.row[col]]} for k, n in nodes.items()
                    if n.row and k in pvs and n.row.get(col)}
        if lang_pvs:
            value[lang] = {"id": source_id, "name": key, "version": version,
                           "in_language": lang,
                           "enums": {key: {"permissible_values": lang_pvs}}}
    return {"locales": {"tag": "locales", "value": value}} if value else {}


def _locales(source, locales, config_file):
    """Languages for the locale extensions: the entry's own locales:, else the
    ones -c passes, else the config file's top-level locales:."""
    if source.get("locales"):
        return list(source["locales"])
    if locales:
        return list(locales)
    try:
        with open(config_file) as f:
            return list((yaml.safe_load(f) or {}).get("locales") or [])
    except OSError:
        return []


def filter_branches(pvs, include=(), minus=()):
    """(kept pvs, unknown keys): keep the branches include names (each value
    with everything under it by is_a or mixins, and the values above it),
    then drop those minus names.  With no include everything is kept."""
    include, minus = set(include), set(minus)
    unknown = sorted((include | minus) - set(pvs))
    kids = collections.defaultdict(set)
    for k, pv in pvs.items():
        for p in [pv.get("is_a")] + list(pv.get("mixins") or []):
            if p:
                kids[p].add(k)

    def below(roots):
        seen, stack = set(), [r for r in roots if r in pvs]
        while stack:
            k = stack.pop()
            if k not in seen:
                seen.add(k)
                stack.extend(kids.get(k, ()))
        return seen

    keep = below(include) if include else set(pvs)
    keep -= below(minus)
    for k in list(keep):           # the groups above a kept value, both ways
        stack = [pvs[k].get("is_a")] + list(pvs[k].get("mixins") or [])
        while stack:
            p = stack.pop()
            if p and p in pvs and p not in keep:
                keep.add(p)
                stack.append(pvs[p].get("is_a"))
    out = {}
    for k, pv in pvs.items():
        if k in keep:
            if pv.get("mixins"):
                pv = dict(pv)
                pv["mixins"] = [m for m in pv["mixins"] if m in keep]
                if not pv["mixins"]:
                    del pv["mixins"]
            out[k] = pv
    return out, unknown


def process_asfis_source(key, source, config_file=MENU_CONFIG, locales=None):
    """Write sources/{key}.yaml from sources/{key}.zip and the NCBITaxon mapping."""
    zip_path = f"sources/{key}.zip"
    if not os.path.exists(zip_path):
        print(f"  Skipping {key}: {zip_path} not found - run -f {key} first",
              file=sys.stderr)
        return
    rows, release = read_asfis(zip_path)
    if not rows:
        print(f"  Error: {zip_path} holds no ASFIS rows", file=sys.stderr)
        return
    odd = [r["Taxonomic_Code"] for r in rows if len(r["Taxonomic_Code"]) not in (12, 15)]
    if odd:
        print(f"  Warning: {key}: {len(odd)} taxonomic codes are not 12 (or 15) "
              f"digits long (e.g. {odd[0]}); this module reads the 12-digit "
              "layout of ASFIS 2024 and later, so the hierarchy may be wrong",
              file=sys.stderr)
    nodes = build_tree(rows)
    mpath = _mapping_path(key, source)
    mapping = read_sssom(mpath)
    if not mapping:
        print(f"  Warning: no NCBITaxon mapping file ({mpath}); no meanings",
              file=sys.stderr)
    pvs = build_enum(nodes, mapping)
    include = keys_from_minus((source.get("include") or {}).get("concepts"))
    minus = keys_from_minus((source.get("minus") or {}).get("concepts"))
    if include or minus:
        pvs, unknown = filter_branches(pvs, include, minus)
        if unknown:
            print(f"  {key}: include/minus concepts that match no ASFIS value: "
                  + ", ".join(unknown), file=sys.stderr)
        if include and not pvs:
            print(f"  Error: {key}: nothing left after include.concepts, so "
                  f"sources/{key}.yaml was not written", file=sys.stderr)
            return
    version = str(source.get("version") or release or "")
    schema = make_config_schema(
        id=(source.get("reachable_from") or {}).get("source_ontology") or DEFAULT_URL,
        name=key,
        title=source.get("title") or f"ASFIS List of Species for Fishery Statistics Purposes {version}",
        description=source.get("description") or _DESCRIPTION,
        version=version,
        license="",
        prefixes=dict(PREFIXES),
        enums={key: {
            "title": "ASFIS species items",
            "description": (
                "FAO ASFIS species items keyed asfis:<3-alpha code> (their FAO "
                "species page), under their genus, "
                "family, order and functional group by is_a (ASFIS taxonomic "
                "code), with their ISSCAAP group as mixin; NCBITaxon term as "
                "meaning where the scientific name matches."),
            "permissible_values": pvs}},
    )
    langs = _locales(source, locales, config_file)
    ext = locale_extensions(nodes, pvs, langs, key, schema["id"], version)
    if ext:
        schema["extensions"] = ext
    with open(f"sources/{key}.yaml", "w", encoding="utf-8") as f:
        yaml.dump(schema, f, Dumper=IndentedDumper, default_flow_style=False,
                  sort_keys=False, allow_unicode=True)
    items = sum(1 for k, n in nodes.items() if n.row and k in pvs)
    added = sum(1 for k, n in nodes.items() if not n.row and k in pvs)
    isscaap = sum(1 for k in pvs if k.startswith("ISSCAAP_"))
    with_meaning = sum(1 for k, n in nodes.items()
                       if n.row and k in pvs and "meaning" in pvs[k])
    log_extraction(key, doc_detail=f"ASFIS {version}", count=len(pvs),
                   lang_counts={lang: len(v["enums"][key]["permissible_values"])
                                for lang, v in (ext.get("locales") or {}).get("value", {}).items()})
    print(f"  {items} ASFIS items, {added} added genus/family/order/group levels, "
          f"{isscaap} ISSCAAP values; "
          f"{with_meaning} items with an NCBITaxon meaning "
          f"({os.path.basename(mpath)})")


_DESCRIPTION = (
    "FAO's ASFIS List of Species for Fishery Statistics Purposes: the aquatic "
    "species items (fishes, crustaceans, molluscs, aquatic mammals, other "
    "aquatic animals and plants) that fishery and aquaculture statistics are "
    "reported for, each with its permanent 3-alpha code, taxonomic code, "
    "ISSCAAP group, scientific name and common names.")


# ---------------------------------------------------------------------------
# Fetch (-f) and add (-a)
# ---------------------------------------------------------------------------

def _download(url, zip_path):
    print(f"  Fetching {url} ...")
    try:
        req = urllib.request.Request(url, headers=BROWSER_HEADERS)
        data = urllib.request.urlopen(req, timeout=300).read()
    except Exception as e:
        print(f"  Error fetching {url}: {e}\n  Save it in a browser and run -a "
              f"with the saved file's path.", file=sys.stderr)
        return False
    tmp = zip_path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    if not _is_asfis_table(tmp):
        os.remove(tmp)
        print(f"  Error: {url} is not an ASFIS zip", file=sys.stderr)
        return False
    os.replace(tmp, zip_path)
    return True


def _store_local(path, zip_path):
    """Copy a saved ASFIS zip, or zip a saved CSV/TXT table, into zip_path."""
    os.makedirs(os.path.dirname(zip_path) or ".", exist_ok=True)
    if zipfile.is_zipfile(path):
        with open(path, "rb") as src, open(zip_path, "wb") as dst:
            dst.write(src.read())
    else:
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(path, os.path.basename(path))


def _rebuild_mapping(key, source):
    """When the entry names an NCBITaxon OBO (ncbitaxon:), rebuild
    sources/{key}_ncbitaxon.sssom.tsv from it."""
    obo = source.get("ncbitaxon")
    if not obo:
        return
    rows, release = read_asfis(f"sources/{key}.zip")
    nodes = build_tree(rows)
    print(f"  Reading NCBITaxon from {obo} ...")
    try:
        mrows, rep = build_ncbitaxon_mappings(nodes, obo, release)
    except Exception as e:
        print(f"  Error reading NCBITaxon {obo}: {e}; mapping kept", file=sys.stderr)
        return
    path = f"sources/{key}_ncbitaxon.sssom.tsv"
    _write_sssom(path, ncbitaxon_header(rep["ncbitaxon_version"], release), mrows)
    print(f"  Wrote {path} ({len(rep['exact'])} exact NCBITaxon matches)")


def fetch_asfis_source(key, source, config_file=MENU_CONFIG):
    url = (source.get("reachable_from") or {}).get("source_ontology") or DEFAULT_URL
    zip_path = f"sources/{key}.zip"
    if re.match(r"^https?://", url):
        ok = _download(url, zip_path)
    elif os.path.exists(url):
        _store_local(url, zip_path)
        ok = True
    else:
        print(f"  {key}: {url} not found; keeping {zip_path}", file=sys.stderr)
        ok = False
    if ok:
        _, release = read_asfis(zip_path)
        update_source_config(key, {"download_date": datetime.date.today().isoformat(),
                                   "version": release or source.get("version")},
                             config_file)
        source = dict(source, version=release or source.get("version"))
        _rebuild_mapping(key, source)
    process_asfis_source(key, source, config_file)


def source_key(name):
    """ASFIS for the current list (ASFIS_sp.zip); ASFIS_<release> for a
    release's own zip (ASFIS_sp_2025.zip -> ASFIS_2025, ASFIS_sp_2026.1.zip
    -> ASFIS_2026_1), so releases can sit side by side."""
    m = _RELEASE_ZIP_RE.search(os.path.basename(name))
    return f"{DEFAULT_KEY}_{re.sub(r'[^A-Za-z0-9]+', '_', m.group(1))}" if m else DEFAULT_KEY


def resolve(url):
    """(key, url) for an -a argument: the word ASFIS or FAO's ASFIS folder
    mean the current list, ASFIS_sp.zip."""
    url = url.strip()
    if url.upper() == CONTENT_TYPE or _FOLDER_RE.match(url):
        url = DEFAULT_URL
    return source_key(url), url


def match_asfis(url, config_file=MENU_CONFIG):
    """Return True if url is ASFIS (the word), FAO's ASFIS zip URL, or a saved
    ASFIS zip or table, and was handled."""
    url = url.strip()
    local = os.path.isfile(url) and re.search(r"asfis", os.path.basename(url), re.I) \
        and _is_asfis_table(url)
    key, url = resolve(url)
    if not (local or _URL_RE.match(url)):
        return False
    try:
        with open(config_file) as f:
            config = yaml.safe_load(f) or {}
    except FileNotFoundError:
        config = {}
    if key in (config.get("sources") or {}) and not local:
        print(f"  Skipping {url}: source key '{key}' already exists in {config_file}",
              file=sys.stderr)
        return True
    zip_path = f"sources/{key}.zip"
    if local:
        _store_local(url, zip_path)
        print(f"  Stored ASFIS from {url}")
    elif not _download(url, zip_path):
        return True
    _, release = read_asfis(zip_path)
    if key in (config.get("sources") or {}):
        entry = config["sources"][key]
    else:
        web = url if not local else (DEFAULT_URL if key == DEFAULT_KEY
                                     else FOLDER_URL + os.path.basename(url))
        entry = make_source_entry(
            key, web, CONTENT_TYPE, "zip",
            title=f"ASFIS List of Species for Fishery Statistics Purposes {release}".strip(),
            version=release or None, description=_DESCRIPTION)
        entry["see_also"] = FOLDER_URL
        config.setdefault("sources", {})[key] = entry
        write_config(config, config_file)
        print(f"  Added source '{key}' to {config_file}")
    process_asfis_source(key, entry, config_file)
    return True


# ---------------------------------------------------------------------------
# Command line: rebuild the shipped mapping files
# ---------------------------------------------------------------------------

def _main(argv):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--asfis", required=True, help="ASFIS_sp.zip or its CSV")
    ap.add_argument("--ncbitaxon", help="ncbitaxon.obo(.gz) path or URL")
    ap.add_argument("--out", default=NCBITAXON_MAPPING,
                    help="NCBITaxon SSSOM file to write (with --ncbitaxon)")
    ap.add_argument("--ncbitaxon-mapping", default=NCBITAXON_MAPPING,
                    help="NCBITaxon SSSOM file to read (for --foodon)")
    ap.add_argument("--foodon", help="FOODON_Reference_Ingredient.zip or a FoodOn src/ontology folder")
    ap.add_argument("--foodon-version", default="", help="FoodOn release or commit, for the header")
    ap.add_argument("--foodon-out", default=os.path.join(_MODULE_DIR, "source_asfis_foodon.sssom.tsv"))
    a = ap.parse_args(argv)
    rows, release = read_asfis(a.asfis)
    nodes = build_tree(rows)
    mapping = read_sssom(a.ncbitaxon_mapping)
    if a.ncbitaxon:
        mapping, rep = build_ncbitaxon_mappings(nodes, a.ncbitaxon, release)
        _write_sssom(a.out, ncbitaxon_header(rep["ncbitaxon_version"], release), mapping)
        print(f"Wrote {a.out}")
        for level, (n, ex, br, none) in coverage(nodes, mapping).items():
            print(f"  {level:9} {n:6} items: {ex} exact, {br} broad only, {none} none")
        reasons = collections.Counter(
            (w.split(":")[0]) for k, w in rep["why"].items() if nodes[k].row)
        print("  no exact match:", dict(reasons))
    if a.foodon:
        frows, frep = build_foodon_comparison(nodes, mapping, a.foodon)
        _write_sssom(a.foodon_out, foodon_header(release, a.foodon_version), frows)
        c = collections.Counter((r["predicate_id"], r["mapping_justification"]) for r in frows)
        print(f"Wrote {a.foodon_out}: {len(frows)} rows")
        for k, v in sorted(c.items()):
            print(f"  {k[0]} {k[1]}: {v}")
        print(f"  FoodOn xrefs whose taxon differs from the ASFIS name's: {len(frep['disagree'])}")
        print(f"  FoodOn classes with an ASFIS xref: {frep['xref_classes']}; "
              f"xrefs to codes not in ASFIS {release}: {len(frep['xref_unknown'])}")


if __name__ == "__main__":
    sys.path.insert(0, _MODULE_DIR)
    _main(sys.argv[1:])
