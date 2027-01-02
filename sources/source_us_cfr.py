"""US Code of Federal Regulations (US_CFR) source for term_harvester.py.

One CFR title, from the eCFR API's structure (table of contents) for a given
date, as one hierarchical enum: title > chapter > subchapter > part > subpart
> section, by is_a.

-a takes an eCFR structure URL,
    https://www.ecfr.gov/api/versioner/v1/structure/<YYYY-MM-DD>/title-<N>.json
(any date eCFR has, see https://www.ecfr.gov/recent-changes), a saved copy of
that JSON, or the bare word US_CFR (alias: US_CFR_FOOD), which adds one entry
for each of DEFAULT_TITLES as of DEFAULT_DATE (Titles 21, 9 and 27 as of
2026-12-22, the food standards bundle).
The source key carries the title and date, e.g.
US_CFR_21_2026_12_22, so editions of a title sit side by side.  -a/-f store
the structure JSON in sources/{key}.zip.

-c writes the title's tree to sources/{key}.yaml, keeping only the branches
the entry's include.concepts names (each with everything under it and the
groups above it) and dropping those minus.concepts names.

Value keys are CURIEs whose local part is eCFR's short path, so each expands
(prefix CFR: https://www.ecfr.gov/current/title-) to its eCFR page:
CFR:21 (title), CFR:21/chapter-I, CFR:21/chapter-I/subchapter-B,
CFR:21/part-131, CFR:21/part-131/subpart-B, CFR:21/section-131.110.  Titles
hold the headings; meaning is left free for ontology terms (e.g. FoodOn).
Branches in include/minus are value keys, or a range of parts such as
CFR:21/part-170-189.  -a fills include.concepts from
DEFAULT_INCLUDE for the title (Title 21: the foods of Subchapter B; Title
9: the meat and poultry standards of Parts 319 and 381; Title 27: the wine,
distilled spirits and malt beverage standards of Parts 4, 5 and 7); with no
include the whole title is kept.  Like OWL's, these concept filters act at
-c, not at -b.

Sections take definitions and examples from the title's lookup table beside
this module, source_us_cfr_title<N>_lookup.tsv (config `lookup:` names
another), keyed by section number: description = simple_definition (a
plain-language definition), annotation cfr_definition = the section's own
defining words, examples = the kinds the section names, comments = where
those are named and any note.  The lookup covers whichever branches have been
written up (for Title 21, the 262 food sections); other sections carry their
heading only.  A lookup section in scope that eCFR no longer has (or
reserves) is kept with status obsolete.

Public API used by term_harvester.py:
    process_us_cfr_source(key, source, locales=None)
    fetch_us_cfr_source(key, source, config_file)
    match_us_cfr(url, config_file)
"""

import csv
import datetime
import html
import json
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

CONTENT_TYPE = "US_CFR"
_MODULE_DIR = os.path.dirname(os.path.abspath(__file__))
_ECFR = "https://www.ecfr.gov"
DEFAULT_DATE = "2026-12-22"
# The titles -a US_CFR adds, each as its own entry: Title 21 (FDA foods),
# Title 9 (USDA FSIS meat and poultry products) and Title 27 (TTB wine,
# distilled spirits and malt beverages).
DEFAULT_TITLES = ("21", "9", "27")
_STRUCTURE_RE = re.compile(
    r"^https?://(?:www\.)?ecfr\.gov/api/versioner/v1/structure/"
    r"(\d{4}-\d{2}-\d{2})/title-(\d+)\.json$", re.IGNORECASE)
_ZIP_MEMBER = "structure.json"

