"""US Census Bureau geographic areas ("USCENSUS_GEO") source.

One enum, ``USCENSUS_GEO``, holds the codes and names of the geographic areas
that the Census Bureau's cartographic boundary (CB) files describe, placed in
the Census hierarchy, so that a county, tract or place can be picked within
its state, county or other area.  No polygons are kept: only the attribute
table (``.dbf``) of each CB shapefile zip is read, so a later version can add
geometry from the very same downloads.

The area types ("layers") are the entity names of the CB file-name
definitions (``https://www2.census.gov/geo/tiger/GENZ2025/2025_file_name_def.pdf``),
and keys are the layer name in capitals plus the Census GEOID::

    NATION_US, REGION_1, DIVISION_1, STATE_06, COUNTY_06001,
    COUSUB_0600192230, TRACT_06001400100, BG_060014001001, PLACE_0606000,
    CBSA_41860, METDIV_4186041884, CSA_488, CD119_0612, SLDU_06009, ...

The prefix is needed because GEOIDs repeat across layers (a county and a CBSA
both have 5 digits; a region and a division both have 1).  Each value's
``meaning`` is its fully qualified GEOID (``census_geo:0500000US06001``,
which opens the area on data.census.gov).

Hierarchy: is_a and mixins
--------------------------
``is_a`` follows the Census Bureau's standard hierarchy, where each area lies
wholly inside one parent::

    nation > region > division > state > county > county subdivision
        > subbarrio (Puerto Rico) or estate (U.S. Virgin Islands)
    county > census tract > block group

Puerto Rico and the Island Areas belong to no region or division and sit
directly under the nation.  Layers that nest only in a state (place,
consolidated city, congressional and state legislative districts, school
districts, Alaska Native Regional Corporations) are ``is_a`` their state.
National layers that cross state lines (CBSA, CSA, American Indian / Alaska
Native / Native Hawaiian areas) are ``is_a`` a group value for the layer
(``CBSA``, ``CSA``, ``AIANNH``) under the nation; metropolitan divisions are
``is_a`` their CBSA, tribal subdivisions and tribal tracts their AIANNH area,
tribal block groups their tribal tract.

``mixins`` place an area in the other structures it lies wholly inside, as in
``STATCAN_SGC``: a CBSA gets its CSA; a county gets its metropolitan division,
CBSA or CSA (the lowest one present) from the OMB delineation file; a county
that lies wholly in one congressional district gets that district (from the
``county_within_cd119`` layer, whose values are the county parts, ``is_a``
their district with a mixin to their county).  Mixins already implied by
another parent are dropped.

Files
-----
``-f`` writes ``sources/{key}.zip`` holding ``dbf/cb_{year}_{us|ss}_{layer}_{res}.dbf``
for every layer in ``layers`` (the national file where the Census Bureau
offers one, else one file per state, limited to ``states`` when given), plus
the OMB delineation workbook ``list1_2023.xlsx`` when a CBSA, CSA or
metropolitan division layer is asked for.  Each CB zip is downloaded, its
``.dbf`` kept and its geometry dropped.  Local copies of CB zips (or bare
``.dbf`` files) in ``reachable_from.local_folder``, ``sources/`` or the
working folder are used instead of downloading.

``-c`` reads only the zip.

Config entry
------------
::

    USCENSUS_GEO:
      title: US Census Bureau geographic areas (cartographic boundary files 2025)
      name: USCENSUS_GEO
      content_type: USCENSUS_GEO
      reachable_from:
        source_ontology: https://www2.census.gov/geo/tiger/GENZ2025/
      year: 2025
      resolution: 500k       # 500k, 5m or 20m; attributes are the same
      layers: [nation, region, division, state, county]
      states: []             # e.g. [CA, '41']; empty = all
      download_date:

Add layers by name: ``cousub``, ``subbarrio``, ``estate``, ``place``,
``concity``, ``tract``, ``bg``, ``cbsa``, ``csa``, ``metdiv``, ``cd119``,
``county_within_cd119``, ``sldu``, ``sldl``, ``elsd``, ``scsd``, ``unsd``,
``sdadm``, ``aiannh``, ``aitsn``, ``anrc``, ``ttract``, ``tbg``.  ``cd`` means
the newest congress the listing offers.  ``python term_harvester.py -a
USCENSUS_GEO_TRACT`` adds one layer, fetches only its files and rebuilds.

Tracts (about 85,000) and block groups (about 240,000) are offered only per
state; use ``states`` to keep the enum small.
"""

import collections
import datetime
import io
import json
import os
import re
import struct
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
import xml.etree.ElementTree as ET

import yaml

from source_utils import (
    IndentedDumper,
    MENU_CONFIG,
    add_permissible_value,
    log_extraction,
    make_config_schema,
    normalize_text,
    update_source_config,
    write_config,
)

CONTENT_TYPE = "USCENSUS_GEO"
DEFAULT_KEY = "USCENSUS_GEO"
DEFAULT_YEAR = 2025
DEFAULT_RESOLUTION = "500k"
RESOLUTIONS = ("500k", "5m", "20m")
DEFAULT_LAYERS = ["nation", "region", "division", "state", "county"]

GENZ_URL = "https://www2.census.gov/geo/tiger/GENZ{year}/"
SHP_URL = GENZ_URL + "shp/"
DEF_PDF_URL = GENZ_URL + "{year}_file_name_def.pdf"
# OMB delineation of CBSAs, metropolitan divisions and CSAs by county (July
# 2023), the delineation the 2024 and 2025 CB files use.
DELINEATION_URL = ("https://www2.census.gov/programs-surveys/metro-micro/geographies/"
                   "reference-files/2023/delineation-files/list1_2023.xlsx")
DELINEATION_FILE = "list1_2023.xlsx"
GEO_PREFIX = "census_geo"
GEO_URI = "https://data.census.gov/all?g="

