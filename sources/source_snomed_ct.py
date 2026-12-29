"""SNOMED CT source (RF2 release files) for term_harvester.py.

This is a stand-alone SNOMED CT source, separate from the OntologyAPI SNOMED
entries (snomed.md), which walk one branch at a time through OLS4.  Here the
user obtains a SNOMED CT Affiliate Licence and downloads the SNOMED CT RF2
release files themselves through SNOMED International's Member Licensing and
Distribution Service (MLDS); in Canada the licence is free through Canada
Health Infoway (docs/sources/snomed_ct.md, "How to Download SNOMED CT RF2
Files in Canada").  Put the RF2 zips, as downloaded, in sources/SNOMED_CT/
(the entry's rf2_folder:), or list their paths (zips or unzipped folders)
under rf2:.  Only the Snapshot files are read.

One config entry, key SNOMED_CT (content type SNOMED_CT), reads the RF2 files
once for all of its components:, and writes sources/SNOMED_CT.yaml with each
component's enums:

  a reference set component (refset: SNOMED:<refset id>)
      the refset's members, split into enums by SNOMED CT top-level hierarchy
      (the component's enums:), plus enums for the concepts the members point
      to by the component's attributes:.  NCPT is set up here by name;
      SNOMED_CT_REFSET:<id> adds any other simple refset as component
      REFSET_<id>, all members in one enum SNOMED_CT_REFSET_<id> unless the
      component is given an enums: split.
  a branch component (branch: SNOMED:<concept id>)
      the concept and every concept under it by is_a, one enum
      SNOMED_CT_<concept id>, each value's attribute links (attributes:,
      default causative_agent 246075003) as annotations, and per attribute
      an enum SNOMED_CT_<concept id>_<Attribute> of the concepts they point
      to outside the branch: for 40733004 |Disorder due to infection| the
      diseases and SNOMED_CT_40733004_Causative_Agent, their organisms.

Commands (from the folder that holds config.yaml):

  python term_harvester.py -a SNOMED_CT              # the entry, no components yet
  python term_harvester.py -a SNOMED_CT_NCPT         # add the NCPT component
  python term_harvester.py -a SNOMED_CT:255620007    # add a branch (also SNOMED_CT_255620007)
  python term_harvester.py -a SNOMED_CT:40733004     # infectious diseases + their organisms
  python term_harvester.py -a SNOMED_CT_REFSET:<id>  # add any simple refset, one enum
  python term_harvester.py -f SNOMED_CT              # re-read the RF2 files (new release)
  python term_harvester.py -c SNOMED_CT              # rebuild sources/SNOMED_CT.yaml
  python term_harvester.py -b

-a adds the entry (and component) and, when RF2 files are there, runs -f.
-f keeps only what the enums need (members, their ancestors, attribute
targets, their terms and language refset rows) in sources/SNOMED_CT.zip;
-c builds the enums from that zip.  Both hold SNOMED CT content, so they fall
under the Affiliate Licence: keep them, and schemas built from them, out of
public repositories unless every user is licensed.

NCPT component
--------------
The Nutrition Care Process Terminology (NCPT) reference set, 1303957004
|Nutrition Care Process Terminology reference set (foundation metadata
concept)|, is published as its own derivative package (the NCPT module,
1303956008); its members are International Edition concepts.  So the RF2
folder needs the edition (the Canadian Edition, holding the International
release plus Canadian English and French, or the International Edition) and
the NCPT package.  The refset does not record the NCP step a member belongs
to, so members are split by top-level hierarchy:

  SNOMED_CT_NCPT_Intervention  under 71388002 |Procedure| (regimes/therapies
                               included): food and nutrient delivery,
                               education, counselling, coordination of care
  SNOMED_CT_NCPT_Diagnosis     under 404684003 |Clinical finding| and
                               243796009 |Situation with explicit context|:
                               nutrition problems, and also the physical
                               findings and goal findings of assessment and
                               monitoring
  SNOMED_CT_NCPT_Assessment    under 363787002 |Observable entity|
  SNOMED_CT_NCPT_Environment   under 308916002 |Environment or geographical
                               location|
  SNOMED_CT_NCPT_Substance     non-member targets under 105590001 |Substance|
                               or 373873005 |Pharmaceutical / biologic
                               product| (Direct substance, Using substance,
                               Component): nutrients, foods, supplements
  SNOMED_CT_NCPT_Focus         every other non-member target (Has focus,
                               Interprets)
  SNOMED_CT_NCPT_Other         members under none of the roots (warned)

Values
------
Keyed SNOMED:<conceptId>, as in the OntologyAPI SNOMED enums, so a concept
keeps its key across enums and sources; text and meaning are the same CURIE,
title the preferred term, description the text definition where SNOMED has
one, annotation semantic_tag the FSN's tag.  The first parent (a member
first, then the deepest) is is_a, any others are mixins (SNOMED CT is
polyhierarchical).  Inactive concepts get status obsolete.  Values are in
tree order, siblings by title.

A refset component's enums also hold the ancestors that connect their values
to their roots; a non-member ancestor that groups only one value is left out
(ancestors: compact, the default; ancestors: all keeps them).  Non-members
carry the component's member annotation set to false (ncpt_member: false).
Attribute links are annotations on each member, as lists of keys
(direct_substance 363701004, using_substance 424361007, component 246093002,
has_focus 363702006, interprets 363714003; the component's attributes:
replaces them); a non-member target gets referenced_by, naming the
attributes that point to it.

Every enum's description ends with the SNOMED CT licence text (and, for NCPT,
the NCPT note), and every enum and the source class have see_also (the
entry's see_also: MLDS, Canada Health Infoway's SNOMED CT page and, with
NCPT, the NCPT implementation guide).

Languages: for each language in the entry's locales: (else the config's),
terms come from that language's language refsets: those named in
language_refsets: (lang: [ids]), else every language refset with
descriptions in that language, national ones before US English and GB
English.  The first language is the enums' own; the others go to
extensions.locales.<lang> as title (and description).

include.concepts / minus.concepts are value keys (SNOMED:<id>) applied at -c
to every enum: include keeps each named value with everything under it and
the values above it, minus drops a value with everything under it.

To see which reference sets your RF2 files hold (refset id, name, kind,
member count; Simple ones can be components):

  python sources/source_snomed_ct.py --list-refsets            # sources/SNOMED_CT/
  python sources/source_snomed_ct.py --list-refsets a.zip b.zip

Public API used by term_harvester.py:
    process_snomed_ct_source(key, source, config_file=MENU_CONFIG, locales=None)
    fetch_snomed_ct_source(key, source, config_file=MENU_CONFIG)
    match_snomed_ct(url, config_file=MENU_CONFIG)
"""

