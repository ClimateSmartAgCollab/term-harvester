"""EFSA FoodEx2 food classification source for term_harvester.py.

FoodEx2 (revision 2) is EFSA's food classification and description system.
EFSA keeps it as the MTX catalogue ("FoodEx2 Matrix") of its Data Collection
Framework: every term has a 5-character code (A01DJ "Apples"), sits in one or
more hierarchies, and carries attributes (scientific names, implicit facets,
term type, LanguaL and other codes).  EFSA publishes the current catalogue
each quarter as MTX.ecf (a zip holding MTX.xml) in its GitHub repository
https://github.com/openefsa/efsa-catalogues (folder ecf_catalogues/), with
release notes per version in release_notes/MTX/.

The catalogue's hierarchies:
  - the master hierarchy MTX, which holds every term (All Lists > Food, Feed,
    Natural sources, Non-food matrices, Groups for hierarchies, Facets);
  - base hierarchies, each a view of the food list for one domain: report
    (Reporting), expo (Exposure), pest, biomo (Zoonoses), feed, vetdrug,
    botanic, PRIMo, feedAddExpo;
  - one hierarchy per facet, the values a FoodEx2 code may add to a base term
    (A01DJ#F28.A07GX, apples + Process: baking): F01 Source (source), F02
    Part-nature (part), F03 Physical-state (state), F04 Ingredient (ingred),
    ... F28 Process (process), ... F34 Host-sampled (hostsampled).  The
    catalogue's attribute list names each facet's hierarchy
    (attributeCatalogueCode MTX.<hierarchy>).

-a takes the word EFSA_FOODEX2 (or FOODEX2), EFSA's MTX.ecf URL (raw or
GitHub page), EFSA's data standardisation page, or a saved MTX.ecf, zip or
MTX.xml.  -f downloads MTX.ecf again into sources/{key}.zip.

-c writes one source (key EFSA_FOODEX2_FOOD) with several enums:

  EFSA_FOODEX2_FOOD        the food list in the exposure hierarchy (expo;
                           config `hierarchy:` names another base hierarchy)
  EFSA_FOODEX2_F01_Source  one enum per facet, its values in the facet's
  EFSA_FOODEX2_F28_Process own hierarchy
  ...

Config `enums:` (written by -a with every enum) lists the enums to build, by
enum name or facet code (F28); remove the ones a project does not need.

Each value is keyed foodex2:<term code> (foodex2:A01DJ) and `is_a` its parent
in the enum's hierarchy (top terms have none).  FoodEx2's master hierarchy
places some terms under another parent (Northern bluefin tuna: Tuna in the
exposure hierarchy, Tuna, bluefin (generic) in the master); where that parent
is a value of the same enum, it is added as a `mixin`.  A term with several
parents is thus one value, as in the master hierarchy.

Each value: title = EFSA's extended name; aliases = its short name (when it
differs) and its common names (attribute A02, in various languages);
description = the scope note's text, see_also = the links after it (Google
searches left out); status obsolete for EFSA's DEPRECATED terms (kept, as in
the catalogue); exact_mappings asfis:<3-alpha code> where EFSA gives FAO's
3-alpha code (organisms in F01 Source, which EFSA took from ASFIS);
annotations: term_type (n natural source, r raw primary commodity, d
derivative, s simple composite, c aggregated composite, g broad or mixed
group, f facet), detail_level, reportable (only when false in this
hierarchy), implicit_facets (FoodEx2's allFacets string, F02.A0EJV$F01.A057V),
scientific_name, efsa_status (PRELIMINARY), and the catalogue's other codes
(langual_code, eppo_code, gems_code, matrix_code, foodex_old_code, isscaap,
taxonomic_code, ...).

include.concepts / minus.concepts name branches by value key (foodex2:A01BS
for fruit and fruit products); each keeps or drops everything under it by
is_a or mixins (and include keeps the groups above), in every enum built.
Like ASFIS's, these are applied at -c, not at -b.  An enum left empty by
include.concepts is not written.

PREFIX: foodex2: expands to FOODEX2_PREFIX below, a placeholder until EFSA's
term URL is settled; config `prefixes: {foodex2: ...}` overrides it.

Public API used by term_harvester.py:
    process_efsa_foodex2_source(key, source, config_file=MENU_CONFIG)
    fetch_efsa_foodex2_source(key, source, config_file)
    match_efsa_foodex2(url, config_file)
"""

