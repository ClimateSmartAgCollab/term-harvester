"""Wikidata cultivars (WIKIDATA_CULTIVARS) source for term_harvester.py.

One enum, WikiData_Cultivars, of every plant cultivar Wikidata has an item
for, under the taxon it is a cultivar of, with FoodOn's curated cultivar
table as a check and an SSSOM side-product of draft rows for FoodOn.

Wikidata does not link cultivars to their taxa in one standard way: an item
can be an instance of "cultivar" (Q4886) or of a class under it ("tomato
cultivar", "grape variety"), a subclass of such a class or of the species
item, a taxon of rank cultivar with a parent taxon, or carry nothing but a
"Genus species 'Name'" label.  So the module starts from the cultivar side
and works up to the taxon by every route it knows (TAXON_ROUTES), and records
on each value which route gave its taxon.  Cultivars with no route are kept,
under a "Cultivar without taxon" value, for review.

Fetch (-a / -f), from Wikidata's query service (WDQS_ENDPOINT, or the
entry's endpoint:, such as https://query-next.wikidata.org/sparql, or QLever
with apis: qlever: true), in small queries so none times out.  A Wikimedia
API key, where the endpoint wants one, comes from the environment variable
WIKIDATA_API_KEY (or the one api_key_env: names), never from the config:

    1  classes   every subclass (P279*) of each root (roots:, default
                 cultivar Q4886)
    2  members   items that are an instance (P31) or subclass (P279) of any
                 of those classes, or of a FoodOn group, or have taxon rank
                 (P105) cultivar; FoodOn's own Wikidata ids are added too
    3  details   for every item, the statements in PROPERTIES and its
                 labels, aliases and descriptions in English and the
                 project's locales
    4  parents   the same for the items those statements point to (groups,
                 species, foods), up to PARENT_DEPTH steps, stopping at taxa
    5  taxa      Wikidata taxa with the NCBI taxonomy ids FoodOn's file names
    6  merges    owl:sameAs targets of items seen before but gone now

All of it goes into sources/{key}.zip (classes.tsv, members.tsv,
statements.tsv, labels.tsv, sameas.tsv, history.tsv, manifest.json) with a
copy of FoodOn's src/templates/sssom_taxonomy.tsv (FOODON_SSSOM_URL), so -c
works offline and the source can be rebuilt from the zip.

Values (-c):

    key          wd:Q... for cultivars, cultivar groups and taxa (the
                 Wikidata item; wd: resolves to the item's page)
    title        FoodOn's label style: "Solanum lycopersicum 'Black Krim'"
                 for a cultivar, "Solanum lycopersicum group 'Tomato'" for a
                 cultivar group, the taxon name for a taxon; a cultivar with
                 no taxon keeps its Wikidata label.  (titles: wikidata in
                 the entry uses Wikidata's English labels throughout.)
    aliases      Wikidata's English label (when not the title) and aliases
    description  Wikidata's English description
    meaning      NCBITaxon:<id> on taxa (Wikidata P685), the only OBO
                 Foundry terms here; cultivars and groups have none
    is_a         taxon > cultivar group > cultivar (> sport): a FoodOn
                 imported row's parent first, then Wikidata's subclass-of
                 or instance-of parent in the enum, else the taxon
    mixins       other parents in the enum
    annotations  wikidata_kind (cultivar / cultivar group / taxon),
                 taxon_route (how the taxon was found, TAXON_ROUTES),
                 foodon_sssom (imported / draft: the row's column in FoodOn's
                 table), taxon_rank, country_of_origin (wd: keys),
                 wikidata_last_seen on obsolete values
    status       obsolete for items seen by an earlier fetch and gone now
                 (deleted, or merged: replaced_by the item they redirect to)

Other languages: extensions.locales.<lang> with each value's label there
as title and aliases as aliases, for the entry's locales: or the project's.

Side-products written by -c into sources/:

    {key}_sssom_taxonomy.tsv  FoodOn's table layout (the same columns and
        ROBOT template rows), one draft row per cultivar group and cultivar
        that FoodOn's table does not have yet, its Wikidata id in the
        "DRAFT ID (not imported yet)" column, as FoodOn keeps rows that need
        human review.  Groups are skos:broadMatch their NCBITaxon taxon;
        cultivars "subclass of - Wikidata" / "instance of" their group as
        Wikidata states it, or skos:broadMatch the taxon when they have no
        group.  The review notes go in the last column (review_note), which
        the ROBOT template does not read, so nothing machine-written ends up
        in rdfs:comment.  sssom_taxa: (taxon keys) limits the drafts to
        those taxa.
    {key}_foodon_checks.tsv  each problem found in FoodOn's table: malformed
        ids, rows listed twice or in both columns, labels that are bare
        Wikidata ids, labels or parents that differ from Wikidata, items
        Wikidata has merged or no longer has under cultivar.

Wikidata's data is CC0 1.0; FoodOn's table is CC BY 4.0 (FoodOn).

Public API used by term_harvester.py:
    process_wikidata_cultivars_source(key, source, config_file, locales=None)
    fetch_wikidata_cultivars_source(key, source, config_file, locales=None)
    match_wikidata_cultivars(url, config_file=MENU_CONFIG)
"""

import collections
import csv
import datetime
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

import yaml

from source_utils import (
    IndentedDumper,
    MENU_CONFIG,
    log_extraction,
    make_config_schema,
    make_source_entry,
    update_source_config,
    write_config,
)

CONTENT_TYPE = "WIKIDATA_CULTIVARS"
DEFAULT_KEY = "WikiData_Cultivars"
SHORTHANDS = {"WIKIDATA_CULTIVARS", "WIKIDATA_CULTIVAR"}

WDQS_ENDPOINT = "https://query.wikidata.org/sparql"
QUERY_NEXT_ENDPOINT = "https://query-next.wikidata.org/sparql"
# A Wikimedia API key (access token) for endpoints that take one, such as
# query-next, is read from this environment variable (or the one the entry's
# api_key_env: names) and sent as "Authorization: Bearer <key>".  It is
# never written to config.yaml or the zip.
API_KEY_ENV = "WIKIDATA_API_KEY"
QLEVER_ENDPOINT = "https://qlever.dev/api/wikidata"
WD = "http://www.wikidata.org/entity/"
WD_PAGE = "https://www.wikidata.org/wiki/"
NCBITAXON = "http://purl.obolibrary.org/obo/NCBITaxon_"
PREFIXES = {"wd": WD, "NCBITaxon": NCBITAXON}

FOODON_SSSOM_URL = ("https://raw.githubusercontent.com/FoodOntology/foodon/"
                    "master/src/templates/sssom_taxonomy.tsv")
FOODON_SSSOM_PAGE = ("https://github.com/FoodOntology/foodon/blob/master/"
                     "src/templates/sssom_taxonomy.tsv")
USER_AGENT = ("term-harvester/1.0 "
              "(https://github.com/ClimateSmartAgCollab/term-harvester)")

# Roots: items under these classes are cultivars or cultivar groups.  Q4886
# is "cultivar"; it is also used as a taxon rank (P105), which members()
# follows too.  An entry's roots: [Q...] replaces the list.
ROOTS = ["Q4886"]

