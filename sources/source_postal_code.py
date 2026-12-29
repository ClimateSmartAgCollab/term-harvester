"""Postal code vocabulary handler for term_harvester.py (content type POSTAL_CODE).

One enum per country, keyed POSTAL_CODE_<CC> (POSTAL_CODE_CA by default), whose
permissible values are the country's postal codes, keyed by the code itself
(``K1A`` or ``K1A 0B1``).

Sources
-------
GeoNames postal code files (https://download.geonames.org/export/zip/,
Creative Commons Attribution licence): one tab-separated table per country,
12 columns (country, postal code, place name, admin name/code 1-3, latitude,
longitude, accuracy).  For Canada GeoNames' ``CA.zip`` holds the forward
sortation areas (FSAs, the first three characters) only; ``CA_full.csv.zip``
holds full six-character codes, but GeoNames does not say where they come
from, and Canada Post sells the full list under licence, so the full level is
opt-in (``level: full``).

Statistics Canada's 2021 Census Forward Sortation Area Boundary File
(catalogue 92-179-X, Statistics Canada Open Licence): its attribute table
(CFSAUID, PRUID, PRNAME) gives the 1,643 census FSAs with their province.  It
is read from StatCan's map service as JSON (``statcan_fsa:``, CA only), or
from a saved copy: the service's JSON, or the boundary file zip
(``lfsa000b21a_e.zip``; its ``.dbf`` table).

Canada (CA)
-----------
is_a follows Canada Post's code structure: postal district (first letter,
``K`` Eastern Ontario) > FSA (``K1A``) > full code (``K1A 0B1``).  Provinces
and territories are values keyed by their ISO 3166-2 code (``CA-ON``), with
the Wikidata item and the SGC code as exact mappings, and are reached by
``mixins``: a district lies in one province except ``X`` (Northwest
Territories and Nunavut), whose FSAs carry the province mixin instead.

Places: the entry's ``uses:`` names the place sources, in order (default:
STATCAN_SGC and the country's GeoWiki settlement / ADM3 sources that are in
the config, else STATCAN_SGC for Canada, GeoWiki_Settlement_<CC> elsewhere).
STATCAN_SGC is read from ``sources/STATCAN_SGC.zip``: each census subdivision
(CSD) by its title, then the SGC element file's place names inside each CSD;
GeoWiki sources from ``sources/{key}.yaml``: settlements by title.  Matching
ignores accents, case and St./Ste. and stays in the province.  The first
source that matches a place name uniquely gives a value keyed by its CURIE
(``STATCAN_SGC:3506008`` Ottawa, or ``wd:Q1930``), ``is_a`` its province;
another source's match becomes its ``close_mappings``; the FSA or code that
lies in that place gets it as a mixin.  Rural FSAs (second character ``0``)
span many places, so their GeoNames name gets no mixin; their full codes do.
At the full level a mixin shared by all of an FSA's codes is put on the FSA
instead.  ``place_overrides:`` in the entry fixes a match
(``"Ottawa (Parliament Hill)|ON": "3506008"``, a CURIE, or ``null`` for
none); every place name, its status and its candidates go to
``sources/{key}_places.tsv`` for review.

Other countries
---------------
Admin level 1 (``US-CA``) > admin level 2 (``US-CA-037``) > code by is_a,
place mixins as above, keys the codes as GeoNames gives them.

Shorthand -a patterns
---------------------
POSTAL_CODE                 -> POSTAL_CODE_CA (FSAs)
POSTAL_CODE_<CC>            -> that country's GeoNames file (POSTAL_CODE_US)
POSTAL_CODE_<CC>_FULL       -> GeoNames' full-code file (POSTAL_CODE_CA_FULL)
https://download.geonames.org/export/zip/CA.zip (or CA_full.csv.zip, US.zip)
A saved GeoNames file (CA.zip, CA.txt, CA_full.csv.zip, CA_full.txt)

Public API used by term_harvester.py
------------------------------------
match_postal_code(url, config_file)
fetch_postal_code_source(key, source, config_file)
process_postal_code_source(key, source, config_file, locales)
"""

import collections
import csv
import datetime
import io
import json
import os
import re
import sys
import unicodedata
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

CONTENT_TYPE = "POSTAL_CODE"
DEFAULT_COUNTRY = "CA"
GEONAMES_FOLDER = "https://download.geonames.org/export/zip/"
GEONAMES_PAGE = "https://www.geonames.org/postal-codes/"
GEONAMES_COLUMNS = ("country_code", "postal_code", "place_name",
                    "admin_name1", "admin_code1", "admin_name2", "admin_code2",
                    "admin_name3", "admin_code3", "latitude", "longitude", "accuracy")
STATCAN_FSA_SERVICE = ("https://geo.statcan.gc.ca/geo_wa/rest/services/2021/"
                       "Cartographic_boundary_files/MapServer/14")
STATCAN_FSA_URL = (STATCAN_FSA_SERVICE + "/query?where=1%3D1"
                   "&outFields=CFSAUID%2CPRUID%2CPRNAME&returnGeometry=false"
                   "&orderByFields=CFSAUID&f=json")
STATCAN_FSA_GUIDE = "https://www150.statcan.gc.ca/n1/pub/92-179-g/92-179-g2021001-eng.htm"
STATCAN_FSA_MEMBER = "statcan_cfsa_2021.json"
MANIFEST = "manifest.json"

WD_BASE = "http://www.wikidata.org/entity/"
SGC_BASE = "https://www.statcan.gc.ca/en/subjects/standard/sgc/2021/element/"
PREFIXES = {"wd": WD_BASE, "STATCAN_SGC": SGC_BASE}

_SHORTHAND_RE = re.compile(r"^POSTAL_CODE(?:_([A-Za-z]{2})(_FULL)?)?$", re.IGNORECASE)
_URL_RE = re.compile(r"^https?://download\.geonames\.org/export/zip/"
                     r"([A-Z]{2})(_full\.csv)?\.zip$")
_FILE_RE = re.compile(r"^([A-Z]{2})(_full)?(?:\.csv)?\.(?:zip|txt)$")