import collections
import csv
import datetime
import io
import json
import os
import re
import sys
import zipfile

import yaml

from source_utils import (
    IndentedDumper,
    MENU_CONFIG,
    keys_from_minus,
    log_extraction,
    make_config_schema,
    make_source_entry,
    normalize_text,
    update_source_config,
    write_config,
)

CONTENT_TYPE = "SNOMED_CT"
SOURCE_KEY = "SNOMED_CT"
PREFIX = "SNOMED"
PREFIXES = {PREFIX: "http://snomed.info/id/"}
DEFAULT_RF2_FOLDER = "sources/SNOMED_CT"

ROOT = "138875005"            # SNOMED CT Concept (the root)
IS_A = "116680003"
FSN = "900000000000003001"
SYNONYM = "900000000000013009"
DEFINITION = "900000000000550004"
PREFERRED = "900000000000548007"
US_ENGLISH = "900000000000509007"
GB_ENGLISH = "900000000000508004"

MLDS_URL = "https://mlds.ihtsdotools.org/#/landing/CA"
INFOWAY_SNOMED = ("https://accelero.infoway-inforoute.ca/en/standards/"
                  "terminology-standards/snomed-ct-snomed-ct-ca")
NCPT_GUIDE = "https://docs.snomed.org/implementation-guides/ncpt-implementation-guide"

LICENCE = (
    "Licence: SNOMED CT content, copyright SNOMED International. Using it needs "
    "a SNOMED CT Affiliate Licence, free in SNOMED International member "
    "countries through their national release centre (in Canada, Canada "
    "Health Infoway) and otherwise obtained from SNOMED International through "
    "MLDS (https://mlds.ihtsdotools.org). Schemas holding these terms may be "
    "shared only with licensed users.")
DESCRIPTION = (
    "SNOMED CT concepts read from SNOMED CT RF2 release files that the user "
    "downloads through MLDS: reference sets and branches chosen as components "
    "of this source. " + LICENCE)

SUBSTANCE_ROOTS = ["105590001", "373873005"]
CAUSATIVE_AGENT = "246075003"
# Attribute links a branch component keeps unless it sets attributes: (an
# empty attributes: {} turns them off).  Causative agent links a disorder to
# the organism, substance or physical force that causes it, so a branch of
# Disorder due to infection (40733004) gets each disease's organism.
BRANCH_ATTRIBUTES = {
    "causative_agent": CAUSATIVE_AGENT,
}
NCPT_ATTRIBUTES = {
    "direct_substance": "363701004",
    "using_substance": "424361007",
    "component": "246093002",
    "has_focus": "363702006",
    "interprets": "363714003",
}

# Components this module knows by name: -a SNOMED_CT_<name> adds them.
COMPONENTS = {
    "NCPT": {
        "refset": "1303957004",
        "module": "1303956008",
        "title": "SNOMED CT Nutrition Care Process Terminology (NCPT) reference set",
        "see_also": NCPT_GUIDE,
        "member_annotation": "ncpt_member",
        "note": (
            "The NCPT reference set (1303957004) is free for use in SNOMED "
            "International member countries. NCPT's own codes and definitions "
            "belong to the Academy of Nutrition and Dietetics and are not "
            "included."),
        "attributes": NCPT_ATTRIBUTES,
        "enums": {
            "Intervention": {
                "title": "NCPT nutrition interventions",
                "roots": ["71388002"],
                "description": (
                    "Nutrition intervention terms of the SNOMED CT NCPT "
                    "reference set: members under Procedure, regimes/therapies "
                    "included (food and nutrient delivery, nutrition education, "
                    "nutrition counselling, coordination of nutrition care)."),
            },
            "Diagnosis": {
                "title": "NCPT nutrition diagnoses and findings",
                "roots": ["404684003", "243796009"],
                "description": (
                    "Nutrition diagnosis terms of the SNOMED CT NCPT reference "
                    "set: members under Clinical finding and Situation with "
                    "explicit context. The refset does not record the NCP step, "
                    "so this enum also holds the nutrition-focused physical "
                    "findings of assessment and the goal findings of monitoring "
                    "and evaluation."),
            },
            "Assessment": {
                "title": "NCPT assessment, monitoring and evaluation measures",
                "roots": ["363787002"],
                "description": (
                    "Nutrition assessment, monitoring and evaluation terms of "
                    "the SNOMED CT NCPT reference set: members under Observable "
                    "entity (food and nutrition history, anthropometric "
                    "measurements, biochemical data, assessment tools)."),
            },
            "Environment": {
                "title": "NCPT environments",
                "roots": ["308916002"],
                "description": (
                    "SNOMED CT NCPT reference set members under Environment or "
                    "geographical location."),
            },
        },
        "derived": {
            "Substance": {
                "title": "NCPT nutrients, foods and supplements",
                "description": (
                    "Substances and products that SNOMED CT NCPT reference set "
                    "members point to (Direct substance, Using substance, "
                    "Component): the nutrients, foods and supplements of NCPT "
                    "interventions and measures. They are not refset members "
                    "themselves (ncpt_member: false); referenced_by names the "
                    "attributes that point to each."),
            },
            "Focus": {
                "title": "NCPT intervention foci and interpreted observables",
                "description": (
                    "Concepts that SNOMED CT NCPT reference set members point to "
                    "by Has focus (what an intervention treats, such as an "
                    "inadequate intake finding) or Interprets (what a finding "
                    "interprets), when they are not refset members themselves "
                    "(ncpt_member: false); referenced_by names the attributes "
                    "that point to each. These are nutrition problems, not "
                    "diseases."),
            },
        },
    },
}

_SEMANTIC_TAG = re.compile(r"\s*\(([^()]*)\)\s*$")
_DATE = re.compile(r"_(\d{8})(?:\.txt)?$")
_BRANCH_ARG = re.compile(r"^SNOMED_CT[_:](\d{6,18})$", re.IGNORECASE)
_REFSET_ARG = re.compile(r"^SNOMED_CT_REFSET[_:](\d{6,18})$", re.IGNORECASE)
_COMPONENT_ARG = re.compile(r"^SNOMED_CT_([A-Za-z][A-Za-z0-9]*)$", re.IGNORECASE)


def curie(cid):
    return f"{PREFIX}:{cid}"


def concept_id(value):
    """'SNOMED:123', 'http://snomed.info/id/123' or '123' -> '123'."""
    value = str(value).strip()
    return re.split(r"[:/]", value)[-1]