# Statements fetched for every item: Wikidata property -> name used here.
PROPERTIES = {
    "P31": "instance_of",
    "P279": "subclass_of",
    "P171": "parent_taxon",
    "P1531": "hybrid_parent",          # parent of this hybrid, breed, or cultivar
    "P1582": "natural_product_of_taxon",
    "P225": "taxon_name",
    "P105": "taxon_rank",
    "P685": "ncbi_taxon_id",
    "P495": "country_of_origin",
}
LITERAL_PROPERTIES = {"P225", "P685"}
PARENT_PROPERTIES = ("P279", "P31", "P171", "P1582", "P1531")
PARENT_DEPTH = 3
BATCH = 200
PAUSE = 1.0            # seconds between queries, to stay well under WDQS limits
RETRY_DELAYS = (15, 60, 120)
TRANSIENT = {429, 500, 502, 503, 504}

# How a value's taxon was found, in the order tried.
TAXON_ROUTES = {
    "foodon_sssom": "FoodOn's table maps it (or its group) to an NCBITaxon taxon",
    "parent_taxon": "Wikidata parent taxon (P171)",
    "subclass_of": "Wikidata subclass of (P279) a taxon",
    "instance_of": "Wikidata instance of (P31) a taxon",
    "natural_product_of_taxon": "a food it is a subclass or instance of names "
                                "its taxon (P1582)",
    "group": "from the cultivar group or cultivar it is under",
    "hybrid_parents": "its hybrid parents (P1531) share one taxon",
    "name": "the taxon name its label or taxon name (P225) starts with",
}

NO_TAXON_KEY = "Cultivar without taxon"
GROUP_WORDS = re.compile(
    r"\b(cultivar groups?|cultivars?|varieties|variety|cultigens?)\b", re.I)

_DESCRIPTION = (
    "Plant cultivars in Wikidata, under the taxon each is a cultivar of, with "
    "cultivar groups (such as Wikidata's tomato cultivar class) between "
    "them, checked against FoodOn's curated cultivar table "
    "(src/templates/sssom_taxonomy.tsv).")
_LICENCE = ("Wikidata data: CC0 1.0 (https://creativecommons.org/publicdomain/"
            "zero/1.0/); FoodOn's sssom_taxonomy.tsv: CC BY 4.0 (FoodOn)")

# FoodOn's table: the columns, in its order.  The 15th column has no header
# in FoodOn's file; the side-product names it review_note.
FOODON_COLUMNS = ["subject_id", "DRAFT ID (not imported yet)", "subject_label",
                  "subject_category", "predicate_id", "object_id",
                  "object_label", "mapping_justification", "mapping_source",
                  "mapping_date", "confidence", "author_id", "comment",
                  "See also", "review_note"]
# Its ROBOT template rows (2 and 3), used when the stored copy lacks them.
FOODON_TEMPLATE_ROWS = [
    ["ID", "", "AL rdfs:label@en", "", "", "SC % SPLIT=|", "", "", "", "", "",
     "", "AL rdfs:comment@en", "", ""],
    ["", "", "", "", "", "", "", "", "", "", "", "A dcterms:contributor SPLIT=|",
     "", "", ""],
]
CAT_CULTIVAR = "cultivar - Wikidata"
CAT_GROUP = "cultivar group - Wikidata"
PRED = {"P279": "subclass of - Wikidata", "P31": "instance of"}

_ZIP_TABLES = {
    "classes.tsv": ["class", "root"],
    "members.tsv": ["item", "property", "class"],
    "statements.tsv": ["item", "property", "value"],
    "labels.tsv": ["item", "kind", "lang", "text"],
    "sameas.tsv": ["item", "same_as"],
    "history.tsv": ["item", "label", "parent", "first_seen", "last_seen"],
}
_QID = re.compile(r"^Q\d+$")


# ---------------------------------------------------------------------------
# Ids
# ---------------------------------------------------------------------------

def qid(value):
    """Q id from a Wikidata entity IRI, a wd: CURIE (also FoodOn's slips
    wd.Q1 and wd_Q1) or a bare Q id; None otherwise."""
    if not value:
        return None
    v = str(value).strip()
    m = re.match(r"^(?:https?://www\.wikidata\.org/(?:entity|wiki)/|wd[:._])?"
                 r"(Q\d+)$", v)
    return m.group(1) if m else None


def norm_curie(value):
    """A FoodOn table id in CURIE form (wd:Q1, NCBITaxon:4072); malformed
    ones (wd.Q1, NCBITaxon_4072, IRIs) are repaired; anything else as is."""
    v = (value or "").strip()
    q = qid(v)
    if q:
        return f"wd:{q}"
    m = re.match(r"^(?:http://purl\.obolibrary\.org/obo/)?NCBITaxon[:_](\d+)$", v)
    if m:
        return f"NCBITaxon:{m.group(1)}"
    return v


# ---------------------------------------------------------------------------
# FoodOn's table
# ---------------------------------------------------------------------------

def read_foodon_sssom(text):
    """(header rows, data rows) of FoodOn's sssom_taxonomy.tsv.  Data rows
    are dicts by FOODON_COLUMNS name plus "line" (1-based); blank rows are
    left out."""
    rows = list(csv.reader(io.StringIO(text.lstrip("\ufeff")), delimiter="\t"))
    header, data = rows[:3], []
    for n, r in enumerate(rows[3:], start=4):
        if not any(c.strip() for c in r):
            continue
        r = r + [""] * (len(FOODON_COLUMNS) - len(r))
        d = {c: r[i].strip() for i, c in enumerate(FOODON_COLUMNS)}
        d["line"] = n
        data.append(d)
    return header, data


def foodon_index(rows):
    """{Q id: info} for FoodOn's rows, with "column" imported / draft,
    category, parent (normalised object id), label, line, predicate.  An id
    in both columns counts as imported.  Also returns the list of problems
    (dicts for the checks file) found in the table itself."""
    index, problems = {}, []
    for r in rows:
        for col, status in (("subject_id", "imported"),
                            ("DRAFT ID (not imported yet)", "draft")):
            raw = r[col]
            if not raw:
                continue
            q = qid(raw)
            if not q:
                problems.append(_problem(r, col, raw, "id is not a Wikidata id"))
                continue
            if raw != f"wd:{q}":
                problems.append(_problem(r, col, raw, "malformed id",
                                         suggestion=f"wd:{q}"))
            obj = norm_curie(r["object_id"])
            if r["object_id"] and obj != r["object_id"]:
                problems.append(_problem(r, "object_id", r["object_id"],
                                         "malformed object id", suggestion=obj))
            if r["subject_id"] and r["DRAFT ID (not imported yet)"] and status == "draft":
                problems.append(_problem(r, col, raw, "id in both the imported "
                                         "and the draft column",
                                         suggestion="keep it in subject_id only"))
                continue
            if q in index:
                old = index[q]
                problems.append(_problem(
                    r, col, raw, f"listed again (first on line {old['line']}, "
                    f"label {old['label']!r})"))
                if old["column"] == "imported" or status == "draft":
                    continue
            if not r["subject_category"] or not r["predicate_id"]:
                problems.append(_problem(r, col, raw,
                                         "row has no category or predicate"))
            if r["subject_category"] not in ("", CAT_CULTIVAR, CAT_GROUP):
                problems.append(_problem(r, col, raw, "unexpected category "
                                         f"{r['subject_category']!r}"))
            index[q] = {"column": status, "line": r["line"],
                        "label": r["subject_label"], "category": r["subject_category"],
                        "predicate": r["predicate_id"], "parent": obj,
                        "parent_label": r["object_label"]}
    return index, problems