# Branches each title keeps by default (written into include.concepts by -a).
# Title 21: the foods Subchapter B defines, i.e. the "Requirements for
# Specific ..." subparts (standards of identity of parts 131-169, the
# nonstandardized foods of part 102) and 131.25, the one food standard among
# part 131's general provisions.  To add, for example, the food additives and
# GRAS substances, add "CFR:21/part-170-189" to include.concepts.
# Title 9: the meat and poultry products FSIS defines: Part 319 (Definitions
# and Standards of Identity or Composition), every subpart with sections but
# Subpart A (General), plus 319.5 Mechanically Separated (Species); and the
# product sections of Part 381 Subpart P (poultry standards), leaving out its
# general rules (381.155, .168, .172, .174).  Egg products have no standards
# of identity in Title 9 (FDA's are 21 CFR 160, in Title 21's default).
# Title 27: the sections that define kinds of drink: 4.21 (the wine classes
# and types), Part 5 Subpart I's class sections (neutral spirits to
# imitations, and specialty products), and 7.142-7.145 (malt beverage
# classes and types); the labeling rules beside them are left out.
DEFAULT_INCLUDE = {
    "21": [f"CFR:21/part-{p}/subpart-B" for p in (
        102, 131, 133, 135, 136, 137, 139, 145, 146, 150, 155, 156, 158, 160,
        161, 163, 164, 165, 166, 168, 169)] + ["CFR:21/section-131.25"],
    "9": [f"CFR:9/part-319/subpart-{s}" for s in "BCDEFGKLMNPQRU"]
         + ["CFR:9/section-319.5"]
         + [f"CFR:9/section-381.{n}" for n in (
             156, 157, 158, 159, 160, 161, 162, 163, 164, 165, 166, 167,
             170, 171, 173)],
    "27": ["CFR:27/section-4.21"]
          + [f"CFR:27/section-5.{n}" for n in (
              142, 143, 144, 145, 146, 147, 148, 150, 151, 152, 156)]
          + [f"CFR:27/section-7.{n}" for n in (142, 143, 144, 145)],
}

_LEVELS = ("title", "chapter", "subchapter", "part", "subpart", "section")
_RANGE_RE = re.compile(r"^CFR:(\d+)/part-(\d+)-(\d+)$")
PREFIX = {"CFR": _ECFR + "/current/title-"}


# ---------------------------------------------------------------------------
# Keys, files, download
# ---------------------------------------------------------------------------

def source_key(title, date):
    """US_CFR_21_2026_12_22 for Title 21 as of 2026-12-22."""
    return f"US_CFR_{title}_{date.replace('-', '_')}" if date else f"US_CFR_{title}"


def structure_url(title, date):
    return f"{_ECFR}/api/versioner/v1/structure/{date}/title-{title}.json"


def lookup_path(title, source=None):
    """The section lookup table for a title (config `lookup:` wins)."""
    if source and source.get("lookup"):
        return source["lookup"]
    return os.path.join(_MODULE_DIR, f"source_us_cfr_title{title}_lookup.tsv")


def read_lookup(path):
    """Return {section: row} from a lookup TSV, or {} when there is none."""
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8", newline="") as f:
        return {r["section"]: r for r in csv.DictReader(f, delimiter="\t")}


def _get_json(url):
    req = urllib.request.Request(url, headers=BROWSER_HEADERS)
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.loads(r.read().decode("utf-8"))