def components(source):
    """{name: spec} for the entry's components:, a known component's defaults
    filled in under what the entry sets."""
    out = {}
    for name, spec in (source.get("components") or {}).items():
        name = str(name)
        spec = dict(spec or {})
        base = COMPONENTS.get(name.upper()) if "branch" not in spec else None
        if base:
            merged = {k: v for k, v in base.items()}
            merged.update(spec)
            spec = merged
        if spec.get("refset"):
            spec["refset"] = concept_id(spec["refset"])
        if spec.get("branch"):
            spec["branch"] = concept_id(spec["branch"])
            if "attributes" not in spec:
                spec["attributes"] = dict(BRANCH_ATTRIBUTES)
        out[name] = spec
    return out


# ---------------------------------------------------------------------------
# Reading RF2
# ---------------------------------------------------------------------------

def _kind(name):
    """Which RF2 snapshot file this is, or None."""
    base = os.path.basename(name)
    if "snapshot" not in name.lower() or not base.endswith(".txt"):
        return None
    if base.startswith("sct2_Concept_Snapshot"):
        return "concept"
    if base.startswith("sct2_Description_Snapshot") or base.startswith("sct2_TextDefinition_Snapshot"):
        return "description"
    if base.startswith("sct2_Relationship_Snapshot"):
        return "relationship"
    if base.startswith("der2_cRefset_Language") and "Snapshot" in base:
        return "language"
    if base.startswith("der2_Refset_Simple") and "Snapshot" in base:
        return "simple"
    return None


def rf2_inputs(source):
    """The RF2 zips and folders named by the entry: rf2: (paths), else every
    zip and folder in rf2_folder: (default sources/SNOMED_CT)."""
    paths = source.get("rf2") or []
    if isinstance(paths, str):
        paths = [paths]
    if not paths:
        folder = source.get("rf2_folder") or DEFAULT_RF2_FOLDER
        if os.path.isdir(folder):
            paths = [os.path.join(folder, n) for n in sorted(os.listdir(folder))
                     if n.lower().endswith(".zip") or os.path.isdir(os.path.join(folder, n))]
    return [p for p in paths if os.path.exists(p)]


def rf2_files(inputs):
    """[(kind, label, opener)] for every snapshot file in the inputs."""
    found = []
    for path in inputs:
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as z:
                names = z.namelist()
            for n in names:
                k = _kind(n)
                if k:
                    found.append((k, f"{os.path.basename(path)}:{n}",
                                  lambda p=path, n=n: _zip_text(p, n)))
        elif os.path.isdir(path):
            for dirpath, _, files in os.walk(path):
                for f in sorted(files):
                    full = os.path.join(dirpath, f)
                    k = _kind(full)
                    if k:
                        found.append((k, full, lambda full=full: open(full, encoding="utf-8", newline="")))
    return found


class _zip_text:
    """Context manager: one text member of a zip, closing the zip after."""

    def __init__(self, path, name):
        self.path, self.name = path, name

    def __enter__(self):
        self.z = zipfile.ZipFile(self.path)
        self.f = io.TextIOWrapper(self.z.open(self.name), encoding="utf-8", newline="")
        return self.f

    def __exit__(self, *exc):
        self.f.close()
        self.z.close()


def _rows(opener):
    with opener() as f:
        reader = csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
        header = next(reader, None)
        if not header:
            return
        idx = {h: i for i, h in enumerate(header)}
        for r in reader:
            if len(r) >= len(header):
                yield {h: r[i] for h, i in idx.items()}


def file_date(label):
    m = _DATE.search(label)
    return m.group(1) if m else ""



def read_rf2(inputs, comps):
    """Read the snapshot files once and return the subset every component's
    enums need."""
    files = rf2_files(inputs)
    kinds = collections.Counter(k for k, _, _ in files)
    for k in ("concept", "description", "relationship"):
        if not kinds[k]:
            raise ValueError(f"no RF2 {k} snapshot file in {', '.join(inputs) or 'the inputs'}")
    refsets = collections.defaultdict(list)          # refset id -> [component]
    for name, spec in comps.items():
        if spec.get("refset"):
            refsets[spec["refset"]].append(name)
    if refsets and not kinds["simple"]:
        raise ValueError("no RF2 simple refset snapshot file (is the refset's package there?)")
    attr_types = collections.defaultdict(dict)       # typeId -> {component: name}
    for name, spec in comps.items():
        for a, t in (spec.get("attributes") or {}).items():
            attr_types[concept_id(t)][name] = a

    members = collections.defaultdict(set)
    refset_dates = collections.defaultdict(set)
    for k, label, op in files:
        if k != "simple" or not refsets:
            continue
        for r in _rows(op):
            if r.get("active") != "1":
                continue
            for name in refsets.get(r.get("refsetId"), ()):
                members[name].add(r["referencedComponentId"])
                refset_dates[name].add(file_date(label))
    for rs, names in refsets.items():
        if not members[names[0]]:
            raise ValueError(f"refset {rs} ({', '.join(names)}) has no active members in "
                             "the RF2 files (is the refset's package among them?)")

    active, concept_dates = {}, collections.Counter()
    for k, label, op in files:
        if k == "concept":
            n = 0
            for r in _rows(op):
                active[r["id"]] = r["active"] == "1"
                n += 1
            concept_dates[file_date(label)] += n

    parents = collections.defaultdict(set)
    attr_rows = []
    for k, label, op in files:
        if k != "relationship":
            continue
        for r in _rows(op):
            if r["active"] != "1":
                continue
            if r["typeId"] == IS_A:
                parents[r["sourceId"]].add(r["destinationId"])
            elif r["typeId"] in attr_types:
                attr_rows.append((r["sourceId"], r["typeId"], r["destinationId"]))

    branches = {name: spec["branch"] for name, spec in comps.items() if spec.get("branch")}
    if branches:
        children = collections.defaultdict(set)
        for c, ps in parents.items():
            for p in ps:
                children[p].add(c)
        for name, root in branches.items():
            if root not in active:
                print(f"  Warning: branch {root} ({name}) is not a concept in the RF2 files",
                      file=sys.stderr)
                continue
            seen, stack = {root}, [root]
            while stack:
                for ch in children.get(stack.pop(), ()):
                    if ch not in seen:
                        seen.add(ch)
                        stack.append(ch)
            members[name] = seen

    links = set()                                    # (component, source, attribute, target)
    for s, t, d in attr_rows:
        for name, a in attr_types[t].items():
            if s in members.get(name, ()):
                links.add((name, s, a, d))

    needed = set().union(*members.values()) if members else set()
    needed |= {d for _, _, _, d in links}
    stack = list(needed)
    while stack:
        c = stack.pop()
        for p in parents.get(c, ()):
            if p not in needed:
                needed.add(p)
                stack.append(p)

    descriptions = {}
    for k, label, op in files:
        if k != "description":
            continue
        for r in _rows(op):
            if r["active"] == "1" and r["conceptId"] in needed:
                descriptions[r["id"]] = {f: r[f] for f in ("id", "conceptId", "languageCode", "typeId", "term")}
    language = []
    for k, label, op in files:
        if k != "language":
            continue
        for r in _rows(op):
            if r["active"] == "1" and r["referencedComponentId"] in descriptions:
                language.append({"refsetId": r["refsetId"],
                                 "descriptionId": r["referencedComponentId"],
                                 "acceptabilityId": r["acceptabilityId"]})
    return {
        "members": sorted((n, c) for n, cs in members.items() for c in cs),
        "concepts": {c: active.get(c, True) for c in sorted(needed)},
        "isa": sorted((c, p) for c in needed for p in parents.get(c, ()) if p in needed),
        "links": sorted(links),
        "descriptions": list(descriptions.values()),
        "language": language,
        "manifest": {
            # the date of the biggest concept file: the edition, not a small package
            "edition_release": concept_dates.most_common(1)[0][0] if concept_dates else "",
            "components": {n: {"refset": s.get("refset", ""), "branch": s.get("branch", ""),
                               "release": max(refset_dates[n]) if refset_dates.get(n) else "",
                               "attributes": sorted(s.get("attributes") or {})}
                           for n, s in comps.items()},
            "inputs": [os.path.basename(p) for p in inputs],
            "files": sorted(label for _, label, _ in files),
        },
    }