def _problem(row, column, value, check, suggestion="", wikidata=""):
    return {"foodon_line": row["line"], "column": column, "id": value,
            "foodon_label": row.get("subject_label", ""), "check": check,
            "wikidata": wikidata, "suggestion": suggestion}


# ---------------------------------------------------------------------------
# SPARQL
# ---------------------------------------------------------------------------

_WIKIDATA_PREFIXES = (
    "PREFIX wd: <http://www.wikidata.org/entity/>\n"
    "PREFIX wdt: <http://www.wikidata.org/prop/direct/>\n"
    "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>\n"
    "PREFIX schema: <http://schema.org/>\n"
    "PREFIX skos: <http://www.w3.org/2004/02/skos/core#>\n"
    "PREFIX owl: <http://www.w3.org/2002/07/owl#>\n")


def sparql_query(sparql, endpoint=WDQS_ENDPOINT, timeout=300, api_key=None):
    """Bindings of one SELECT query (POST, JSON results), retried on
    transient HTTP errors.  Tests replace this function."""
    if endpoint == QLEVER_ENDPOINT:
        sparql = _WIKIDATA_PREFIXES + sparql
    body = urllib.parse.urlencode({"query": sparql}).encode("utf-8")
    headers = {"Accept": "application/sparql-results+json",
               "Content-Type": "application/x-www-form-urlencoded",
               "User-Agent": USER_AGENT}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    for attempt, delay in enumerate((*RETRY_DELAYS, None)):
        req = urllib.request.Request(endpoint, data=body, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))["results"]["bindings"]
        except urllib.error.HTTPError as e:
            if e.code not in TRANSIENT or delay is None:
                raise
            print(f"    query service HTTP {e.code} (try {attempt + 1}); "
                  f"again in {delay} s", file=sys.stderr)
            time.sleep(delay)


def _val(binding, name):
    """A binding's value: Q id for Wikidata entities, else the text."""
    b = binding.get(name)
    if not b:
        return ""
    v = b["value"]
    if b.get("type") == "uri" and v.startswith(WD):
        return v[len(WD):]
    if b.get("type") == "uri" and v.startswith("http://www.wikidata.org/prop/direct/"):
        return v.rsplit("/", 1)[1]
    return v


def _values(qids):
    return " ".join(f"wd:{q}" for q in qids)


def _batches(items, size):
    items = sorted(items, key=lambda q: int(q[1:]))
    for i in range(0, len(items), size):
        yield items[i:i + size]


def q_classes(root):
    return ("# kind: classes\n"
            f"SELECT ?class WHERE {{ ?class wdt:P279* wd:{root} . }}")


def q_members(classes, rank_roots=()):
    """Items that are an instance or subclass of the classes, or have one of
    rank_roots as taxon rank."""
    parts = [f"{{ VALUES ?class {{ {_values(classes)} }} "
             f"VALUES ?property {{ wdt:P31 wdt:P279 }} ?item ?property ?class . }}"]
    if rank_roots:
        parts.append(f"{{ VALUES ?class {{ {_values(rank_roots)} }} "
                     f"?item wdt:P105 ?class . BIND(wdt:P105 AS ?property) }}")
    return ("# kind: members\nSELECT ?item ?property ?class WHERE { "
            + " UNION ".join(parts) + " }")


def q_statements(items):
    props = " ".join(f"wdt:{p}" for p in PROPERTIES)
    return ("# kind: statements\nSELECT ?item ?property ?value WHERE { "
            f"VALUES ?item {{ {_values(items)} }} VALUES ?property {{ {props} }} "
            "?item ?property ?value . }")


def q_labels(items, langs):
    langs_s = ", ".join(f'"{lang}"' for lang in langs)
    return ("# kind: labels\nSELECT ?item ?kind ?lang ?text WHERE { "
            f"VALUES ?item {{ {_values(items)} }} "
            "VALUES ?kind { rdfs:label skos:altLabel schema:description } "
            "?item ?kind ?text . BIND(LANG(?text) AS ?lang) "
            f"FILTER(?lang IN ({langs_s})) }}")


def q_ncbi(ids):
    vals = " ".join(f'"{i}"' for i in ids)
    return ("# kind: ncbi\nSELECT ?item WHERE { "
            f"VALUES ?id {{ {vals} }} ?item wdt:P685 ?id . }}")


def q_sameas(items):
    return ("# kind: sameas\nSELECT ?item ?same WHERE { "
            f"VALUES ?item {{ {_values(items)} }} ?item owl:sameAs ?same . }}")


_KIND_NAMES = {"http://www.w3.org/2000/01/rdf-schema#label": "label",
               "http://www.w3.org/2004/02/skos/core#altLabel": "alias",
               "http://schema.org/description": "description"}