import collections
import datetime
import os
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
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
    normalize_text,
    update_source_config,
    write_config,
)

CONTENT_TYPE = "EFSA_FOODEX2"
DEFAULT_KEY = "EFSA_FOODEX2_FOOD"
DEFAULT_HIERARCHY = "expo"
REPO_PAGE = "https://github.com/openefsa/efsa-catalogues"
DEFAULT_URL = ("https://raw.githubusercontent.com/openefsa/efsa-catalogues/"
               "master/ecf_catalogues/MTX.ecf")
INFO_PAGE = "https://www.efsa.europa.eu/en/data/data-standardisation"
# PLACEHOLDER: the foodex2: prefix URL is still to be chosen (Damion will
# supply it).  ".invalid" is a reserved top-level domain, so nothing resolves
# until this is replaced (or a project's config sets prefixes: foodex2:).
FOODEX2_PREFIX = "https://foodex2.placeholder.invalid/"
PREFIXES = {
    "foodex2": FOODEX2_PREFIX,
    "asfis": "https://www.fao.org/fishery/species/",
}

_URL_RE = re.compile(
    r"^https?://(?:raw\.githubusercontent\.com/openefsa/efsa-catalogues/[^/]+/"
    r"|github\.com/openefsa/efsa-catalogues/(?:raw|blob)/[^/]+/)"
    r"ecf_catalogues/MTX\.ecf(?:\?raw=true)?$", re.IGNORECASE)
_PAGE_RE = re.compile(r"^https?://(?:www\.)?efsa\.europa\.eu/[a-z]{2,4}/data/data-standardisation/?$",
                      re.IGNORECASE)
_WORDS = {"EFSA_FOODEX2", "FOODEX2", "EFSA_FOODEX2_FOOD"}

# Enum names of the facets: EFSA_FOODEX2_<facet code>_<EFSA's facet name>.
ENUM_PREFIX = "EFSA_FOODEX2_"

TERM_TYPES = {
    "n": "natural source",
    "r": "raw primary commodity (RPC)",
    "d": "RPC derivative or ingredient",
    "s": "composite food, simple",
    "c": "composite food, aggregated",
    "g": "broad or mixed group",
    "f": "facet",
}

# Catalogue attributes kept as annotations (attribute code -> annotation name).
# allFacets, termType, detailLevel, A01 and alpha3Code are handled apart;
# A02 (common names) goes to aliases; implicitFacets is the subset of
# allFacets that the term itself adds.
CODE_ANNOTATIONS = {
    "LangualCode": "langual_code",
    "EPPOCode": "eppo_code",
    "GEMSCode": "gems_code",
    "matrixCode": "matrix_code",
    "foodexOldCode": "foodex_old_code",
    "ISSCAAP": "isscaap",
    "taxonomicCode": "taxonomic_code",
    "EuringsCode": "eurings_code",
    "EUFeedReg": "eu_feed_reg",
    "IFNCode": "ifn_code",
    "ADDFOODCode": "addfood_code",
    "VectorNetCode": "vectornet_code",
    "prodTreat": "prod_treat",
    "prodMeth": "prod_meth",
    "prodPack": "prod_pack",
}

# Scope-note links that are searches, not references.
_SKIP_LINK_RE = re.compile(r"^https?://(?:www\.)?google\.[a-z.]+/search", re.IGNORECASE)
# Characters kept as they are when a link is made a valid URI (a space in
# "tName=Oncorhynchus mykiss" becomes %20).
_URL_SAFE = ":/?#[]@!$&'()*+,;=%~"