_TITLE = "US Census Bureau geographic areas ({year})"
_DESCRIPTION = (
    "Geographic areas of the US Census Bureau's cartographic boundary files "
    "({year}): their GEOID codes and names, placed by is_a in the Census "
    "hierarchy (nation, region, division, state, county, county subdivision, "
    "census tract, block group; other areas within their state or their own "
    "group), with mixins to the metropolitan and other areas they lie wholly in.")

# ---------------------------------------------------------------------------
# Built-in tables (fixed since 1984 / FIPS)
# ---------------------------------------------------------------------------

# FIPS state code: (USPS code, name)
STATES = {
    "01": ("AL", "Alabama"), "02": ("AK", "Alaska"), "04": ("AZ", "Arizona"),
    "05": ("AR", "Arkansas"), "06": ("CA", "California"), "08": ("CO", "Colorado"),
    "09": ("CT", "Connecticut"), "10": ("DE", "Delaware"),
    "11": ("DC", "District of Columbia"), "12": ("FL", "Florida"),
    "13": ("GA", "Georgia"), "15": ("HI", "Hawaii"), "16": ("ID", "Idaho"),
    "17": ("IL", "Illinois"), "18": ("IN", "Indiana"), "19": ("IA", "Iowa"),
    "20": ("KS", "Kansas"), "21": ("KY", "Kentucky"), "22": ("LA", "Louisiana"),
    "23": ("ME", "Maine"), "24": ("MD", "Maryland"), "25": ("MA", "Massachusetts"),
    "26": ("MI", "Michigan"), "27": ("MN", "Minnesota"), "28": ("MS", "Mississippi"),
    "29": ("MO", "Missouri"), "30": ("MT", "Montana"), "31": ("NE", "Nebraska"),
    "32": ("NV", "Nevada"), "33": ("NH", "New Hampshire"), "34": ("NJ", "New Jersey"),
    "35": ("NM", "New Mexico"), "36": ("NY", "New York"),
    "37": ("NC", "North Carolina"), "38": ("ND", "North Dakota"), "39": ("OH", "Ohio"),
    "40": ("OK", "Oklahoma"), "41": ("OR", "Oregon"), "42": ("PA", "Pennsylvania"),
    "44": ("RI", "Rhode Island"), "45": ("SC", "South Carolina"),
    "46": ("SD", "South Dakota"), "47": ("TN", "Tennessee"), "48": ("TX", "Texas"),
    "49": ("UT", "Utah"), "50": ("VT", "Vermont"), "51": ("VA", "Virginia"),
    "53": ("WA", "Washington"), "54": ("WV", "West Virginia"),
    "55": ("WI", "Wisconsin"), "56": ("WY", "Wyoming"),
    "60": ("AS", "American Samoa"), "66": ("GU", "Guam"),
    "69": ("MP", "Commonwealth of the Northern Mariana Islands"),
    "72": ("PR", "Puerto Rico"), "74": ("UM", "U.S. Minor Outlying Islands"),
    "78": ("VI", "United States Virgin Islands"),
}
_FIPS_BY_USPS = {usps: fips for fips, (usps, _) in STATES.items()}

REGIONS = {"1": "Northeast", "2": "Midwest", "3": "South", "4": "West"}
DIVISIONS = {  # division: (region, name)
    "1": ("1", "New England"), "2": ("1", "Middle Atlantic"),
    "3": ("2", "East North Central"), "4": ("2", "West North Central"),
    "5": ("3", "South Atlantic"), "6": ("3", "East South Central"),
    "7": ("3", "West South Central"), "8": ("4", "Mountain"), "9": ("4", "Pacific"),
}
_STATES_BY_DIVISION = {
    "1": "09 23 25 33 44 50", "2": "34 36 42", "3": "17 18 26 39 55",
    "4": "19 20 27 29 31 38 46", "5": "10 11 12 13 24 37 45 51 54",
    "6": "01 21 28 47", "7": "05 22 40 48", "8": "04 08 16 30 32 35 49 56",
    "9": "02 06 15 41 53",
}
STATE_DIVISION = {s: d for d, ss in _STATES_BY_DIVISION.items() for s in ss.split()}

# ---------------------------------------------------------------------------
# Layers: one per CB entity type.  "scope" says whether the Census Bureau
# offers one national file ("us") or one file per state ("state"); the fetch
# step checks the listing in any case.  "group" names the group value that
# holds the layer's areas when they have no area parent.
# ---------------------------------------------------------------------------

LAYERS = {
    "nation":    {"label": "Nation", "scope": "us"},
    "region":    {"label": "Census region", "scope": "us"},
    "division":  {"label": "Census division", "scope": "us"},
    "state":     {"label": "State or equivalent", "scope": "us"},
    "county":    {"label": "County or equivalent", "scope": "us"},
    "cousub":    {"label": "County subdivision", "scope": "state"},
    "subbarrio": {"label": "Subbarrio, a sub-minor civil division of Puerto Rico",
                  "scope": "state"},
    "estate":    {"label": "Estate, a sub-minor civil division of the "
                           "U.S. Virgin Islands", "scope": "state"},
    "tract":     {"label": "Census tract", "scope": "state"},
    "bg":        {"label": "Block group", "scope": "state"},
    "place":     {"label": "Place (incorporated place or census designated place)",
                  "scope": "state"},
    "concity":   {"label": "Consolidated city", "scope": "state"},
    "csa":       {"label": "Combined statistical area", "scope": "us",
                  "group": "Combined statistical areas"},
    "cbsa":      {"label": "Core based statistical area (metropolitan or "
                           "micropolitan statistical area)", "scope": "us",
                  "group": "Core based statistical areas"},
    "metdiv":    {"label": "Metropolitan division", "scope": "us",
                  "group": "Metropolitan divisions"},
    "cd":        {"label": "Congressional district", "scope": "us"},
    "county_within_cd": {"label": "Part of a county within a congressional district",
                         "scope": "us"},
    "sldu":      {"label": "State legislative district, upper chamber", "scope": "state"},
    "sldl":      {"label": "State legislative district, lower chamber", "scope": "state"},
    "elsd":      {"label": "Elementary school district", "scope": "state"},
    "scsd":      {"label": "Secondary school district", "scope": "state"},
    "unsd":      {"label": "Unified school district", "scope": "state"},
    "sdadm":     {"label": "School district administrative area", "scope": "state"},
    "aiannh":    {"label": "American Indian, Alaska Native or Native Hawaiian area",
                  "scope": "us",
                  "group": "American Indian, Alaska Native and Native Hawaiian areas"},
    "aitsn":     {"label": "American Indian tribal subdivision", "scope": "us"},
    "anrc":      {"label": "Alaska Native Regional Corporation", "scope": "state"},
    "ttract":    {"label": "Tribal census tract", "scope": "us"},
    "tbg":       {"label": "Tribal block group", "scope": "us"},
}
# Processing order: parents before children.
_ORDER = list(LAYERS)
# Layers whose titles list their containing areas with "; " (Census style).
_SEMI = {"tract", "bg", "ttract", "tbg"}
# Layers whose titles name their containing areas up to the state or AIANNH area.
_CHAIN = {"county", "cousub", "subbarrio", "estate", "tract", "bg", "place",
          "concity", "cd", "county_within_cd", "sldu", "sldl", "elsd", "scsd",
          "unsd", "sdadm", "anrc", "aitsn", "ttract", "tbg"}