class Fetcher:
    """Runs the queries and collects the tables that go into the zip."""

    def __init__(self, endpoint=WDQS_ENDPOINT, batch=BATCH, pause=PAUSE,
                 query=None, log=print, api_key=None):
        self.endpoint, self.batch, self.pause = endpoint, batch, pause
        self.query = query or (lambda s: sparql_query(s, self.endpoint,
                                                      api_key=api_key))
        self.log = log
        self.n_queries = 0

    def run(self, sparql):
        if self.n_queries and self.pause:
            time.sleep(self.pause)
        self.n_queries += 1
        return self.query(sparql)

    def fetch(self, roots, langs, foodon=None, previous=()):
        """{table name: rows} for the zip."""
        foodon = foodon or {}
        classes = {}
        for root in roots:
            for b in self.run(q_classes(root)):
                classes.setdefault(_val(b, "class"), root)
        self.log(f"    {len(classes)} cultivar classes under {', '.join(roots)}")
        # FoodOn's groups are classes too, even where Wikidata does not put
        # them under cultivar.
        targets = set(classes) | {q for q, f in foodon.items()
                                  if f["category"] == CAT_GROUP}
        members = set()
        rank_roots = [r for r in roots]
        first = True
        for b in _batches(targets, self.batch):
            for row in self.run(q_members(b, rank_roots if first else ())):
                members.add((_val(row, "item"), _val(row, "property"),
                             _val(row, "class")))
            first = False
        if not targets and rank_roots:
            for row in self.run(q_members([], rank_roots)):
                members.add((_val(row, "item"), _val(row, "property"),
                             _val(row, "class")))
        items = ({m[0] for m in members} | set(classes)) - set(roots)
        items = {q for q in items if _QID.match(q)}
        # FoodOn's ids Wikidata does not have under cultivar: fetched for the
        # checks file only.
        extra = {q for q in foodon if _QID.match(q)} - items
        self.log(f"    {len(items)} cultivar and group items "
                 f"({len(members)} membership statements)")
        statements, labels = set(), set()
        done = set()

        def details(qs, label_langs):
            qs = sorted(set(qs) - done)
            for b in _batches(qs, self.batch):
                for row in self.run(q_statements(b)):
                    statements.add((_val(row, "item"), _val(row, "property"),
                                    _val(row, "value")))
                for row in self.run(q_labels(b, label_langs)):
                    kind = _KIND_NAMES.get(row["kind"]["value"], "")
                    if kind:
                        labels.add((_val(row, "item"), kind, _val(row, "lang"),
                                    _val(row, "text")))
            done.update(qs)
            return qs

        details(items | extra, langs)
        frontier = set(items | extra)
        taxa = set()
        for depth in range(PARENT_DEPTH + 1):
            by_item = collections.defaultdict(list)
            for i, p, v in statements:
                by_item[i].append((p, v))
            nxt = set()
            for i in frontier:
                if i in taxa:
                    continue
                for p, v in by_item[i]:
                    if p in PARENT_PROPERTIES and _QID.match(v) and v not in done:
                        nxt.add(v)
                    if p == "P105" and _QID.match(v) and v not in done:
                        nxt.add(v)        # rank items, for their labels
            for i in frontier:
                if any(p in ("P225", "P685") for p, _ in by_item[i]) and i not in items:
                    taxa.add(i)
            nxt -= set(roots)
            if not nxt or depth == PARENT_DEPTH:
                break
            self.log(f"    {len(nxt)} parent items (step {depth + 1})")
            frontier = set(details(nxt, ["en"]))
        # Taxa FoodOn's table names by NCBI taxonomy id.
        ncbi = sorted({f["parent"].split(":", 1)[1] for f in foodon.values()
                       if f["parent"].startswith("NCBITaxon:")})
        found = set()
        for i in range(0, len(ncbi), self.batch):
            for row in self.run(q_ncbi(ncbi[i:i + self.batch])):
                found.add(_val(row, "item"))
        details(found, ["en"])
        # Items an earlier fetch had that are gone: merged (owl:sameAs) or deleted.
        gone = sorted(set(previous) - items)
        sameas = set()
        for b in _batches(gone, self.batch):
            for row in self.run(q_sameas(b)):
                sameas.add((_val(row, "item"), _val(row, "same")))
        return {
            "classes": sorted((c, r) for c, r in classes.items()),
            "members": sorted(members),
            "statements": sorted(statements),
            "labels": sorted(labels),
            "sameas": sorted(sameas),
            "items": items,
        }


# ---------------------------------------------------------------------------
# Zip
# ---------------------------------------------------------------------------

def _tsv(rows, columns):
    out = io.StringIO()
    w = csv.writer(out, delimiter="\t", lineterminator="\n")
    w.writerow(columns)
    w.writerows(rows)
    return out.getvalue()


def _read_tsv(text):
    rows = list(csv.reader(io.StringIO(text), delimiter="\t"))
    return [tuple(r) for r in rows[1:] if r]


def read_zip(zip_path):
    """{table name (no .tsv): rows, "manifest": dict, "foodon": text or None}."""
    out = {"manifest": {}, "foodon": None}
    with zipfile.ZipFile(zip_path) as zf:
        names = set(zf.namelist())
        for member in _ZIP_TABLES:
            out[member[:-4]] = (_read_tsv(zf.read(member).decode("utf-8"))
                                if member in names else [])
        if "manifest.json" in names:
            out["manifest"] = json.loads(zf.read("manifest.json"))
        if "foodon_sssom_taxonomy.tsv" in names:
            out["foodon"] = zf.read("foodon_sssom_taxonomy.tsv").decode("utf-8")
    return out


def write_zip(zip_path, tables, manifest, foodon_text):
    os.makedirs(os.path.dirname(zip_path) or ".", exist_ok=True)
    tmp = zip_path + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zf:
        for member, cols in _ZIP_TABLES.items():
            zf.writestr(member, _tsv(tables.get(member[:-4], []), cols))
        zf.writestr("manifest.json", json.dumps(manifest, indent=2,
                                                ensure_ascii=False) + "\n")
        if foodon_text is not None:
            zf.writestr("foodon_sssom_taxonomy.tsv", foodon_text)
    os.replace(tmp, zip_path)


def is_cultivars_zip(path):
    try:
        with zipfile.ZipFile(path) as zf:
            names = set(zf.namelist())
    except (OSError, zipfile.BadZipFile):
        return False
    return {"statements.tsv", "members.tsv", "manifest.json"} <= names


def update_history(old_rows, items, statements, labels, members, today):
    """history.tsv rows: every item ever fetched, with its English label,
    first parent in the set, first and last date seen."""
    old = {r[0]: list(r) + [""] * (5 - len(r)) for r in old_rows}
    en = {}
    for i, kind, lang, text in labels:
        if kind == "label" and lang == "en":
            en[i] = text
    parent = {}
    for i, p, c in sorted(members):
        if c in items and c != i:
            parent.setdefault(i, f"wd:{c}")
    for i, p, v in sorted(statements):
        if p in ("P279", "P31") and v in items and v != i:
            parent.setdefault(i, f"wd:{v}")
    for i in items:
        row = old.get(i) or [i, "", "", today, ""]
        row[1] = en.get(i, row[1])
        row[2] = parent.get(i, row[2])
        row[4] = today
        old[i] = row
    return [tuple(old[k]) for k in sorted(old, key=lambda q: int(q[1:]))]


# ---------------------------------------------------------------------------
# Build (-c)
# ---------------------------------------------------------------------------

class Graph:
    """The fetched tables, indexed."""

    def __init__(self, data):
        self.items = set()
        self.classes = {c for c, _ in data.get("classes", [])}
        self.roots = {r for _, r in data.get("classes", [])} | set(
            (data.get("manifest") or {}).get("roots") or [])
        self.st = collections.defaultdict(lambda: collections.defaultdict(list))
        for i, p, v in data.get("statements", []):
            if v not in self.st[i][p]:
                self.st[i][p].append(v)
        self.labels = collections.defaultdict(lambda: collections.defaultdict(list))
        self.desc = collections.defaultdict(dict)
        for i, kind, lang, text in data.get("labels", []):
            if kind == "description":
                self.desc[i][lang] = text
            elif kind == "label":
                self.labels[i][lang].insert(0, text)
            else:
                self.labels[i][lang].append(text)
        self.members = collections.defaultdict(list)   # class -> [(item, prop)]
        for i, p, c in data.get("members", []):
            self.members[c].append((i, p))
            self.items.add(i)
        self.items |= self.classes
        self.items -= self.roots
        self.sameas = dict(data.get("sameas", []))
        self.history = {r[0]: r for r in data.get("history", [])}
        self.ncbi = {}
        for i, props in self.st.items():
            for v in props.get("P685", []):
                self.ncbi.setdefault(v, i)

    def label(self, q, lang="en"):
        names = self.labels.get(q, {}).get(lang) or []
        return names[0] if names else ""

    def aliases(self, q, lang="en"):
        return (self.labels.get(q, {}).get(lang) or [])[1:]

    def is_taxon(self, q):
        if q in self.items or q in self.roots:
            return False
        p = self.st.get(q, {})
        return bool(p.get("P225") or p.get("P685") or p.get("P105"))

    def taxon_name(self, q):
        names = self.st.get(q, {}).get("P225") or []
        return names[0] if names else self.label(q)