# ---------------------------------------------------------------------------
# Reading MTX.xml (inside MTX.ecf)
# ---------------------------------------------------------------------------

class Catalogue:
    """The parts of an EFSA catalogue export that this module uses."""

    def __init__(self):
        self.desc = {}          # catalogueDesc fields
        self.version = {}       # catalogueVersion fields
        self.hierarchies = {}   # code -> hierarchyDesc fields
        self.attributes = {}    # code -> attributeDesc fields
        self.terms = {}         # code -> term dict (see _term)

    def facets(self):
        """[(facet code, hierarchy code, facet name)] in facet-code order:
        the attributes whose values come from a hierarchy of this catalogue."""
        own = self.desc.get("code") or "MTX"
        out = []
        for code, a in self.attributes.items():
            cat = a.get("attributeCatalogueCode") or ""
            if not cat.startswith(own + "."):
                continue
            hier = cat.split(".", 1)[1]
            if hier in self.hierarchies and re.fullmatch(r"F\d+", code):
                out.append((code, hier, a.get("label") or a.get("name") or hier))
        return sorted(out)


def _fields(element):
    return {c.tag: (c.text or "").strip() for c in element} if element is not None else {}


def _term(element):
    desc = _fields(element.find("termDesc"))
    ver = _fields(element.find("termVersion"))
    assign = {}
    for a in element.findall("hierarchyAssignments/hierarchyAssignment"):
        h = a.findtext("hierarchyCode")
        if h:
            assign[h] = {"parent": (a.findtext("parentCode") or "").strip(),
                         "order": int(a.findtext("order") or 0),
                         "reportable": (a.findtext("reportable") or "").strip() != "false"}
    attrs = {}
    for a in element.findall("implicitAttributes/implicitAttribute"):
        code = a.findtext("attributeCode")
        vals = [(v.text or "").strip() for v in a.findall("attributeValues/attributeValue")]
        vals = [v for v in vals if v]
        if code and vals:
            attrs.setdefault(code, []).extend(vals)
    return {"code": desc.get("termCode", ""),
            "name": desc.get("termExtendedName", ""),
            "short": desc.get("termShortName", ""),
            "note": desc.get("termScopeNote", ""),
            "status": ver.get("status", ""),
            "valid_to": ver.get("validTo", ""),
            "version": ver.get("version", ""),
            "hier": assign,
            "attrs": attrs}


def _open_xml(path):
    """A file object on MTX.xml: path is the .xml itself or a zip / .ecf
    holding one .xml."""
    if zipfile.is_zipfile(path):
        z = zipfile.ZipFile(path)
        names = [n for n in z.namelist() if n.lower().endswith(".xml")]
        if not names:
            raise ValueError(f"{path} holds no .xml file")
        return z.open(names[0])
    return open(path, "rb")


def read_catalogue(path):
    """Catalogue from an EFSA catalogue export (MTX.ecf, a zip, or MTX.xml)."""
    cat = Catalogue()
    with _open_xml(path) as f:
        stack = []
        for event, el in ET.iterparse(f, events=("start", "end")):
            if event == "start":
                stack.append(el.tag)
                continue
            parent = stack[-2] if len(stack) > 1 else ""
            tag = el.tag
            if tag == "catalogueDesc":
                cat.desc = _fields(el)
            elif tag == "catalogueVersion":
                cat.version = _fields(el)
            elif tag == "hierarchy" and parent == "catalogueHierarchies":
                d = _fields(el.find("hierarchyDesc"))
                if d.get("code"):
                    cat.hierarchies[d["code"]] = d
                el.clear()
            elif tag == "attribute" and parent == "catalogueAttributes":
                d = _fields(el.find("attributeDesc"))
                if d.get("code"):
                    cat.attributes[d["code"]] = d
                el.clear()
            elif tag == "term" and parent == "catalogueTerms":
                t = _term(el)
                if t["code"]:
                    cat.terms[t["code"]] = t
                el.clear()
            stack.pop()
    return cat