# Canada: provinces and territories by SGC code (PRUID): ISO 3166-2 / Canada
# Post abbreviation and English name.
CA_PROVINCES = {
    "10": ("NL", "Newfoundland and Labrador"),
    "11": ("PE", "Prince Edward Island"),
    "12": ("NS", "Nova Scotia"),
    "13": ("NB", "New Brunswick"),
    "24": ("QC", "Quebec"),
    "35": ("ON", "Ontario"),
    "46": ("MB", "Manitoba"),
    "47": ("SK", "Saskatchewan"),
    "48": ("AB", "Alberta"),
    "59": ("BC", "British Columbia"),
    "60": ("YT", "Yukon"),
    "61": ("NT", "Northwest Territories"),
    "62": ("NU", "Nunavut"),
}
_CA_ABBR = {abbr: pruid for pruid, (abbr, _) in CA_PROVINCES.items()}

# Canada Post postal districts: the first letter of a postal code.
CA_DISTRICTS = {
    "A": ("Newfoundland and Labrador", ["NL"]),
    "B": ("Nova Scotia", ["NS"]),
    "C": ("Prince Edward Island", ["PE"]),
    "E": ("New Brunswick", ["NB"]),
    "G": ("Eastern Quebec", ["QC"]),
    "H": ("Metropolitan Montréal", ["QC"]),
    "J": ("Western Quebec", ["QC"]),
    "K": ("Eastern Ontario", ["ON"]),
    "L": ("Central Ontario", ["ON"]),
    "M": ("Metropolitan Toronto", ["ON"]),
    "N": ("Southwestern Ontario", ["ON"]),
    "P": ("Northern Ontario", ["ON"]),
    "R": ("Manitoba", ["MB"]),
    "S": ("Saskatchewan", ["SK"]),
    "T": ("Alberta", ["AB"]),
    "V": ("British Columbia", ["BC"]),
    "X": ("Northwest Territories and Nunavut", ["NT", "NU"]),
    "Y": ("Yukon", ["YT"]),
}
_CA_FSA_RE = re.compile(r"^[ABCEGHJ-NPRSTVXY]\d[ABCEGHJ-NPRSTV-Z]$")
_CA_CODE_RE = re.compile(r"^([ABCEGHJ-NPRSTVXY]\d[ABCEGHJ-NPRSTV-Z]) ?(\d[ABCEGHJ-NPRSTV-Z]\d)$")


# ---------------------------------------------------------------------------
# Keys and config
# ---------------------------------------------------------------------------

def source_key(country, full=False):
    return f"{CONTENT_TYPE}_{country.upper()}" + ("_FULL" if full else "")


def geonames_url(country, full=False):
    return GEONAMES_FOLDER + (f"{country.upper()}_full.csv.zip" if full
                              else f"{country.upper()}.zip")


def resolve(arg):
    """(country, full, url or local path) for an -a argument, or None."""
    arg = arg.strip()
    m = _SHORTHAND_RE.match(arg)
    if m:
        country = (m.group(1) or DEFAULT_COUNTRY).upper()
        full = bool(m.group(2))
        return country, full, geonames_url(country, full)
    m = _URL_RE.match(arg)
    if m:
        return m.group(1), bool(m.group(2)), arg
    if os.path.isfile(arg):
        m = _FILE_RE.match(os.path.basename(arg))
        if m and _looks_geonames(arg, m.group(1)):
            return m.group(1), bool(m.group(2)), arg
    return None


def _load_config(config_file):
    try:
        with open(config_file) as f:
            return yaml.safe_load(f) or {}
    except FileNotFoundError:
        return {}


def _country(key, source):
    return (source.get("country") or key.split("_")[2]).upper()


def _is_full(source):
    return str(source.get("level") or "fsa").lower() == "full"


# ---------------------------------------------------------------------------
# Reading GeoNames and Statistics Canada files
# ---------------------------------------------------------------------------