def group_name(label):
    """The crop name of a cultivar group's label ("tomato cultivar" ->
    "Tomato")."""
    s = re.sub(r"\s+", " ", GROUP_WORDS.sub(" ", label or "")).strip(" ,-")
    s = s or (label or "").strip()
    return s[:1].upper() + s[1:]


_QUOTES = "'\"‘’“”`"


def cultivar_name(label, taxon_name=""):
    """The cultivar's own name from its label ("Gala (apple)" -> "Gala",
    "Malus domestica 'Gala'" -> "Gala")."""
    s = (label or "").strip()
    s = re.sub(r"\s*\([^)]*\)\s*$", "", s)
    if taxon_name:
        for t in (taxon_name, taxon_name.split()[0] if taxon_name else ""):
            if t and s.lower().startswith(t.lower() + " "):
                s = s[len(t):].strip()
                break
    m = re.match(r"^[A-Z][a-z]+(?: [×x])? [a-z][a-z-]+ (.+)$", s)
    if m and m.group(1)[:1] in _QUOTES:
        s = m.group(1)
    return s.strip(_QUOTES + " ")


def _name_prefix(text):
    """'Genus species' (or 'Genus × species', or a lone genus before a
    quoted name) at the start of a label or taxon name."""
    t = (text or "").strip()
    m = re.match(r"^([A-Z][a-z]+(?: ×)? [a-z][a-z-]+)(?: |$)", t)
    if m and not m.group(1).split()[-1] in ("group", "cultivar", "variety"):
        return m.group(1)
    m = re.match(r"^([A-Z][a-z]+) [" + _QUOTES + "]", t)
    return m.group(1) if m else ""


class Builder:
    def __init__(self, graph, foodon, titles="foodon"):
        self.g, self.f = graph, foodon
        self.titles = titles
        self.taxon_memo = {}
        self.names = {}
        for q in list(graph.st):
            if graph.is_taxon(q):
                for n in graph.st[q].get("P225", []):
                    self.names.setdefault(n.lower(), q)
        self.notes = []

    # -- kinds and parents ----------------------------------------------------

    def kind(self, q):
        f = self.f.get(q)
        if f and f["category"] == CAT_GROUP:
            return "cultivar group"
        if f and f["category"] == CAT_CULTIVAR:
            return "cultivar"
        if any(p == "P31" for _, p in self.g.members.get(q, [])):
            return "cultivar group"
        if GROUP_WORDS.search(self.g.label(q)) and q in self.g.classes:
            return "cultivar group"
        return "cultivar"

    def set_parents(self, q):
        """[(parent Q id, Wikidata property)] in the enum, in preference order."""
        out = []
        f = self.f.get(q)
        if f and f["column"] == "imported" and qid(f["parent"]) in self.g.items:
            out.append((qid(f["parent"]), "foodon"))
        st = self.g.st.get(q, {})
        for prop in ("P279", "P31"):
            for v in st.get(prop, []):
                if v in self.g.items and v != q and (v, prop) not in out:
                    out.append((v, prop))
        if f and f["column"] == "draft" and qid(f["parent"]) in self.g.items:
            p = (qid(f["parent"]), "foodon")
            if p[0] not in [o[0] for o in out]:
                out.append(p)
        return out

    def taxon(self, q, seen=()):
        """(taxon key or None, route)."""
        if q in self.taxon_memo:
            return self.taxon_memo[q]
        if q in seen:
            return None, ""
        seen = set(seen) | {q}
        res = self._taxon(q, seen)
        self.taxon_memo[q] = res
        return res

    def _taxon_key(self, t):
        return f"wd:{t}"

    def _taxon(self, q, seen):
        g, st = self.g, self.g.st.get(q, {})
        f = self.f.get(q)
        if f and f["parent"].startswith("NCBITaxon:"):
            t = g.ncbi.get(f["parent"].split(":", 1)[1])
            return (self._taxon_key(t) if t else f["parent"]), "foodon_sssom"
        for prop, route in (("P171", "parent_taxon"), ("P279", "subclass_of"),
                            ("P31", "instance_of")):
            for v in st.get(prop, []):
                if g.is_taxon(v):
                    return self._taxon_key(v), route
        for prop in ("P279", "P31"):
            for v in st.get(prop, []):
                for t in g.st.get(v, {}).get("P1582", []):
                    if g.is_taxon(t):
                        return self._taxon_key(t), "natural_product_of_taxon"
        for p, _ in self.set_parents(q):
            t, _route = self.taxon(p, seen)
            if t:
                return t, "group"
        hybrid = set()
        for v in st.get("P1531", []):
            if g.is_taxon(v):
                hybrid.add(self._taxon_key(v))
            elif v in g.items:
                t, _route = self.taxon(v, seen)
                if t:
                    hybrid.add(t)
        if len(hybrid) == 1:
            return hybrid.pop(), "hybrid_parents"
        for text in st.get("P225", []) + [g.label(q)]:
            n = _name_prefix(text)
            if n and n.lower() in self.names:
                return self._taxon_key(self.names[n.lower()]), "name"
        return None, ""

    # -- titles ------------------------------------------------------------------

    def taxon_title(self, tkey):
        if tkey.startswith("NCBITaxon:"):
            for f in self.f.values():
                if f["parent"] == tkey and f["parent_label"]:
                    return f["parent_label"]
            return tkey
        return self.g.taxon_name(qid(tkey)) or tkey

    def title(self, q, kind, tkey):
        label = self.g.label(q)
        if self.titles == "wikidata":
            return label or f"wd:{q}"
        tname = self.taxon_title(tkey) if tkey else ""
        for text in self.g.st.get(q, {}).get("P225", []):
            if kind == "cultivar" and any(c in text for c in _QUOTES):
                return _straight_quotes(text)
        if not label:
            f = self.f.get(q)
            label = f["label"] if f and f["label"] and not qid(f["label"]) else ""
        if not label:
            return f"wd:{q}"
        if not tname:
            return label
        if kind == "cultivar group":
            return f"{tname} group '{group_name(label)}'"
        return f"{tname} '{cultivar_name(label, tname)}'"

    # -- the enum --------------------------------------------------------------

    def build(self):
        g = self.g
        info = {}
        for q in g.items:
            kind = self.kind(q)
            tkey, route = self.taxon(q)
            info[q] = {"kind": kind, "taxon": tkey, "route": route,
                       "parents": self.set_parents(q)}
        pvs = {}
        taxa = sorted({i["taxon"] for i in info.values() if i["taxon"]},
                      key=lambda k: self.taxon_title(k).lower())
        for tkey in taxa:
            t = qid(tkey)
            pv = {"title": self.taxon_title(tkey)}
            if t:
                al = [a for a in [g.label(t)] + g.aliases(t)
                      if a and a != pv["title"]]
                if al:
                    pv["aliases"] = _dedupe(al)
                if g.desc.get(t, {}).get("en"):
                    pv["description"] = g.desc[t]["en"]
                ids = g.st.get(t, {}).get("P685", [])
                if ids:
                    pv["meaning"] = f"NCBITaxon:{ids[0]}"
                ann = {"wikidata_kind": "taxon"}
                ranks = [g.label(r) or f"wd:{r}" for r in g.st.get(t, {}).get("P105", [])]
                if ranks:
                    ann["taxon_rank"] = ranks[0]
                pv["annotations"] = ann
            else:
                pv["meaning"] = tkey
                pv["annotations"] = {"wikidata_kind": "taxon"}
                self.notes.append(f"{tkey} (from FoodOn's table) has no "
                                  "Wikidata item with that NCBI taxonomy id")
            pvs[tkey] = pv
        no_taxon = [q for q, i in info.items() if not i["taxon"]
                    and not any(p in info for p, _ in i["parents"])]
        # values, parents first so that is_a never points down
        values = {}
        for q, i in info.items():
            values[f"wd:{q}"] = self._value(q, i, info)
        self._break_cycles(values)
        # obsolete: items seen before, gone now
        for q, row in g.history.items():
            if q in g.items or not _QID.match(q):
                continue
            label, parent, last = row[1], row[2], row[4]
            pv = {"title": label or f"wd:{q}", "status": "obsolete",
                  "annotations": {"wikidata_last_seen": last}}
            if q in g.sameas:
                pv["replaced_by"] = f"wd:{g.sameas[q]}"
            if parent and parent in values:
                pv["is_a"] = parent
            values[f"wd:{q}"] = pv
        if no_taxon or any("is_a" not in v and v.get("status") == "obsolete"
                           for v in values.values()):
            pvs[NO_TAXON_KEY] = {
                "title": "Cultivar without taxon",
                "description": ("Wikidata cultivars and cultivar groups for "
                                "which no route to a taxon was found; for "
                                "review."),
                "annotations": {"wikidata_kind": "review"}}
        for k, v in values.items():
            if "is_a" not in v:
                v["is_a"] = NO_TAXON_KEY
        # tree order
        kids = collections.defaultdict(list)
        for k, v in values.items():
            kids[v["is_a"]].append(k)
        out = {}

        def walk(k):
            for c in sorted(kids.get(k, []), key=lambda c: (
                    values[c].get("annotations", {}).get("wikidata_kind") != "cultivar group",
                    values[c]["title"].lower(), c)):
                if c not in out:
                    out[c] = values[c]
                    walk(c)

        for k, pv in pvs.items():
            out[k] = pv
            walk(k)
        for k in values:          # anything a cycle left out
            if k not in out:
                out[k] = values[k]
        return out, info

    def _value(self, q, i, info):
        g = self.g
        pv = {"title": self.title(q, i["kind"], i["taxon"])}
        al = [a for a in [g.label(q)] + g.aliases(q) if a and a != pv["title"]]
        if al:
            pv["aliases"] = _dedupe(al)
        if g.desc.get(q, {}).get("en"):
            pv["description"] = g.desc[q]["en"]
        parents = [f"wd:{p}" for p, _ in i["parents"] if p in info]
        parents = _dedupe(parents)
        if parents:
            pv["is_a"] = parents[0]
            if parents[1:]:
                pv["mixins"] = parents[1:]
        elif i["taxon"]:
            pv["is_a"] = i["taxon"]
        ann = {"wikidata_kind": i["kind"]}
        if i["route"]:
            ann["taxon_route"] = i["route"]
        f = self.f.get(q)
        if f:
            ann["foodon_sssom"] = f["column"]
        countries = [f"wd:{c}" for c in g.st.get(q, {}).get("P495", [])]
        if countries:
            ann["country_of_origin"] = countries
        pv["annotations"] = ann
        return pv

    def _break_cycles(self, values):
        """Wikidata subclass loops: a value whose is_a chain comes back to
        it goes under its taxon (or its next parent) instead."""
        for k in list(values):
            seen, cur = [], k
            while cur in values and cur not in seen:
                seen.append(cur)
                cur = values[cur].get("is_a")
            if cur == k or (cur in seen):
                v = values[k]
                q = qid(k)
                t = self.taxon_memo.get(q, (None, ""))[0]
                mix = [m for m in v.get("mixins", []) if m not in seen]
                old = v.pop("is_a", None)
                if mix:
                    v["is_a"] = mix.pop(0)
                elif t:
                    v["is_a"] = t
                v["mixins"] = _dedupe(mix + ([old] if old else []))
                if not v["mixins"]:
                    del v["mixins"]
                self.notes.append(f"{k}: Wikidata parent loop, is_a now "
                                  f"{v.get('is_a', NO_TAXON_KEY)}")