_CB_NAME_RE = re.compile(
    r"^cb_(\d{4})_(us|\d\d)_([a-z0-9_]+?)_(500k|5m|20m)\.(zip|dbf)$", re.I)


def layer_spec_name(entity):
    """LAYERS key for a CB entity name ('cd119' -> 'cd')."""
    e = entity.lower()
    if re.fullmatch(r"cd\d*", e):
        return "cd"
    if re.fullmatch(r"county_within_cd\d*", e):
        return "county_within_cd"
    return e if e in LAYERS else None


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _zip_path(key):
    return f"sources/{key}.zip"


def _config(config_file):
    try:
        with open(config_file) as f:
            return yaml.safe_load(f) or {}
    except OSError:
        return {}


def _year(source):
    try:
        return int(source.get("year") or DEFAULT_YEAR)
    except (TypeError, ValueError):
        return DEFAULT_YEAR


def _states_filter(source):
    """Set of FIPS state codes from config ``states`` (USPS or FIPS), or None."""
    want = source.get("states") or []
    if isinstance(want, str):
        want = re.split(r"[,\s]+", want)
    out = set()
    for s in want:
        s = str(s).strip().upper()
        if not s:
            continue
        if s.isdigit():
            out.add(s.zfill(2))
        elif s in _FIPS_BY_USPS:
            out.add(_FIPS_BY_USPS[s])
        else:
            print(f"  Warning: unknown state {s!r} in states:", file=sys.stderr)
    return out or None


def requested_layers(source):
    """CB entity names (e.g. 'county', 'cd119') the source asks for, in order."""
    want = source.get("layers")
    if want is None:
        want = DEFAULT_LAYERS
    if isinstance(want, str):
        want = re.split(r"[,\s]+", want)
    out = []
    for w in want:
        w = str(w).strip().lower()
        if not w:
            continue
        if not layer_spec_name(w):
            print(f"  Warning: unknown Census layer {w!r}; known: "
                  f"{', '.join(LAYERS)}", file=sys.stderr)
            continue
        if w not in out:
            out.append(w)
    return out


# ---------------------------------------------------------------------------
# dBASE (.dbf) and .xlsx readers (stdlib only)
# ---------------------------------------------------------------------------

def read_dbf(data, encoding="utf-8"):
    """Records of a dBASE III table as a list of {field: str}."""
    if len(data) < 32:
        return []
    n_records, header_len, record_len = struct.unpack("<IHH", data[4:12])
    fields = []
    pos = 32
    while pos + 32 <= header_len and data[pos] != 0x0D:
        name = data[pos:pos + 11].split(b"\x00")[0].decode("ascii", "replace").strip()
        length = data[pos + 16]
        fields.append((name, length))
        pos += 32
    rows = []
    pos = header_len
    for _ in range(n_records):
        rec = data[pos:pos + record_len]
        pos += record_len
        if len(rec) < record_len:
            break
        if rec[:1] == b"*":  # deleted
            continue
        row, off = {}, 1
        for name, length in fields:
            raw = rec[off:off + length]
            off += length
            try:
                val = raw.decode(encoding)
            except UnicodeDecodeError:
                val = raw.decode("latin-1")
            row[name] = val.strip()
        rows.append(row)
    return rows


_XNS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def _xlsx_col(ref):
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1