def _store(structure, zip_path):
    os.makedirs(os.path.dirname(zip_path) or ".", exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(_ZIP_MEMBER, json.dumps(structure, ensure_ascii=False))


def _download(url, zip_path):
    """Fetch a structure JSON into zip_path; True on success (else the old
    zip stays)."""
    print(f"  Fetching {url} ...")
    try:
        structure = _get_json(url)
    except Exception as e:
        print(f"  Error fetching {url}: {e}\n"
              f"  Save it in a browser and run -a with the saved file's path.",
              file=sys.stderr)
        return False
    if structure.get("type") != "title":
        print(f"  Error: {url} is not an eCFR title structure", file=sys.stderr)
        return False
    _store(structure, zip_path)
    return True


def _latest_received(node):
    """Newest received_on date (YYYY-MM-DD) in an eCFR structure, or ""."""
    best = (node.get("received_on") or "")[:10]
    for c in node.get("children") or []:
        best = max(best, _latest_received(c))
    return best


# ---------------------------------------------------------------------------
# Tree
# ---------------------------------------------------------------------------

def _plain(text):
    """Plain text: eCFR marks species names with <em>; drop tags."""
    return html.unescape(re.sub(r"<[^>]+>", "", text or "")).strip()


def _heading(node):
    """Heading without its final period ("Milk." -> "Milk")."""
    text = _plain(node.get("label_description"))
    if text.endswith(".\u201d"):
        return text[:-2] + "\u201d"
    return text.rstrip(".")


def _nodes(title_node):
    """Yield (key, node, level, parent_key, part) for the title's tree.
    Subject groups are passed through (their sections go to the subpart or
    part above); appendices are skipped."""
    t = str(title_node["identifier"])
    root = f"CFR:{t}"

    def walk(node, parent, part, chapter_key):
        for child in node.get("children") or []:
            kind = child.get("type")
            ident = str(child.get("identifier"))
            if kind == "chapter":
                key = f"{root}/chapter-{ident}"
                yield key, child, kind, parent, None
                yield from walk(child, key, None, key)
            elif kind == "subchapter":
                key = f"{chapter_key}/subchapter-{ident}"
                yield key, child, kind, parent, None
                yield from walk(child, key, None, chapter_key)
            elif kind == "part":
                key = f"{root}/part-{ident}"
                yield key, child, kind, parent, ident
                yield from walk(child, key, ident, chapter_key)
            elif kind == "subpart":
                key = f"{root}/part-{part}/subpart-{ident}"
                yield key, child, kind, parent, part
                yield from walk(child, key, part, chapter_key)
            elif kind == "section":
                yield f"{root}/section-{ident}", child, kind, parent, part
            elif kind == "subject_group":
                yield from walk(child, parent, part, chapter_key)
            # appendix and other kinds: not terms

    yield root, title_node, "title", None, None
    yield from walk(title_node, root, None, root)


def _expand(names, title, parts_present):
    """Turn include/minus names into a set of value keys (part ranges
    expanded)."""
    out = set()
    for n in names:
        m = _RANGE_RE.match(n.strip())
        if m and m.group(1) == title:
            lo, hi = int(m.group(2)), int(m.group(3))
            out |= {f"CFR:{title}/part-{p}" for p in parts_present
                    if p.isdigit() and lo <= int(p) <= hi}
        else:
            out.add(n.strip())
    return out


_CITATION_FORMS = (
    (re.compile(r"^(\d+) CFR Chapter (\w+) Subchapter (\w+)$"),
     "CFR:{0}/chapter-{1}/subchapter-{2}"),
    (re.compile(r"^(\d+) CFR Chapter (\w+)$"), "CFR:{0}/chapter-{1}"),
    (re.compile(r"^(\d+) CFR (\d+) Subpart (\w+)$"), "CFR:{0}/part-{1}/subpart-{2}"),
    (re.compile(r"^(\d+) CFR (\d+)-(\d+)$"), "CFR:{0}/part-{1}-{2}"),
    (re.compile(r"^(\d+) CFR (\d+\.\w+)$"), "CFR:{0}/section-{1}"),
    (re.compile(r"^(\d+) CFR (\d+)$"), "CFR:{0}/part-{1}"),
)


def key_for(name):
    """The value key a citation-style branch name stands for ("21 CFR 131
    Subpart B" -> "CFR:21/part-131/subpart-B"), or None."""
    for rx, form in _CITATION_FORMS:
        m = rx.match(name.strip())
        if m:
            return form.format(*m.groups())
    return None


def _cite(section, where):
    parts = [w.strip() for w in where.split(";") if w.strip()]
    joined = (", ".join(parts[:-1]) + " and " + parts[-1]
              if len(parts) > 1 else parts[0])
    return (f"CFR {section}{joined}" if joined.startswith("(")
            else f"CFR {section}, {joined}")


def _section_pv(title, section, heading, row, parent):
    pv = {"title": heading}
    if row and (row.get("simple_definition") or row.get("definition")):
        pv["description"] = row.get("simple_definition") or row["definition"]
    if parent:
        pv["is_a"] = parent
    comments = []
    if row and row.get("examples"):
        pv["examples"] = [{"value": e.strip()}
                          for e in row["examples"].split(";") if e.strip()]
        if (row.get("examples_where") or "").strip():
            comments.append(f"Examples are named in {title} "
                            f"{_cite(section, row['examples_where'])}.")
    if row and row.get("note"):
        comments.append(f"Covers more than one food: {row['note']}.")
    if comments:
        pv["comments"] = " ".join(comments)
    if row and row.get("definition") and row.get("simple_definition"):
        pv["annotations"] = {"cfr_definition": row["definition"]}
    return pv


def build_enum(structure, lookup, include=(), minus=()):
    """Return (permissible_values, report) for one title structure."""
    title = str(structure["identifier"])
    nodes = list(_nodes(structure))
    parent_of = {k: p for k, _, _, p, _ in nodes}
    parts_present = {n["identifier"] for _, n, lvl, _, _ in nodes if lvl == "part"}
    inc = _expand(include, title, parts_present)
    mns = _expand(minus, title, parts_present)
    known = set(parent_of)
    report = {"not_found": sorted((inc | mns) - known), "no_lookup": 0,
              "obsolete": [], "renamed": []}

    def under(key, targets):
        while key:
            if key in targets:
                return True
            key = parent_of.get(key)
        return False

    keep = set()
    for key, node, lvl, parent, _ in nodes:
        if node.get("reserved"):  # [Reserved] parts, subparts and sections
            continue
        if inc and not under(key, inc):
            continue
        if mns and under(key, mns):
            continue
        keep.add(key)
        p = parent
        while p and p not in keep:  # the groups above a kept value
            keep.add(p)
            p = parent_of.get(p)

    pvs = {}
    for key, node, lvl, parent, part in nodes:
        if key not in keep:
            continue
        ident = str(node.get("identifier"))
        if lvl == "title":
            pvs[key] = {"title": f"Title {title}: {_plain(node.get('label_description'))}"}
            continue
        if lvl == "section":
            section = ident
            row = lookup.get(section)
            heading = _heading(node)
            if row is None:
                report["no_lookup"] += 1
            elif row.get("label") and row["label"] != heading:
                report["renamed"].append(f"{section}: {row['label']} -> {heading}")
            pvs[key] = _section_pv(title, section, heading, row, parent)
            continue
        level_name = {"chapter": "Chapter", "subchapter": "Subchapter",
                      "part": "Part", "subpart": "Subpart"}[lvl]
        pvs[key] = {"title": f"{level_name} {ident}: {_heading(node)}",
                    "is_a": parent}

    # Lookup sections in scope that eCFR no longer has, or reserves.
    present = {str(n.get("identifier")) for k, n, lvl, _, _ in nodes
               if lvl == "section" and not n.get("reserved")}
    for section, row in lookup.items():
        key = f"CFR:{title}/section-{section}"
        part_key = f"CFR:{title}/part-{section.split('.')[0]}"
        if section in present:
            continue
        in_scope = (not inc or key in inc or part_key in inc
                    or any(i.startswith(part_key + "/") for i in inc))
        if not in_scope:
            continue
        report["obsolete"].append(f"{section} {row.get('label', '')}")
        pv = _section_pv(title, section, row.get("label") or section, row, None)
        pv["status"] = "obsolete"
        pvs[key] = pv
    return pvs, report


# ---------------------------------------------------------------------------
# Process (-c)
# ---------------------------------------------------------------------------

def _read_structure(zip_path):
    with zipfile.ZipFile(zip_path) as zf:
        return json.loads(zf.read(_ZIP_MEMBER).decode("utf-8"))


def process_us_cfr_source(key, source, locales=None):
    """Build sources/{key}.yaml from sources/{key}.zip and the lookup table."""
    zip_path = f"sources/{key}.zip"
    if not os.path.exists(zip_path):
        print(f"  Skipping {key}: {zip_path} not found — run -f {key} first",
              file=sys.stderr)
        return
    structure = _read_structure(zip_path)
    title = str(structure["identifier"])
    lpath = lookup_path(title, source)
    lookup = read_lookup(lpath)
    include = keys_from_minus((source.get("include") or {}).get("concepts"))
    minus = keys_from_minus((source.get("minus") or {}).get("concepts"))
    pvs, report = build_enum(structure, lookup, include, minus)
    if report["not_found"]:
        print(f"  {key}: include/minus keys that match nothing in Title {title}:",
              file=sys.stderr)
        for name in report["not_found"]:
            hint = key_for(name)
            print(f"    {name}" + (f"  (the key is {hint})" if hint else ""),
                  file=sys.stderr)
    if include and not any(k in pvs for k in _expand(
            include, title, {n["identifier"] for _, n, lvl, _, _ in _nodes(structure)
                             if lvl == "part"})):
        print(f"  Error: {key}: no include.concepts key matched, so "
              f"sources/{key}.yaml was not written.  Keys look like "
              f"CFR:{title}/part-131/subpart-B (see the README).", file=sys.stderr)
        return
    version = str(source.get("version") or "")
    heading = _plain(structure.get("label_description"))
    schema = make_config_schema(
        id=source.get("reachable_from", {}).get("source_ontology")
            or f"{_ECFR}/current/title-{title}",
        name=key,
        title=source.get("title") or f"US CFR Title {title}: {heading}",
        description=source.get("description") or (
            f"US Code of Federal Regulations Title {title} ({heading}) as "
            f"eCFR gives it for {version or 'the stored date'}: chapters, "
            "subchapters, parts, subparts and sections by is_a."),
        version=version,
        license="Public domain: a work of the US federal government",
        prefixes=dict(PREFIX),
        enums={key: {
            "title": f"US CFR Title {title}",
            "description": (f"Sections of US Code of Federal Regulations "
                            f"Title {title} ({heading}), under their subpart, "
                            "part, subchapter and chapter."),
            "permissible_values": pvs}},
    )
    with open(f"sources/{key}.yaml", "w", encoding="utf-8") as f:
        yaml.dump(schema, f, Dumper=IndentedDumper, default_flow_style=False,
                  sort_keys=False, allow_unicode=True)
    sections = sum(1 for k in pvs if "/section-" in k)
    log_extraction(key, doc_detail=f"eCFR Title {title} {version}", count=len(pvs))
    described = sum(1 for k, pv in pvs.items()
                    if "/section-" in k and pv.get("description"))
    print(f"  {sections} sections, {described} with a definition from "
          f"{os.path.basename(lpath) if lookup else 'no lookup table'}")
    for label, items in (
            ("Headings that differ from the lookup table", report["renamed"]),
            ("Lookup sections eCFR no longer has (status obsolete)",
             report["obsolete"])):
        if items:
            print(f"  {label}: {len(items)}", file=sys.stderr)
            for s in items[:20]:
                print(f"    {s}", file=sys.stderr)


# ---------------------------------------------------------------------------
# Fetch (-f)
# ---------------------------------------------------------------------------

def fetch_us_cfr_source(key, source, config_file=MENU_CONFIG):
    """Re-download the entry's structure URL (keeping the old zip on
    failure); the date is the one in the URL, so the edition stays the same."""
    url = (source.get("reachable_from") or {}).get("source_ontology") or ""
    if _STRUCTURE_RE.match(url) and _download(url, f"sources/{key}.zip"):
        update_source_config(
            key, {"download_date": datetime.date.today().isoformat()}, config_file)
    elif not _STRUCTURE_RE.match(url):
        print(f"  {key}: no eCFR structure URL to fetch; keeping "
              f"sources/{key}.zip", file=sys.stderr)
    process_us_cfr_source(key, source)


# ---------------------------------------------------------------------------
# Match / initial add (-a)
# ---------------------------------------------------------------------------

def _saved_structure(path):
    """Return the title structure in a saved JSON file, else None."""
    if not (path.lower().endswith(".json") and os.path.isfile(path)):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    if isinstance(data, dict) and data.get("type") == "title":
        return data
    return None


_BUNDLE_SHORTHANDS = {CONTENT_TYPE, "US_CFR_FOOD"}

def match_us_cfr(url, config_file=MENU_CONFIG):
    """Return True if url is US_CFR / US_CFR_FOOD, an eCFR structure URL or a
    saved eCFR title structure, and was handled."""
    url = url.strip()
    if url.upper() in _BUNDLE_SHORTHANDS:
        for title in DEFAULT_TITLES:
            match_us_cfr(structure_url(title, DEFAULT_DATE), config_file)
        return True
    saved = _saved_structure(url)
    m = _STRUCTURE_RE.match(url)
    if saved is None and not m:
        return False

    if m:
        date, title = m.group(1), m.group(2)
    else:
        title = str(saved["identifier"])
        d = re.search(r"(\d{4}-\d{2}-\d{2})", os.path.basename(url))
        # A date in the file name, else the newest date eCFR received a
        # change anywhere in the title.
        date = d.group(1) if d else _latest_received(saved)
    key = source_key(title, date)

    try:
        with open(config_file) as f:
            config = yaml.safe_load(f) or {}
    except FileNotFoundError:
        config = {}
    if key in (config.get("sources") or {}) and saved is None:
        print(f"  Skipping {url}: source key '{key}' already exists in"
              f" {config_file}", file=sys.stderr)
        return True

    zip_path = f"sources/{key}.zip"
    if saved is not None:
        _store(saved, zip_path)
        print(f"  Stored the Title {title} structure from {url}")
    elif not _download(url, zip_path):
        return True

    if key in (config.get("sources") or {}):
        entry = config["sources"][key]
    else:
        heading = _plain((saved or _read_structure(zip_path)).get("label_description"))
        entry = make_source_entry(
            key, structure_url(title, date) if date else url, CONTENT_TYPE, "zip",
            title=f"US CFR Title {title}: {heading} ({date})",
            version=date,
            description=(f"US Code of Federal Regulations Title {title} "
                         f"({heading}) from the eCFR structure of {date}."))
        if DEFAULT_INCLUDE.get(title):
            entry["include"] = {"concepts": list(DEFAULT_INCLUDE[title])}
        config.setdefault("sources", {})[key] = entry
        write_config(config, config_file)
        print(f"  Added source '{key}' to {config_file}"
              + (f" (include: {len(DEFAULT_INCLUDE[title])} default branches)"
                 if DEFAULT_INCLUDE.get(title) else " (whole title)"))
    process_us_cfr_source(key, entry)
    return True
