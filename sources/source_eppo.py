"""EPPO codes and pest lists (EPPO Global Database) as Term Harvester source.

EPPO, the European and Mediterranean Plant Protection Organization, gives
every plant, pest (insects, mites, nematodes, fungi, bacteria, viruses...)
and many groups of them a short code, the EPPO Code (``BEMITA`` Bemisia
tabaci, ``SOLTU`` Solanum tuberosum, ``1SOLF`` Solanaceae).  The EPPO Global
Database (https://gd.eppo.int) shows each code's names, taxonomy, hosts and
its place on regulated pest lists.

Data comes from two places, both of which need a free EPPO account at
https://data.eppo.int (the account holder accepts EPPO's Open Data Licence
there; Term Harvester does not):

1. The EPPO Codes download (data.eppo.int, "EPPO Codes" in the dashboard),
   saved by hand and added with ``-a <file>``.  Read here:
   - SQLite (``sqlite.zip`` / ``eppocodes.sqlite``): tables ``t_codes``
     (codeid, eppocode, dtcode, status, c_date, m_date) and ``t_names``
     (nameid, codeid, fullname, codelang, isocountry, preferred, idauth,
     status, c_date, m_date); an authorities table (``idauth`` plus a text
     column) and a links table (``codeid`` plus a parent column) are found
     by their columns when the file has them;
   - the Bayer flat files (``PFLNAME.TXT``, ``PFLGROUP.TXT``, ``PFLLINK.TXT``,
     ``GAI*``, ``GAF*``; UTF-16LE, comma separated, quoted), whose LINK files
     give each code's groups (the taxonomy);
   - XML Access (``<dataroot><name>...``), names only.
   Several formats may sit in the zip together; names come from the first
   of SQLite, XML Access, Bayer that has them, and links from all.
2. The EPPO Global Database REST API v2 (https://api.eppo.int/gd/v2, API
   key from the same account in the environment variable ``EPPO_API_KEY``,
   or the one the entry's ``api_key_env:`` names): the regulated pest lists
   the entry's ``lists:`` names (``rppo:9A`` EPPO A1/A2 lists, ``rppo:9L``
   EU, ``country:CA`` Canada...), the hosts of the pests on them
   (``hosts: true``), and for listed pests or ``codes:`` that the download
   lacks, their taxonomy and names.  ``-f`` stores the answers under
   ``api/`` in ``sources/{key}.zip``, so ``-c`` runs offline.

Enums (``enums:`` picks, default all that have values):

- ``EPPO_Plant`` (datatypes PFL and SPT), ``EPPO_Animal`` (GAI, SIT),
  ``EPPO_Microorganism`` (GAF, SFT), ``EPPO_Non_Taxonomic`` (codes starting
  with 2, commodity and other non-taxonomic codes): values keyed
  ``eppo:<CODE>`` (prefix https://gd.eppo.int/taxon/, the code's own page),
  title the preferred name, aliases the other Latin names and English
  common names, other languages in ``extensions.locales``; ``is_a`` the
  taxonomic parent, deactivated codes ``status: obsolete``; annotations
  ``eppo_datatype``, ``eppo_rank``, ``authority`` (without an NCBITaxon
  meaning), ``eppo_groups`` (non-taxonomic groups);  NCBITaxon ``meaning``
  from ``sources/{key}_ncbitaxon.sssom.tsv``, which ``-f`` builds from the
  NCBITaxon OBO file the entry's ``ncbitaxon:`` names (scientific name or
  NCBITaxon synonym at a fitting rank, in Viridiplantae for plants and
  Metazoa for animals).
- one enum per list, ``EPPO_List_RPPO_9A``, ``EPPO_List_CA``: the list's
  sections (``A1 list``, ``A2 list``, ``Quarantine pest``, keyed by name)
  with the pests under them, pests only deleted from the list under
  ``Formerly listed``; annotations ``year_added``/``year_deleted``/
  ``year_transient``, host codes by host class (``eppo_major_host``...).

``include.concepts`` / ``minus.concepts`` are value keys (branches) applied
at ``-c`` to every enum.

Public API used by term_harvester.py:
    process_eppo_source(key, source, config_file=MENU_CONFIG, locales=None)
    fetch_eppo_source(key, source, config_file=MENU_CONFIG, locales=None)
    match_eppo(url, config_file=MENU_CONFIG)
"""

import collections
import csv
import datetime
import io
import json
import os
import re
import sqlite3
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

import yaml

from source_utils import (
    IndentedDumper,
    MENU_CONFIG,
    keys_from_minus,
    log_extraction,
    make_config_schema,
    make_source_entry,
    update_source_config,
    write_config,
)

CONTENT_TYPE = "EPPO"
DEFAULT_KEY = "EPPO"
SHORTHANDS = {"EPPO", "EPPO_CODES", "EPPO_GD", "EPPO_GLOBAL_DATABASE"}
HOME_PAGE = "https://gd.eppo.int/"
DATA_PAGE = "https://data.eppo.int/"
LICENCE_URL = "https://data.eppo.int/media/Open_Licence.pdf"
EPPO_PAGE = "https://gd.eppo.int/taxon/"
NCBITAXON = "http://purl.obolibrary.org/obo/NCBITaxon_"
PREFIXES = {"eppo": EPPO_PAGE, "NCBITaxon": NCBITAXON}
API_BASE = "https://api.eppo.int/gd/v2"
API_KEY_ENV = "EPPO_API_KEY"
PAUSE = 0.2                     # seconds between API calls
RETRY_DELAYS = (10, 30, 90)
TRANSIENT = {429, 500, 502, 503, 504}
USER_AGENT = "term-harvester (https://github.com/ClimateSmartAgCollab/term-harvester)"

_HOST_RE = re.compile(r"^https?://(?:[\w-]+\.)*eppo\.int(?:/|$)", re.IGNORECASE)
_CODE_RE = re.compile(r"^[A-Z0-9]{5,6}$")

# EPPO datatypes (XML Access / t_codes.dtcode) -> (what it is, enum)
DATATYPES = {
    "PFL": ("plant", "EPPO_Plant"),
    "SPT": ("plant taxonomic group", "EPPO_Plant"),
    "GAI": ("animal", "EPPO_Animal"),
    "SIT": ("animal taxonomic group", "EPPO_Animal"),
    "GAF": ("microorganism", "EPPO_Microorganism"),
    "SFT": ("microorganism taxonomic group", "EPPO_Microorganism"),
}
NON_TAXONOMIC = "EPPO_Non_Taxonomic"
ENUMS = {
    "EPPO_Plant": ("EPPO plants",
                   "Plants (EPPO datatype PFL) and plant taxonomic groups (SPT)"),
    "EPPO_Animal": ("EPPO animals",
                    "Animals, mostly pests (GAI), and animal taxonomic groups (SIT)"),
    "EPPO_Microorganism": ("EPPO microorganisms",
                           "Microorganisms and viruses (GAF) and their "
                           "taxonomic groups (SFT)"),
    NON_TAXONOMIC: ("EPPO non-taxonomic codes",
                    "EPPO's non-taxonomic groups (codes starting with 2, such "
                    "as 2PLAN), commodities and other codes of no taxon"),
}
# Bayer flat files: organism file prefixes -> datatype of their NAME rows
_BAYER_FILES = {"PFL": "PFL", "GAI": "GAI", "GAF": "GAF"}