def read_xlsx_rows(data):
    """Rows (lists of str) of the first sheet of an .xlsx workbook."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in root.findall("m:si", _XNS):
                shared.append("".join(t.text or "" for t in si.iter(f"{{{_XNS['m']}}}t")))
        sheets = sorted(n for n in z.namelist()
                        if re.match(r"xl/worksheets/sheet\d+\.xml$", n))
        if not sheets:
            return []
        root = ET.fromstring(z.read(sheets[0]))
    rows = []
    for r in root.iter(f"{{{_XNS['m']}}}row"):
        cells = {}
        for c in r.findall("m:c", _XNS):
            v = c.find("m:v", _XNS)
            t = c.get("t")
            if t == "inlineStr":
                text = "".join(x.text or "" for x in c.iter(f"{{{_XNS['m']}}}t"))
            elif v is None:
                text = ""
            elif t == "s":
                text = shared[int(v.text)]
            else:
                text = v.text or ""
            cells[_xlsx_col(c.get("r"))] = text.strip()
        if cells:
            rows.append([cells.get(i, "") for i in range(max(cells) + 1)])
    return rows


def read_delineation(data):
    """[{cbsa, metdiv, csa, county (5-digit FIPS)}] from OMB list1 workbook."""
    rows = read_xlsx_rows(data)
    head = None
    out = []
    for r in rows:
        low = [c.lower() for c in r]
        if head is None:
            if "cbsa code" in low:
                head = {name: i for i, name in enumerate(low)}
            continue

        def col(*names):
            for n in names:
                i = head.get(n)
                if i is not None and i < len(r):
                    return r[i].strip()
            return ""
        st = col("fips state code")
        co = col("fips county code")
        cb = col("cbsa code")
        if not (st and co and cb and st.isdigit() and co.isdigit()):
            continue
        out.append({"cbsa": cb, "metdiv": col("metropolitan division code"),
                    "csa": col("csa code"),
                    "county": st.zfill(2) + co.zfill(3)})
    return out


# ---------------------------------------------------------------------------
# -f: CB attribute tables into sources/{key}.zip
# ---------------------------------------------------------------------------

_HTTP_HEADERS = {
    "User-Agent": "term-harvester (+https://github.com/ClimateSmartAgCollab/term-harvester)",
}


def _open(url, timeout=300):
    req = urllib.request.Request(url, headers=_HTTP_HEADERS)
    return urllib.request.urlopen(req, timeout=timeout)


def _download(url, timeout=300):
    with _open(url, timeout) as r:
        return r.read()


def _download_to_file(url, timeout=600):
    """Download to a temporary file; return its path (caller deletes it)."""
    fd, path = tempfile.mkstemp(suffix=".zip")
    try:
        with _open(url, timeout) as r, os.fdopen(fd, "wb") as f:
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
    except BaseException:
        os.unlink(path)
        raise
    return path


def list_cb_files(year):
    """Names of the CB shapefile zips in the year's shp/ folder, or None."""
    try:
        html_text = _download(SHP_URL.format(year=year), timeout=120).decode(
            "utf-8", "replace")
    except Exception as e:
        print(f"  Note: could not list {SHP_URL.format(year=year)} ({e}); "
              f"trying file names directly", file=sys.stderr)
        return None
    names = set(re.findall(r'href="(cb_\d{4}_[^"/]+?\.zip)"', html_text, re.I))
    return names or None


def _resolve_entity(entity, year, listing):
    """'cd' -> the newest 'cdNNN' in the listing (or cd119 without one)."""
    e = entity.lower()
    if e in ("cd", "county_within_cd"):
        found = set()
        for n in listing or ():
            m = _CB_NAME_RE.match(n)
            if m and re.fullmatch(e + r"\d+", m.group(3).lower()):
                found.add(m.group(3).lower())
        return max(found, key=lambda x: int(re.sub(r"\D", "", x))) if found else e + "119"
    return e


def cb_files_for(entity, year, resolution, listing, states):
    """CB zip names to fetch for one entity: the national file if listed, else
    the per-state files (limited to *states*).  Without a listing, the
    national name followed by every per-state name."""
    res_order = [resolution] + [r for r in RESOLUTIONS if r != resolution]
    if listing is not None:
        for res in res_order:
            nat = f"cb_{year}_us_{entity}_{res}.zip"
            if nat in listing:
                return [nat]
            per = sorted(n for n in listing
                         if re.fullmatch(rf"cb_{year}_(\d\d)_{re.escape(entity)}_{res}\.zip",
                                         n, re.I)
                         and (not states or n.split("_")[2] in states))
            if per:
                return per
        return []
    nat = [f"cb_{year}_us_{entity}_{resolution}.zip"]
    per = [f"cb_{year}_{s}_{entity}_{resolution}.zip" for s in sorted(STATES)
           if not states or s in states]
    return nat + per


def _local_copy(name, source):
    """Path of a local copy of a CB zip (or its bare .dbf), if any."""
    reach = source.get("reachable_from") or {}
    stem = name[:-4]
    for folder in (reach.get("local_folder"), "sources", "."):
        if not folder:
            continue
        for cand in (name, stem + ".dbf"):
            p = os.path.join(folder, cand)
            if os.path.exists(p):
                return p
    return None


def _dbf_members_from_zip(path_or_bytes):
    """{member name: bytes} of the .dbf and .cpg files in a CB zip."""
    src = io.BytesIO(path_or_bytes) if isinstance(path_or_bytes, bytes) else path_or_bytes
    out = {}
    with zipfile.ZipFile(src) as z:
        for n in z.namelist():
            if n.lower().endswith((".dbf", ".cpg")):
                out[os.path.basename(n)] = z.read(n)
    return out


def _get_cb_file(name, year, source, required):
    """{member: bytes} for one CB zip, from a local copy or the Census site.
    Returns None when the file does not exist (404) or cannot be read."""
    local = _local_copy(name, source)
    if local:
        if local.lower().endswith(".dbf"):
            with open(local, "rb") as f:
                return {os.path.basename(local): f.read()}
        return _dbf_members_from_zip(local)
    url = SHP_URL.format(year=year) + name
    try:
        path = _download_to_file(url)
    except urllib.error.HTTPError as e:
        if e.code != 404 or required:
            print(f"  Warning: could not download {url} ({e})", file=sys.stderr)
        return None
    except Exception as e:
        print(f"  Warning: could not download {url} ({e})", file=sys.stderr)
        return None
    try:
        return _dbf_members_from_zip(path)
    except zipfile.BadZipFile as e:
        print(f"  Warning: {url} is not a zip ({e})", file=sys.stderr)
        return None
    finally:
        os.unlink(path)


def _fetch_layers(entities, year, resolution, states, source, listing):
    """{zip member: bytes} for the given CB entities."""
    members = {}
    for entity in entities:
        ent = _resolve_entity(entity, year, listing)
        names = cb_files_for(ent, year, resolution, listing, states)
        if not names:
            print(f"  Warning: no cb_{year}_*_{ent}_*.zip in the Census listing",
                  file=sys.stderr)
            continue
        got = 0
        for i, name in enumerate(names):
            files = _get_cb_file(name, year, source, required=listing is not None)
            if files:
                for n, data in files.items():
                    members["dbf/" + n] = data
                got += 1
            # Without a listing, names[0] is the national file: when it exists,
            # the per-state names after it are not needed.
            if listing is None and i == 0 and files:
                break
        print(f"  {ent}: {got} file(s)")
    return members


def _needs_delineation(entities):
    return any(layer_spec_name(e) in ("cbsa", "csa", "metdiv") for e in entities)