def _is_mtx(path):
    """True if path is an EFSA catalogue export of the MTX (FoodEx2) catalogue."""
    try:
        with _open_xml(path) as f:
            head = f.read(4096).decode("utf-8", "replace")
    except (OSError, ValueError, zipfile.BadZipFile):
        return False
    return bool(re.search(r"<catalogueDesc>\s*<code>MTX</code>", head))


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

def name_key(text):
    """EFSA's facet name as part of an enum name: Part-nature -> Part_nature."""
    text = re.sub(r"^\[F\d+\]\s*", "", text or "")
    return re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_")


def item_key(code):
    return f"foodex2:{code}"


def code_of(key):
    return key.split(":", 1)[1] if ":" in key else key


def split_note(note):
    """(text, links) from a scope note: EFSA appends reference links to the
    text, each after a pound sign (text£https://...£https://...)."""
    parts = (note or "").split("£")
    links = [p.strip() for p in parts[1:] if re.match(r"^https?://", p.strip())]
    return parts[0].strip(), links


def is_obsolete(t, today=None):
    if t["status"].upper() == "DEPRECATED":
        return True
    if t["valid_to"]:
        today = today or datetime.date.today().isoformat()
        return t["valid_to"][:10] < today
    return False


def _ordered(cat, hier):
    """Codes of the terms in hierarchy hier, parents before children and
    siblings in alphabetical title order (depth first)."""
    members = {c for c, t in cat.terms.items() if hier in t["hier"]}
    kids = collections.defaultdict(list)
    for c in members:
        p = cat.terms[c]["hier"][hier]["parent"]
        kids[p if p in members else None].append(c)
    for v in kids.values():
        v.sort(key=lambda c: normalize_text(cat.terms[c]["name"]).casefold())
    out, stack = [], list(reversed(kids[None]))
    while stack:
        c = stack.pop()
        out.append(c)
        stack.extend(reversed(kids.get(c, [])))
    return out, members


def _ancestors(cat, hier, code, members):
    seen = set()
    while code in members and code not in seen:
        seen.add(code)
        code = cat.terms[code]["hier"][hier]["parent"]
    return seen


def make_pv(t, hier, members, cat):
    """The permissible value of term t in hierarchy hier."""
    pv = {}
    if t["name"]:
        pv["title"] = normalize_text(t["name"])
    aliases = []
    if t["short"] and t["short"] != t["name"]:
        aliases.append(normalize_text(t["short"]))
    for a in t["attrs"].get("A02", []):
        a = normalize_text(a)
        if a and a not in aliases and a != pv.get("title"):
            aliases.append(a)
    if aliases:
        pv["aliases"] = aliases
    text, links = split_note(t["note"])
    if text:
        pv["description"] = normalize_text(text)
    parent = t["hier"][hier]["parent"]
    if parent in members:
        pv["is_a"] = item_key(parent)
    # Master-hierarchy parent as a mixin, where it is another value of this
    # enum and not one of the term's own descendants.
    master = (t["hier"].get("MTX") or {}).get("parent")
    if (master and master != parent and master in members
            and t["code"] not in _ancestors(cat, hier, master, members)):
        pv["mixins"] = [item_key(master)]
    if is_obsolete(t):
        pv["status"] = "obsolete"
    a3 = t["attrs"].get("alpha3Code")
    if a3:
        pv["exact_mappings"] = [f"asfis:{a}" for a in a3]
    see = [urllib.parse.quote(u, safe=_URL_SAFE) for u in links
           if not _SKIP_LINK_RE.match(u)]
    if see:
        pv["see_also"] = see
    ann = {}
    tt = (t["attrs"].get("termType") or [""])[0]
    if tt:
        ann["term_type"] = tt
    dl = (t["attrs"].get("detailLevel") or [""])[0]
    if dl:
        ann["detail_level"] = dl
    if not t["hier"][hier]["reportable"]:
        ann["reportable"] = False
    allf = (t["attrs"].get("allFacets") or [""])[0]
    if "#" in allf:
        ann["implicit_facets"] = allf.split("#", 1)[1]
    sci = t["attrs"].get("A01")
    if sci:
        ann["scientific_name"] = "; ".join(normalize_text(s) for s in sci)
    if t["status"] and t["status"].upper() not in ("APPROVED", "DEPRECATED"):
        ann["efsa_status"] = t["status"]
    for code, name in CODE_ANNOTATIONS.items():
        vals = t["attrs"].get(code)
        if vals:
            ann[name] = "; ".join(vals)
    if ann:
        pv["annotations"] = ann
    return pv