# ---------------------------------------------------------------------------
# sources/{key}.zip (the subset)
# ---------------------------------------------------------------------------

_TABLES = {
    "members.tsv": ("members", ["component", "conceptId"]),
    "concepts.tsv": ("concepts", ["conceptId", "active"]),
    "isa.tsv": ("isa", ["sourceId", "destinationId"]),
    "attributes.tsv": ("links", ["component", "sourceId", "attribute", "destinationId"]),
    "descriptions.tsv": ("descriptions", ["id", "conceptId", "languageCode", "typeId", "term"]),
    "language.tsv": ("language", ["refsetId", "descriptionId", "acceptabilityId"]),
}


def write_subset(data, zip_path):
    os.makedirs(os.path.dirname(zip_path) or ".", exist_ok=True)
    tmp = zip_path + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for name, (field, cols) in _TABLES.items():
            buf = io.StringIO()
            w = csv.writer(buf, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE,
                           escapechar="\\")
            w.writerow(cols)
            rows = data[field]
            if field == "concepts":
                rows = [[c, "1" if a else "0"] for c, a in rows.items()]
            elif field in ("descriptions", "language"):
                rows = [[r[c] for c in cols] for r in rows]
            w.writerows(rows)
            z.writestr(name, buf.getvalue())
        z.writestr("manifest.json", json.dumps(data["manifest"], indent=2))
    os.replace(tmp, zip_path)


def read_subset(zip_path):
    data = {}
    with zipfile.ZipFile(zip_path) as z:
        for name, (field, cols) in _TABLES.items():
            text = z.read(name).decode("utf-8")
            reader = csv.reader(io.StringIO(text), delimiter="\t", quoting=csv.QUOTE_NONE,
                                escapechar="\\")
            next(reader, None)
            rows = [r for r in reader if r]
            if field == "concepts":
                data[field] = {r[0]: r[1] == "1" for r in rows}
            elif field in ("members", "isa", "links"):
                data[field] = [tuple(r) for r in rows]
            else:
                data[field] = [dict(zip(cols, r)) for r in rows]
        data["manifest"] = json.loads(z.read("manifest.json"))
    return data


# ---------------------------------------------------------------------------
# Terms
# ---------------------------------------------------------------------------

def language_order(data, lang, configured=None):
    """Language refset ids to take `lang` terms from, best first."""
    if configured:
        ids = configured if isinstance(configured, list) else [configured]
        return [concept_id(i) for i in ids]
    lang_of = {d["id"]: d["languageCode"] for d in data["descriptions"]}
    counts = collections.Counter(r["refsetId"] for r in data["language"]
                                 if lang_of.get(r["descriptionId"]) == lang
                                 and r["acceptabilityId"] == PREFERRED)
    intl = {US_ENGLISH: 1, GB_ENGLISH: 2}
    return sorted(counts, key=lambda r: (intl.get(r, 0), -counts[r], r))


def terms(data, langs, language_refsets=None):
    """{lang: {conceptId: {title, description}}} plus {conceptId: semantic tag}."""
    by_concept = collections.defaultdict(list)
    for d in data["descriptions"]:
        by_concept[d["conceptId"]].append(d)
    preferred = collections.defaultdict(dict)      # refsetId -> {descriptionId}
    for r in data["language"]:
        if r["acceptabilityId"] == PREFERRED:
            preferred[r["refsetId"]][r["descriptionId"]] = True
    tags, fsn = {}, {}
    for c, ds in by_concept.items():
        f = [d for d in ds if d["typeId"] == FSN]
        f.sort(key=lambda d: d["languageCode"] != "en")
        if f:
            fsn[c] = f[0]["term"]
            m = _SEMANTIC_TAG.search(f[0]["term"])
            if m:
                tags[c] = m.group(1)
    out = {}
    for lang in langs:
        order = language_order(data, lang, (language_refsets or {}).get(lang))
        table = {}
        for c, ds in by_concept.items():
            entry = {}
            for kind in (SYNONYM, DEFINITION):
                cands = [d for d in ds if d["typeId"] == kind and d["languageCode"] == lang]
                pick = None
                for rs in order:
                    hit = [d for d in cands if d["id"] in preferred.get(rs, {})]
                    if hit:
                        pick = sorted(hit, key=lambda d: d["id"])[0]
                        break
                if pick is None and kind == DEFINITION and cands:
                    pick = sorted(cands, key=lambda d: d["id"])[0]
                if pick:
                    entry["title" if kind == SYNONYM else "description"] = normalize_text(pick["term"])
            if "title" not in entry and lang == langs[0] and c in fsn:
                entry["title"] = normalize_text(_SEMANTIC_TAG.sub("", fsn[c]))
            if entry:
                table[c] = entry
        out[lang] = table
    return out, tags


# ---------------------------------------------------------------------------