# Last letter of a taxonomic group code (codes starting with 1) -> rank
RANKS = {"K": "kingdom", "P": "phylum", "Q": "subphylum", "C": "class",
         "L": "subclass", "O": "order", "R": "suborder", "F": "family",
         "S": "subfamily", "G": "genus"}
_RANK_DEPTH = {r: i for i, r in enumerate(
    ["kingdom", "phylum", "subphylum", "class", "subclass", "order",
     "suborder", "family", "subfamily", "genus", "species"])}

_LICENCE = (
    "EPPO Codes are used under the EPPO Codes Open Data Licence "
    f"({LICENCE_URL}).  Contains EPPO Codes (www.eppo.int), last "
    "downloaded {date}.")
_API_NOTE = (
    "Pest list and host data are from the EPPO Global Database "
    "(https://gd.eppo.int), retrieved {date}; cite as EPPO ({year}) EPPO "
    "Global Database.  The EPPO Codes Open Data Licence covers the codes; "
    "check EPPO's terms before passing this data on.")
_DESCRIPTION = (
    "EPPO Codes: the codes, names and taxonomy that the European and "
    "Mediterranean Plant Protection Organization (EPPO) gives plants, "
    "pests and pathogens, with EPPO Global Database pest lists.")

FORMERLY = "Formerly listed"


def item_key(code):
    return f"eppo:{code}"


def code_of(key):
    return key.split(":", 1)[1] if key.startswith("eppo:") else key


def rank_of(code, datatype=""):
    """EPPO rank from the code: 1XXXXF family ...; 'species' for an
    organism code; '' for non-taxonomic codes."""
    if code.startswith("1") and code[-1:] in RANKS:
        return RANKS[code[-1]]
    if code[:1] in "23" or (datatype and datatype not in DATATYPES):
        return ""
    return "species"


def enum_of(code, datatype):
    if code[:1] in "23":
        return NON_TAXONOMIC
    return DATATYPES.get(datatype, (None, NON_TAXONOMIC))[1]


# ---------------------------------------------------------------------------
# Reading the EPPO Codes download
# ---------------------------------------------------------------------------

class Codes:
    """Codes read from the download(s) and the API answers.

    code -> {"datatype", "status" ("A"/"N"), "names": [name dicts],
             "parents": [codes], "replaced_by": code}
    A name dict: name, lang, preferred (bool), active (bool), country,
    authority."""

    def __init__(self):
        self.codes = {}
        self.sources = []          # what the names came from
        self.link_sources = []

    def get(self, code):
        return self.codes.setdefault(code, {"datatype": "", "status": "A",
                                            "names": [], "parents": []})

    def add_parent(self, code, parent):
        if parent and parent != code:
            c = self.get(code)
            if parent not in c["parents"]:
                c["parents"].append(parent)


def _norm_status(value):
    v = str(value or "A").strip().upper()
    return "A" if v in ("A", "1", "TRUE", "Y", "YES") else "N"


def _is_true(value):
    return str(value).strip().lower() in ("1", "true", "yes", "y", "t")


def _columns(con, table):
    return [r[1] for r in con.execute(f'PRAGMA table_info("{table}")')]