def build_hierarchy_enum(cat, hier):
    """Permissible values of hierarchy hier, keyed foodex2:<code>."""
    order, members = _ordered(cat, hier)
    return {item_key(c): make_pv(cat.terms[c], hier, members, cat) for c in order}


def enum_specs(cat, hierarchy=DEFAULT_HIERARCHY, key=DEFAULT_KEY):
    """[(enum name, hierarchy code, facet code or '', title)]: the food list
    enum first, then one per facet."""
    h = cat.hierarchies.get(hierarchy) or {}
    specs = [(key, hierarchy, "", h.get("label") or hierarchy)]
    for fcode, hier, label in cat.facets():
        specs.append((f"{ENUM_PREFIX}{fcode}_{name_key(label)}", hier, fcode, label))
    return specs


def _wanted(specs, enums):
    """The specs that config enums: names (by enum name or facet code); all
    when enums: is empty."""
    if not enums:
        return specs, []
    want = {str(e) for e in enums}
    out = [s for s in specs if s[0] in want or (s[2] and s[2] in want)]
    known = {s[0] for s in specs} | {s[2] for s in specs if s[2]}
    return out, sorted(want - known)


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
    for k in list(keep):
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


def _enum_description(hier, fcode, label, cat):
    h = cat.hierarchies.get(hier) or {}
    types = "; ".join(f"{k} {v}" for k, v in TERM_TYPES.items())
    if fcode:
        a = cat.attributes.get(fcode) or {}
        note = normalize_text(a.get("scopeNote") or "")
        return (f"FoodEx2 facet {fcode} {name_key(label).replace('_', '-')}: the values a "
                f"FoodEx2 code may add as {fcode}.<code>, under their parents in "
                f"EFSA's {hier} hierarchy by is_a. {note}").strip()
    return (f"FoodEx2 food list in EFSA's {h.get('label') or hier} ({hier}), keyed "
            "foodex2:<term code>, under its parents by is_a; a different parent in "
            "FoodEx2's master hierarchy, when in this enum, as mixin. Annotation "
            f"term_type: {types}.")