class Graph:
    def __init__(self, isa):
        self.parents = collections.defaultdict(set)
        for c, p in isa:
            self.parents[c].add(p)
        self._anc = {}

    def ancestors(self, c):
        if c not in self._anc:
            seen, stack = set(), list(self.parents.get(c, ()))
            while stack:
                p = stack.pop()
                if p not in seen:
                    seen.add(p)
                    stack.extend(self.parents.get(p, ()))
            self._anc[c] = seen
        return self._anc[c]


def tree(graph, core, roots, compact=True):
    """{node: [kept parents]} for the core concepts, their ancestors at or
    under the roots, and (compact) without non-core ancestors that group only
    one value."""
    roots = set(roots)
    nodes = set()
    for c in core:
        nodes.add(c)
        nodes |= {a for a in graph.ancestors(c) if a in roots or graph.ancestors(a) & roots}
    keep = set(nodes)

    def reduced():
        up = {}
        for n in keep:
            found, stack, seen = set(), list(graph.parents.get(n, ())), set()
            while stack:
                p = stack.pop()
                if p in seen or p not in nodes:
                    continue
                seen.add(p)
                if p in keep:
                    found.add(p)
                else:
                    stack.extend(graph.parents.get(p, ()))
            # transitive reduction: drop a parent that is an ancestor of another
            up[n] = sorted(p for p in found
                           if not any(p in graph.ancestors(q) for q in found if q != p))
        return up

    up = reduced()
    while compact:
        kids = collections.Counter(p for ps in up.values() for p in ps)
        drop = {n for n in keep if n not in core and n not in roots and kids[n] <= 1}
        if not drop:
            break
        keep -= drop
        up = reduced()
    return up


def _depth(graph, c):
    return len(graph.ancestors(c))


def order_parents(graph, parents, core, titles):
    """is_a first: a core value, then the deepest, then by title."""
    return sorted(parents, key=lambda p: (p not in core, -_depth(graph, p),
                                          (titles.get(p) or {}).get("title", ""), p))


def under(graph, c, roots):
    return c in roots or bool(graph.ancestors(c) & set(roots))




# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

def make_values(graph, up, core, titles, tags, concepts, members=None,
                member_annotation=None, out_links=None, referenced=None):
    """Permissible values for one enum's nodes (up: {node: [parents]})."""
    pvs = {}
    for c in up:
        k = curie(c)
        pv = {"text": k, "meaning": k}
        t = titles.get(c) or {}
        if t.get("title"):
            pv["title"] = t["title"]
        if t.get("description"):
            pv["description"] = t["description"]
        ps = order_parents(graph, up[c], core, titles)
        if ps:
            pv["is_a"] = curie(ps[0])
            if len(ps) > 1:
                pv["mixins"] = [curie(p) for p in ps[1:]]
        if not concepts.get(c, True):
            pv["status"] = "obsolete"
        ann = {}
        if c in tags:
            ann["semantic_tag"] = tags[c]
        if members is not None and member_annotation and c not in members:
            ann[member_annotation] = False
        for a in sorted((out_links or {}).get(c, {})):
            ann[a] = [curie(x) for x in sorted(out_links[c][a])]
        if referenced and c in referenced:
            ann["referenced_by"] = sorted(referenced[c])
        if ann:
            pv["annotations"] = ann
        pvs[k] = pv
    return tree_order(pvs)


def plan_refset(key, name, spec, graph, members, links):
    """[(enum name, title, description, core, roots, member set, out_links,
    referenced)] for a refset component."""
    out_links = collections.defaultdict(lambda: collections.defaultdict(set))
    referenced = collections.defaultdict(set)
    for s, a, t in links:
        out_links[s][a].add(t)
        if t not in members:
            referenced[t].add(a)
    specs = {s: dict(v or {}) for s, v in (spec.get("enums") or {}).items()}
    for v in specs.values():
        v["roots"] = [concept_id(r) for r in v.get("roots") or []]
    groups = collections.OrderedDict((s, set()) for s in specs)
    other = []
    for m in sorted(members):
        hit = [s for s, v in specs.items() if under(graph, m, v["roots"])]
        for s in hit:
            groups[s].add(m)
        if not hit:
            other.append(m)
    prefix = f"{key}_{name}"
    plan = [(f"{prefix}_{s}", specs[s], groups[s], specs[s]["roots"]) for s in specs]
    if not specs:
        # no split asked for: one enum of every member, under its top-level
        # hierarchies
        tops = sorted({a for m in other for a in graph.ancestors(m) | {m}
                       if ROOT in graph.parents.get(a, ())})
        plan = [(prefix, {"title": spec.get("title") or f"{name} reference set",
                          "description": spec.get("description") or
                          f"Members of SNOMED CT reference set {spec.get('refset')}."},
                 set(other), tops)]
        other = []
    if other:
        print(f"  Warning: {prefix}: {len(other)} refset members under none of the "
              f"enums' roots go to {prefix}_Other (e.g. {curie(other[0])})", file=sys.stderr)
        tops = sorted({a for m in other for a in graph.ancestors(m) | {m}
                       if ROOT in graph.parents.get(a, ())})
        plan.append((f"{prefix}_Other",
                     {"title": f"Other {name} members",
                      "description": "Refset members under none of the other enums' roots."},
                     set(other), tops))
    derived = spec.get("derived") or {
        "Substance": {"title": f"{name} substances and products",
                      "description": "Substances and products that refset members point to."},
        "Focus": {"title": f"{name} other attribute targets",
                  "description": "Other concepts that refset members point to."}}
    subs = {t for t in referenced if under(graph, t, SUBSTANCE_ROOTS)}
    rest = set(referenced) - subs
    plan.append((f"{prefix}_Substance", derived["Substance"], subs, SUBSTANCE_ROOTS))
    tops = sorted({a for t in rest for a in graph.ancestors(t) | {t}
                   if ROOT in graph.parents.get(a, ())})
    plan.append((f"{prefix}_Focus", derived["Focus"], rest, tops))
    return plan, out_links, referenced


def _attribute_words(a):
    """'causative_agent' -> 'Causative agent'."""
    return a.replace("_", " ").strip().capitalize()


def _attribute_suffix(a):
    """'causative_agent' -> 'Causative_Agent'."""
    return "_".join(w.capitalize() for w in a.split("_") if w)