def _straight_quotes(text):
    return re.sub("[‘’`]", "'", text)


def _dedupe(seq):
    out = []
    for s in seq:
        if s not in out:
            out.append(s)
    return out


# ---------------------------------------------------------------------------
# Side-products
# ---------------------------------------------------------------------------

def _foodon_date(d):
    """FoodOn's table writes dates like "April 14,2025"."""
    try:
        dt = datetime.date.fromisoformat(d)
    except (TypeError, ValueError):
        return d or ""
    return f"{dt.strftime('%B')} {dt.day},{dt.year}"


def sssom_drafts(builder, pvs, info, foodon_header, fetch_date, taxa=None):
    """Rows (lists) for {key}_sssom_taxonomy.tsv: FoodOn's three header rows
    and one draft row per group and cultivar FoodOn's table lacks."""
    g = builder.g
    header = [list(r) + [""] * (len(FOODON_COLUMNS) - len(r))
              for r in (foodon_header or [])]
    if not header:
        header = [list(FOODON_COLUMNS)] + [list(r) for r in FOODON_TEMPLATE_ROWS]
    header[0] = list(FOODON_COLUMNS)
    if len(header) < 3:
        header += [list(r) for r in FOODON_TEMPLATE_ROWS][len(header) - 1:]
    keep = None
    if taxa:
        keep = set()
        for t in taxa:
            t = norm_curie(t)
            keep.add(t)
            q = g.ncbi.get(t.split(":", 1)[1]) if t.startswith("NCBITaxon:") else None
            if q:
                keep.add(f"wd:{q}")
    rows, date = [], _foodon_date(fetch_date)
    for k, pv in pvs.items():
        q = qid(k)
        if not q or q not in info or q in builder.f or pv.get("status"):
            continue
        i = info[q]
        if keep is not None and i["taxon"] not in keep:
            continue
        cat = CAT_GROUP if i["kind"] == "cultivar group" else CAT_CULTIVAR
        pred, obj, obj_label, note = "", "", "", []
        group = next(((p, prop) for p, prop in i["parents"] if p in info), None)
        tkey = i["taxon"]
        if group and cat == CAT_CULTIVAR:
            p, prop = group
            pred = PRED.get(prop, "subclass of - Wikidata")
            obj = f"wd:{p}"
            obj_label = _cap(g.label(p)) or pvs.get(obj, {}).get("title", "")
            if p in builder.f:
                note.append(f"{'imported' if builder.f[p]['column'] == 'imported' else 'draft'} "
                            "FoodOn group")
            else:
                note.append("its group is a draft row too")
        elif tkey:
            t = qid(tkey)
            ncbi = (g.st.get(t, {}).get("P685") or [None])[0] if t else tkey.split(":", 1)[1]
            if ncbi:
                pred, obj = "skos:broadMatch", f"NCBITaxon:{ncbi}"
            else:
                pred, obj = PRED.get("P279"), tkey
                note.append("taxon has no NCBI taxonomy id in Wikidata")
            obj_label = builder.taxon_title(tkey)
        else:
            note.append("no taxon found; place by hand")
        if i["route"]:
            note.append("taxon: " + TAXON_ROUTES[i["route"]])
        if not g.label(q):
            note.append("no English label in Wikidata")
        row = [""] * len(FOODON_COLUMNS)
        row[1], row[2], row[3], row[4] = f"wd:{q}", pv["title"], cat, pred
        row[5], row[6], row[7], row[9] = obj, obj_label, "UnspecifiedMatching", date
        row[14] = "; ".join(note)
        rows.append(row)
    return header, rows