def read_sqlite(path, codes):
    """Read the EPPO Codes SQLite file into codes; True when it had codes."""
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        tables = {r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type IN ('table', 'view')")}
        if "t_codes" not in tables or "t_names" not in tables:
            return False
        ccols = _columns(con, "t_codes")
        by_id = {}
        for row in con.execute("SELECT * FROM t_codes"):
            r = dict(zip(ccols, row))
            code = str(r.get("eppocode") or "").strip()
            if not code:
                continue
            by_id[r.get("codeid")] = code
            c = codes.get(code)
            c["datatype"] = str(r.get("dtcode") or r.get("datatype") or "").strip()
            c["status"] = _norm_status(r.get("status"))
        auth = _sqlite_authorities(con, tables)
        ncols = _columns(con, "t_names")
        for row in con.execute("SELECT * FROM t_names"):
            r = dict(zip(ncols, row))
            code = by_id.get(r.get("codeid"))
            name = str(r.get("fullname") or "").strip()
            if not code or not name:
                continue
            codes.get(code)["names"].append({
                "name": name,
                "lang": str(r.get("codelang") or "").strip().lower(),
                "preferred": _is_true(r.get("preferred")),
                "active": _norm_status(r.get("status")) == "A",
                "country": str(r.get("isocountry") or "").strip(),
                "authority": auth.get(r.get("idauth"), ""),
            })
        _sqlite_links(con, tables, by_id, codes)
        _sqlite_replaced(con, tables, by_id, codes)
        codes.sources.append("SQLite")
        return bool(by_id)
    finally:
        con.close()


def _sqlite_authorities(con, tables):
    """{idauth: text} from the table holding authorities, if any."""
    for t in sorted(tables):
        if t in ("t_names", "t_codes"):
            continue
        cols = _columns(con, t)
        if "idauth" not in cols:
            continue
        text_cols = [c for c in cols if c != "idauth" and
                     re.search(r"auth|desc|name|text", c, re.I)]
        if not text_cols:
            continue
        return {r[0]: str(r[1] or "").strip() for r in con.execute(
            f'SELECT "idauth", "{text_cols[0]}" FROM "{t}"')}
    return {}


_PARENT_COL = re.compile(r"parent|^grp|group|codeid_?p", re.I)


def _sqlite_links(con, tables, by_id, codes):
    """Links table: codeid plus a parent column holding a codeid or a code."""
    for t in sorted(tables):
        if t in ("t_names", "t_codes"):
            continue
        cols = _columns(con, t)
        if "codeid" not in cols:
            continue
        pcols = [c for c in cols if c != "codeid" and _PARENT_COL.search(c)]
        if not pcols:
            continue
        pcol = pcols[0]
        n = 0
        for cid, pid in con.execute(f'SELECT "codeid", "{pcol}" FROM "{t}"'):
            code = by_id.get(cid)
            parent = by_id.get(pid) if not isinstance(pid, str) else pid.strip()
            if isinstance(pid, str) and pid.isdigit():
                parent = by_id.get(int(pid), parent)
            if code and parent:
                codes.add_parent(code, parent)
                n += 1
        if n:
            codes.link_sources.append(f"SQLite {t}.{pcol}")
            return


def _sqlite_replaced(con, tables, by_id, codes):
    for t in sorted(tables):
        cols = _columns(con, t)
        new = [c for c in cols if re.search(r"replac|new_?code", c, re.I)]
        if "codeid" not in cols or not new:
            continue
        for cid, nid in con.execute(f'SELECT "codeid", "{new[0]}" FROM "{t}"'):
            code = by_id.get(cid)
            repl = by_id.get(nid) if not isinstance(nid, str) else nid.strip()
            if code and repl and repl != code:
                codes.get(code)["replaced_by"] = repl


def _decode(data):
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16")
    if len(data) > 1 and data[1:2] == b"\x00":
        return data.decode("utf-16-le")
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            pass
    return data.decode("latin-1")


def _bayer_rows(text):
    for row in csv.reader(io.StringIO(text)):
        row = [c.strip() for c in row]
        if not row or not any(row) or row[0].upper() == "IDENTIFIER":
            continue
        yield row


def read_bayer_name(text, codes, group=False):
    """NAME / GROUP files: IDENTIFIER, DATATYPE, CODE, LANGUAGE, LANG_NO,
    COUNTRY, FULL NAME, AUTHORITY, SHORT NAME."""
    n = 0
    for row in _bayer_rows(text):
        row += [""] * (9 - len(row))
        dtype, code, lang, lang_no, country, name, authority = \
            row[1], row[2], row[3].lower(), row[4], row[5], row[6], row[7]
        if not code or not name:
            continue
        c = codes.get(code)
        if not c["datatype"] or group:
            c["datatype"] = c["datatype"] or dtype
        c["names"].append({"name": name, "lang": lang,
                           "preferred": lang == "la" and lang_no in ("1", "01", ""),
                           "active": True, "country": country,
                           "authority": authority, "lang_no": lang_no})
        n += 1
    return n


def read_bayer_link(text, codes):
    """LINK files: IDENTIFIER, DATATYPE, CODE, GRP_DTYPE, GRP_CODE."""
    n = 0
    for row in _bayer_rows(text):
        row += [""] * (5 - len(row))
        code, grp_type, grp = row[2], row[3], row[4]
        if code and grp:
            codes.add_parent(code, grp)
            g = codes.get(grp)
            g["datatype"] = g["datatype"] or grp_type
            n += 1
    return n


def read_xml_access(data, codes):
    """XML Access: <dataroot><name><datatype/><code/><lang/><preferred/>
    <status/><fullname/><authority/>...</name>."""
    n = 0
    for _, el in ET.iterparse(io.BytesIO(data), events=("end",)):
        if el.tag.split("}")[-1] != "name":
            continue
        f = {ch.tag.split("}")[-1]: (ch.text or "").strip() for ch in el}
        code, name = f.get("code", ""), f.get("fullname", "")
        if code and name:
            c = codes.get(code)
            c["datatype"] = c["datatype"] or f.get("datatype", "")
            c["names"].append({"name": name, "lang": f.get("lang", "").lower(),
                               "preferred": _is_true(f.get("preferred")),
                               "active": _norm_status(f.get("status")) == "A",
                               "country": f.get("country", ""),
                               "authority": f.get("authority", "")})
            n += 1
        el.clear()
    return n


def _kind(name, data=None):
    """'sqlite', 'bayer_name', 'bayer_group', 'bayer_link', 'xml' or None
    for a download member."""
    base = os.path.basename(name).upper()
    if data is not None and data[:16] == b"SQLite format 3\x00":
        return "sqlite"
    if base.endswith((".SQLITE", ".SQLITE3", ".DB")):
        return "sqlite"
    m = re.match(r"^(PFL|GAI|GAF)(NAME|GROUP|LINK)\.TXT$", base)
    if m:
        return "bayer_" + m.group(2).lower()
    if base.endswith(".XML"):
        return "xml"
    return None


def read_codes(zip_path):
    """Codes from the download members (codes/...) and API answers (api/...)
    in zip_path."""
    codes = Codes()
    if not os.path.exists(zip_path):
        return codes
    with zipfile.ZipFile(zip_path) as z:
        members = [m for m in z.namelist() if m.startswith("codes/")]
        kinds = {m: _kind(m) for m in members}
        got_names = False
        for m in [m for m in members if kinds[m] == "sqlite"]:
            with tempfile.NamedTemporaryFile(suffix=".sqlite", delete=False) as tmp:
                tmp.write(z.read(m))
            try:
                got_names = read_sqlite(tmp.name, codes) or got_names
            except sqlite3.DatabaseError as e:
                print(f"  Warning: {m} is not a readable SQLite file: {e}",
                      file=sys.stderr)
            finally:
                os.remove(tmp.name)
        if not got_names:
            for m in [m for m in members if kinds[m] == "xml"]:
                if read_xml_access(z.read(m), codes):
                    codes.sources.append("XML Access")
                    got_names = True
        bayer_names = [m for m in members if kinds[m] in ("bayer_name", "bayer_group")]
        if not got_names and bayer_names:
            for m in bayer_names:
                read_bayer_name(_decode(z.read(m)), codes,
                                group=kinds[m] == "bayer_group")
            codes.sources.append("Bayer flat files")
        for m in [m for m in members if kinds[m] == "bayer_link"]:
            if read_bayer_link(_decode(z.read(m)), codes):
                if "Bayer LINK files" not in codes.link_sources:
                    codes.link_sources.append("Bayer LINK files")
        read_api_codes(z, codes)
    return codes


# ---------------------------------------------------------------------------
# API answers (stored by -f under api/)
# ---------------------------------------------------------------------------

def _pick(d, *names):
    for n in names:
        if isinstance(d, dict) and d.get(n) not in (None, ""):
            return d[n]
    return None


def _records(obj):
    """The list of record dicts in an API answer (a list, or a dict with a
    list under data/results/items, or a dict of lists)."""
    if isinstance(obj, list):
        return [r for r in obj if isinstance(r, dict)]
    if isinstance(obj, dict):
        for k in ("data", "results", "items", "list"):
            if isinstance(obj.get(k), list):
                return _records(obj[k])
        if all(isinstance(v, list) for v in obj.values()) and obj:
            out = []
            for k, v in obj.items():
                for r in _records(v):
                    out.append(dict(r, _group=k))
            return out
        return [obj]
    return []


def read_api_codes(z, codes):
    """Taxonomy and names answers for single codes: api/taxonomy/<CODE>.json,
    api/names/<CODE>.json, api/overview/<CODE>.json."""
    names = set(z.namelist())
    for m in sorted(names):
        mm = re.match(r"^api/(taxonomy|names|overview)/([A-Z0-9]+)\.json$", m)
        if not mm:
            continue
        kind, code = mm.groups()
        data = json.loads(z.read(m).decode("utf-8") or "null")
        recs = _records(data)
        if kind == "taxonomy":
            chain = [r for _, r in sorted(
                enumerate(recs), key=lambda ir: (_int(_pick(ir[1], "level"), ir[0]), ir[0]))]
            kingdom = next((str(_pick(r, "prefname") or "") for r in chain
                            if str(_pick(r, "type") or "").lower() == "kingdom"), "")
            org, grp = _KINGDOM_TYPES.get(kingdom, ("GAF", "SFT"))
            prev = None
            for r in chain:
                c = str(_pick(r, "eppocode", "code") or "").strip()
                if not c:
                    continue
                e = codes.get(c)
                if not e["datatype"]:
                    e["datatype"] = grp if c.startswith("1") else org
                if not e["names"] and _pick(r, "prefname", "fullname"):
                    e["names"].append({"name": str(_pick(r, "prefname", "fullname")),
                                       "lang": "la", "preferred": True,
                                       "active": True, "country": "",
                                       "authority": "", "api": True})
                if prev and not e["parents"]:
                    codes.add_parent(c, prev)
                prev = c
            if "API taxonomy" not in codes.link_sources:
                codes.link_sources.append("API taxonomy")
        elif kind == "names":
            e = codes.get(code)
            api_only = all(n.get("api") for n in e["names"])
            if not api_only:
                continue
            e["names"] = []
            for r in recs:
                name = _pick(r, "fullname", "full_name", "name")
                if not name:
                    continue
                e["names"].append({
                    "name": str(name).strip(),
                    "lang": str(_pick(r, "codelang", "lang", "language") or "").lower(),
                    "preferred": _is_true(_pick(r, "preferred", "is_preferred") or 0),
                    "active": _is_true(_pick(r, "isactive", "is_active", "status_active")
                                       if _pick(r, "isactive", "is_active") is not None
                                       else True)
                    and _norm_status(_pick(r, "status") or "A") == "A",
                    "country": str(_pick(r, "isocountry", "country") or ""),
                    "authority": str(_pick(r, "authority", "authdesc") or ""),
                    "api": True})
        elif kind == "overview":
            r = recs[0] if recs else {}
            e = codes.get(code)
            e["datatype"] = e["datatype"] or str(_pick(r, "datatype") or "")
            active = _pick(r, "is_active", "isactive")
            if active is not None and not _is_true(active):
                e["status"] = "N"
            if _pick(r, "replacedby"):
                e["replaced_by"] = str(_pick(r, "replacedby")).strip()


_KINGDOM_TYPES = {"Plantae": ("PFL", "SPT"), "Animalia": ("GAI", "SIT")}


def _int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def list_slug(spec):
    """'rppo:9A' -> 'RPPO_9A', 'country:CA' -> 'CA'."""
    kind, _, code = spec.partition(":")
    code = re.sub(r"[^A-Za-z0-9]+", "_", code).strip("_").upper()
    return code if kind.lower() == "country" else f"{kind.upper()}_{code}"


def list_enum_name(spec):
    return f"EPPO_List_{list_slug(spec)}"


def _list_member(spec):
    return f"api/lists/{list_slug(spec)}.json"


def read_list(z, spec):
    """[(code, name, section, year_add, year_delete, year_transient)] from a
    stored categorization answer, or None when not stored."""
    member = _list_member(spec)
    if member not in z.namelist():
        return None
    out = []
    for r in _records(json.loads(z.read(member).decode("utf-8") or "null")):
        code = str(_pick(r, "eppocode", "eppo_code", "code") or "").strip()
        if not code:
            continue
        section = _pick(r, "qlist_label", "qlistlabel", "list_label", "label",
                        "qlist", "_group") or "Listed"
        out.append((code, str(_pick(r, "prefname", "fullname", "full_name", "name") or ""),
                    str(section).strip(),
                    _pick(r, "year_add", "yr_add"), _pick(r, "year_delete", "yr_del"),
                    _pick(r, "year_transient", "yr_trans")))
    return out


def list_title(z, spec):
    member = f"api/lists/{list_slug(spec)}_overview.json"
    if member in z.namelist():
        recs = _records(json.loads(z.read(member).decode("utf-8") or "null"))
        if recs:
            t = _pick(recs[0], "rppo_name", "name", "country_name", "title", "label")
            if t:
                return str(t)
    return spec


def read_hosts(z, code):
    """{host class label: [host codes]} from api/hosts/<CODE>.json."""
    member = f"api/hosts/{code}.json"
    if member not in z.namelist():
        return None
    out = collections.OrderedDict()
    for r in _records(json.loads(z.read(member).decode("utf-8") or "null")):
        host = str(_pick(r, "eppocode", "host_eppocode", "code") or "").strip()
        if not host:
            continue
        label = str(_pick(r, "labelclass", "label_class", "host_class", "class",
                          "_group") or "Host")
        out.setdefault(label, [])
        if host not in out[label]:
            out[label].append(host)
    return out


def host_annotation(label):
    slug = re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_") or "host"
    return slug if slug.startswith("eppo_") else "eppo_" + slug


# ---------------------------------------------------------------------------
# Building the enums
# ---------------------------------------------------------------------------

def _preferred(names):
    """(title name dict, other names) for a code's names."""
    active = [n for n in names if n["active"]] or names
    for test in (lambda n: n["preferred"] and n["lang"] == "la",
                 lambda n: n["preferred"],
                 lambda n: n["lang"] == "la"):
        hit = [n for n in active if test(n)]
        if hit:
            hit.sort(key=lambda n: n.get("lang_no") or "")
            return hit[0], [n for n in active if n is not hit[0]]
    return (active[0], active[1:]) if active else (None, [])


def _dedupe(seq):
    seen, out = set(), []
    for x in seq:
        if x and x not in seen:
            seen.add(x)
            out.append(x)
    return out


def taxonomic_parent(code, info, codes):
    """The deepest taxonomic parent among a code's links."""
    best, depth = None, -1
    for p in info["parents"]:
        if p[:1] in "23":
            continue
        pinfo = codes.codes.get(p, {})
        r = rank_of(p, pinfo.get("datatype", ""))
        d = _RANK_DEPTH.get(r, -1)
        if d > depth:
            best, depth = p, d
    return best


def build_values(codes, mapping_rows=()):
    """({enum name: pvs}, {enum name: {lang: {key: aliases}}})."""
    exact = {code_of(r["subject_id"]): r["object_id"] for r in mapping_rows
             if r.get("predicate_id") == "skos:exactMatch"}
    broad = {code_of(r["subject_id"]): r["object_id"] for r in mapping_rows
             if r.get("predicate_id") == "skos:broadMatch"}
    node = {}
    for code, info in codes.codes.items():
        if not _CODE_RE.match(code):
            continue
        title_n, others = _preferred(info["names"])
        if title_n is None:
            continue
        enum = enum_of(code, info["datatype"])
        pv = {"title": title_n["name"]}
        parent = taxonomic_parent(code, info, codes)
        aliases = [n["name"] for n in others if n["lang"] in ("la", "en")
                   and n["name"] != title_n["name"]]
        aliases = _dedupe(aliases)
        if aliases:
            pv["aliases"] = aliases
        if code in exact:
            pv["meaning"] = exact[code]
        elif code in broad:
            pv["broad_mappings"] = [broad[code]]
        if info["status"] != "A":
            pv["status"] = "obsolete"
            if info.get("replaced_by"):
                pv["replaced_by"] = item_key(info["replaced_by"])
        ann = {}
        kind = DATATYPES.get(info["datatype"], (info["datatype"] or "", ""))[0]
        if kind:
            ann["eppo_datatype"] = kind
        rank = rank_of(code, info["datatype"])
        if rank:
            ann["eppo_rank"] = rank
        if title_n.get("authority") and "meaning" not in pv:
            ann["authority"] = title_n["authority"]
        groups = [item_key(p) for p in info["parents"] if p[:1] in "23"]
        if groups and enum != NON_TAXONOMIC:
            ann["eppo_groups"] = groups
        if ann:
            pv["annotations"] = ann
        locs = collections.defaultdict(list)
        for n in others:
            if n["lang"] not in ("la", "en", "") and n["name"] != title_n["name"]:
                locs[n["lang"]].append(n["name"])
        node[code] = (enum, parent, pv, {k: _dedupe(v) for k, v in locs.items()})

    enums = collections.OrderedDict((e, {}) for e in ENUMS)
    locales = {e: collections.defaultdict(dict) for e in ENUMS}
    children = collections.defaultdict(list)
    roots = collections.defaultdict(list)
    for code, (enum, parent, pv, _) in node.items():
        if parent and parent in node and node[parent][0] == enum:
            pv["is_a"] = item_key(parent)
            children[parent].append(code)
        else:
            roots[enum].append(code)

    def title(c):
        return node[c][2]["title"].casefold()

    def visit(code, enum):
        pvs = enums[enum]
        pvs[item_key(code)] = node[code][2]
        for lang, names in node[code][3].items():
            locales[enum][lang][item_key(code)] = names
        for child in sorted(children.get(code, []), key=title):
            visit(child, enum)

    for enum in ENUMS:
        for code in sorted(roots[enum], key=title):
            visit(code, enum)
    return enums, locales


def build_list_enum(z, spec, codes, with_hosts=True):
    """Permissible values for one pest list, or None when not fetched."""
    rows = read_list(z, spec)
    if rows is None:
        return None
    sections = collections.OrderedDict()
    pests = collections.OrderedDict()
    for code, name, section, y_add, y_del, y_tr in rows:
        p = pests.setdefault(code, {"name": name, "listings": []})
        p["listings"].append((section, y_add, y_del, y_tr))
    pvs = {}
    for code, p in pests.items():
        current = [l for l in p["listings"] if not l[2]]
        for l in current or [(FORMERLY, None, None, None)]:
            sections.setdefault(l[0], None)
    for s in sections:
        pvs[s] = {"title": s, "annotations": {"eppo_list_section": True}}
    members = []
    for code, p in pests.items():
        info = codes.codes.get(code, {})
        title_n, _ = _preferred(info.get("names", []))
        pv = {"title": title_n["name"] if title_n else (p["name"] or code)}
        current = [l for l in p["listings"] if not l[2]]
        secs = _dedupe([l[0] for l in current]) or [FORMERLY]
        pv["is_a"] = secs[0]
        if len(secs) > 1:
            pv["mixins"] = secs[1:]
        ann = {}
        for label, idx in (("year_added", 1), ("year_deleted", 2), ("year_transient", 3)):
            vals = _dedupe([str(l[idx]) for l in p["listings"] if l[idx] not in (None, "")])
            if vals:
                ann[label] = vals[0] if len(vals) == 1 else vals
        if with_hosts:
            hosts = read_hosts(z, code)
            for label, hcodes in (hosts or {}).items():
                ann[host_annotation(label)] = [item_key(h) for h in hcodes]
        kind = DATATYPES.get(info.get("datatype", ""), ("", ""))[0]
        if kind:
            ann["eppo_datatype"] = kind
        if ann:
            pv["annotations"] = ann
        members.append((secs[0], pv["title"].casefold(), item_key(code), pv))
    out = {}
    for s in sections:
        out[s] = pvs[s]
        for sec, _, key, pv in sorted(m for m in members if m[0] == s):
            out[key] = pv
    return out


def filter_branches(pvs, include=(), minus=()):
    """(kept pvs, unknown): keep include branches (and the values above
    them), drop minus branches; with no include everything is kept."""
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
    for k in list(keep):
        p = pvs[k].get("is_a")
        while p and p in pvs and p not in keep:
            keep.add(p)
            p = pvs[p].get("is_a")
    out = {}
    for k, pv in pvs.items():
        if k in keep:
            if pv.get("mixins"):
                pv = dict(pv, mixins=[m for m in pv["mixins"] if m in keep])
                if not pv["mixins"]:
                    del pv["mixins"]
            out[k] = pv
    return out, unknown


# ---------------------------------------------------------------------------
# NCBITaxon mapping
# ---------------------------------------------------------------------------

_CLADES = {"EPPO_Plant": ("33090",), "EPPO_Animal": ("33208",)}
_NCBI_RANKS = {
    "species": {"species", "subspecies", "varietas", "forma", "species group",
                "strain", "serotype", "isolate", "no rank", "forma specialis",
                "pathogroup", "biotype"},
    "genus": {"genus", "subgenus"},
}
SSSOM_COLUMNS = ["subject_id", "subject_label", "predicate_id", "object_id",
                 "object_label", "mapping_justification", "subject_category",
                 "comment"]


class NCBITaxonNames:
    """Names, synonyms, ranks and parents from an NCBITaxon OBO file, kept
    only for the names asked for.  NCBI's disambiguated names
    ("Drosophila <flies,genus>") are also found by their plain name; a taxon
    without has_rank counts as "no rank"."""

    _SYN_RE = re.compile(r'^synonym: "((?:[^"\\]|\\.)*)" \w+ (\S+)')
    _SYN_TYPES = {"synonym", "equivalent_name", "genbank_synonym", "anamorph",
                  "genbank_anamorph", "teleomorph"}

    def __init__(self, path, wanted):
        from source_asfis import _open_text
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
                    plain = re.sub(r"\s*<[^>]*>$", "", n).lower()
                    if plain in wanted:
                        self.name[tid] = n
                        self.by_name[plain].append(tid)
                elif line.startswith("is_a: NCBITaxon:"):
                    self.parent[tid] = line[16:].split()[0]
                elif line.startswith("property_value: has_rank NCBITaxon:"):
                    self.rank[tid] = sys.intern(line[35:].strip())
                elif line.startswith("synonym: "):
                    m = self._SYN_RE.match(line)
                    if m and m.group(2) in self._SYN_TYPES \
                            and m.group(1).lower() in wanted:
                        self.by_synonym[m.group(1).lower()].append((tid, m.group(2)))
                elif line.startswith("[Typedef]"):
                    tid = None

    def in_clade(self, tid, clades):
        anc, t = {tid}, tid
        while t in self.parent and len(anc) < 200:
            t = self.parent[t]
            anc.add(t)
        return all(c in anc for c in clades)


def _match_ncbi(ncbi, name, enum, rank):
    clades = _CLADES.get(enum, ())
    ranks = _NCBI_RANKS.get(rank, {rank} if rank else None)
    for how, hits in (("scientific name", [(t, "name") for t in ncbi.by_name.get(name.lower(), [])]),
                      ("synonym", ncbi.by_synonym.get(name.lower(), []))):
        hits = [(t, k) for t, k in hits if ncbi.in_clade(t, clades)]
        if ranks:
            fit = [(t, k) for t, k in hits if ncbi.rank.get(t, "no rank") in ranks]
            same = [(t, k) for t, k in fit if ncbi.rank.get(t) == rank]
            hits = same or fit or ([] if len(name.split()) > 1 else hits)
        ids = sorted({t for t, _ in hits}, key=int)
        if len(ids) == 1:
            kind = next(k for t, k in hits if t == ids[0])
            return ids[0], (how if how == "scientific name" else f"synonym ({kind})")
        if len(ids) > 1:
            return None, "ambiguous: " + " ".join(f"NCBITaxon:{t}" for t in ids)
    return None, "not found"


def build_ncbitaxon_mappings(codes, ncbi_path):
    """(SSSOM rows, NCBITaxon version): exact matches by scientific name at a
    fitting rank; broad to the nearest parent with an exact match."""
    names = {}
    for code, info in codes.codes.items():
        t, _ = _preferred(info["names"])
        enum = enum_of(code, info["datatype"])
        if t and enum != NON_TAXONOMIC and _CODE_RE.match(code):
            names[code] = (t["name"], enum, rank_of(code, info["datatype"]))
    ncbi = NCBITaxonNames(ncbi_path, {n for n, _, _ in names.values()})
    exact, why = {}, {}
    for code, (name, enum, rank) in names.items():
        tid, how = _match_ncbi(ncbi, name, enum, rank)
        if tid:
            exact[code] = (tid, how)
        else:
            why[code] = how
    rows = []
    for code in sorted(names):
        name, enum, rank = names[code]
        if code in exact:
            tid, how = exact[code]
            rows.append({"subject_id": item_key(code), "subject_label": name,
                         "predicate_id": "skos:exactMatch",
                         "object_id": f"NCBITaxon:{tid}",
                         "object_label": ncbi.name.get(tid) or name,
                         "mapping_justification": "semapv:LexicalMatching",
                         "subject_category": rank or enum,
                         "comment": "" if how == "scientific name"
                         else f"{name} is an NCBITaxon {how}"})
            continue
        seen, p = set(), taxonomic_parent(code, codes.codes[code], codes)
        while p and p not in exact and p not in seen:
            seen.add(p)
            p = taxonomic_parent(p, codes.codes.get(p, {"parents": []}), codes)
        if p in exact:
            tid = exact[p][0]
            rows.append({"subject_id": item_key(code), "subject_label": name,
                         "predicate_id": "skos:broadMatch",
                         "object_id": f"NCBITaxon:{tid}",
                         "object_label": ncbi.name.get(tid) or "",
                         "mapping_justification": "semapv:MappingChaining",
                         "subject_category": rank or enum,
                         "comment": f"{why.get(code, '')}; via {item_key(p)}".lstrip("; ")})
    return rows, ncbi.version


def write_sssom(path, rows, ncbi_version="", eppo_date=""):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write("# EPPO code to NCBITaxon mappings (term_harvester source_eppo.py)\n"
                "# curie_map:\n"
                f"#   eppo: {EPPO_PAGE}\n"
                "#   NCBITaxon: http://purl.obolibrary.org/obo/NCBITaxon_\n"
                "#   semapv: https://w3id.org/semapv/vocab/\n"
                "#   skos: http://www.w3.org/2004/02/skos/core#\n"
                f"# comment: EPPO Codes downloaded {eppo_date or '?'}; NCBITaxon "
                f"{ncbi_version or '?'}; exact = preferred name equals an NCBITaxon "
                "scientific name or synonym at a fitting rank (plants in "
                "Viridiplantae, animals in Metazoa); broad = nearest EPPO "
                "parent with an exact match\n")
        w = csv.DictWriter(f, fieldnames=SSSOM_COLUMNS, delimiter="\t",
                           lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def read_sssom(path):
    if not path or not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader([ln for ln in f if not ln.startswith("#")],
                                   delimiter="\t"))


def _mapping_path(key, source):
    return source.get("ncbitaxon_mapping") or f"sources/{key}_ncbitaxon.sssom.tsv"


# ---------------------------------------------------------------------------
# -c
# ---------------------------------------------------------------------------

def _locales(source, locales, config_file):
    if source.get("locales"):
        return list(source["locales"])
    if locales:
        return list(locales)
    try:
        with open(config_file) as f:
            return list((yaml.safe_load(f) or {}).get("locales") or [])
    except OSError:
        return []


def _manifest(zip_path):
    try:
        with zipfile.ZipFile(zip_path) as z:
            if "manifest.json" in z.namelist():
                return json.loads(z.read("manifest.json").decode("utf-8"))
    except (OSError, zipfile.BadZipFile, ValueError):
        pass
    return {}


def process_eppo_source(key, source, config_file=MENU_CONFIG, locales=None):
    """Write sources/{key}.yaml from sources/{key}.zip."""
    zip_path = f"sources/{key}.zip"
    if not os.path.exists(zip_path):
        print(f"  Skipping {key}: {zip_path} not found - add the EPPO Codes "
              f"download with -a <file>, or set {API_KEY_ENV} and run -f {key}",
              file=sys.stderr)
        return
    codes = read_codes(zip_path)
    manifest = _manifest(zip_path)
    mapping = read_sssom(_mapping_path(key, source))
    enums, loc_values = build_values(codes, mapping)
    wanted = source.get("enums")
    lists = list(source.get("lists") or [])
    with zipfile.ZipFile(zip_path) as z:
        titles = {}
        for spec in lists:
            pvs = build_list_enum(z, spec, codes, source.get("hosts", True))
            if pvs is None:
                print(f"  Warning: {key}: list {spec} not fetched yet; run -f {key} "
                      f"with {source.get('api_key_env') or API_KEY_ENV} set",
                      file=sys.stderr)
                continue
            enums[list_enum_name(spec)] = pvs
            titles[list_enum_name(spec)] = list_title(z, spec)
    if wanted:
        enums = collections.OrderedDict((e, enums[e]) for e in wanted if e in enums)
    include = keys_from_minus((source.get("include") or {}).get("concepts"))
    minus = keys_from_minus((source.get("minus") or {}).get("concepts"))
    if include or minus:
        seen = set()
        for e in list(enums):
            enums[e], unknown = filter_branches(enums[e], include, minus)
            seen |= (include | minus) - set(unknown)
        missing = sorted((include | minus) - seen)
        if missing:
            print(f"  {key}: include/minus concepts that match no EPPO value: "
                  + ", ".join(missing), file=sys.stderr)
    enums = collections.OrderedDict((e, v) for e, v in enums.items() if v)
    if not enums:
        print(f"  Error: {key}: no EPPO values in {zip_path}, so "
              f"sources/{key}.yaml was not written", file=sys.stderr)
        return
    codes_date = manifest.get("codes_date") or source.get("download_date") or "?"
    api_date = manifest.get("api_date") or ""
    licence = _LICENCE.format(date=codes_date) if codes.sources else ""
    api_note = _API_NOTE.format(date=api_date, year=api_date[:4]) if api_date else ""
    enum_defs = collections.OrderedDict()
    for e, pvs in enums.items():
        if e in ENUMS:
            title, desc = ENUMS[e]
            desc += (", keyed eppo:<EPPO Code> (the code's EPPO Global "
                     "Database page), under their taxonomic parent by is_a; "
                     "NCBITaxon term as meaning where the name matches.")
        else:
            title = f"EPPO pest list: {titles.get(e, e)}"
            desc = (f"Pests on {titles.get(e, e)} in the EPPO Global Database, "
                    "under the list's sections by is_a, keyed eppo:<EPPO Code>.")
        notes = " ".join(x for x in (licence, api_note) if x)
        enum_defs[e] = {"title": title, "description": f"{desc}  {notes}".strip(),
                        "see_also": [HOME_PAGE], "permissible_values": pvs}
    version = str(source.get("version") or codes_date)
    schema = make_config_schema(
        id=(source.get("reachable_from") or {}).get("source_ontology") or HOME_PAGE,
        name=key, title=source.get("title") or "EPPO Codes and pest lists",
        description=source.get("description") or _DESCRIPTION,
        version=version, license=LICENCE_URL if codes.sources else "",
        prefixes=dict(PREFIXES), enums=enum_defs)
    langs = [l for l in _locales(source, locales, config_file) if l != "en"]
    value = {}
    for lang in langs:
        lang_enums = {}
        for e in enum_defs:
            if e not in loc_values:
                continue
            pvs = {k: {"aliases": v} for k, v in loc_values[e].get(lang, {}).items()
                   if k in enum_defs[e]["permissible_values"]}
            if pvs:
                lang_enums[e] = {"permissible_values": pvs}
        if lang_enums:
            value[lang] = {"id": schema["id"], "name": key, "version": version,
                           "in_language": lang, "enums": lang_enums}
    if value:
        schema["extensions"] = {"locales": {"tag": "locales", "value": value}}
    with open(f"sources/{key}.yaml", "w", encoding="utf-8") as f:
        yaml.dump(schema, f, Dumper=IndentedDumper, default_flow_style=False,
                  sort_keys=False, allow_unicode=True)
    for e, d in enum_defs.items():
        log_extraction(e, doc_detail=", ".join(codes.sources) or "EPPO API",
                       count=len(d["permissible_values"]),
                       lang_counts={l: len(v["enums"].get(e, {}).get("permissible_values", {}))
                                    for l, v in value.items() if e in v["enums"]})
    with_meaning = sum(1 for d in enum_defs.values()
                       for pv in d["permissible_values"].values() if "meaning" in pv)
    links = ", ".join(codes.link_sources) or "none (flat enums)"
    print(f"  {len(codes.codes)} EPPO codes read (names: "
          f"{', '.join(codes.sources) or 'API only'}; taxonomy: {links}); "
          f"{with_meaning} values with an NCBITaxon meaning")


# ---------------------------------------------------------------------------
# -f / -a
# ---------------------------------------------------------------------------

def _api_key(source):
    return os.environ.get(source.get("api_key_env") or API_KEY_ENV, "").strip()


def api_get(path, api_key, params=None, base=API_BASE):
    """JSON answer of one API v2 call (None for 404)."""
    url = base.rstrip("/") + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"X-Api-Key": api_key,
                                               "Accept": "application/json",
                                               "User-Agent": USER_AGENT})
    for delay in RETRY_DELAYS + (None,):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read().decode("utf-8") or "null")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code in (401, 403):
                raise RuntimeError(f"EPPO API refused the key ({e.code}) for {path}")
            if e.code not in TRANSIENT or delay is None:
                raise
        except urllib.error.URLError:
            if delay is None:
                raise
        print(f"  EPPO API busy; waiting {delay} s ...", file=sys.stderr)
        time.sleep(delay)