def plan_branch(key, name, spec, graph, members, links, titles, tags, concepts,
                manifest, add, entry_ancestors=None):
    """Enums for a branch component: SNOMED_CT_<root>, every concept under the
    root, its attribute links (attributes:, default causative_agent) as
    annotations; and for each attribute, SNOMED_CT_<root>_<Attribute> with the
    concepts the branch points to by it that are outside the branch (for
    40733004 |Disorder due to infection|, the organisms)."""
    root = spec["branch"]
    attributes = spec.get("attributes") or {}
    read = manifest.get("attributes")
    if attributes and read is not None and set(attributes) - set(read):
        print(f"  Warning: {key}: component {name} asks for attributes "
              f"{', '.join(sorted(set(attributes) - set(read)))} that sources/{key}.zip "
              f"was not read with; run -f {key}", file=sys.stderr)
    out_links = collections.defaultdict(lambda: collections.defaultdict(set))
    targets = collections.defaultdict(set)           # attribute -> outside targets
    for s, a, t in links:
        out_links[s][a].add(t)
        if t not in members:
            targets[a].add(t)
    rt = (titles.get(root) or {}).get("title") or root
    enum_name = f"{key}_{root}" if name != root else f"{key}_{name}"
    link_note = ""
    if attributes:
        link_note = " ".join(
            f"Annotation {a} lists each value's {_attribute_words(a)} "
            f"({concept_id(t)}) targets; those outside this branch are in "
            f"{enum_name}_{_attribute_suffix(a)}."
            for a, t in attributes.items())
    up = tree(graph, members, [root], compact=False)
    pvs = make_values(graph, up, members, titles, tags, concepts, out_links=out_links)
    add(enum_name, spec.get("title") or rt,
        _description(" ".join(x for x in [
            spec.get("description") or
            f"SNOMED CT concept {root} |{rt}| and every concept under it.",
            link_note] if x), spec.get("note")),
        up, pvs)
    compact = (spec.get("ancestors") or entry_ancestors or "compact") != "all"
    derived = spec.get("derived") or {}
    for a, t in attributes.items():
        core = targets.get(a)
        if not core:
            continue
        d = derived.get(a) or {}
        words = _attribute_words(a)
        tops = sorted({x for c in core for x in graph.ancestors(c) | {c}
                       if ROOT in graph.parents.get(x, ())})
        tup = tree(graph, core, tops, compact)
        tpvs = make_values(graph, tup, core, titles, tags, concepts)
        add(f"{enum_name}_{_attribute_suffix(a)}",
            d.get("title") or f"{words}s of {rt}",
            _description(d.get("description") or
                         f"Concepts that values of {enum_name} (SNOMED CT {root} |{rt}| and "
                         f"the concepts under it) point to by {words} ({concept_id(t)}), "
                         f"with the ancestors that group them under their top-level "
                         f"hierarchies.", spec.get("note")),
            tup, tpvs)


def _description(text, note=""):
    return " ".join(x for x in [(text or "").strip(), (note or "").strip(), LICENCE] if x)


def build_enums(key, source, data, langs):
    """(enums, locale values {lang: {enum: pvs}}) for every component."""
    graph = Graph(data["isa"])
    concepts = data["concepts"]
    comps = components(source)
    table, tags = terms(data, langs, source.get("language_refsets"))
    titles = table.get(langs[0], {})
    see_also = list(source.get("see_also") or [MLDS_URL, INFOWAY_SNOMED])
    by_comp = collections.defaultdict(set)
    for name, c in data["members"]:
        by_comp[name].add(c)
    links_by = collections.defaultdict(list)
    for name, s, a, t in data["links"]:
        links_by[name].append((s, a, t))
    releases = (data["manifest"].get("components") or {})

    enums, locale_pvs = {}, collections.defaultdict(dict)

    def add(enum_name, title, description, up, pvs):
        if not pvs:
            return
        enums[enum_name] = {"name": enum_name, "title": title,
                            "description": description, "see_also": list(see_also),
                            "permissible_values": pvs}
        for lang in langs[1:]:
            lt = table.get(lang, {})
            lp = {k: dict(lt[concept_id(k)]) for k in pvs if lt.get(concept_id(k))}
            if lp:
                locale_pvs[lang][enum_name] = {"permissible_values": lp}

    for name, spec in comps.items():
        members = by_comp.get(name, set())
        if not members:
            print(f"  Warning: {key}: component {name} has no concepts in sources/{key}.zip; "
                  f"run -f {key}", file=sys.stderr)
            continue
        if spec.get("branch"):
            plan_branch(key, name, spec, graph, members, links_by.get(name, []),
                        titles, tags, concepts, releases.get(name) or {}, add,
                        source.get("ancestors"))
            continue
        compact = (spec.get("ancestors") or source.get("ancestors") or "compact") != "all"
        plan, out_links, referenced = plan_refset(key, name, spec, graph, members,
                                                  links_by.get(name, []))
        rel = (releases.get(name) or {}).get("release")
        ref_line = f"Reference set {spec.get('refset')}" + (f", release {rel}." if rel else ".")
        for enum_name, espec, core, roots in plan:
            if not core:
                continue
            up = tree(graph, core, roots, compact)
            pvs = make_values(graph, up, core, titles, tags, concepts, members,
                              spec.get("member_annotation") or "refset_member",
                              out_links, referenced)
            add(enum_name, espec.get("title") or enum_name,
                _description(f"{espec.get('description') or ''} {ref_line}", spec.get("note")),
                up, pvs)
    return enums, locale_pvs


def filter_values(pvs, include=(), minus=()):
    """Keep include's branches (and the values above them), drop minus's."""
    include, minus = set(include), set(minus)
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
        stack = [pvs[k].get("is_a")] + list(pvs[k].get("mixins") or [])
        while stack:
            p = stack.pop()
            if p and p in pvs and p not in keep and p not in minus:
                keep.add(p)
                stack.extend([pvs[p].get("is_a")] + list(pvs[p].get("mixins") or []))
    out = {}
    for k, pv in pvs.items():
        if k not in keep:
            continue
        pv = dict(pv)
        if pv.get("is_a") and pv["is_a"] not in keep:
            ms = [m for m in pv.get("mixins") or [] if m in keep]
            pv.pop("is_a")
            if ms:
                pv["is_a"] = ms.pop(0)
            pv.pop("mixins", None)
            if ms:
                pv["mixins"] = ms
        elif pv.get("mixins"):
            ms = [m for m in pv["mixins"] if m in keep]
            pv.pop("mixins")
            if ms:
                pv["mixins"] = ms
        out[k] = pv
    return out