def _cap(s):
    return s[:1].upper() + s[1:] if s else ""


def foodon_checks(builder, pvs, info, problems):
    """Rows (dicts) for {key}_foodon_checks.tsv."""
    g, out = builder.g, list(problems)
    for q, f in sorted(builder.f.items(), key=lambda kv: kv[1]["line"]):
        row = {"line": f["line"], "subject_label": f["label"]}
        col = "subject_id" if f["column"] == "imported" else "DRAFT ID (not imported yet)"
        if q in g.sameas:
            out.append(_problem(row, col, f"wd:{q}", "Wikidata merged this item",
                                wikidata=f"wd:{g.sameas[q]}",
                                suggestion=f"use wd:{g.sameas[q]}"))
            continue
        if q not in info:
            out.append(_problem(row, col, f"wd:{q}",
                                "not under cultivar in Wikidata (or deleted)"))
            continue
        pv = pvs.get(f"wd:{q}", {})
        if qid(f["label"]) or not f["label"]:
            out.append(_problem(row, col, f"wd:{q}", "label is a bare Wikidata id",
                                wikidata=g.label(q), suggestion=pv.get("title", "")))
        elif _straight_quotes(f["label"]).strip() != pv.get("title", ""):
            out.append(_problem(row, col, f"wd:{q}", "label differs from "
                                "Wikidata's (in FoodOn's style)",
                                wikidata=g.label(q), suggestion=pv.get("title", "")))
        kind = info[q]["kind"]
        want = CAT_GROUP if kind == "cultivar group" else CAT_CULTIVAR
        if f["category"] in (CAT_GROUP, CAT_CULTIVAR) and f["category"] != want:
            out.append(_problem(row, col, f"wd:{q}", f"Wikidata makes it a {kind}",
                                wikidata=want))
        fp = qid(f["parent"])
        if fp:
            wd_parents = [p for p, prop in info[q]["parents"] if prop != "foodon"]
            st = g.st.get(q, {})
            direct = st.get("P279", []) + st.get("P31", [])
            if fp not in direct and fp not in wd_parents:
                out.append(_problem(row, col, f"wd:{q}", "Wikidata does not state "
                                    f"this parent ({f['parent']})",
                                    wikidata=", ".join(f"wd:{p}" for p in direct)))
            else:
                prop = "P279" if fp in st.get("P279", []) else "P31"
                if f["predicate"] in PRED.values() and f["predicate"] != PRED[prop]:
                    out.append(_problem(row, col, f"wd:{q}", "Wikidata states "
                                        f"{PRED[prop]!r} for this parent",
                                        wikidata=PRED[prop]))
        elif f["parent"].startswith("NCBITaxon:"):
            t = g.ncbi.get(f["parent"].split(":", 1)[1])
            mine = info[q]["taxon"]
            if not t:
                out.append(_problem(row, col, f"wd:{q}", "no Wikidata taxon has "
                                    f"NCBI taxonomy id {f['parent']}"))
            elif kind == "cultivar group":
                # the group's own Wikidata route, ignoring FoodOn's row
                f_saved = builder.f.pop(q)
                builder.taxon_memo.pop(q, None)
                own, route = builder.taxon(q)
                builder.f[q] = f_saved
                builder.taxon_memo[q] = (mine, info[q]["route"])
                if own and own != f"wd:{t}":
                    out.append(_problem(row, col, f"wd:{q}", "Wikidata gives "
                                        f"another taxon ({TAXON_ROUTES[route]})",
                                        wikidata=own))
    cols = ["foodon_line", "column", "id", "foodon_label", "check", "wikidata",
            "suggestion"]
    return cols, out