def _get_delineation(source):
    reach = source.get("reachable_from") or {}
    for p in (reach.get("delineation_file"), os.path.join("sources", DELINEATION_FILE),
              DELINEATION_FILE):
        if p and os.path.exists(p):
            with open(p, "rb") as f:
                return f.read()
    url = source.get("delineation_url") or DELINEATION_URL
    try:
        return _download(url)
    except Exception as e:
        print(f"  Warning: could not download {url} ({e}); counties get no "
              f"CBSA mixins", file=sys.stderr)
        return None


def _write_zip(key, members, manifest):
    os.makedirs("sources", exist_ok=True)
    path = _zip_path(key)
    tmp = path + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in sorted(members.items()):
            z.writestr(name, data)
        z.writestr("manifest.json", json.dumps(manifest, indent=2))
    os.replace(tmp, path)
    return path


def fetch_uscensus_geo_source(key, source, config_file=MENU_CONFIG, locales=None,
                              only_layers=None):
    """Write the attribute tables of the requested CB layers to sources/{key}.zip.

    With *only_layers*, fetch just those layers and keep the zip's other files.
    """
    year = _year(source)
    resolution = str(source.get("resolution") or DEFAULT_RESOLUTION).lower()
    states = _states_filter(source)
    entities = only_layers or requested_layers(source)
    listing = list_cb_files(year)

    members = {}
    if only_layers and os.path.exists(_zip_path(key)):
        members, _ = read_zip(_zip_path(key))
        members = {n: d for n, d in members.items()}
    members.update(_fetch_layers(entities, year, resolution, states, source, listing))
    if _needs_delineation(requested_layers(source)) and DELINEATION_FILE not in members:
        data = _get_delineation(source)
        if data:
            members[DELINEATION_FILE] = data
            print(f"  {DELINEATION_FILE}: {len(data):,} bytes")
    if not any(n.startswith("dbf/") for n in members):
        print(f"  Error: no Census attribute tables fetched; {_zip_path(key)} not "
              f"written", file=sys.stderr)
        return False
    manifest = {"year": year, "resolution": resolution,
                "source": SHP_URL.format(year=year),
                "states": sorted(states) if states else [],
                "files": sorted(n for n in members if n.startswith("dbf/"))}
    path = _write_zip(key, members, manifest)
    n_dbf = sum(1 for n in members if n.lower().endswith(".dbf"))
    print(f"  Wrote {path}: {n_dbf} attribute table(s)")
    update_source_config(key, {"download_date": datetime.date.today().isoformat(),
                               "file_format": "zip"}, config_file)
    return True


def read_zip(path):
    """({member name: bytes}, manifest dict)."""
    members, manifest = {}, {}
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            if n == "manifest.json":
                manifest = json.loads(z.read(n).decode("utf-8"))
            else:
                members[n] = z.read(n)
    return members, manifest


# ---------------------------------------------------------------------------
# -c: build the enum
# ---------------------------------------------------------------------------

def _f(rec, *names):
    for n in names:
        v = rec.get(n)
        if v:
            return v
    return ""


class CensusGeo:
    """Areas keyed LAYER_GEOID with title, layer, is_a and mixins."""

    def __init__(self):
        self.title = {}
        self.short = {}
        self.layer = {}
        self.geoid = {}
        self.geoidfq = {}
        self.is_a = {}
        self.mixins = collections.defaultdict(list)
        self.order = []
        self.state_name = {f: n for f, (_, n) in STATES.items()}

    def add(self, key, layer, geoid, short, parent=None, geoidfq=None):
        if key in self.title:
            return False
        self.title[key] = short
        self.short[key] = short
        self.layer[key] = layer
        self.geoid[key] = geoid
        if geoidfq:
            self.geoidfq[key] = geoidfq
        if parent:
            self.is_a[key] = parent
        self.order.append(key)
        return True

    def first(self, *keys):
        for k in keys:
            if k and k in self.title:
                return k
        return None

    def group(self, layer):
        """Key of the group value for *layer*, created on first use."""
        g = layer.upper()
        if g not in self.title:
            label = LAYERS[layer_spec_name(layer)].get("group") or LAYERS[
                layer_spec_name(layer)]["label"]
            self.add(g, "group", "", label, parent=self.first("NATION_US"))
        return g

    def add_mixin(self, key, parent):
        if parent and parent in self.title and parent != self.is_a.get(key) \
                and parent not in self.mixins[key]:
            self.mixins[key].append(parent)

    def ancestors(self, key, skip=None):
        seen, stack = set(), [key]
        while stack:
            k = stack.pop()
            parents = ([self.is_a[k]] if k in self.is_a else []) + self.mixins.get(k, [])
            for p in parents:
                if k == key and p == skip:
                    continue
                if p not in seen:
                    seen.add(p)
                    stack.append(p)
        return seen

    def reduce(self):
        """Drop mixins already reachable through another parent."""
        dropped = 0
        for k in list(self.mixins):
            for m in list(self.mixins[k]):
                if m in self.ancestors(k, skip=m):
                    self.mixins[k].remove(m)
                    dropped += 1
        return dropped


def _builtin_spine(geo, layers):
    """Nation, regions and divisions from the built-in tables."""
    if "nation" in layers:
        geo.add("NATION_US", "nation", "US", "United States", geoidfq="0100000US")
    if "region" in layers:
        for r, name in REGIONS.items():
            geo.add(f"REGION_{r}", "region", r, f"{name} Region",
                    parent=geo.first("NATION_US"), geoidfq=f"0200000US{r}")
    if "division" in layers:
        for d, (r, name) in DIVISIONS.items():
            geo.add(f"DIVISION_{d}", "division", d, f"{name} Division",
                    parent=geo.first(f"REGION_{r}", "NATION_US"),
                    geoidfq=f"0300000US{d}")