def tree_order(pvs):
    """Values in tree order: each value followed by its is_a children,
    siblings by title (case-insensitive), top values first."""
    kids = collections.defaultdict(list)
    tops = []
    for k, pv in pvs.items():
        p = pv.get("is_a")
        (kids[p] if p in pvs else tops).append(k)

    def by_title(k):
        return ((pvs[k].get("title") or "").lower(), k)

    out, stack = {}, sorted(tops, key=by_title, reverse=True)
    while stack:
        k = stack.pop()
        if k in out:
            continue
        out[k] = pvs[k]
        stack.extend(sorted(kids.get(k, ()), key=by_title, reverse=True))
    for k in pvs:              # a cycle would leave values out; keep them
        out.setdefault(k, pvs[k])
    return out


def class_name(key):
    """The auto-class name term_harvester gives a source key (SNOMED_CT ->
    SnomedCT): two-letter upper-case parts kept, others capitalised."""
    parts = []
    for seg in key.split("_"):
        if len(seg) == 2 and seg.isalpha() and seg.isupper():
            parts.append(seg)
        elif seg.isupper() or seg.islower():
            parts.append(seg.capitalize())
        else:
            parts.append(seg)
    return "".join(parts)


def _locales(source, locales, config_file):
    if source.get("locales"):
        return list(source["locales"])
    if locales:
        return list(locales)
    try:
        with open(config_file) as f:
            return list((yaml.safe_load(f) or {}).get("locales") or []) or ["en"]
    except OSError:
        return ["en"]


def process_snomed_ct_source(key, source, config_file=MENU_CONFIG, locales=None):
    """Write sources/{key}.yaml from the RF2 subset in sources/{key}.zip."""
    zip_path = f"sources/{key}.zip"
    if not os.path.exists(zip_path):
        print(f"  Skipping {key}: {zip_path} not found - put the RF2 zips in "
              f"{source.get('rf2_folder') or DEFAULT_RF2_FOLDER} and run -f {key}",
              file=sys.stderr)
        return
    if not source.get("components"):
        print(f"  Skipping {key}: no components: yet - add one with -a SNOMED_CT_NCPT "
              f"or -a SNOMED_CT:<conceptId>", file=sys.stderr)
        return
    data = read_subset(zip_path)
    langs = _locales(source, locales, config_file)
    enums, locale_pvs = build_enums(key, source, data, langs)
    include = {curie(concept_id(c)) for c in keys_from_minus((source.get("include") or {}).get("concepts"))}
    minus = {curie(concept_id(c)) for c in keys_from_minus((source.get("minus") or {}).get("concepts"))}
    if include or minus:
        all_keys = {k for e in enums.values() for k in e["permissible_values"]}
        unknown = sorted((include | minus) - all_keys)
        if unknown:
            print(f"  {key}: include/minus concepts that match no value: {', '.join(unknown)}",
                  file=sys.stderr)
        for name in list(enums):
            pvs = enums[name]["permissible_values"]
            inc = include & set(pvs)
            if include and not inc:
                del enums[name]
                continue
            enums[name]["permissible_values"] = filter_values(pvs, inc, minus)
            if not enums[name]["permissible_values"]:
                del enums[name]
    if not enums:
        print(f"  Error: {key}: no values, so sources/{key}.yaml was not written", file=sys.stderr)
        return
    m = data["manifest"]
    version = str(source.get("version") or m.get("edition_release") or "")
    see_also = list(source.get("see_also") or [MLDS_URL, INFOWAY_SNOMED])
    schema = make_config_schema(
        id=(source.get("reachable_from") or {}).get("source_ontology") or MLDS_URL,
        name=key,
        title=source.get("title") or key,
        description=source.get("description") or DESCRIPTION,
        version=version,
        license="SNOMED CT Affiliate Licence (SNOMED International)",
        prefixes=dict(PREFIXES),
        in_language=langs[0],
        enums=enums,
    )
    # The class -c's auto-class step fills with slots keeps these keys, so the
    # class carries the source's see_also beside its licence description.
    schema["classes"] = {class_name(key): {
        "name": class_name(key),
        "title": source.get("title") or key,
        "see_also": see_also,
    }}
    value = {}
    for lang, lenums in locale_pvs.items():
        lenums = {n: {"permissible_values": {k: v for k, v in e["permissible_values"].items()
                                             if k in enums.get(n, {}).get("permissible_values", {})}}
                  for n, e in lenums.items() if n in enums}
        lenums = {n: e for n, e in lenums.items() if e["permissible_values"]}
        if lenums:
            value[lang] = {"id": schema["id"], "name": key, "version": version,
                           "in_language": lang, "enums": lenums}
    if value:
        schema["extensions"] = {"locales": {"tag": "locales", "value": value}}
    with open(f"sources/{key}.yaml", "w", encoding="utf-8") as f:
        yaml.dump(schema, f, Dumper=IndentedDumper, default_flow_style=False,
                  sort_keys=False, allow_unicode=True)
    for name, e in enums.items():
        log_extraction(name, doc_detail=f"SNOMED CT RF2 {version}",
                       count=len(e["permissible_values"]),
                       lang_counts={lang: len(v["enums"].get(name, {}).get("permissible_values", {}))
                                    for lang, v in value.items()})
    for name, c in (m.get("components") or {}).items():
        n = sum(1 for comp, _ in data["members"] if comp == name)
        what = f"refset {c['refset']} release {c.get('release') or '?'}" if c.get("refset") \
            else f"branch {c.get('branch')}"
        print(f"  {name}: {n} concepts ({what})")
    print(f"  Edition release {m.get('edition_release') or '?'}")


# ---------------------------------------------------------------------------
# Fetch (-f) and add (-a)
# ---------------------------------------------------------------------------

def fetch_snomed_ct_source(key, source, config_file=MENU_CONFIG):
    """Read the entry's RF2 files into sources/{key}.zip, then rebuild the YAML."""
    inputs = rf2_inputs(source)
    folder = source.get("rf2_folder") or DEFAULT_RF2_FOLDER
    if not inputs:
        print(f"  {key}: no RF2 files found (rf2: or {folder}/). Download the "
              "SNOMED CT RF2 packages through MLDS (see docs/sources/snomed_ct.md) "
              "and put the zips there.", file=sys.stderr)
        return False
    comps = components(source)
    if not comps:
        print(f"  {key}: no components: yet - add one with -a SNOMED_CT_NCPT or "
              f"-a SNOMED_CT:<conceptId>", file=sys.stderr)
        return False
    print(f"  Reading RF2 snapshot files from {', '.join(inputs)} ...")
    try:
        data = read_rf2(inputs, comps)
    except ValueError as e:
        print(f"  Error: {key}: {e}", file=sys.stderr)
        return False
    write_subset(data, f"sources/{key}.zip")
    m = data["manifest"]
    print(f"  Stored {len(data['concepts'])} concepts in sources/{key}.zip "
          f"(edition release {m['edition_release'] or '?'})")
    update_source_config(key, {"download_date": datetime.date.today().isoformat(),
                               "version": m["edition_release"] or source.get("version")},
                         config_file)
    source = dict(source, version=m["edition_release"] or source.get("version"))
    process_snomed_ct_source(key, source, config_file)
    return True