def _write_rows(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerows(rows)


# ---------------------------------------------------------------------------
# process (-c)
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


def locale_extensions(graph, pvs, langs, key, source_id, version):
    value = {}
    for lang in langs:
        if lang == "en":
            continue
        lang_pvs = {}
        for k in pvs:
            q = qid(k)
            names = graph.labels.get(q, {}).get(lang) if q else None
            if names:
                pv = {"title": names[0]}
                if names[1:]:
                    pv["aliases"] = _dedupe(names[1:])
                lang_pvs[k] = pv
        if lang_pvs:
            value[lang] = {"id": source_id, "name": key, "version": version,
                           "in_language": lang,
                           "enums": {key: {"permissible_values": lang_pvs}}}
    return {"locales": {"tag": "locales", "value": value}} if value else {}


def filter_values(pvs, source):
    """include.concepts / minus.concepts (value keys, branches) at -c."""
    inc = ((source.get("include") or {}).get("concepts")) or []
    minus = ((source.get("minus") or {}).get("concepts")) or []
    if not inc and not minus:
        return pvs
    from source_asfis import filter_branches
    kept, unknown = filter_branches(pvs, inc, minus)
    for u in unknown:
        print(f"  include/minus key {u} is not a value", file=sys.stderr)
    return kept


def process_wikidata_cultivars_source(key, source, config_file=MENU_CONFIG,
                                      locales=None):
    """Write sources/{key}.yaml and the two side-products from sources/{key}.zip."""
    zip_path = f"sources/{key}.zip"
    data = read_zip(zip_path)
    manifest = data["manifest"]
    graph = Graph(data)
    header, rows = read_foodon_sssom(data["foodon"]) if data["foodon"] else ([], [])
    findex, problems = foodon_index(rows)
    builder = Builder(graph, findex, titles=source.get("titles") or "foodon")
    pvs, info = builder.build()
    for n in builder.notes:
        print(f"  {key}: {n}", file=sys.stderr)
    pvs = filter_values(pvs, source)
    version = str(source.get("version") or manifest.get("date") or "")

    prefixes = dict(PREFIXES)
    prefixes.update(source.get("prefixes") or {})
    see_also = [WD_PAGE + "Q4886", FOODON_SSSOM_PAGE]
    routes = collections.Counter(i["route"] or "none" for i in info.values())
    schema = make_config_schema(
        id=(source.get("reachable_from") or {}).get("source_ontology") or WDQS_ENDPOINT,
        name=key,
        title=source.get("title") or "Wikidata cultivars",
        description=source.get("description") or _DESCRIPTION,
        version=version,
        license=_LICENCE,
        prefixes=prefixes,
        enums={key: {
            "title": "Wikidata cultivars",
            "description": (
                "Plant cultivars and cultivar groups in Wikidata (wd: keys), "
                "is_a the taxon each is a cultivar of (meaning NCBITaxon where "
                "Wikidata has the NCBI taxonomy id), titles in FoodOn's style "
                "(Genus species 'Name'); annotation taxon_route says how the "
                "taxon was found.  Wikidata data is CC0 1.0."),
            "see_also": list(see_also),
            "permissible_values": pvs}},
    )
    schema["see_also"] = list(see_also)
    langs = _locales(source, locales, config_file)
    ext = locale_extensions(graph, pvs, langs, key, schema["id"], version)
    if ext:
        schema["extensions"] = ext
    with open(f"sources/{key}.yaml", "w", encoding="utf-8") as f:
        yaml.dump(schema, f, Dumper=IndentedDumper, default_flow_style=False,
                  sort_keys=False, allow_unicode=True)

    head, drafts = sssom_drafts(builder, pvs, info, header,
                                manifest.get("date", ""),
                                taxa=source.get("sssom_taxa"))
    _write_rows(f"sources/{key}_sssom_taxonomy.tsv", head + drafts)
    cols, checks = foodon_checks(builder, pvs, info, problems)
    _write_rows(f"sources/{key}_foodon_checks.tsv",
                [cols] + [[str(c.get(k, "")) for k in cols] for c in checks])

    kinds = collections.Counter(i["kind"] for i in info.values())
    log_extraction(key, doc_detail=f"Wikidata ({manifest.get('date', '?')})",
                   count=len(pvs),
                   lang_counts={lang: len(v["enums"][key]["permissible_values"])
                                for lang, v in (ext.get("locales") or {})
                                .get("value", {}).items()})
    print(f"  {kinds['cultivar']} cultivars, {kinds['cultivar group']} groups, "
          f"{sum(1 for v in pvs.values() if v.get('annotations', {}).get('wikidata_kind') == 'taxon')} taxa; "
          "taxon routes: " + ", ".join(f"{r} {n}" for r, n in routes.most_common()))
    print(f"  {len(drafts)} draft rows -> sources/{key}_sssom_taxonomy.tsv; "
          f"{len(checks)} FoodOn table checks -> sources/{key}_foodon_checks.tsv")


# ---------------------------------------------------------------------------
# fetch (-f) and add (-a)
# ---------------------------------------------------------------------------

def _endpoint(source):
    if source.get("endpoint"):
        return source["endpoint"]
    if (source.get("apis") or {}).get("qlever"):
        return QLEVER_ENDPOINT
    return WDQS_ENDPOINT


def _get_text(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read().decode("utf-8")


def fetch_to_zip(key, source, config_file=MENU_CONFIG, locales=None,
                 query=None, foodon_text=None):
    """Query Wikidata and write sources/{key}.zip; True on success (the old
    zip is kept on failure)."""
    zip_path = f"sources/{key}.zip"
    old = read_zip(zip_path) if os.path.exists(zip_path) else {}
    if foodon_text is None:
        url = source.get("foodon_sssom") or FOODON_SSSOM_URL
        try:
            foodon_text = (_get_text(url) if url.startswith(("http://", "https://"))
                           else open(url, encoding="utf-8").read())
        except Exception as e:     # keep the stored copy
            print(f"  {key}: could not read FoodOn's table ({e}); "
                  "using the stored copy", file=sys.stderr)
            foodon_text = old.get("foodon")
    findex = foodon_index(read_foodon_sssom(foodon_text)[1])[0] if foodon_text else {}
    langs = _dedupe(["en"] + _locales(source, locales, config_file))
    roots = [qid(r) or r for r in (source.get("roots") or ROOTS)]
    endpoint = _endpoint(source)
    print(f"  Querying {endpoint} for cultivars (this takes a while) ...")
    key_env = source.get("api_key_env") or API_KEY_ENV
    api_key = os.environ.get(key_env) or None
    if endpoint == QUERY_NEXT_ENDPOINT and not api_key:
        print(f"  {key}: {endpoint} may want a Wikimedia API key; set "
              f"{key_env} in your environment", file=sys.stderr)
    fetcher = Fetcher(endpoint, batch=int(source.get("batch_size") or BATCH),
                      query=query, pause=0 if query else PAUSE, api_key=api_key)
    previous = {r[0] for r in old.get("history", [])}
    try:
        tables = fetcher.fetch(roots, langs, findex, previous)
    except Exception as e:
        print(f"  {key}: Wikidata query failed: {e}\n"
              f"  The query service may be busy: run -f {key} again later, or "
              "set apis: qlever: true (or endpoint:) in the entry.",
              file=sys.stderr)
        return False
    today = datetime.date.today().isoformat()
    tables["history"] = update_history(old.get("history", []), tables["items"],
                                       tables["statements"], tables["labels"],
                                       tables["members"], today)
    manifest = {"date": today, "endpoint": endpoint, "roots": roots,
                "languages": langs, "queries": fetcher.n_queries,
                "items": len(tables["items"]),
                "foodon_sssom": source.get("foodon_sssom") or FOODON_SSSOM_URL}
    write_zip(zip_path, tables, manifest, foodon_text)
    print(f"  {len(tables['items'])} items in {fetcher.n_queries} queries -> {zip_path}")
    return True


def fetch_wikidata_cultivars_source(key, source, config_file=MENU_CONFIG,
                                    locales=None):
    if fetch_to_zip(key, source, config_file, locales):
        today = datetime.date.today().isoformat()
        update_source_config(key, {"download_date": today, "version": today},
                             config_file)
        source = dict(source, version=today)
    if os.path.exists(f"sources/{key}.zip"):
        process_wikidata_cultivars_source(key, source, config_file, locales=locales)


def match_wikidata_cultivars(url, config_file=MENU_CONFIG):
    """True if url is the WikiData_Cultivars shorthand (any case) or a zip
    this module wrote, and was handled."""
    u = url.strip()
    saved = u.lower().endswith(".zip") and os.path.isfile(u) and is_cultivars_zip(u)
    if u.upper() not in SHORTHANDS and not saved:
        return False
    key = DEFAULT_KEY
    try:
        with open(config_file) as f:
            config = yaml.safe_load(f) or {}
    except FileNotFoundError:
        config = {}
    sources = config.setdefault("sources", {})
    zip_path = f"sources/{key}.zip"
    if key in sources and not saved:
        print(f"  Skipping {u}: source key '{key}' already exists in "
              f"{config_file} (-f {key} refreshes it)", file=sys.stderr)
        return True
    entry = sources.get(key) or make_source_entry(
        key, WDQS_ENDPOINT, CONTENT_TYPE, "zip", title="Wikidata cultivars",
        version=None, description=_DESCRIPTION)
    entry.setdefault("see_also", [WD_PAGE + "Q4886", FOODON_SSSOM_PAGE])
    if saved:
        os.makedirs("sources", exist_ok=True)
        if os.path.abspath(u) != os.path.abspath(zip_path):
            with open(u, "rb") as a, open(zip_path, "wb") as b:
                b.write(a.read())
        entry["version"] = read_zip(zip_path)["manifest"].get("date")
        print(f"  Stored {u} as {zip_path}")
    elif fetch_to_zip(key, entry, config_file):
        entry["version"] = datetime.date.today().isoformat()
    else:
        print(f"  {key}: adding the entry anyway; run -f {key} when Wikidata's "
              "query service answers", file=sys.stderr)
    sources[key] = entry
    write_config(config, config_file)
    print(f"  Added source '{key}' to {config_file}")
    if os.path.exists(zip_path):
        process_wikidata_cultivars_source(key, entry, config_file)
    return True