def _parent_for(geo, layer, rec, geoid, prefix_of):
    """is_a parent key of one record of *layer* (spec name)."""
    st = _f(rec, "STATEFP") or (geoid[:2] if layer not in (
        "nation", "region", "division", "csa", "cbsa", "metdiv", "aiannh", "aitsn",
        "ttract", "tbg") else "")
    co = _f(rec, "COUNTYFP")
    if layer == "region":
        return geo.first("NATION_US")
    if layer == "division":
        reg = _f(rec, "REGIONCE") or DIVISIONS.get(geoid, ("",))[0]
        return geo.first(f"REGION_{reg}", "NATION_US")
    if layer == "state":
        div = _f(rec, "DIVISIONCE") or STATE_DIVISION.get(geoid, "")
        reg = _f(rec, "REGIONCE") or DIVISIONS.get(div, ("",))[0]
        return geo.first(f"DIVISION_{div}" if div else None,
                         f"REGION_{reg}" if reg else None, "NATION_US")
    state = f"STATE_{st}" if st else None
    if layer == "county":
        return geo.first(state)
    county = f"COUNTY_{st}{co or geoid[2:5]}" if st else None
    if layer in ("cousub", "tract"):
        return geo.first(county, state)
    if layer in ("subbarrio", "estate"):
        cs = _f(rec, "COUSUBFP") or geoid[5:10]
        return geo.first(f"{prefix_of('cousub')}_{st}{co or geoid[2:5]}{cs}", county, state)
    if layer == "bg":
        tr = _f(rec, "TRACTCE") or geoid[5:11]
        return geo.first(f"TRACT_{st}{co or geoid[2:5]}{tr}", county, state)
    if layer == "metdiv":
        cb = _f(rec, "CBSAFP") or geoid[:5]
        return geo.first(f"CBSA_{cb}") or geo.group("metdiv")
    if layer in ("csa", "cbsa", "aiannh"):
        return geo.group(layer)
    if layer == "aitsn" or layer == "ttract":
        ai = _f(rec, "AIANNHCE") or geoid[:4]
        return geo.first(f"AIANNH_{ai}") or geo.group("aiannh")
    if layer == "tbg":
        ai = _f(rec, "AIANNHCE") or geoid[:4]
        tt = _f(rec, "TTRACTCE") or geoid[4:10]
        return geo.first(f"TTRACT_{ai}{tt}", f"AIANNH_{ai}") or geo.group("aiannh")
    if layer == "county_within_cd":
        cdfp = _f(rec, *[k for k in rec if re.fullmatch(r"CD\d*FP", k)]) or geoid[2:4]
        return geo.first(f"{prefix_of('cd')}_{st}{cdfp}", state)
    if layer == "anrc":
        return geo.first(state, "STATE_02")
    # place, concity, cd, sld*, *sd*, sdadm
    return geo.first(state) or geo.group(layer)


def _short_name(layer, rec):
    name = _f(rec, "NAMELSAD", "NAME")
    if layer == "region" and name and "region" not in name.lower():
        name += " Region"
    if layer == "division" and name and "division" not in name.lower():
        name += " Division"
    if layer == "county_within_cd" and name and "part" not in name.lower():
        name += " (part)"
    return normalize_text(name)


def _chain_title(geo, key, layer):
    """Census-style display name: the area, then its containing areas up to
    the state (or AIANNH area)."""
    parts = [geo.short[key]]
    k = geo.is_a.get(key)
    while k and geo.layer.get(k) not in (None, "group", "division", "region", "nation"):
        parts.append(geo.short[k])
        if geo.layer[k] in ("state", "aiannh"):
            break
        k = geo.is_a.get(k)
    return ("; " if layer in _SEMI else ", ").join(parts)