def process_efsa_foodex2_source(key, source, config_file=MENU_CONFIG, locales=None):
    """Write sources/{key}.yaml from sources/{key}.zip (MTX.ecf)."""
    zip_path = f"sources/{key}.zip"
    if not os.path.exists(zip_path):
        print(f"  Skipping {key}: {zip_path} not found - run -f {key} first",
              file=sys.stderr)
        return
    cat = read_catalogue(zip_path)
    if not cat.terms:
        print(f"  Error: {zip_path} holds no catalogue terms", file=sys.stderr)
        return
    hierarchy = source.get("hierarchy") or DEFAULT_HIERARCHY
    if hierarchy not in cat.hierarchies:
        print(f"  Error: {key}: hierarchy '{hierarchy}' is not in the catalogue "
              f"(base hierarchies: "
              + ", ".join(c for c, h in cat.hierarchies.items()
                          if h.get("hierarchyApplicability") == "base") + ")",
              file=sys.stderr)
        return
    specs, unknown_enums = _wanted(enum_specs(cat, hierarchy, key), source.get("enums"))
    if unknown_enums:
        print(f"  {key}: enums: entries that name no FoodEx2 enum: "
              + ", ".join(unknown_enums), file=sys.stderr)
    include = keys_from_minus((source.get("include") or {}).get("concepts"))
    minus = keys_from_minus((source.get("minus") or {}).get("concepts"))
    enums, unknown_all, counts = {}, None, {}
    for name, hier, fcode, label in specs:
        pvs = build_hierarchy_enum(cat, hier)
        if include or minus:
            pvs, unknown = filter_branches(pvs, include, minus)
            unknown_all = set(unknown) if unknown_all is None else unknown_all & set(unknown)
            if not pvs:
                continue
        title = (f"FoodEx2 facet {fcode} {name_key(label).replace('_', '-')}" if fcode
                 else f"FoodEx2 food list, {(cat.hierarchies[hier].get('label') or hier)}")
        enums[name] = {"title": title,
                       "description": _enum_description(hier, fcode, label, cat),
                       "permissible_values": pvs}
        counts[name] = len(pvs)
    if unknown_all:
        print(f"  {key}: include/minus concepts that match no FoodEx2 value: "
              + ", ".join(sorted(unknown_all)), file=sys.stderr)
    if not enums:
        print(f"  Error: {key}: no enum left to write, so sources/{key}.yaml was "
              "not written", file=sys.stderr)
        return
    version = str(source.get("version") or cat.version.get("version") or "")
    prefixes = dict(PREFIXES)
    prefixes.update({k: v for k, v in (source.get("prefixes") or {}).items()
                     if k in ("foodex2", "asfis")})
    schema = make_config_schema(
        id=(source.get("reachable_from") or {}).get("source_ontology") or DEFAULT_URL,
        name=key,
        title=source.get("title") or _title(version),
        description=source.get("description") or _DESCRIPTION,
        version=version,
        license="",
        prefixes=prefixes,
        enums=enums,
    )
    with open(f"sources/{key}.yaml", "w", encoding="utf-8") as f:
        yaml.dump(schema, f, Dumper=IndentedDumper, default_flow_style=False,
                  sort_keys=False, allow_unicode=True)
    total = sum(counts.values())
    log_extraction(key, doc_detail=f"MTX {version}", count=total)
    food = counts.get(key)
    print(f"  {len(enums)} enums"
          + (f"; {key}: {food} values" if food is not None else "")
          + f"; {len(enums) - (food is not None)} facet enums, "
          f"{total - (food or 0)} values")


def _title(version):
    return f"EFSA FoodEx2 food classification (MTX catalogue {version})".replace(" ()", "")


_DESCRIPTION = (
    "EFSA's FoodEx2 (revision 2) food classification and description system, "
    "the MTX catalogue of EFSA's Data Collection Framework: food list terms in "
    "the exposure hierarchy, and the facets (source, part-nature, physical "
    "state, process, ...) whose values describe a food further.")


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
    os.makedirs(os.path.dirname(zip_path) or ".", exist_ok=True)
    tmp = zip_path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    if not _is_mtx(tmp):
        os.remove(tmp)
        print(f"  Error: {url} is not EFSA's MTX (FoodEx2) catalogue", file=sys.stderr)
        return False
    os.replace(tmp, zip_path)
    return True


def _store_local(path, zip_path):
    """Copy a saved MTX.ecf / zip, or zip a saved MTX.xml, into zip_path."""
    os.makedirs(os.path.dirname(zip_path) or ".", exist_ok=True)
    if zipfile.is_zipfile(path):
        with open(path, "rb") as src, open(zip_path, "wb") as dst:
            dst.write(src.read())
    else:
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(path, "MTX.xml")