def _list_path(spec, service):
    kind, _, code = spec.partition(":")
    kind = kind.lower()
    if kind not in ("rppo", "country") or not code:
        raise ValueError(f"list {spec!r}: use rppo:<code> or country:<ISO code>")
    return f"/{kind}/{code}/{service}"


def fetch_api(key, source, zip_path, getter=api_get):
    """Fetch the lists, hosts and missing codes into api/ members of
    zip_path.  getter(path, api_key) is api_get (tests pass a fake)."""
    api_key = _api_key(source)
    if not api_key:
        print(f"  {key}: no EPPO API key in ${source.get('api_key_env') or API_KEY_ENV}; "
              "lists, hosts and codes: not fetched", file=sys.stderr)
        return False
    known = read_codes(zip_path) if os.path.exists(zip_path) else Codes()
    have_names = {c for c, i in known.codes.items()
                  if i["names"] and not all(n.get("api") for n in i["names"])}
    have_links = bool([s for s in known.link_sources if s != "API taxonomy"])
    out = {}
    listed = []
    for spec in source.get("lists") or []:
        print(f"  Fetching EPPO list {spec} ...")
        data = getter(_list_path(spec, "categorization"), api_key)
        out[_list_member(spec)] = data
        try:
            out[f"api/lists/{list_slug(spec)}_overview.json"] = \
                getter(_list_path(spec, "overview"), api_key)
        except Exception as e:                 # the title is optional
            print(f"  ({spec} overview: {e})", file=sys.stderr)
        listed += [str(_pick(r, "eppocode", "eppo_code", "code") or "").strip()
                   for r in _records(data)]
        if getter is api_get:
            time.sleep(PAUSE)
    listed = _dedupe(listed)
    extra = _dedupe([str(c).strip().upper() for c in source.get("codes") or []])
    for code in _dedupe(listed + extra):
        if source.get("hosts", True) and code in listed:
            out[f"api/hosts/{code}.json"] = getter(f"/taxons/taxon/{code}/hosts", api_key)
        if code not in have_names or not have_links:
            out[f"api/taxonomy/{code}.json"] = getter(f"/taxons/taxon/{code}/taxonomy", api_key)
        if code not in have_names:
            out[f"api/names/{code}.json"] = getter(f"/taxons/taxon/{code}/names", api_key)
            out[f"api/overview/{code}.json"] = getter(f"/taxons/taxon/{code}/overview", api_key)
        if getter is api_get:
            time.sleep(PAUSE)
    _rewrite_zip(zip_path, {k: json.dumps(v, ensure_ascii=False, indent=1)
                            for k, v in out.items() if v is not None},
                 drop_prefix="api/",
                 manifest={"api_date": datetime.date.today().isoformat(),
                           "api_base": API_BASE, "lists": list(source.get("lists") or []),
                           "codes": extra})
    print(f"  Stored {len(out)} EPPO API answers ({len(listed)} listed pests) "
          f"in {zip_path}")
    return True