def _new_entry():
    entry = make_source_entry(SOURCE_KEY, MLDS_URL, CONTENT_TYPE, "zip",
                              title="SNOMED CT (RF2 release files)", description=DESCRIPTION)
    entry["rf2_folder"] = DEFAULT_RF2_FOLDER
    entry["see_also"] = [MLDS_URL, INFOWAY_SNOMED]
    entry["prefixes"] = dict(PREFIXES)
    entry["components"] = {}
    return entry


def match_snomed_ct(url, config_file=MENU_CONFIG):
    """Return True if url is SNOMED_CT, SNOMED_CT_<component> (NCPT),
    SNOMED_CT:<conceptId> / SNOMED_CT_<conceptId> (a branch) or
    SNOMED_CT_REFSET:<refsetId> (any simple refset), and was handled:
    adds the entry and the component, then reads the RF2 files if present."""
    arg = url.strip()
    refset = _REFSET_ARG.match(arg)
    branch = _BRANCH_ARG.match(arg)
    comp = None if refset else _COMPONENT_ARG.match(arg)
    if not (arg.upper() == SOURCE_KEY or branch or refset
            or (comp and comp.group(1).upper() in COMPONENTS)):
        if comp:
            print(f"  {arg}: unknown SNOMED CT component; known: "
                  + ", ".join(f"SNOMED_CT_{n}" for n in COMPONENTS)
                  + ", SNOMED_CT:<conceptId> for a branch, or "
                  "SNOMED_CT_REFSET:<refsetId> for a refset", file=sys.stderr)
            return True
        return False
    try:
        with open(config_file) as f:
            config = yaml.safe_load(f) or {}
    except FileNotFoundError:
        config = {}
    sources = config.setdefault("sources", {})
    entry = sources.get(SOURCE_KEY)
    if entry is None:
        entry = sources[SOURCE_KEY] = _new_entry()
        print(f"  Added source '{SOURCE_KEY}' to {config_file}")
    comps = entry.get("components") or {}
    added = None
    if refset:
        rid = refset.group(1)
        name = f"REFSET_{rid}"
        if name not in comps:
            comps[name] = {"refset": curie(rid)}
            added = name
    elif branch:
        cid = branch.group(1)
        if cid not in comps:
            comps[cid] = {"branch": curie(cid)}
            added = cid
    elif comp:
        name = comp.group(1).upper()
        if name not in comps:
            info = COMPONENTS[name]
            comps[name] = {"refset": curie(info["refset"]), "module": curie(info["module"]),
                           "title": info["title"]}
            added = name
            if info.get("see_also"):
                sa = list(entry.get("see_also") or [])
                if info["see_also"] not in sa:
                    entry["see_also"] = sa + [info["see_also"]]
    entry["components"] = comps
    write_config(config, config_file)
    if added:
        print(f"  Added component '{added}' to {SOURCE_KEY}")
    os.makedirs(entry.get("rf2_folder") or DEFAULT_RF2_FOLDER, exist_ok=True)
    if comps:
        fetch_snomed_ct_source(SOURCE_KEY, entry, config_file)
    else:
        print(f"  Put the SNOMED CT RF2 zips in {entry.get('rf2_folder') or DEFAULT_RF2_FOLDER}/, "
              "then add a component: -a SNOMED_CT_NCPT or -a SNOMED_CT:<conceptId>")
    return True


# ---------------------------------------------------------------------------
# Command line: list the reference sets in the RF2 files
# ---------------------------------------------------------------------------

def _refset_kind(name):
    """A label for any der2_*Refset_*Snapshot file: Simple, SimpleMap,
    Association, Language, ..."""
    m = re.match(r"der2_\w*?Refset_(\w+?)Snapshot", os.path.basename(name))
    return m.group(1) if m else None


def list_refsets(inputs, lang="en"):
    """[(refset id, name, kind, active members)] for every refset in the RF2
    snapshot files, simple ones first, then by name."""
    counts = collections.Counter()
    kinds = {}
    for path in inputs:
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as z:
                names = [(n, (lambda p=path, n=n: _zip_text(p, n))) for n in z.namelist()]
        else:
            names = [(os.path.join(d, f), (lambda full=os.path.join(d, f):
                                            open(full, encoding="utf-8", newline="")))
                     for d, _, fs in os.walk(path) for f in fs]
        for n, op in names:
            if "snapshot" not in n.lower() or not n.endswith(".txt"):
                continue
            kind = _refset_kind(n)
            if not kind or kind == "Language":
                continue
            for r in _rows(op):
                if r.get("active") == "1":
                    counts[r["refsetId"]] += 1
                    kinds.setdefault(r["refsetId"], kind)
    titles = {}
    for k, label, op in rf2_files(inputs):
        if k != "description":
            continue
        for r in _rows(op):
            c = r["conceptId"]
            if c in counts and r["active"] == "1":
                if r["typeId"] == FSN and c not in titles:
                    titles[c] = _SEMANTIC_TAG.sub("", r["term"])
                elif r["typeId"] == SYNONYM and r["languageCode"] == lang and \
                        "reference set" in r["term"].lower():
                    titles.setdefault(c, r["term"])
    rows = [(rid, titles.get(rid, ""), kinds[rid], n) for rid, n in counts.items()]
    return sorted(rows, key=lambda r: (r[2] != "Simple", r[1].lower(), r[0]))


def _main(argv):
    import argparse
    ap = argparse.ArgumentParser(
        description="List the reference sets in SNOMED CT RF2 files, as a TSV: "
                    "refset id, name, kind (Simple refsets can be components: "
                    "-a SNOMED_CT_REFSET:<id>), active members.")
    ap.add_argument("--list-refsets", nargs="*", metavar="RF2",
                    help=f"RF2 zips or folders (default: everything in {DEFAULT_RF2_FOLDER})")
    a = ap.parse_args(argv)
    if a.list_refsets is None:
        ap.print_help()
        return 1
    inputs = rf2_inputs({"rf2": a.list_refsets} if a.list_refsets else {})
    if not inputs:
        print(f"No RF2 zips or folders found ({DEFAULT_RF2_FOLDER})", file=sys.stderr)
        return 1
    w = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    w.writerow(["refset_id", "name", "kind", "active_members"])
    for row in list_refsets(inputs):
        w.writerow(row)
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