def _geonames_text(path_or_bytes, name=""):
    """The GeoNames table's text from a zip (its one .txt/.csv member) or a
    plain file."""
    data = path_or_bytes
    if isinstance(path_or_bytes, str):
        name = name or os.path.basename(path_or_bytes)
        with open(path_or_bytes, "rb") as f:
            data = f.read()
    if data[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            members = [n for n in z.namelist()
                       if n.lower().endswith((".txt", ".csv"))
                       and not n.lower().startswith("readme")]
            if not members:
                return "", ""
            name = members[0]
            data = z.read(name)
    return data.decode("utf-8", "replace"), os.path.basename(name)


def read_geonames(text):
    """Rows of a GeoNames postal code table as dicts of GEONAMES_COLUMNS.
    GeoNames' files are tab-separated; a comma-separated copy (as a
    spreadsheet would save one), with or without a header row, reads too."""
    lines = [l for l in text.splitlines() if l.strip()]
    if not lines:
        return []
    if "\t" in lines[0]:
        table = (l.split("\t") for l in lines)
    else:
        table = csv.reader(lines)
    rows = []
    for cells in table:
        if len(cells) < 3 or not re.fullmatch(r"[A-Z]{2}", cells[0].strip()):
            continue   # a header row, or not a row
        cells = list(cells) + [""] * (len(GEONAMES_COLUMNS) - len(cells))
        rows.append({c: v.strip() for c, v in zip(GEONAMES_COLUMNS, cells)})
    return rows


def _looks_geonames(path, country):
    try:
        text, _ = _geonames_text(path)
    except (OSError, zipfile.BadZipFile):
        return False
    rows = read_geonames("\n".join(text.splitlines()[:5]))
    return bool(rows) and rows[0]["country_code"] == country


def read_statcan_fsa(data, name=""):
    """{CFSAUID: PRUID} from the map service's JSON, our stored JSON list, or
    the boundary file zip's .dbf table."""
    if data[:2] == b"PK":
        from source_uscensus_geo import read_dbf
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            dbf = next((n for n in z.namelist() if n.lower().endswith(".dbf")), None)
            rows = read_dbf(z.read(dbf), "latin-1") if dbf else []
    else:
        doc = json.loads(data.decode("utf-8"))
        if isinstance(doc, dict):
            if doc.get("error"):
                raise ValueError(f"map service error: {doc['error']}")
            rows = [f.get("attributes") or {} for f in doc.get("features") or []]
        else:
            rows = doc
    out = {}
    for r in rows:
        fsa, pr = (r.get("CFSAUID") or "").strip().upper(), (r.get("PRUID") or "").strip()
        if fsa:
            out[fsa] = pr
    return out


def read_zip(path):
    """(fsa_rows, full_rows, statcan {FSA: PRUID}, manifest) from sources/{key}.zip."""
    fsa_rows, full_rows, statcan, manifest = [], [], {}, {}
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if MANIFEST in names:
            manifest = json.loads(z.read(MANIFEST).decode("utf-8"))
        for n in names:
            if n == STATCAN_FSA_MEMBER:
                statcan = read_statcan_fsa(z.read(n))
            elif n.startswith("geonames/"):
                rows = read_geonames(z.read(n).decode("utf-8", "replace"))
                (full_rows if "_full" in n.lower() else fsa_rows).extend(rows)
    return fsa_rows, full_rows, statcan, manifest


# ---------------------------------------------------------------------------
# Place names and the GeoWiki sources named in uses:
# ---------------------------------------------------------------------------

def norm_name(name):
    """Place name for matching: no accents, case, punctuation; St./Ste. as
    Saint/Sainte."""
    s = unicodedata.normalize("NFKD", name or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r"\bste\b\.?", "sainte", s)
    s = re.sub(r"\bst\b\.?", "saint", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return s.strip()


_COMPASS = r"(?:north|south|east|west|northeast|northwest|southeast|southwest|central|downtown|centre|center|inner|outer|upper|lower)"
_COMPASS_TAIL = re.compile(rf"(?:\s+{_COMPASS})+$")
_COMPASS_HEAD = re.compile(rf"^(?:{_COMPASS}\s+)+")


def name_candidates(place):
    """Names to try for a place, most literal first: the whole name, the part
    before a parenthesis, the parts inside it, and the name without leading or
    trailing compass words (``Calgary Northwest`` -> ``Calgary``)."""
    out = []

    def add(s):
        s = norm_name(s)
        if s and s not in out:
            out.append(s)

    add(place)
    base = re.split(r"\s*\(", place, 1)[0]
    add(base)
    for inner in re.findall(r"\(([^)]*)\)", place):
        for part in re.split(r"\s*[/,;]\s*", inner):
            add(part)
    for s in list(out):
        add(_COMPASS_HEAD.sub("", _COMPASS_TAIL.sub("", s)))
    return out


# Wikidata items of Canada's provinces and territories.
CA_PROVINCE_QIDS = {
    "Q2003": "NL", "Q1978": "PE", "Q1952": "NS", "Q1965": "NB", "Q176": "QC",
    "Q1904": "ON", "Q1948": "MB", "Q1989": "SK", "Q1951": "AB", "Q1973": "BC",
    "Q2009": "YT", "Q2007": "NT", "Q2023": "NU",
}


def _bare_qid(k):
    k = str(k)
    return k.split(":", 1)[1] if k.startswith("wd:") else k


class PlaceIndex:
    """Values of the GeoWiki enums named in uses:, by normalized title within
    their province.  A value's province comes from, in order: its
    STATCAN_SGC exact mapping (the code's first two digits), its is_a chain
    (followed through every sources/GeoWiki_*.yaml, since an ADM3 or
    settlement file may leave its provinces to the ADM1/ADM2 files it
    inherits), or a province named in its description ("town in Ontario,
    Canada")."""

    def __init__(self, region_titles, country="CA"):
        self.region_by_title = {norm_name(t): k for k, t in region_titles.items()}
        self.names = collections.defaultdict(lambda: collections.defaultdict(dict))
        self.city_names = collections.defaultdict(lambda: collections.defaultdict(dict))
        self.values = {}
        self.region_qids = {}
        self.sgc_links = {}      # STATCAN_SGC:<code> -> wd:Q...
        self.loaded = []
        self.country = country
        self._parents = None
        if country == "CA":
            for q, abbr in CA_PROVINCE_QIDS.items():
                self.region_qids[_ca_region(abbr)] = f"wd:{q}"

    def _all_parents(self, folder):
        """{qid: (is_a, title)} of every value in sources/GeoWiki_*.yaml."""
        if self._parents is None:
            self._parents = {}
            for fn in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
                if fn.startswith("GeoWiki_") and fn.endswith(".yaml"):
                    try:
                        with open(os.path.join(folder, fn), encoding="utf-8") as f:
                            doc = yaml.safe_load(f) or {}
                    except (OSError, yaml.YAMLError):
                        continue
                    for enum in (doc.get("enums") or {}).values():
                        for k, pv in ((enum or {}).get("permissible_values") or {}).items():
                            pv = pv or {}
                            self._parents.setdefault(_bare_qid(k), (
                                _bare_qid(pv["is_a"]) if pv.get("is_a") else None,
                                pv.get("title") or ""))
        return self._parents

    def _region_of_qid(self, qid, parents):
        """A region key if qid is a province or territory: its Wikidata item,
        or a value titled like one whose parent is a header or nothing."""
        if self.country == "CA" and qid in CA_PROVINCE_QIDS:
            return _ca_region(CA_PROVINCE_QIDS[qid])
        is_a, title = parents.get(qid, (None, ""))
        r = self.region_by_title.get(norm_name(title))
        if r and (not is_a or not parents.get(is_a, (None, ""))[0]):
            return r
        return None

    def _region_from_description(self, desc):
        d = norm_name(desc or "")
        for t, r in self.region_by_title.items():
            if t and re.search(rf"\bin {re.escape(t)}\b", d):
                return r
        return None

    def load(self, path):
        with open(path, encoding="utf-8") as f:
            doc = yaml.safe_load(f) or {}
        pvs = {}
        for enum in (doc.get("enums") or {}).values():
            pvs.update((enum or {}).get("permissible_values") or {})
        locale_titles = collections.defaultdict(list)
        for loc in (((doc.get("extensions") or {}).get("locales") or {}).get("value") or {}).values():
            for enum in ((loc or {}).get("enums") or {}).values():
                for k, pv in ((enum or {}).get("permissible_values") or {}).items():
                    if (pv or {}).get("title"):
                        locale_titles[_bare_qid(k)].append(pv["title"])
        parents = dict(self._all_parents(os.path.dirname(path) or "."))
        for k, pv in pvs.items():
            pv = pv or {}
            parents[_bare_qid(k)] = (_bare_qid(pv["is_a"]) if pv.get("is_a") else None,
                                     pv.get("title") or "")
        n = 0
        for k, pv in pvs.items():
            pv = pv or {}
            qid = _bare_qid(k)
            if not pv.get("title") or self._region_of_qid(qid, parents):
                if self._region_of_qid(qid, parents):
                    self.region_qids.setdefault(self._region_of_qid(qid, parents), f"wd:{qid}")
                continue
            region = None
            sgc = [m.split(":", 1)[1] for m in pv.get("exact_mappings") or []
                   if str(m).startswith("STATCAN_SGC:")]
            if sgc and sgc[0][:2] in CA_PROVINCES and self.country == "CA":
                region = _ca_region(CA_PROVINCES[sgc[0][:2]][0])
            seen, p = set(), parents.get(qid, (None, ""))[0]
            while not region and p and p not in seen:
                region = self._region_of_qid(p, parents)
                seen.add(p)
                p = parents.get(p, (None, ""))[0]
            if not region:
                region = self._region_from_description(pv.get("description"))
            if not region:
                continue
            curie = str(k) if ":" in str(k) else f"wd:{k}"
            for code in sgc:
                self.sgc_links.setdefault(f"STATCAN_SGC:{code}", curie)
            # A settlement value carries its settlement type as a mixin;
            # administrative units (regional county municipalities and
            # the like) in the same file carry none.
            typed = bool(pv.get("mixins")) and pv.get("status") not in ("historical", "obsolete")
            self.values[curie] = {"title": pv["title"], "description": pv.get("description"),
                                  "region": region, "typed": typed}
            names = [pv["title"]] + list(pv.get("aliases") or []) + locale_titles.get(qid, [])
            # Wikidata titles that carry a qualifier ("Lancaster (St.
            # Catharines)", "Mount Hebron, New Brunswick") also answer to the
            # bare name.
            names += [re.sub(r"\s*\([^)]*\)$", "", n) for n in names if n.endswith(")")]
            names += [n.split(",")[0] for n in names if "," in n]
            for name in names:
                self.names[region][norm_name(name)][curie] = True
                # "Quebec City" also answers to "Quebec".
                short = re.sub(r"\s+city$", "", norm_name(name))
                if short != norm_name(name):
                    self.city_names[region][short][curie] = True
            n += 1
        self.loaded.append((os.path.basename(path), n))
        if not n and pvs:
            print(f"  Warning: {os.path.basename(path)}: none of its {len(pvs)} values "
                  f"could be placed in a province (no STATCAN_SGC mapping, no is_a "
                  f"chain to a province in sources/GeoWiki_*.yaml, no province in "
                  f"the description)", file=sys.stderr)
        return n

    def match(self, place, region):
        """(status, curie or None, candidates): matched when the first name
        candidate that names any value in the region names exactly one
        settlement (a value with a settlement type mixin), or exactly one
        value when none of them is a settlement."""
        if not self.loaded or not region:
            return "no index", None, []
        for cand in name_candidates(place):
            hits = list(self.names.get(region, {}).get(cand, {}))
            hits += [h for h in self.city_names.get(region, {}).get(cand, {}) if h not in hits]
            if not hits:
                continue
            # Settlements (typed, current) before administrative units.
            typed = [h for h in hits if self.values[h]["typed"]]
            best = typed or hits
            if len(best) == 1:
                return "matched", best[0], hits
            return "ambiguous", None, hits
        return "unmatched", None, []


# ---------------------------------------------------------------------------
# Building the enum
# ---------------------------------------------------------------------------

def _ca_region(abbr):
    return f"CA-{abbr}"


def _ca_fsa_province(fsa, statcan, rows_by_fsa):
    """Province abbreviation of an FSA: Statistics Canada's PRUID, else its
    district's one province, else GeoNames' admin code or name."""
    pr = statcan.get(fsa)
    if pr in CA_PROVINCES:
        return CA_PROVINCES[pr][0]
    provs = CA_DISTRICTS.get(fsa[0], ("", []))[1]
    if len(provs) == 1:
        return provs[0]
    by_name = {norm_name(t): a for a, t in CA_PROVINCES.values()}
    for r in rows_by_fsa.get(fsa, []):
        if r["admin_code1"] in _CA_ABBR:
            return r["admin_code1"]
        a = by_name.get(norm_name(r["admin_name1"]))
        if a:
            return a
    return None


class SgcIndex:
    """Census subdivisions of the STATCAN_SGC source named in uses:, by
    normalized title within their province, and the SGC element file's
    place names (communities, neighbourhoods) within each subdivision."""

    def __init__(self):
        self.titles = collections.defaultdict(lambda: collections.defaultdict(dict))
        self.elements = collections.defaultdict(lambda: collections.defaultdict(dict))
        self.values = {}
        self.region_qids = {}
        self.loaded = []

    def load(self, key):
        """Read sources/{key}.zip (the SGC CSVs) and, for its titles,
        sources/{key}.yaml.  Returns the number of subdivisions."""
        import source_statcan_sgc as S
        members, _ = S.read_zip(f"sources/{key}.zip")
        if S.STRUCTURE_CSV not in members:
            raise ValueError(f"sources/{key}.zip has no {S.STRUCTURE_CSV}")
        sgc = S.read_sgc_csv(members[S.STRUCTURE_CSV])
        if S.ELEMENT_CSV in members:
            S.read_place_names(sgc, members[S.ELEMENT_CSV])
        shown = {}
        if os.path.exists(f"sources/{key}.yaml"):
            with open(f"sources/{key}.yaml", encoding="utf-8") as f:
                doc = yaml.safe_load(f) or {}
            for enum in (doc.get("enums") or {}).values():
                for k, pv in ((enum or {}).get("permissible_values") or {}).items():
                    shown[str(k)] = (pv or {}).get("title")
        n = 0
        for code, level in sgc.level.items():
            if level != "subdivision" or code[:2] not in CA_PROVINCES:
                continue
            region = _ca_region(CA_PROVINCES[code[:2]][0])
            curie = f"STATCAN_SGC:{code}"
            self.values[curie] = {"title": shown.get(code) or sgc.title[code],
                                  "description": "census subdivision",
                                  "region": region, "typed": True}
            self.titles[region][norm_name(sgc.title[code])][curie] = True
            for name in sgc.place_names.get(code, []):
                if ": " not in name:       # place names, not other element types
                    self.elements[region][norm_name(name)][curie] = True
            n += 1
        self.loaded.append((key, n))
        return n

    def match(self, place, region):
        if not self.loaded or not region:
            return "no index", None, []
        for cand in name_candidates(place):
            for table, how in ((self.titles, "matched"), (self.elements, "matched place name")):
                hits = list(table.get(region, {}).get(cand, {}))
                if len(hits) == 1:
                    return how, hits[0], hits
                if hits:
                    return "ambiguous", None, hits
        return "unmatched", None, []


class Places:
    """The place sources in uses:, in order: the first that matches a place
    name gives its value; the others' matches become close_mappings."""

    def __init__(self, indexes):
        self.indexes = indexes
        self.values = {}
        self.region_qids = {}
        self.loaded = []
        for idx in indexes:
            self.values.update(idx.values)
            for r, q in idx.region_qids.items():
                self.region_qids.setdefault(r, q)
            self.loaded += idx.loaded

    def match(self, place, region):
        first = None
        for idx in self.indexes:
            st, cur, cands = idx.match(place, region)
            if cur:
                return st, cur, cands
            if first is None or (first[0] in ("no index", "unmatched") and cands):
                first = (st, cur, cands)
        return first or ("no index", None, [])

    def exact(self, chosen):
        """Wikidata items whose STATCAN_SGC exact mapping is this place."""
        out = []
        for idx in self.indexes:
            q = getattr(idx, "sgc_links", {}).get(chosen)
            if q and q not in out:
                out.append(q)
        return out

    def also(self, place, region, chosen):
        out = []
        for idx in self.indexes:
            st, cur, _ = idx.match(place, region)
            if cur and cur != chosen and cur not in out:
                out.append(cur)
        return out


class Builder:
    def __init__(self, places, overrides=None):
        self.pvs = {}
        self.places = places
        self.overrides = {str(k): v for k, v in (overrides or {}).items()}
        self.place_report = {}   # (place, region) -> [status, curie, candidates, count]

    def place_mixin(self, place, region, region_abbr):
        """The place value's key for a place name, adding the value, or None."""
        if not place:
            return None
        rk = (place, region)
        if rk not in self.place_report:
            okey = f"{place}|{region_abbr}"
            if okey in self.overrides:
                cur = self.overrides[okey]
                cur = (cur if not cur or ":" in str(cur) else
                       f"STATCAN_SGC:{cur}" if str(cur).isdigit() else f"wd:{cur}")
                status = "override" if cur else "override: none"
                self.place_report[rk] = [status, cur, [], 0]
            else:
                status, cur, cands = self.places.match(place, region)
                self.place_report[rk] = [status, cur, cands, 0]
        rep = self.place_report[rk]
        rep[3] += 1
        cur = rep[1]
        if not cur:
            return None
        if cur not in self.pvs:
            info = self.places.values.get(cur) or {}
            pv = {"title": info.get("title") or place, "is_a": region, "meaning": cur}
            if info.get("description"):
                pv["description"] = info["description"]
            pv["annotations"] = {"level": "place"}
            self.pvs[cur] = pv
        if hasattr(self.places, "also"):
            exact = self.places.exact(cur)
            for q in exact:
                em = self.pvs[cur].setdefault("exact_mappings", [])
                if q not in em:
                    em.append(q)
            if rep[0] != "override":
                for other in self.places.also(place, region, cur):
                    if other in exact:
                        continue
                    cm = self.pvs[cur].setdefault("close_mappings", [])
                    if other not in cm:
                        cm.append(other)
        return cur


def _add_mixin(pv, m):
    if m and m not in pv.setdefault("mixins", []):
        pv["mixins"].append(m)


def build_ca(fsa_rows, full_rows, statcan, builder):
    pvs = builder.pvs
    # Provinces and territories.
    for pruid, (abbr, title) in CA_PROVINCES.items():
        pv = {"title": title, "annotations": {"level": "province or territory",
                                              "sgc_code": pruid}}
        maps = [f"STATCAN_SGC:{pruid}"]
        pvs[_ca_region(abbr)] = pv
        pv["exact_mappings"] = maps
    # Wikidata items of provinces, where a GeoWiki source names them.
    for region_key, qid in builder.places.region_qids.items():
        pvs[region_key]["exact_mappings"].insert(0, qid)
    # Postal districts.
    for letter, (title, provs) in CA_DISTRICTS.items():
        pv = {"title": title, "annotations": {"level": "postal district"}}
        if len(provs) == 1:
            pv["mixins"] = [_ca_region(provs[0])]
        pvs[letter] = pv
    rows_by_fsa = collections.defaultdict(list)
    for r in fsa_rows:
        rows_by_fsa[r["postal_code"].upper()].append(r)
    codes_by_fsa = collections.defaultdict(list)
    bad = []
    for r in full_rows:
        m = _CA_CODE_RE.match(r["postal_code"].upper())
        if not m:
            bad.append(r["postal_code"])
            continue
        codes_by_fsa[m.group(1)].append((f"{m.group(1)} {m.group(2)}", r))
    fsas = set(k for k in rows_by_fsa if _CA_FSA_RE.match(k)) | set(statcan) | set(codes_by_fsa)
    bad += [k for k in rows_by_fsa if not _CA_FSA_RE.match(k)]
    for fsa in sorted(fsas):
        if not _CA_FSA_RE.match(fsa):
            continue
        prov = _ca_fsa_province(fsa, statcan, rows_by_fsa)
        region = _ca_region(prov) if prov else None
        names = [r["place_name"] for r in rows_by_fsa.get(fsa, []) if r["place_name"]]
        pv = {}
        if names:
            pv["title"] = names[0]
        pv["is_a"] = fsa[0]
        if region and len(CA_DISTRICTS[fsa[0]][1]) > 1:
            pv["mixins"] = [region]
        ann = {"level": "forward sortation area"}
        if fsa[1] == "0":
            ann["rural"] = True
        if statcan and fsa not in statcan:
            pv["comments"] = "Not in Statistics Canada's 2021 census forward sortation area list."
        elif statcan and fsa in statcan and not names:
            pv["comments"] = ("Census forward sortation area (Statistics Canada 2021); "
                              "GeoNames gives no place name.")
        pv["annotations"] = ann
        pvs[fsa] = pv
        # An urban FSA named for one place lies in that place.
        if names and fsa[1] != "0" and not codes_by_fsa.get(fsa):
            _add_mixin(pv, builder.place_mixin(names[0], region, prov))
        # Full codes.
        if codes_by_fsa.get(fsa):
            code_places = {}
            for code, r in codes_by_fsa[fsa]:
                cpv = {"title": r["place_name"]} if r["place_name"] else {}
                cpv["is_a"] = fsa
                code_places[code] = builder.place_mixin(r["place_name"], region, prov)
                pvs[code] = cpv
            shared = set(code_places.values())
            if len(shared) == 1 and None not in shared:
                _add_mixin(pv, shared.pop())
            else:
                for code, m in code_places.items():
                    _add_mixin(pvs[code], m)
    return bad


def build_generic(country, rows, builder):
    pvs = builder.pvs
    for r in rows:
        a1 = r["admin_code1"] or norm_name(r["admin_name1"]).replace(" ", "_")
        k1 = f"{country}-{a1}" if a1 else None
        if k1 and k1 not in pvs:
            pvs[k1] = {"title": r["admin_name1"] or a1,
                       "annotations": {"level": "admin level 1"}}
        parent = k1
        if r["admin_code2"] or r["admin_name2"]:
            a2 = r["admin_code2"] or norm_name(r["admin_name2"]).replace(" ", "_")
            k2 = f"{k1}-{a2}" if k1 else f"{country}--{a2}"
            if k2 not in pvs:
                pvs[k2] = {"title": r["admin_name2"] or a2,
                           "annotations": {"level": "admin level 2"}}
                if k1:
                    pvs[k2]["is_a"] = k1
            parent = k2
        code = r["postal_code"]
        pv = pvs.setdefault(code, {})
        if "is_a" not in pv:
            if r["place_name"]:
                pv["title"] = r["place_name"]
            if parent:
                pv["is_a"] = parent
        _add_mixin(pv, builder.place_mixin(r["place_name"], k1, a1))
    for pv in pvs.values():
        if pv.get("mixins") == []:
            del pv["mixins"]
    return []


_FIELD_ORDER = ("title", "is_a", "mixins", "meaning", "description", "comments",
                "annotations", "exact_mappings", "close_mappings")


def _tidy(pvs):
    """Drop a region mixin that a place mixin already implies (the place is_a
    that region), and write each value's fields in one order."""
    for pv in pvs.values():
        mix = pv.get("mixins") or []
        implied = {(pvs.get(m) or {}).get("is_a") for m in mix}
        mix = [m for m in mix if m not in implied]
        if mix:
            pv["mixins"] = mix
        else:
            pv.pop("mixins", None)
    return {k: {f: pv[f] for f in sorted(pv, key=lambda f: (
                _FIELD_ORDER.index(f) if f in _FIELD_ORDER else len(_FIELD_ORDER), f))}
            for k, pv in pvs.items()}


def _order(pvs):
    """Values in tree order, each followed by what lies under it by is_a (as
    ASFIS, FoodEx2 and GS1 order theirs): provinces and other admin areas
    first by title, each with its places by title; then the postal districts,
    each with its FSAs and their codes, by key (a code's title is a place
    name, so the codes stay in code order)."""
    children = collections.defaultdict(list)
    roots = []
    for k, pv in pvs.items():
        p = pv.get("is_a")
        (children[p] if p in pvs else roots).append(k)

    def level(k):
        return (pvs[k].get("annotations") or {}).get("level", "")

    def sort_key(k):
        lvl = level(k)
        group = {"province or territory": 0, "admin level 1": 0, "admin level 2": 1,
                 "place": 2, "postal district": 3}.get(lvl, 4)
        by_title = lvl in ("province or territory", "admin level 1", "admin level 2", "place")
        return (group, (pvs[k].get("title") or str(k)).casefold() if by_title else str(k))

    out = {}

    def visit(k):
        out[k] = pvs[k]
        for c in sorted(children.get(k, []), key=sort_key):
            visit(c)

    for k in sorted(roots, key=sort_key):
        visit(k)
    return out


def filter_branches(pvs, include=(), minus=()):
    from source_asfis import filter_branches as _fb
    return _fb(pvs, include, minus)


def _write_places_tsv(path, builder):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["place_name", "region", "values", "status", "place",
                    "place_title", "close_mappings", "candidates"])
        for (place, region), (status, cur, cands, n) in sorted(
                builder.place_report.items(), key=lambda x: (str(x[0][1]), x[0][0])):
            title = lambda c: (builder.places.values.get(c) or {}).get("title", "")
            w.writerow([place, region or "", n, status, cur or "",
                        title(cur) if cur else "",
                        " ".join((builder.pvs.get(cur) or {}).get("close_mappings") or []) if cur else "",
                        " ".join(f"{c} ({title(c)})" for c in cands)])


def default_uses(country, config_sources=()):
    """Place sources for an entry without uses:: STATCAN_SGC (Canada) and
    the GeoWiki settlement / ADM3 sources of the country that are in the
    config; with none there, STATCAN_SGC for Canada, else
    GeoWiki_Settlement_<CC>."""
    keys = [k for k in config_sources if k == "STATCAN_SGC" and country == "CA"]
    keys += [k for k in config_sources if re.match(
        rf"^GeoWiki_(?:Settlement|ADM3|ADM3ADM4)_{country}$", k)]
    return keys or (["STATCAN_SGC"] if country == "CA" else [f"GeoWiki_Settlement_{country}"])


def _places(country, source, config_file, region_titles):
    """Places of the sources in uses: (STATCAN_SGC and GeoWiki sources), in
    their order."""
    uses = source.get("uses")
    if uses is None:
        uses = default_uses(country, (_load_config(config_file).get("sources") or {}))
    indexes = []
    for k in uses or []:
        try:
            if k.startswith("STATCAN_SGC"):
                if not os.path.exists(f"sources/{k}.zip"):
                    raise FileNotFoundError(f"sources/{k}.zip")
                idx = SgcIndex()
                idx.load(k)
            else:
                if not os.path.exists(f"sources/{k}.yaml"):
                    raise FileNotFoundError(f"sources/{k}.yaml")
                idx = PlaceIndex(region_titles, country)
                idx.load(f"sources/{k}.yaml")
        except (OSError, ValueError) as e:
            print(f"  Warning: uses: {k}, but {e} is missing or unreadable; run "
                  f"`python term_harvester.py -a {k}` (or -f/-c {k}) first, then -c again",
                  file=sys.stderr)
            continue
        indexes.append(idx)
    return Places(indexes)


_DESCRIPTION_CA = (
    "Canadian postal codes from GeoNames' postal code files (Creative Commons "
    "Attribution) and Statistics Canada's 2021 census forward sortation area "
    "list (Statistics Canada Open Licence), keyed by the code, under Canada "
    "Post's postal district (first letter) by is_a, with their province or "
    "territory and their place (a census subdivision of STATCAN_SGC, or a "
    "Wikidata settlement of a GeoWiki source) as mixins.  "
    "Postal code is an official mark of Canada Post Corporation; the full "
    "postal code list is a licensed Canada Post product.")


def process_postal_code_source(key, source, config_file=MENU_CONFIG, locales=None):
    """Write sources/{key}.yaml (and sources/{key}_places.tsv)."""
    zip_path = f"sources/{key}.zip"
    if not os.path.exists(zip_path):
        print(f"  Skipping {key}: {zip_path} not found - run -f {key} first",
              file=sys.stderr)
        return
    country = _country(key, source)
    full = _is_full(source)
    fsa_rows, full_rows, statcan, manifest = read_zip(zip_path)
    if country == "CA":
        region_titles = {_ca_region(a): t for a, t in CA_PROVINCES.values()}
    else:
        region_titles = {}
        for r in fsa_rows + full_rows:
            a1 = r["admin_code1"] or norm_name(r["admin_name1"]).replace(" ", "_")
            if a1 and r["admin_name1"]:
                region_titles[f"{country}-{a1}"] = r["admin_name1"]
    places = _places(country, source, config_file, region_titles)
    builder = Builder(places, source.get("place_overrides"))
    if country == "CA":
        if not (fsa_rows or full_rows or statcan):
            print(f"  Error: {zip_path} holds no postal codes", file=sys.stderr)
            return
        bad = build_ca(fsa_rows, full_rows if full else [], statcan, builder)
        if bad:
            print(f"  Warning: {len(bad)} GeoNames codes are not Canadian postal "
                  f"codes and were left out (e.g. {bad[0]})", file=sys.stderr)
    else:
        rows = full_rows if (full and full_rows) else (fsa_rows or full_rows)
        if not rows:
            print(f"  Error: {zip_path} holds no postal codes", file=sys.stderr)
            return
        build_generic(country, rows, builder)
        for k, q in places.region_qids.items():
            if k in builder.pvs:
                builder.pvs[k].setdefault("exact_mappings", []).append(q)
    pvs = _tidy(_order(builder.pvs))
    include = keys_from_minus((source.get("include") or {}).get("concepts"))
    minus = keys_from_minus((source.get("minus") or {}).get("concepts"))
    if include or minus:
        pvs, unknown = filter_branches(pvs, include, minus)
        if unknown:
            print(f"  {key}: include/minus concepts that match no value: "
                  + ", ".join(unknown), file=sys.stderr)
        if include and not pvs:
            print(f"  Error: {key}: nothing left after include.concepts, so "
                  f"sources/{key}.yaml was not written", file=sys.stderr)
            return
    version = str(source.get("version") or manifest.get("version") or "")
    level_word = "postal codes" if full else "forward sortation areas" if country == "CA" else "postal codes"
    schema = make_config_schema(
        id=(source.get("reachable_from") or {}).get("source_ontology") or geonames_url(country, full),
        name=key,
        title=source.get("title") or _title(country, full),
        description=source.get("description") or (_DESCRIPTION_CA if country == "CA" else _description(country)),
        version=version,
        license=source.get("license") or _LICENSE.get(country, _LICENSE[""]),
        prefixes=dict(PREFIXES),
        enums={key: {
            "title": _title(country, full),
            "description": (
                f"{country} {level_word} keyed by the code"
                + (", under their postal district by is_a, with province or "
                   "territory and place as mixins" if country == "CA" else
                   ", under their admin level 1 and 2 areas by is_a, with place as mixins")
                + "."),
            "permissible_values": pvs}},
    )
    with open(f"sources/{key}.yaml", "w", encoding="utf-8") as f:
        yaml.dump(schema, f, Dumper=IndentedDumper, default_flow_style=False,
                  sort_keys=False, allow_unicode=True)
    places_tsv = f"sources/{key}_places.tsv"
    if builder.place_report:
        _write_places_tsv(places_tsv, builder)
    log_extraction(key, doc_detail=", ".join(manifest.get("files") or []) or zip_path,
                   count=len(pvs))
    counts = collections.Counter((pv.get("annotations") or {}).get("level", "code")
                                 for pv in pvs.values())
    status = collections.Counter(r[0] for r in builder.place_report.values())
    print("  " + ", ".join(f"{n} {lvl}" for lvl, n in counts.most_common()))
    if places.loaded:
        print(f"  Place names: " + ", ".join(f"{n} {s}" for s, n in status.most_common())
              + f" against {', '.join(f'{p} ({n} places)' for p, n in places.loaded)}; "
              f"review {places_tsv}")
    elif builder.place_report:
        print(f"  No place source read, so no place mixins (see uses:)")


def _title(country, full):
    if country == "CA":
        return "Canadian postal codes" if full else "Canadian forward sortation areas"
    return f"{country} postal codes"


def _description(country):
    return (f"{country} postal codes from GeoNames' postal code file (Creative "
            "Commons Attribution), keyed by the code, under their admin level 1 "
            "and 2 areas by is_a.")


_LICENSE = {
    "CA": "CC BY 4.0 (GeoNames); Statistics Canada Open Licence (census FSA list)",
    "": "CC BY 4.0 (GeoNames)",
}


# ---------------------------------------------------------------------------
# Fetch (-f) and add (-a)
# ---------------------------------------------------------------------------

def _get(url, timeout=300):
    req = urllib.request.Request(url, headers=BROWSER_HEADERS)
    return urllib.request.urlopen(req, timeout=timeout).read()


def _read_any(where):
    """Bytes of a URL or a local file."""
    if re.match(r"^https?://", where):
        print(f"  Fetching {where} ...")
        return _get(where)
    with open(where, "rb") as f:
        return f.read()


def fetch_postal_code_source(key, source, config_file=MENU_CONFIG, process=True):
    """Write sources/{key}.zip: geonames/<file>.txt (and, for the full level,
    the FSA file too), statcan_cfsa_2021.json (CA), manifest.json."""
    country = _country(key, source)
    full = _is_full(source)
    main = (source.get("reachable_from") or {}).get("source_ontology") or geonames_url(country, full)
    wanted = [main]
    if full and country == "CA":
        wanted.append(source.get("fsa_file") or geonames_url(country, False))
    zip_path = f"sources/{key}.zip"
    old = {}
    if os.path.exists(zip_path):
        with zipfile.ZipFile(zip_path) as z:
            old = {n: z.read(n) for n in z.namelist()}
    members, files, ok = {}, [], True
    for where in wanted:
        try:
            text, name = _geonames_text(_read_any(where), os.path.basename(where))
        except Exception as e:
            print(f"  Error reading {where}: {e}\n  Save it in a browser and run "
                  f"-a with the saved file's path, or set the entry's "
                  f"reachable_from.source_ontology (fsa_file: for the FSA file "
                  f"of a full-level entry) to it.", file=sys.stderr)
            ok = False
            continue
        if not read_geonames(text):
            print(f"  Error: {where} is not a GeoNames postal code table", file=sys.stderr)
            ok = False
            continue
        members[f"geonames/{name}"] = text.encode("utf-8")
        files.append(name)
    sc = source.get("statcan_fsa", STATCAN_FSA_URL if country == "CA" else None)
    if sc:
        try:
            fsa = read_statcan_fsa(_read_any(sc))
            members[STATCAN_FSA_MEMBER] = json.dumps(
                [{"CFSAUID": k, "PRUID": v} for k, v in sorted(fsa.items())],
                indent=0).encode("utf-8")
            files.append(f"Statistics Canada census FSAs 2021 ({len(fsa)})")
        except Exception as e:
            print(f"  Warning: Statistics Canada FSA list not read from {sc}: {e}; "
                  "the previous copy is kept if there is one", file=sys.stderr)
            if STATCAN_FSA_MEMBER in old:
                members[STATCAN_FSA_MEMBER] = old[STATCAN_FSA_MEMBER]
    if not ok:
        for n, d in old.items():
            if n.startswith("geonames/") and n not in members:
                members[n] = d
    if not any(n.startswith("geonames/") for n in members) and STATCAN_FSA_MEMBER not in members:
        print(f"  {key}: nothing fetched; keeping {zip_path}", file=sys.stderr)
        return False
    today = datetime.date.today().isoformat()
    manifest = {"files": files, "download_date": today, "sources": wanted + ([sc] if sc else [])}
    members[MANIFEST] = json.dumps(manifest, indent=1).encode("utf-8")
    os.makedirs("sources", exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for n, d in members.items():
            z.writestr(n, d)
    if os.path.exists(config_file):
        cfg = _load_config(config_file)
        if key in (cfg.get("sources") or {}):
            update_source_config(key, {"download_date": today}, config_file)
    if process:
        process_postal_code_source(key, source, config_file)
    return True


def match_postal_code(url, config_file=MENU_CONFIG):
    """Return True if url is POSTAL_CODE shorthand, a GeoNames postal code
    zip URL or a saved GeoNames postal code file, and was handled."""
    r = resolve(url)
    if not r:
        return False
    country, full, where = r
    key = source_key(country, full)
    config = _load_config(config_file)
    srcs = config.get("sources") or {}
    local = not re.match(r"^https?://", where)
    if key in srcs and not local:
        print(f"  Skipping {url}: source key '{key}' already exists in {config_file}",
              file=sys.stderr)
        return True
    entry = srcs.get(key) or make_source_entry(
        key, where, CONTENT_TYPE, "zip", title=_title(country, full),
        description=_DESCRIPTION_CA if country == "CA" else _description(country))
    entry["reachable_from"] = {"source_ontology": os.path.abspath(where) if local else where}
    entry["country"] = country
    entry["level"] = "full" if full else ("fsa" if country == "CA" else "code")
    entry["see_also"] = GEONAMES_PAGE
    entry["license"] = _LICENSE.get(country, _LICENSE[""])
    if country == "CA":
        entry.setdefault("statcan_fsa", STATCAN_FSA_URL)
    entry.setdefault("uses", default_uses(country, srcs))
    if not fetch_postal_code_source(key, entry, config_file, process=False):
        return True
    config.setdefault("sources", {})[key] = entry
    write_config(config, config_file)
    print(f"  Added source '{key}' to {config_file}")
    missing = [k for k in entry["uses"] if k not in srcs]
    if missing:
        print(f"  Note: place names map to Wikidata only through {', '.join(missing)}; "
              f"add {'it' if len(missing) == 1 else 'them'} with -a "
              + " / -a ".join(missing) + f", then run -c {key}")
    process_postal_code_source(key, entry, config_file)
    return True