def build(members, source, manifest=None):
    """Return a CensusGeo from the zip members."""
    manifest = manifest or {}
    layers_cfg = requested_layers(source)
    spec_names = {layer_spec_name(e) for e in layers_cfg}
    states = _states_filter(source)
    geo = CensusGeo()

    # Tables by layer, in processing order.
    tables = collections.defaultdict(list)
    entity_of = {}
    for name, data in members.items():
        base = os.path.basename(name)
        m = _CB_NAME_RE.match(base)
        if not m or not base.lower().endswith(".dbf"):
            continue
        spec = layer_spec_name(m.group(3))
        if not spec:
            continue
        if spec not in spec_names:
            continue
        cpg = members.get(name[:-4] + ".cpg")
        enc = (cpg.decode("ascii", "replace").strip() if cpg else "") or "utf-8"
        if enc.upper() in ("UTF-8", "UTF8"):
            enc = "utf-8"
        try:
            rows = read_dbf(data, enc)
        except LookupError:
            rows = read_dbf(data)
        tables[spec].extend(rows)
        entity_of[spec] = m.group(3).upper()

    def prefix_of(spec):
        if spec in entity_of:
            return entity_of[spec]
        for e in layers_cfg:
            if layer_spec_name(e) == spec:
                return e.upper()
        return spec.upper()

    _builtin_spine(geo, spec_names)
    # With a states filter, keep only the metropolitan areas that have a
    # county in those states (from the delineation).
    metro_ok = None
    if states and DELINEATION_FILE in members:
        metro_ok = {"cbsa": set(), "csa": set(), "metdiv": set()}
        for row in read_delineation(members[DELINEATION_FILE]):
            if row["county"][:2] in states:
                metro_ok["cbsa"].add(row["cbsa"])
                if row["csa"]:
                    metro_ok["csa"].add(row["csa"])
                if row["metdiv"]:
                    metro_ok["metdiv"].add(row["metdiv"])
    metro_field = {"cbsa": "CBSAFP", "csa": "CSAFP", "metdiv": "METDIVFP"}
    counts = collections.Counter()
    dup = collections.Counter()
    for spec in _ORDER:
        if spec not in spec_names:
            continue
        rows = tables.get(spec, [])
        if not rows and spec not in ("nation", "region", "division"):
            print(f"  Warning: no {spec} table in the zip; run -f", file=sys.stderr)
        # Spine layers come in code order so the tree reads in order.
        rows = sorted(rows, key=lambda r: _f(r, "GEOID", "GEOIDFQ", "AFFGEOID"))
        for rec in rows:
            geoid = _f(rec, "GEOID")
            if not geoid:
                fq = _f(rec, "GEOIDFQ", "AFFGEOID")
                geoid = fq.split("US", 1)[1] if "US" in fq else ""
            if spec == "nation":
                geoid = geoid or "US"
            if not geoid:
                continue
            st = _f(rec, "STATEFP")
            if spec == "state":
                st = geoid
            elif not st and spec in ("county", "cousub", "subbarrio", "estate", "tract",
                                     "bg", "place", "concity", "cd", "county_within_cd",
                                     "sldu", "sldl", "elsd", "scsd", "unsd", "sdadm",
                                     "anrc"):
                st = geoid[:2]
            if states and st and st not in states:
                continue
            if metro_ok is not None and spec in metro_ok:
                code = _f(rec, metro_field[spec]) or (geoid[-5:] if spec == "metdiv" else geoid)
                if code not in metro_ok[spec]:
                    continue
            key = f"{prefix_of(spec)}_{geoid}"
            if spec == "nation":
                key = "NATION_US"
            if spec in ("region", "division", "nation") and key in geo.title:
                # Built-in node: take the file's name and GEOIDFQ.
                name = _short_name(spec, rec)
                if name:
                    geo.title[key] = geo.short[key] = name
                fq = _f(rec, "GEOIDFQ", "AFFGEOID")
                if fq:
                    geo.geoidfq[key] = fq
                continue
            if spec == "state" and st in STATES:
                geo.state_name[st] = _f(rec, "NAME") or geo.state_name[st]
            parent = _parent_for(geo, spec, rec, geoid, prefix_of)
            short = _short_name(spec, rec) or geoid
            fq = _f(rec, "GEOIDFQ", "AFFGEOID") or None
            if key in geo.title:
                if geo.geoidfq.get(key) == fq:
                    continue
                dup[spec] += 1
                key = f"{key}_{dup[spec]}"
            geo.add(key, spec, geoid, short, parent=parent, geoidfq=fq)
            counts[spec] += 1
            # Mixins carried in the record itself.
            if spec == "cbsa" and _f(rec, "CSAFP"):
                geo.add_mixin(key, f"CSA_{_f(rec, 'CSAFP')}")
            if spec == "county_within_cd":
                co = _f(rec, "COUNTYFP") or geoid[-3:]
                geo.add_mixin(key, f"COUNTY_{st}{co}")
    for spec in ("nation", "region", "division"):
        n = sum(1 for k in geo.order if geo.layer[k] == spec)
        if n:
            counts[spec] = n
    counts = collections.Counter({s: counts[s] for s in _ORDER if counts.get(s)})
    for spec, n in counts.items():
        if dup.get(spec):
            print(f"  Note: {dup[spec]} {spec} GEOIDs repeat; suffixed _2, _3, ...")

    _weave_counties(geo, members, prefix_of)

    # Titles.
    for key in geo.order:
        layer = geo.layer[key]
        if layer in _CHAIN:
            geo.title[key] = _chain_title(geo, key, layer)
    _dedup_titles(geo)
    geo.counts = counts
    return geo


def _weave_counties(geo, members, prefix_of):
    """County mixins: metropolitan division / CBSA / CSA from the delineation,
    and congressional district for counties wholly in one district."""
    data = members.get(DELINEATION_FILE)
    if data:
        n = 0
        for row in read_delineation(data):
            ck = f"COUNTY_{row['county']}"
            if ck not in geo.title:
                continue
            md = row["metdiv"]
            target = geo.first(
                f"METDIV_{row['cbsa']}{md}" if md else None,
                f"METDIV_{md}" if md else None,
                f"CBSA_{row['cbsa']}",
                f"CSA_{row['csa']}" if row["csa"] else None)
            if target:
                geo.add_mixin(ck, target)
                n += 1
        if n:
            print(f"  Delineation: {n} counties placed in CBSAs or CSAs")
    # Counties with exactly one part in the county_within_cd layer lie wholly
    # in that district.
    parts = collections.defaultdict(list)
    for k in geo.order:
        if geo.layer[k] == "county_within_cd":
            for m in geo.mixins.get(k, []):
                if m.startswith("COUNTY_"):
                    parts[m].append(geo.is_a.get(k))
    for county, cds in parts.items():
        if len(cds) == 1 and cds[0]:
            geo.add_mixin(county, cds[0])


def _dedup_titles(geo):
    by_title = collections.defaultdict(list)
    for k in geo.order:
        by_title[geo.title[k]].append(k)
    n = 0
    for t, keys in by_title.items():
        if len(keys) > 1:
            for k in keys:
                geo.title[k] = f"{t} ({geo.geoid[k] or k})"
                n += 1
    if n:
        print(f"  Disambiguated {n} duplicate titles with their GEOID")


def _tree_order(geo):
    """Keys depth-first from the roots, children in key order."""
    children = collections.defaultdict(list)
    roots = []
    for k in geo.order:
        p = geo.is_a.get(k)
        (children[p] if p in geo.title else roots).append(k)
    out, seen = [], set()

    def walk(k):
        stack = [k]
        while stack:
            x = stack.pop()
            if x in seen:
                continue
            seen.add(x)
            out.append(x)
            stack.extend(reversed(children.get(x, [])))
    for r in roots:
        walk(r)
    out.extend(k for k in geo.order if k not in seen)
    return out


def permissible_values(geo):
    pvs = {}
    for k in _tree_order(geo):
        layer = geo.layer[k]
        if layer == "group":
            desc = None
        else:
            desc = f"{LAYERS[layer]['label']}; GEOID {geo.geoid[k]}"
        fq = geo.geoidfq.get(k)
        add_permissible_value(
            pvs, k, title=geo.title[k], description=desc, is_a=geo.is_a.get(k),
            mixins=geo.mixins.get(k) or None,
            meaning=(GEO_URI + fq) if fq else None,
            prefixes={GEO_PREFIX: GEO_URI})
    return pvs