def fetch_efsa_foodex2_source(key, source, config_file=MENU_CONFIG):
    url = (source.get("reachable_from") or {}).get("source_ontology") or DEFAULT_URL
    zip_path = f"sources/{key}.zip"
    if re.match(r"^https?://", url):
        ok = _download(resolve(url), zip_path)
    elif os.path.exists(url):
        _store_local(url, zip_path)
        ok = True
    else:
        print(f"  {key}: {url} not found; keeping {zip_path}", file=sys.stderr)
        ok = False
    if ok:
        cat = read_catalogue(zip_path)
        version = cat.version.get("version") or source.get("version")
        update_source_config(key, {"download_date": datetime.date.today().isoformat(),
                                   "version": version}, config_file)
        source = dict(source, version=version)
    process_efsa_foodex2_source(key, source, config_file)


def resolve(url):
    """The MTX.ecf download URL for an -a argument: the words EFSA_FOODEX2 /
    FOODEX2, EFSA's data standardisation page, or a GitHub page URL of
    MTX.ecf; other URLs are returned unchanged."""
    url = url.strip()
    if url.upper() in _WORDS or _PAGE_RE.match(url):
        return DEFAULT_URL
    m = re.match(r"^https?://github\.com/openefsa/efsa-catalogues/(?:raw|blob)/([^/]+)/"
                 r"(ecf_catalogues/MTX\.ecf)", url, re.IGNORECASE)
    if m:
        return (f"https://raw.githubusercontent.com/openefsa/efsa-catalogues/"
                f"{m.group(1)}/{m.group(2)}")
    return url


def match_efsa_foodex2(url, config_file=MENU_CONFIG):
    """Return True if url is EFSA FoodEx2 (a shorthand word, EFSA's page or
    MTX.ecf URL, or a saved MTX catalogue file) and was handled."""
    url = url.strip()
    local = os.path.isfile(url) and _is_mtx(url)
    if not local:
        if not (url.upper() in _WORDS or _PAGE_RE.match(url) or _URL_RE.match(url)):
            return False
        url = resolve(url)
    key = DEFAULT_KEY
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
        print(f"  Stored EFSA FoodEx2 catalogue from {url}")
    elif not _download(url, zip_path):
        return True
    cat = read_catalogue(zip_path)
    version = cat.version.get("version")
    if key in (config.get("sources") or {}):
        entry = config["sources"][key]
    else:
        entry = make_source_entry(key, DEFAULT_URL if local else url, CONTENT_TYPE, "zip",
                                  title=_title(version or ""), version=version or None,
                                  description=_DESCRIPTION)
        entry["see_also"] = INFO_PAGE
        entry["hierarchy"] = DEFAULT_HIERARCHY
        entry["enums"] = [s[0] for s in enum_specs(cat, DEFAULT_HIERARCHY, key)]
        entry["prefixes"] = dict(PREFIXES)
        config.setdefault("sources", {})[key] = entry
        write_config(config, config_file)
        print(f"  Added source '{key}' to {config_file}")
    process_efsa_foodex2_source(key, entry, config_file)
    return True


# ---------------------------------------------------------------------------
# Command line: a summary of a catalogue file
# ---------------------------------------------------------------------------

def _main(argv):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("catalogue", help="MTX.ecf, a zip holding MTX.xml, or MTX.xml")
    ap.add_argument("--hierarchy", default=DEFAULT_HIERARCHY)
    a = ap.parse_args(argv)
    cat = read_catalogue(a.catalogue)
    print(f"MTX {cat.version.get('version')} valid from {cat.version.get('validFrom')}: "
          f"{len(cat.terms)} terms, {len(cat.hierarchies)} hierarchies")
    for name, hier, fcode, label in enum_specs(cat, a.hierarchy):
        pvs = build_hierarchy_enum(cat, hier)
        mix = sum(1 for pv in pvs.values() if pv.get("mixins"))
        obs = sum(1 for pv in pvs.values() if pv.get("status") == "obsolete")
        print(f"  {name:45} {hier:12} {len(pvs):6} values, {mix} with mixins, {obs} obsolete")


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    _main(sys.argv[1:])