def _rewrite_zip(zip_path, members, drop_prefix=None, manifest=None):
    """Write members (name -> str/bytes) into zip_path, keeping its other
    members (those under drop_prefix are replaced)."""
    old = {}
    if os.path.exists(zip_path):
        with zipfile.ZipFile(zip_path) as z:
            for m in z.namelist():
                if drop_prefix and m.startswith(drop_prefix):
                    continue
                old[m] = z.read(m)
    man = json.loads(old.pop("manifest.json", b"{}").decode("utf-8") or "{}")
    man.update(manifest or {})
    old.update(members)
    old["manifest.json"] = json.dumps(man, indent=1)
    os.makedirs(os.path.dirname(zip_path) or ".", exist_ok=True)
    tmp = zip_path + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for m, data in old.items():
            z.writestr(m, data)
    os.replace(tmp, zip_path)


def _download_members(path):
    """{codes/<name>: bytes} for a saved EPPO Codes download (a zip of
    them, one file, or a folder)."""
    out = {}
    if os.path.isdir(path):
        for name in sorted(os.listdir(path)):
            out.update(_download_members(os.path.join(path, name)))
        return out
    with open(path, "rb") as f:
        data = f.read()
    if zipfile.is_zipfile(io.BytesIO(data)):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for m in z.namelist():
                if m.endswith("/") or "__MACOSX" in m:
                    continue
                inner = z.read(m)
                if zipfile.is_zipfile(io.BytesIO(inner)):
                    tmp = tempfile.NamedTemporaryFile(suffix=".zip", delete=False)
                    tmp.write(inner)
                    tmp.close()
                    try:
                        out.update(_download_members(tmp.name))
                    finally:
                        os.remove(tmp.name)
                elif m.startswith(("codes/", "api/")) or m == "manifest.json":
                    out[m] = inner             # a zip this source wrote
                elif _kind(m, inner):
                    out["codes/" + os.path.basename(m)] = inner
        return out
    if _kind(path, data):
        out["codes/" + os.path.basename(path)] = data
    return out