def process_uscensus_geo_source(key, source, config_file=MENU_CONFIG, locales=None):
    """Build sources/{key}.yaml from sources/{key}.zip."""
    path = _zip_path(key)
    if not os.path.exists(path):
        print(f"Skipping {key}: {path} not found — run -f {key} to fetch first",
              file=sys.stderr)
        return
    members, manifest = read_zip(path)
    geo = build(members, source, manifest)
    dropped = geo.reduce()
    if dropped:
        print(f"  Dropped {dropped} mixins already implied by other parents")
    pvs = permissible_values(geo)
    year = _year(source)
    title = source.get("title") or _TITLE.format(year=year)
    description = source.get("description") or _DESCRIPTION.format(year=year)
    enum_name = source.get("enum_name") or key
    schema = make_config_schema(
        id=(source.get("reachable_from") or {}).get("source_ontology")
        or GENZ_URL.format(year=year),
        name=key, title=title, description=description,
        version=str(source.get("version") or year),
        prefixes={GEO_PREFIX: GEO_URI},
        enums={enum_name: {"name": enum_name, "title": title,
                           "description": description, "permissible_values": pvs}},
    )
    yaml_path = f"sources/{key}.yaml"
    with open(yaml_path, "w", encoding="utf-8") as f:
        yaml.dump(schema, f, Dumper=IndentedDumper, default_flow_style=False,
                  sort_keys=False)
    n_mix = sum(len(v) for v in geo.mixins.values())
    counts = ", ".join(f"{n:,} {layer}" for layer, n in geo.counts.items())
    print(f"  Written {len(pvs):,} values ({counts}; {n_mix:,} mixins) to {yaml_path}")
    log_extraction(key, count=len(pvs))


# ---------------------------------------------------------------------------
# -a
# ---------------------------------------------------------------------------

_URL_RE = re.compile(
    r"census\.gov/geo/tiger/GENZ(\d{4})|(?:^|/)(\d{4})_file_name_def\.pdf$|"
    r"(?:^|/)cb_(\d{4})_(?:us|\d\d)_[a-z0-9_]+_(?:500k|5m|20m)\.(?:zip|dbf)$", re.I)
_LAYER_SHORTCUT_RE = re.compile(r"^USCENSUS_GEO_([A-Za-z0-9_]+)$", re.I)


def new_entry(year=DEFAULT_YEAR, local_folder=None):
    entry = {
        "title": _TITLE.format(year=year),
        "name": DEFAULT_KEY,
        "content_type": CONTENT_TYPE,
        "reachable_from": {"source_ontology": GENZ_URL.format(year=year)},
        "year": year,
        "resolution": DEFAULT_RESOLUTION,
        "layers": list(DEFAULT_LAYERS),
        "states": [],
        "download_date": None,
    }
    if local_folder:
        entry["reachable_from"]["local_folder"] = local_folder
    return entry


def _add_layer(entity, config_file=MENU_CONFIG):
    """Add one layer to USCENSUS_GEO (creating the source if needed), fetch
    only its files, and rebuild."""
    entity = entity.lower()
    if not layer_spec_name(entity):
        print(f"  Unknown Census layer {entity!r}; known: {', '.join(LAYERS)}",
              file=sys.stderr)
        return True
    config = _config(config_file)
    sources = config.setdefault("sources", {})
    if DEFAULT_KEY not in sources:
        sources[DEFAULT_KEY] = new_entry()
        write_config(config, config_file)
        print(f"  Added '{DEFAULT_KEY}' to {config_file}")
        config = _config(config_file)
    source = config["sources"][DEFAULT_KEY]
    layers = requested_layers(source)
    if entity in layers:
        print(f"  Layer {entity!r} already in {DEFAULT_KEY}; refetching it")
    else:
        layers.append(entity)
        update_source_config(DEFAULT_KEY, {"layers": layers}, config_file)
        print(f"  Added layer {entity!r} to {DEFAULT_KEY} (layers: {layers})")
        source = _config(config_file)["sources"][DEFAULT_KEY]
    only = None if not os.path.exists(_zip_path(DEFAULT_KEY)) else [entity]
    if fetch_uscensus_geo_source(DEFAULT_KEY, source, config_file, only_layers=only):
        process_uscensus_geo_source(DEFAULT_KEY, _config(config_file)["sources"][DEFAULT_KEY],
                                    config_file)
    return True


def match_uscensus_geo(url, config_file=MENU_CONFIG):
    """Return True if *url* names the Census CB files (GENZyyyy folder or
    file-name definitions PDF, a CB zip, or a folder holding CB zips), the
    alias ``USCENSUS_GEO``, or a layer shortcut ``USCENSUS_GEO_TRACT``, and
    was handled."""
    url = url.strip()
    if url.upper() == DEFAULT_KEY:
        url = DEF_PDF_URL.format(year=DEFAULT_YEAR)
    m = _LAYER_SHORTCUT_RE.match(url)
    if m:
        return _add_layer(m.group(1), config_file)

    local_folder = None
    year = None
    if os.path.isdir(url):
        names = [n for n in os.listdir(url) if _CB_NAME_RE.match(n)]
        if not names:
            return False
        local_folder = url
        year = int(_CB_NAME_RE.match(sorted(names)[-1]).group(1))
    else:
        m = _URL_RE.search(url)
        if not m:
            return False
        year = int(next(g for g in m.groups() if g))
        if os.path.exists(url):
            local_folder = os.path.dirname(url) or "."

    config = _config(config_file)
    if DEFAULT_KEY in (config.get("sources") or {}):
        print(f"  Skipping {url}: source key '{DEFAULT_KEY}' already exists in "
              f"{config_file}")
        return True
    entry = new_entry(year, local_folder)
    config.setdefault("sources", {})[DEFAULT_KEY] = entry
    write_config(config, config_file)
    print(f"  Added '{DEFAULT_KEY}' to {config_file}")
    if fetch_uscensus_geo_source(DEFAULT_KEY, entry, config_file):
        process_uscensus_geo_source(DEFAULT_KEY, _config(config_file)["sources"][DEFAULT_KEY],
                                    config_file)
    return True