def is_eppo_download(path):
    """True for a saved EPPO Codes download Term Harvester can read."""
    try:
        members = _download_members(path)
    except (OSError, zipfile.BadZipFile):
        return False
    for m, data in members.items():
        k = _kind(m, data)
        if k == "sqlite" and data[:16] == b"SQLite format 3\x00":
            try:
                with tempfile.NamedTemporaryFile(suffix=".sqlite", delete=False) as t:
                    t.write(data)
                con = sqlite3.connect(f"file:{t.name}?mode=ro", uri=True)
                names = {r[0] for r in con.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'")}
                con.close()
                if {"t_codes", "t_names"} <= names:
                    return True
            except sqlite3.DatabaseError:
                pass
            finally:
                os.remove(t.name)
        elif k and k.startswith("bayer_"):
            return True
        elif k == "xml" and b"<dataroot" in data[:4096] \
                and b"<fullname>" in data[:65536] and b"<code>" in data[:65536]:
            return True
        elif m.startswith("api/"):
            return True
    return False


def store_download(path, zip_path):
    """Add a saved download to zip_path; returns the member names added."""
    members = _download_members(path)
    if not members:
        return []
    manifest = {"codes_date": datetime.date.fromtimestamp(
        os.path.getmtime(path)).isoformat()} if any(
        m.startswith("codes/") for m in members) else {}
    inner_manifest = members.pop("manifest.json", None)
    if inner_manifest:
        manifest = dict(json.loads(inner_manifest.decode("utf-8")), **manifest)
    _rewrite_zip(zip_path, members, manifest=manifest)
    return sorted(members)


def _rebuild_mapping(key, source, zip_path):
    obo = source.get("ncbitaxon")
    if not obo:
        return
    codes = read_codes(zip_path)
    print(f"  Reading NCBITaxon from {obo} ...")
    try:
        rows, version = build_ncbitaxon_mappings(codes, obo)
    except Exception as e:
        print(f"  Error reading NCBITaxon {obo}: {e}; mapping kept", file=sys.stderr)
        return
    path = _mapping_path(key, source)
    write_sssom(path, rows, version, _manifest(zip_path).get("codes_date", ""))
    n = sum(1 for r in rows if r["predicate_id"] == "skos:exactMatch")
    print(f"  Wrote {path} ({n} exact NCBITaxon matches)")


def fetch_eppo_source(key, source, config_file=MENU_CONFIG, locales=None,
                      getter=api_get):
    """-f: re-store the saved downloads the entry's files: names, fetch the
    API data, rebuild the NCBITaxon mapping, then -c."""
    zip_path = f"sources/{key}.zip"
    for path in source.get("files") or []:
        if re.match(r"^https?://", str(path)):
            print(f"  {key}: {path} needs your EPPO login; download it in a "
                  "browser and list the saved path in files:", file=sys.stderr)
        elif os.path.exists(path):
            store_download(path, zip_path)
            print(f"  Stored {path}")
        else:
            print(f"  {key}: {path} not found; keeping {zip_path}", file=sys.stderr)
    try:
        if source.get("lists") or source.get("codes"):
            fetch_api(key, source, zip_path, getter=getter)
    except Exception as e:
        print(f"  Error fetching from the EPPO API: {e}", file=sys.stderr)
    if os.path.exists(zip_path):
        update_source_config(key, {"download_date": datetime.date.today().isoformat()},
                             config_file)
        _rebuild_mapping(key, source, zip_path)
    process_eppo_source(key, source, config_file, locales=locales)


DEFAULT_LISTS = ["rppo:9A"]


def match_eppo(url, config_file=MENU_CONFIG):
    """True if url is the word EPPO, an eppo.int address, or a saved EPPO
    Codes download (handled: entry added, file stored, -c run)."""
    url = str(url).strip()
    local = os.path.exists(url) and is_eppo_download(url)
    if not (local or url.upper() in SHORTHANDS or _HOST_RE.match(url)):
        return False
    try:
        with open(config_file) as f:
            config = yaml.safe_load(f) or {}
    except FileNotFoundError:
        config = {}
    sources = config.setdefault("sources", {})
    key = DEFAULT_KEY
    zip_path = f"sources/{key}.zip"
    entry = sources.get(key)
    if entry is None:
        entry = make_source_entry(key, HOME_PAGE, CONTENT_TYPE, "zip",
                                  title="EPPO Codes and pest lists",
                                  description=_DESCRIPTION)
        entry["see_also"] = [HOME_PAGE, DATA_PAGE]
        entry["lists"] = list(DEFAULT_LISTS)
        entry["hosts"] = True
        entry["enums"] = list(ENUMS) + [list_enum_name(s) for s in DEFAULT_LISTS]
        sources[key] = entry
        print(f"  Added source '{key}' to {config_file}")
    elif not local:
        print(f"  Skipping {url}: source key '{key}' already exists in {config_file}",
              file=sys.stderr)
        return True
    if local:
        added = store_download(url, zip_path)
        files = list(entry.get("files") or [])
        if os.path.abspath(url) not in [os.path.abspath(p) for p in files]:
            files.append(url)
        entry["files"] = files
        print(f"  Stored {len(added)} EPPO file(s) from {url} in {zip_path}")
        entry["version"] = _manifest(zip_path).get("codes_date") or entry.get("version")
    write_config(config, config_file)
    if not local and not os.path.exists(zip_path):
        if _api_key(entry):
            fetch_eppo_source(key, entry, config_file)
        else:
            print(f"  {key}: nothing to read yet.  Sign in at {DATA_PAGE} (free "
                  "account), download the EPPO Codes (SQLite, Bayer flat files "
                  "or XML Access) and run -a with the saved file; for the pest "
                  f"lists and hosts put your API key in ${API_KEY_ENV} and run "
                  f"-f {key}.", file=sys.stderr)
        return True
    process_eppo_source(key, entry, config_file)
    return True
