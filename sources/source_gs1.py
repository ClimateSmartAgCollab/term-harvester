"""GS1 food, beverage and tobacco vocabularies for term_harvester.py.

GS1, the barcode standards body, publishes two vocabularies that describe
food products:

  - the Global Product Classification (GPC): segment > family > class >
    brick, each with an 8-digit code.  A brick is GS1's product category
    (10000025 "Milk (Perishable)"); a product's GPC code is its brick code.
    Each brick lists attribute types (20002673 "Refrigeration State") and
    their attribute values (30002518 "CHILLED").  GS1 publishes GPC twice a
    year in its GPC browser (https://gpc-browser.gs1.org/), as JSON, XML or
    XLSX, one file per language.  Food and beverages are segment 50000000
    "Food/Beverage"; tobacco and cannabis moved to their own segment
    12000000 "Tobacco/Cannabis" (the older "Food/Beverage/Tobacco" name lives
    on in the Web Vocabulary's FoodBeverageTobaccoProduct class).

  - the GS1 Web Vocabulary (https://ref.gs1.org/voc/), an extension of
    schema.org: classes (gs1:FoodBeverageTobaccoProduct and its subclasses),
    properties (gs1:proteinPerNutrientBasis, gs1:dailyValueIntakePercent,
    ...) and code lists (gs1:AllergenTypeCode, gs1:PreservationTechniqueCode,
    ...), whose values are IRIs such as gs1:SharpnessOfCheeseCode-EXTRA_SHARP.
    GS1 keeps every release in its GitHub repository gs1/WebVoc
    (v1.16/gs1Voc.jsonld).

-a takes the word GS1 (or GS1_FBT), the Web Vocabulary JSON-LD URL (GitHub or
ref.gs1.org), or a saved file: a Web Vocabulary .jsonld, or a GPC download
(.json, .xml, or a zip holding one).  A saved GPC file added after the GS1
entry exists goes into the same entry.  Both files are kept in
sources/{key}.zip (gs1Voc.jsonld, gpc.json or gpc.xml).  -f downloads the Web
Vocabulary again and tries GS1's GPC download API (the one the GPC browser
uses; it may refuse scripts, in which case download the JSON in the GPC
browser and run -a with its path).

-c writes one source, key GS1, holding:

  GS1_FBT             GPC segments `segments:` (default 50000000 and
                      12000000) down to bricks, keyed gpc:<code>, by is_a
  GS1_FBT_Attribute   the attribute types those bricks use, with their values
                      under them (is_a the first type, mixins the others;
                      values that many types share, such as UNIDENTIFIED, YES,
                      NO, stay at the top)
  GS1_Nutrient        the Web Vocabulary's nutrients: each a property
                      (gs1:proteinPerNutrientBasis) whose value is a
                      gs1:NutritionMeasurementType
  GS1_FBT_Relation    every food property (relation) below, under the class
                      it applies to
  GS1_<CodeList>      one enum per code list those properties take
                      (GS1_AllergenTypeCode, GS1_PreparationTypeCode, ...)

and its own LinkML slots and classes (like ETB's, copied as given by -b):
one slot per food property (gs1_ + the property name in snake_case,
slot_uri gs1:<property>), its range the property's datatype (float, string,
date, ...), its code-list enum, GS1_FBT for gs1:gpcCategoryCode, or the
class it takes (GS1NutritionMeasurementType, GS1QuantitativeValue, ...); and
one class per Web Vocabulary class involved (GS1FoodBeverageTobaccoProduct,
GS1Beverage, ...) listing its slots.

The food properties are those whose domain is gs1:FoodBeverageTobaccoProduct
or one of its subclasses, followed through the classes they take (allergen,
ingredient, preparation, nutrient measurement, product yield, quantitative
value), plus `extra_properties:` (default EXTRA_PROPERTIES: GS1 attaches
these to every gs1:Product, but they matter for food), placed on
GS1FoodBeverageTobaccoProduct.

Keys are CURIEs: gs1: https://ref.gs1.org/voc/ and gpc: https://gs1.org/gpc/
(the GPC prefix that GS1's own linked-data GPC prototype used; GS1 has no
resolving GPC IRIs, so the entry's `prefixes:` may override it).

Public API used by term_harvester.py:
    process_gs1_source(key, source, config_file=MENU_CONFIG)
    fetch_gs1_source(key, source, config_file)
    match_gs1(url, config_file)
"""

import collections
import datetime
import io
import json
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

import yaml

from source_utils import (
    BROWSER_HEADERS,
    IndentedDumper,
    MENU_CONFIG,
    camel_to_snake,
    log_extraction,
    make_config_schema,
    make_source_entry,
    normalize_text,
    update_source_config,
    write_config,
)

CONTENT_TYPE = "GS1"
DEFAULT_KEY = "GS1"
VOC_URL = "https://raw.githubusercontent.com/gs1/WebVoc/master/v1.16/gs1Voc.jsonld"
VOC_PAGE = "https://ref.gs1.org/voc/"
GPC_PAGE = "https://www.gs1.org/standards/gpc"
GPC_BROWSER = "https://gpc-browser.gs1.org/"
# GS1's GPC browser API (as used by the browser page; not a documented API).
GPC_API_PUBLICATIONS = "https://gpc-api.gs1.org/api/browser/publication?languageId={lang}"
GPC_API_FILES = ("https://gpc-api.gs1.org/api/blob/download/publication/{id}/json",
                 "https://gpc-api.gs1.org/api/blob/dynamic/download/publication/{id}/json")
GPC_LANGUAGE_ID = 1     # English
PREFIXES = {
    "gs1": "https://ref.gs1.org/voc/",
    "gpc": "https://gs1.org/gpc/",
}
MAPPING_PREFIXES = {"schema": "http://schema.org/"}

VOC_MEMBER = "gs1Voc.jsonld"
GPC_MEMBERS = ("gpc.json", "gpc.xml")

DEFAULT_SEGMENTS = ["50000000", "12000000"]
ROOT_CLASS = "gs1:FoodBeverageTobaccoProduct"
NUTRIENT_CLASS = "gs1:NutritionMeasurementType"
# Properties GS1 attaches to gs1:Product (any product) that food data needs.
EXTRA_PROPERTIES = [
    "gs1:gpcCategoryCode",
    "gs1:regulatedProductName",
    "gs1:growingMethod",
    "gs1:organicClaim",
    "gs1:bestBeforeDate",
    "gs1:expirationDate",
    "gs1:firstFreezeDate",
    "gs1:harvestDate",
    "gs1:harvestDateStart",
    "gs1:harvestDateEnd",
]
# Classes not followed when collecting food properties (each would pull in
# GS1's whole product, party or location model).
_STOP_CLASSES = {"gs1:Product", "gs1:Organization", "gs1:Place", "gs1:Offer",
                 "gs1:Country", "gs1:PriceSpecification"}

GPC_LEVELS = {1: "segment", 2: "family", 3: "class", 4: "brick",
              5: "attribute type", 6: "attribute value"}
# Storage or preparation states that GPC writes in brackets after a brick name.
GPC_STATES = ["Shelf Stable", "Perishable", "Frozen", "Fresh Cut", "Fresh",
              "In Shell", "Out of Shell"]
_STATE_RE = re.compile(r"\((?:\s*-\s*)?(" + "|".join(map(re.escape, GPC_STATES)) + r")\)",
                       re.IGNORECASE)
# An attribute value used by more than this many attribute types is not put
# under any of them (UNIDENTIFIED, UNCLASSIFIED, YES, NO, COMBINATION, ...).
SHARED_VALUE_LIMIT = 5

XSD_RANGES = {
    "xsd:float": "float",
    "xsd:double": "double",
    "xsd:decimal": "decimal",
    "xsd:integer": "integer",
    "xsd:nonNegativeInteger": "integer",
    "xsd:string": "string",
    "rdf:langString": "string",
    "xsd:boolean": "boolean",
    "xsd:date": "date",
    "xsd:dateTime": "datetime",
    "xsd:time": "time",
    "xsd:anyURI": "uri",
}

_URL_RE = re.compile(
    r"^https?://(?:raw\.githubusercontent\.com/gs1/WebVoc/[^/]+/"
    r"|github\.com/gs1/WebVoc/(?:raw|blob)/[^/]+/"
    r"|ref\.gs1\.org/voc/data/)"
    r"(?:v[\d.]+/)?gs1Voc(?:_v[\d_]+)?\.jsonld$", re.IGNORECASE)
_WORDS = {"GS1", "GS1_FBT", "GPC"}


# ---------------------------------------------------------------------------
# GPC (JSON or XML download)
# ---------------------------------------------------------------------------

class GPCNode:
    __slots__ = ("code", "level", "title", "definition", "excludes", "active",
                 "children", "parent")

    def __init__(self, code, level, title, definition="", excludes="", active=True):
        self.code, self.level, self.title = str(code), int(level), title or ""
        self.definition, self.excludes, self.active = definition or "", excludes or "", active
        self.children, self.parent = [], None


def _json_node(d, parent=None):
    n = GPCNode(d.get("Code"), d.get("Level"), d.get("Title"), d.get("Definition"),
                d.get("DefinitionExcludes"), d.get("Active", True) is not False)
    n.parent = parent
    n.children = [_json_node(c, n) for c in d.get("Childs") or []]
    return n


_XML_LEVELS = {"segment": 1, "family": 2, "class": 3, "brick": 4,
               "attType": 5, "attValue": 6}


def _xml_node(e, parent=None):
    a = e.attrib
    active = (a.get("active") or a.get("Active") or "true").lower() != "false"
    n = GPCNode(a.get("code"), _XML_LEVELS[e.tag.split("}")[-1]], a.get("text"),
                a.get("definition"), a.get("definitionExcludes") or a.get("excludes"),
                active)
    n.parent = parent
    n.children = [_xml_node(c, n) for c in e if c.tag.split("}")[-1] in _XML_LEVELS]
    return n


class GPC:
    """A GPC publication: its segments (GPCNode trees), language and date."""

    def __init__(self, segments, language="", date="", fmt=""):
        self.segments, self.language, self.date, self.format = segments, language, date, fmt

    @property
    def version(self):
        return self.date


def _iso_date(text):
    """'3/6/2024' (GPC's day/month/year) -> '2024-06-03'; others unchanged."""
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", (text or "").strip())
    return f"{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}" if m else (text or "").strip()


def parse_gpc(data, name=""):
    """A GPC from the bytes of a GPC JSON or XML download."""
    text = data.lstrip(b"\xef\xbb\xbf").lstrip()
    if text[:1] in (b"{", b"["):
        d = json.loads(text.decode("utf-8"))
        segs = d.get("Schema") if isinstance(d, dict) else d
        return GPC([_json_node(s) for s in segs or []],
                   (d.get("LanguageCode") or "") if isinstance(d, dict) else "",
                   _iso_date(d.get("DateUtc") if isinstance(d, dict) else ""), "json")
    root = ET.fromstring(data)
    segs = [e for e in root.iter() if e.tag.split("}")[-1] == "segment"]
    version = ""
    for e in root.iter():
        if e.tag.split("}")[-1] == "currentVersion":
            version = (e.text or "").strip()
            break
    m = re.search(r"(\d{2})(\d{2})(\d{4})", version)
    date = f"{m[3]}-{m[2]}-{m[1]}" if m else version
    return GPC([_xml_node(s) for s in segs], "", date, "xml")


def is_gpc(data):
    head = data[:4000].lstrip(b"\xef\xbb\xbf").lstrip()
    if head[:1] == b"{":
        return b'"Schema"' in head and b'"Childs"' in data[:20000]
    return b"<segment" in data[:200000] and b"<brick" in data


def is_web_vocabulary(data):
    head = data[:5000]
    return b'"@graph"' in data[:3000000] and b"ref.gs1.org/voc" in head


# ---------------------------------------------------------------------------
# GS1 Web Vocabulary (JSON-LD)
# ---------------------------------------------------------------------------

def _lit(v, lang="en"):
    """The text of a JSON-LD literal (the English one of several)."""
    if v is None:
        return ""
    if isinstance(v, list):
        for x in v:
            if isinstance(x, dict) and x.get("@language") == lang:
                return _lit(x)
        return _lit(v[0]) if v else ""
    if isinstance(v, dict):
        return str(v.get("@value") or "")
    return str(v)


class Vocabulary:
    """The parts of the GS1 Web Vocabulary graph that this module uses."""

    def __init__(self, data):
        doc = json.loads(data.decode("utf-8-sig"))
        self.nodes = {n["@id"]: n for n in doc.get("@graph", []) if "@id" in n}
        onto = self.nodes.get("gs1:") or {}
        self.version = _lit(onto.get("owl:versionInfo"))
        self.sub = collections.defaultdict(list)
        for i, n in self.nodes.items():
            for p in self.ids(n.get("rdfs:subClassOf")):
                self.sub[p].append(i)
        self.code_lists = self.descendants("gs1:TypeCode")
        self.members = collections.defaultdict(list)
        self.properties = {}
        self.domain = collections.defaultdict(list)
        for i, n in self.nodes.items():
            types = self.types(n)
            for t in types:
                if t in self.code_lists:
                    self.members[t].append(i)
            if "rdf:Property" in types:
                self.properties[i] = n
                for d in self.ids(n.get("rdfs:domain")):
                    self.domain[d].append(i)

    @staticmethod
    def types(n):
        t = n.get("@type")
        return t if isinstance(t, list) else [t]

    def ids(self, v):
        """The IRIs a JSON-LD value names, with owl:unionOf classes opened."""
        if v is None:
            return []
        if isinstance(v, list):
            return [x for item in v for x in self.ids(item)]
        if isinstance(v, dict):
            if "@id" in v:
                n = self.nodes.get(v["@id"])
                if n and "owl:unionOf" in n:
                    return self.ids(n["owl:unionOf"])
                return [v["@id"]]
            if "@list" in v:
                return self.ids(v["@list"])
            return []
        return [v]

    def descendants(self, root):
        out, stack = set(), [root]
        while stack:
            for k in self.sub.get(stack.pop(), ()):
                if k not in out:
                    out.add(k)
                    stack.append(k)
        return out

    def label(self, i):
        return _clean(_lit((self.nodes.get(i) or {}).get("rdfs:label"))) or local(i)

    def comment(self, i):
        return _clean(_lit((self.nodes.get(i) or {}).get("rdfs:comment")))

    def ranges(self, p):
        return self.ids(self.properties[p].get("rdfs:range"))

    def superclasses(self, c):
        return self.ids((self.nodes.get(c) or {}).get("rdfs:subClassOf"))


def local(curie):
    return curie.split(":", 1)[1] if ":" in curie else curie


def food_model(voc, extra_properties=None):
    """(classes, properties, code lists, {extra property: True}) of the food part
    of the Web Vocabulary: classes from gs1:FoodBeverageTobaccoProduct down,
    the properties whose domain is one of them, and the classes and code
    lists those take, followed to the end; then the extra properties (placed
    on gs1:FoodBeverageTobaccoProduct) and what they take."""
    classes = [ROOT_CLASS] + sorted(voc.descendants(ROOT_CLASS))
    seen = set(classes)
    props, code_lists, extra = [], [], {}
    todo = list(classes)

    def take(p):
        if p in props or p not in voc.properties:
            return
        props.append(p)
        for r in voc.ranges(p):
            if r in voc.code_lists:
                if r not in code_lists:
                    code_lists.append(r)
            elif r.startswith("gs1:"):
                add_class(r)

    def add_class(c):
        """Add class c and its gs1 superclasses (whose properties it inherits)."""
        if c in seen or c in _STOP_CLASSES or c not in voc.nodes:
            return
        seen.add(c)
        classes.append(c)
        todo.append(c)
        for s in voc.superclasses(c):
            if s.startswith("gs1:"):
                add_class(s)

    while True:
        while todo:
            c = todo.pop(0)
            for p in sorted(voc.domain.get(c, ())):
                take(p)
        pending = [p if ":" in p else f"gs1:{p}" for p in (extra_properties or [])]
        pending = [p for p in pending if p not in props and p not in extra]
        if not pending:
            break
        for p in pending:
            if p in voc.properties:
                extra[p] = True
                take(p)
            else:
                print(f"  GS1: extra property {p} is not in the Web Vocabulary",
                      file=sys.stderr)
                extra[p] = False
    return classes, props, code_lists, {p for p, ok in extra.items() if ok}


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

def gpc_key(code):
    return f"gpc:{code}"


def gpc_state(title):
    m = _STATE_RE.search(title or "")
    if not m:
        return None
    s = m.group(1).lower()
    return next(x for x in GPC_STATES if x.lower() == s)


def _clean(text):
    return re.sub(r"\s+", " ", normalize_text(text or "")).strip()


def _gpc_description(n):
    parts = [_clean(n.definition), _clean(n.excludes)]
    return " ".join(p for p in parts if p)


def build_fbt(gpc, segments):
    """(GS1_FBT pvs, {attribute type code: GPCNode}, {value code: (GPCNode,
    [type codes])}, unknown segments)."""
    want = [str(s) for s in segments]
    by_code = {s.code: s for s in gpc.segments}
    unknown = [s for s in want if s not in by_code]
    pvs, types, values = {}, {}, {}
    brick_count = collections.Counter()

    def walk(n):
        if n.level <= 4:
            pv = {"title": _clean(n.title)}
            desc = _gpc_description(n)
            if desc:
                pv["description"] = desc
            if n.parent is not None and n.parent.level <= 4:
                pv["is_a"] = gpc_key(n.parent.code)
            if not n.active:
                pv["status"] = "obsolete"
            ann = {"gpc_level": GPC_LEVELS[n.level]}
            if n.level == 4:
                state = gpc_state(n.title)
                if state:
                    ann["gpc_state"] = state
                att = [c for c in n.children if c.level == 5]
                if att:
                    ann["gpc_attribute_types"] = " ".join(gpc_key(c.code) for c in sorted(att, key=lambda c: c.code))
                if re.search(r"variety packs?\b", n.title, re.IGNORECASE):
                    pv["comments"] = [
                        "GPC brick for packs that hold products of several bricks of "
                        "one class; a packaging grouping, not a kind of food."]
                for c in att:
                    types.setdefault(c.code, c)
                    brick_count[c.code] += 1
                    for v in c.children:
                        if v.level != 6:
                            continue
                        node, tl = values.setdefault(v.code, (v, []))
                        if c.code not in tl:
                            tl.append(c.code)
            pv["annotations"] = ann
            pvs[gpc_key(n.code)] = pv
            for c in sorted(n.children, key=lambda c: _clean(c.title).casefold()):
                walk(c)

    for s in sorted(want, key=lambda s: _clean(by_code[s].title).casefold() if s in by_code else s):
        if s in by_code:
            walk(by_code[s])
    return pvs, types, values, brick_count, unknown


def _retire(pv, retired, code):
    """Mark a value that only an older GPC publication has as obsolete."""
    if code in retired:
        pv["status"] = "obsolete"
        pv.setdefault("annotations", {})["gpc_last_publication"] = retired[code]
    return pv


def build_fbt_attributes(types, values, brick_count, retired=None):
    """GS1_FBT_Attribute pvs: attribute types, each followed by its values.
    retired: {code: publication date} of types and values that only older
    GPC publications have (status obsolete)."""
    retired = retired or {}
    pvs = {}
    by_type = collections.defaultdict(list)
    shared = []
    for vcode, (v, tl) in values.items():
        if len(tl) > SHARED_VALUE_LIMIT:
            shared.append(vcode)
        else:
            by_type[tl[0]].append(vcode)
    for tcode in sorted(types, key=lambda c: normalize_text(types[c].title).lower()):
        t = types[tcode]
        pv = {"title": _clean(t.title)}
        desc = _gpc_description(t)
        if desc:
            pv["description"] = desc
        if not t.active:
            pv["status"] = "obsolete"
        pv["annotations"] = {"gpc_level": "attribute type",
                             "gpc_brick_count": brick_count[tcode]}
        pvs[gpc_key(tcode)] = _retire(pv, retired, tcode)
        for vcode in sorted(by_type.get(tcode, ()),
                            key=lambda c: normalize_text(values[c][0].title).lower()):
            v, tl = values[vcode]
            vpv = {"title": _clean(v.title), "is_a": gpc_key(tl[0])}
            if len(tl) > 1:
                vpv["mixins"] = [gpc_key(x) for x in tl[1:]]
            desc = _gpc_description(v)
            if desc:
                vpv["description"] = desc
            if not v.active:
                vpv["status"] = "obsolete"
            vpv["annotations"] = {"gpc_level": "attribute value"}
            pvs[gpc_key(vcode)] = _retire(vpv, retired, vcode)
    for vcode in sorted(shared, key=lambda c: normalize_text(values[c][0].title).lower()):
        v, tl = values[vcode]
        vpv = {"title": _clean(v.title)}
        desc = _gpc_description(v)
        if desc:
            vpv["description"] = desc
        if not v.active:
            vpv["status"] = "obsolete"
        vpv["comments"] = [f"A general GPC attribute value that {len(tl)} attribute "
                           "types share, so it is not placed under any of them."]
        vpv["annotations"] = {"gpc_level": "attribute value",
                              "gpc_attribute_type_count": len(tl)}
        pvs[gpc_key(vcode)] = _retire(vpv, retired, vcode)
    return pvs


def add_retired(fbt, types, values, brick_count, older, segments):
    """Add to the newest publication's GS1_FBT pvs, attribute types and values
    the codes that only older GPC publications (older: newest first) have,
    as status obsolete with annotation gpc_last_publication (the newest
    publication that still had them).  Returns (GS1_FBT pvs in hierarchy
    order, {attribute type or value code: date})."""
    retired = {}
    for old in older:
        ofbt, otypes, ovalues, obc, _unknown = build_fbt(old, segments)
        for k, pv in ofbt.items():
            if k not in fbt:
                pv = dict(pv, status="obsolete")
                pv["annotations"] = dict(pv.get("annotations") or {},
                                         gpc_last_publication=old.version)
                fbt[k] = pv
        for code, node in otypes.items():
            if code not in types:
                types[code] = node
                brick_count[code] = obc[code]
                retired[code] = old.version
        for code, (node, tl) in ovalues.items():
            if code not in values:
                values[code] = (node, list(tl))
                retired[code] = old.version
    # Put each retired code back beside its former siblings.
    kids = collections.defaultdict(list)
    roots = []
    for k, pv in fbt.items():
        (kids[pv["is_a"]] if pv.get("is_a") in fbt else roots).append(k)
    ordered, stack = {}, list(reversed(roots))
    while stack:
        k = stack.pop()
        if k not in ordered:
            ordered[k] = fbt[k]
            stack.extend(reversed(kids.get(k, [])))
    return ordered, retired


def code_list_enum_name(cl):
    return "GS1_" + local(cl)


def class_name(c):
    return "GS1" + local(c)


def slot_name(p):
    return "gs1_" + camel_to_snake(local(p))


def _mappings(n):
    out = {}
    for key, slot in (("skos:exactMatch", "exact_mappings"),
                      ("skos:closeMatch", "close_mappings"),
                      ("skos:broadMatch", "broad_mappings"),
                      ("skos:narrowMatch", "narrow_mappings"),
                      ("skos:relatedMatch", "related_mappings")):
        vals = [x for x in Vocabulary.ids_static(n.get(key)) if ":" in x
                and not x.startswith("http")]
        if vals:
            out[slot] = vals
    return out


def _ids_static(v):
    if v is None:
        return []
    if isinstance(v, list):
        return [x for item in v for x in _ids_static(item)]
    if isinstance(v, dict):
        return [v["@id"]] if "@id" in v else []
    return [v]


Vocabulary.ids_static = staticmethod(_ids_static)


def build_code_list(voc, cl):
    pvs = {}
    for m in voc.members.get(cl, []):
        n = voc.nodes[m]
        pv = {"title": voc.label(m)}
        code = _lit(n.get("skos:prefLabel"))
        if code and code != pv["title"]:
            pv["aliases"] = [code]
        desc = voc.comment(m)
        if desc:
            pv["description"] = desc
        if "owl:deprecated" in n:
            pv["status"] = "obsolete"
        ann = {}
        repl = _ids_static(n.get("owl:deprecated"))
        repl = [r for r in repl if r.startswith("gs1:")]
        if repl:
            ann["replaced_by"] = " ".join(repl)
        orig = n.get("gs1:originalCodeValue")
        if orig:
            ann["gs1_code_value"] = _lit(orig)
        status = n.get("sw:term_status")
        if status and status != "stable":
            ann["gs1_term_status"] = status
        if ann:
            pv["annotations"] = ann
        pv.update(_mappings(n))
        pvs[m] = pv
    enum = {"title": f"GS1 {voc.label(cl)}",
            "description": voc.comment(cl) or f"Values of the GS1 Web Vocabulary code list {cl}.",
            "enum_uri": cl,
            "permissible_values": pvs}
    note = CODE_LIST_NOTES.get(cl)
    if note:
        enum["comments"] = list(note)
    return enum


def relation_kind(voc, p, gpc_slot=False):
    if gpc_slot:
        return "GPC brick"
    rs = voc.ranges(p)
    r = rs[0] if rs else ""
    if r == NUTRIENT_CLASS:
        return "nutrient amount"
    if r == "gs1:NonbinaryLogicCode":
        return "yes / no / unspecified"
    if r in voc.code_lists:
        return "code list"
    if r == "gs1:QuantitativeValue":
        return "quantity"
    if r in ("rdf:langString", "xsd:string"):
        return "text"
    if r in ("xsd:float", "xsd:double", "xsd:decimal", "xsd:integer"):
        return "number"
    if r in ("xsd:date", "xsd:dateTime"):
        return "date"
    if r.startswith("gs1:"):
        return "structure"
    return "other"


def nutrient_title(voc, p):
    t = voc.label(p)
    return re.sub(r"\s+per\s+nutrient\s+basis(?:\s+quantity)?$", "", t, flags=re.IGNORECASE)


def build_nutrients(voc, props):
    pvs = {}
    for p in props:
        if NUTRIENT_CLASS not in voc.ranges(p):
            continue
        pv = {"title": nutrient_title(voc, p)}
        desc = voc.comment(p)
        if desc:
            pv["description"] = desc
        pv["annotations"] = {"slot": slot_name(p)}
        pvs[p] = pv
    return dict(sorted(pvs.items(), key=lambda kv: kv[1]["title"].lower()))


def build_relations(voc, classes, props, extra):
    """GS1_FBT_Relation pvs: the classes (as groups, by rdfs:subClassOf) and
    under them the properties that apply to them."""
    pvs = {}
    cls = set(classes)
    for c in classes:
        pv = {"title": voc.label(c)}
        desc = voc.comment(c)
        if desc:
            pv["description"] = desc
        sup = [s for s in voc.superclasses(c) if s in cls]
        if sup:
            pv["is_a"] = sup[0]
        pv["annotations"] = {"gs1_kind": "class", "class": class_name(c)}
        pvs[c] = pv
    for p in props:
        n = voc.properties[p]
        doms = [d for d in voc.ids(n.get("rdfs:domain")) if d in cls]
        if p in extra or not doms:
            doms = [ROOT_CLASS] + [d for d in doms if d != ROOT_CLASS]
        pv = {"title": voc.label(p)}
        desc = voc.comment(p)
        if desc:
            pv["description"] = desc
        pv["is_a"] = doms[0]
        if len(doms) > 1:
            pv["mixins"] = doms[1:]
        ann = {"gs1_kind": relation_kind(voc, p, p == "gs1:gpcCategoryCode"),
               "gs1_range": " ".join(voc.ranges(p)),
               "slot": slot_name(p)}
        if p in extra:
            ann["gs1_domain"] = " ".join(voc.ids(n.get("rdfs:domain")))
        pv["annotations"] = ann
        if "owl:deprecated" in n or n.get("sw:term_status") == "deprecated":
            pv["status"] = "obsolete"
        pvs[p] = pv
    return pvs


# ---------------------------------------------------------------------------
# Slots and classes
# ---------------------------------------------------------------------------

def build_slot(voc, p, code_list_enums, class_names, has_fbt):
    n = voc.properties[p]
    s = {"name": slot_name(p), "title": voc.label(p)}
    desc = voc.comment(p)
    if desc:
        s["description"] = desc
    s["slot_uri"] = p
    rs = voc.ranges(p)
    r = rs[0] if rs else ""
    comments = []
    if p == "gs1:gpcCategoryCode" and has_fbt:
        s["range"] = "GS1_FBT"
        comments.append("GS1 gives this property the range xsd:string (the bare "
                        "8-digit brick code); here its range is GS1_FBT, whose "
                        "keys are the brick code as a gpc: CURIE.")
    elif r in code_list_enums:
        s["range"] = code_list_enums[r]
    elif r in class_names:
        s["range"] = class_names[r]
        s["inlined"] = True
    elif r in XSD_RANGES:
        s["range"] = XSD_RANGES[r]
        if r == "rdf:langString":
            comments.append("GS1 gives this text with a language tag (rdf:langString).")
    else:
        s["range"] = "string"
        if r:
            comments.append(f"GS1's range {r} is not modelled here.")
    if len(rs) > 1:
        comments.append("GS1 allows any of: " + ", ".join(rs) + f"; the slot takes {rs[0]}.")
    if "owl:FunctionalProperty" in voc.types(n):
        s["multivalued"] = False
    comments.extend(PROPERTY_NOTES.get(p, ()))
    if comments:
        s["comments"] = comments
    ann = {"gs1_range": " ".join(rs)}
    notation = n.get("skos:notation")
    if notation:
        ann["gs1_application_identifier"] = _lit(notation)
    status = n.get("sw:term_status")
    if status and status != "stable":
        ann["gs1_term_status"] = status
    s["annotations"] = ann
    s.update(_mappings(n))
    return s


def build_slots_and_classes(voc, classes, props, extra, code_list_enums, has_fbt,
                            with_nutrient=True, with_attribute=False):
    class_names = {c: class_name(c) for c in classes}
    slots = {}
    for p in props:
        slots[slot_name(p)] = build_slot(voc, p, code_list_enums, class_names, has_fbt)
    # Term Harvester's own menu slots for enums that no GS1 property takes.
    if with_nutrient:
        slots["gs1_nutrient"] = {
            "name": "gs1_nutrient", "title": "GS1 nutrient",
            "description": ("A nutrient as the GS1 Web Vocabulary names it (a "
                            "...PerNutrientBasis property). Term Harvester slot "
                            "for nutrient tables with a row per nutrient; not a "
                            "GS1 property."),
            "range": "GS1_Nutrient"}
    if with_attribute:
        slots["gs1_gpc_attribute_value"] = {
            "name": "gs1_gpc_attribute_value", "title": "GPC attribute value",
            "description": ("GPC attribute values that describe a product within "
                            "its brick. Term Harvester slot; GPC itself has no "
                            "property for these."),
            "range": "GS1_FBT_Attribute", "multivalued": True}
    out = {}
    cls = set(classes)
    for c in classes:
        own = [p for p in props if c in voc.ids(voc.properties[p].get("rdfs:domain"))]
        if c == ROOT_CLASS:
            own += [p for p in props if p in extra and p not in own]
        k = {"name": class_names[c], "title": voc.label(c)}
        desc = voc.comment(c)
        if desc:
            k["description"] = desc
        k["class_uri"] = c
        sup = [s for s in voc.superclasses(c) if s in cls]
        if sup:
            k["is_a"] = class_names[sup[0]]
        k["slots"] = [slot_name(p) for p in own]
        if c == ROOT_CLASS and any(p in extra for p in own):
            k["comments"] = [
                "Also lists properties that GS1 attaches to gs1:Product (any "
                "product): " + ", ".join(p for p in own if p in extra) + "."]
        k.update(_mappings(voc.nodes.get(c) or {}))
        out[class_names[c]] = k
    return slots, out


# ---------------------------------------------------------------------------
# Notes on GS1's limits (enum and slot comments)
# ---------------------------------------------------------------------------

FBT_COMMENTS = [
    "A GPC brick is a product category for trade, not a food concept: bricks "
    "mix what a food is with how it is stored, prepared and packed.",
    "Storage state is part of the brick, not an attribute of it: one food is "
    "split into separate bricks such as Milk (Frozen), Milk (Perishable) and "
    "Milk (Shelf Stable), so a product's GPC code changes with its state. "
    "GPC's definitions say Perishable products must be refrigerated and Shelf "
    "Stable ones are treated or packed to extend their consumable life. "
    "Annotation gpc_state holds the state read from the brick name; bricks "
    "without one in their name have none.",
    "Detail is uneven: fresh fruit and vegetables have a brick per kind (Apples, "
    "Apricots), while frozen or shelf-stable fruit is one brick for all kinds "
    "(Fruit - Unprepared/Unprocessed (Frozen)), the kind of fruit being left to "
    "an attribute.",
    "Several splits cross each other (Prepared/Processed against "
    "Unprepared/Unprocessed, Ready to Eat or Drink against Not Ready, "
    "Animal Based against Non Animal Based), so the same food can sit under "
    "quite different families.",
    "Variety Packs bricks and some others (alcohol making kits, food casings, "
    "smoking accessories, cannabis non-edibles in segment 12000000) are not "
    "foods.",
    "GPC gives no scientific names, ingredient links or mappings to food "
    "ontologies; titles are GS1's English category names, as published.",
    "A new GPC publication leaves out the codes GS1 retired instead of marking "
    "them inactive (two cannabis bricks of June 2024 are gone by November "
    "2026). Every GPC file given to -a or -f is kept in sources/GS1.zip, and "
    "codes that only older files have are kept here as status obsolete, with "
    "annotation gpc_last_publication.",
]

ATTRIBUTE_COMMENTS = [
    "GPC attribute values are written in capitals, as GS1 publishes them.",
    "An attribute value code can be shared by several attribute types "
    "(BLACK is a colour of grapes and of olives); here it is_a its first type "
    "and has the others as mixins.",
    "Values shared by many types (UNIDENTIFIED, UNCLASSIFIED, YES, NO, "
    "COMBINATION, ...) are general answers, kept at the top level.",
    "Which attribute types apply to a brick is in the brick's "
    "gpc_attribute_types annotation in GS1_FBT; GPC does not say which values "
    "of a type a given brick allows beyond the type's own list.",
]

NUTRIENT_COMMENTS = [
    "GS1 has no nutrient code list: each nutrient is a separate property "
    "(gs1:proteinPerNutrientBasis) whose value is a "
    "gs1:NutritionMeasurementType (an amount, a unit, a measurement precision "
    "and a daily value intake percent). This enum lists those properties.",
    "The list is fixed and short, shaped by front-of-pack nutrition labels: "
    "fatty acids only as saturated, monounsaturated, polyunsaturated and "
    "trans fat; no amino acids, no individual sugars; both salt and sodium.",
    "GS1 relates no nutrient to another (sugars and starch are not marked as "
    "parts of carbohydrates) and gives no analytical method or definition "
    "beyond a sentence (carbohydrates by difference or available "
    "carbohydrates is not said).",
    "Amounts are per gs1:nutrientBasisQuantity (for example 100 g), with "
    "units as UN/ECE Recommendation 20 codes (GRM, MGM, E14 for kcal), not "
    "UCUM.",
]

RELATION_COMMENTS = [
    "GS1 Web Vocabulary properties that describe food, beverage and tobacco "
    "products, under the class they apply to (rdfs:domain); a property with "
    "several domains has the others as mixins. Annotation gs1_kind sorts them "
    "by what they take (nutrient amount, code list, yes / no / unspecified, "
    "text, number, quantity, date, structure), slot names the LinkML slot.",
    "GS1 says nothing of how many values a property may have except where it "
    "marks one owl:FunctionalProperty.",
    "Many yes/no facts are separate properties taking gs1:NonbinaryLogicCode "
    "(TRUE, FALSE, NOT_APPLICABLE, UNSPECIFIED) rather than one code list of "
    "claims.",
    "The food subclasses cover only beverages, fruit and vegetables, meat and "
    "poultry, dairy and eggs, and seafood; bakery, cereal, confectionery and "
    "other GPC families have no class or properties of their own.",
]

CODE_LIST_NOTES = {
    "gs1:AllergenTypeCode": [
        "Mixes food allergens (crustaceans, peanuts, ...) with cosmetic and "
        "contact allergens (fragrance substances, hair dye chemicals).",
        "Values named by substance (AllergenTypeCode-1-NAPHTHOL) are obsolete, "
        "replaced by values named by GS1's two- or three-letter code (annotation "
        "replaced_by); the code is in aliases and annotation gs1_code_value.",
    ],
    "gs1:NonbinaryLogicCode": [
        "GS1's yes / no / unspecified answer, used by many separate properties."],
    "gs1:DietTypeCode": [
        "Mixes religious, ethical and production claims (halal, kosher, vegan, "
        "organic) in one list."],
    "gs1:NutritionalClaimTypeCode": [
        "Each value names a claim made on the label (LOW_FAT, SOURCE_OF_FIBRE), "
        "not a measured amount; what qualifies for a claim is left to the "
        "regulations of the target market."],
}

PROPERTY_NOTES = {
    "gs1:unitCode": [
        "Units are UN/ECE Recommendation 20 codes (GRM gram, MGM milligram, "
        "KGM kilogram, MLT millilitre, LTR litre, E14 kilocalorie, KJO "
        "kilojoule), not UCUM codes (g, mg, kg, mL, L, kcal, kJ)."],
    "gs1:dailyValueIntakePercent": [
        "The reference daily intake is that of the target market's authorities, "
        "so the same product can carry different percentages in different "
        "markets."],
}


# ---------------------------------------------------------------------------
# -c
# ---------------------------------------------------------------------------

_GPC_MEMBER_RE = re.compile(r"^gpc(?:_[\w.-]+)?\.(?:json|xml)$")


def read_zip(zip_path):
    """(Vocabulary or None, [GPC, newest first]) from sources/{key}.zip."""
    voc, gpcs = None, []
    with zipfile.ZipFile(zip_path) as z:
        names = z.namelist()
        if VOC_MEMBER in names:
            voc = Vocabulary(z.read(VOC_MEMBER))
        for m in names:
            if _GPC_MEMBER_RE.match(m):
                gpcs.append(parse_gpc(z.read(m), m))
    gpcs.sort(key=lambda g: g.version or "", reverse=True)
    return voc, gpcs


def _title(voc, gpc):
    parts = []
    if voc:
        parts.append(f"Web Vocabulary {voc.version}".strip())
    if gpc:
        parts.append(f"GPC {gpc.version}".strip())
    return "GS1 food, beverage and tobacco vocabularies" + (
        f" ({'; '.join(parts)})" if parts else "")


def _version(voc, gpc):
    return "; ".join(x for x in (voc and voc.version and f"WebVoc {voc.version}",
                                 gpc and gpc.version and f"GPC {gpc.version}") if x)


_DESCRIPTION = (
    "GS1's Global Product Classification (GPC) bricks for food, beverages and "
    "tobacco, with their attributes, and the food part of the GS1 Web "
    "Vocabulary: nutrients, food properties (as slots) and the code lists they "
    "take.")


def process_gs1_source(key, source, config_file=MENU_CONFIG, locales=None):
    zip_path = f"sources/{key}.zip"
    if not os.path.exists(zip_path):
        print(f"  Skipping {key}: {zip_path} not found - run -f {key} first",
              file=sys.stderr)
        return
    voc, gpcs = read_zip(zip_path)
    gpc = gpcs[0] if gpcs else None
    if not voc and not gpc:
        print(f"  Error: {zip_path} holds neither {VOC_MEMBER} nor a GPC file",
              file=sys.stderr)
        return
    enums, counts = {}, {}
    has_fbt = False
    if gpc:
        segments = [str(s) for s in (source.get("segments") or DEFAULT_SEGMENTS)]
        fbt, types, values, brick_count, unknown = build_fbt(gpc, segments)
        if unknown:
            print(f"  {key}: segments not in this GPC: {', '.join(unknown)}",
                  file=sys.stderr)
        n_fbt = len(fbt)
        fbt, retired = add_retired(fbt, types, values, brick_count, gpcs[1:], segments)
        if len(gpcs) > 1:
            print(f"  GPC {gpc.version}, with codes only in "
                  + ", ".join(g.version for g in gpcs[1:]) + f" kept as obsolete: "
                  f"GS1_FBT {len(fbt) - n_fbt}, GS1_FBT_Attribute {len(retired)}")
        if fbt:
            has_fbt = True
            seg_titles = "; ".join(f"{s} {fbt[gpc_key(s)]['title']}" for s in segments
                                   if gpc_key(s) in fbt)
            enums["GS1_FBT"] = {
                "title": "GS1 GPC food, beverage and tobacco bricks",
                "description": (
                    f"GS1 Global Product Classification ({gpc.version or 'undated'}) "
                    f"segments {seg_titles}: segment > family > class > brick by "
                    "is_a, keyed gpc:<8-digit code>. A product's GPC code is its "
                    "brick's code; annotation gpc_state holds the storage state "
                    "named in a brick's title, gpc_attribute_types the attribute "
                    "types (GS1_FBT_Attribute) that apply to it. Codes that only "
                    "an older publication kept in sources/GS1.zip has are "
                    "status obsolete, with gpc_last_publication."),
                "see_also": [GPC_PAGE, GPC_BROWSER],
                "comments": list(FBT_COMMENTS),
                "permissible_values": fbt}
            enums["GS1_FBT_Attribute"] = {
                "title": "GS1 GPC food, beverage and tobacco brick attributes",
                "description": (
                    "The GPC attribute types that GS1_FBT bricks use, each with "
                    "its attribute values under it by is_a, keyed gpc:<code>."),
                "see_also": [GPC_BROWSER],
                "comments": list(ATTRIBUTE_COMMENTS),
                "permissible_values": build_fbt_attributes(types, values, brick_count,
                                                           retired)}
    if voc:
        extra = source.get("extra_properties")
        classes, props, code_lists, extra_set = food_model(
            voc, EXTRA_PROPERTIES if extra is None else extra)
        nutrients = build_nutrients(voc, props)
        if nutrients:
            enums["GS1_Nutrient"] = {
                "title": "GS1 nutrients",
                "description": (
                    "Nutrients in the GS1 Web Vocabulary: the properties whose "
                    f"value is a {NUTRIENT_CLASS}, titled by nutrient; annotation "
                    "slot names the slot for its amount."),
                "see_also": [VOC_PAGE + local(NUTRIENT_CLASS)],
                "comments": list(NUTRIENT_COMMENTS),
                "permissible_values": nutrients}
        enums["GS1_FBT_Relation"] = {
            "title": "GS1 food, beverage and tobacco relations",
            "description": (
                "The GS1 Web Vocabulary's food classes and, under each, the "
                "properties (relations) that apply to it, keyed by GS1 CURIE."),
            "see_also": [VOC_PAGE + local(ROOT_CLASS)],
            "comments": list(RELATION_COMMENTS),
            "permissible_values": build_relations(voc, classes, props, extra_set)}
        code_list_enums = {}
        for cl in sorted(code_lists, key=lambda c: local(c).lower()):
            name = code_list_enum_name(cl)
            code_list_enums[cl] = name
            enums[name] = build_code_list(voc, cl)
        slots, classes_out = build_slots_and_classes(
            voc, classes, props, extra_set, code_list_enums, has_fbt,
            with_nutrient=bool(nutrients), with_attribute=has_fbt)
    else:
        slots, classes_out = {}, {}
        if has_fbt:
            slots["gs1_gpc_category_code"] = {
                "name": "gs1_gpc_category_code", "title": "GPC Category Code",
                "description": "8-digit GPC brick code (GS1 Global Product Classification).",
                "slot_uri": "gs1:gpcCategoryCode", "range": "GS1_FBT"}
    for name, e in enums.items():
        e["name"] = name
        counts[name] = len(e["permissible_values"])
    prefixes = dict(PREFIXES)
    prefixes.update({k: v for k, v in (source.get("prefixes") or {}).items()
                     if k in PREFIXES})
    used = {m.split(":", 1)[0] for d in list(slots.values()) + list(classes_out.values())
            for k in ("exact_mappings", "close_mappings", "broad_mappings",
                      "narrow_mappings", "related_mappings") for m in d.get(k) or []}
    used |= {m.split(":", 1)[0] for e in enums.values() for pv in e["permissible_values"].values()
             for k in ("exact_mappings", "close_mappings", "broad_mappings",
                       "narrow_mappings", "related_mappings") for m in pv.get(k) or []}
    prefixes.update({p: u for p, u in MAPPING_PREFIXES.items() if p in used})
    version = str(source.get("version") or _version(voc, gpc))
    schema = make_config_schema(
        id=(source.get("reachable_from") or {}).get("source_ontology") or VOC_URL,
        name=key,
        title=source.get("title") or _title(voc, gpc),
        description=source.get("description") or _DESCRIPTION,
        version=version,
        license="",
        prefixes=prefixes,
        enums=enums,
    )
    schema["slots"] = slots
    schema["classes"] = classes_out
    with open(f"sources/{key}.yaml", "w", encoding="utf-8") as f:
        yaml.dump(schema, f, Dumper=IndentedDumper, default_flow_style=False,
                  sort_keys=False, allow_unicode=True)
    if dict(source.get("prefixes") or {}) != prefixes:
        # -b declares the prefixes stored on the config entry.
        update_source_config(key, {"prefixes": prefixes}, config_file)
    total = sum(counts.values())
    log_extraction(key, doc_detail=version or "GS1", count=total)
    main = ("GS1_FBT", "GS1_FBT_Attribute", "GS1_Nutrient", "GS1_FBT_Relation")
    print(f"  {len(enums)} enums, {total} values ("
          + ", ".join(f"{k} {counts[k]}" for k in main if k in counts)
          + f"; {sum(1 for k in counts if k not in main)} code lists)"
          + f"; {len(slots)} slots, {len(classes_out)} classes")
    if not gpc:
        print(f"  {key}: no GPC file in {zip_path}, so GS1_FBT was not built. "
              f"Download the GPC JSON from {GPC_BROWSER} and run -a with its path.",
              file=sys.stderr)


# ---------------------------------------------------------------------------
# Fetch (-f) and add (-a)
# ---------------------------------------------------------------------------

def _get(url, timeout=300, headers=None):
    req = urllib.request.Request(url, headers=dict(BROWSER_HEADERS, **(headers or {})))
    return urllib.request.urlopen(req, timeout=timeout).read()


def fetch_gpc_json(language_id=GPC_LANGUAGE_ID):
    """(bytes, publication name) of the newest GPC JSON from GS1's GPC browser
    API, or (None, error message)."""
    h = {"Referer": GPC_BROWSER}
    try:
        pubs = json.loads(_get(GPC_API_PUBLICATIONS.format(lang=language_id), 60, h))
        pubs = pubs.get("result") or []
        pubs.sort(key=lambda p: p.get("publicationDate") or "", reverse=True)
        pub = pubs[0]
    except Exception as e:
        return None, f"GPC publication list: {e}"
    for u in GPC_API_FILES:
        try:
            data = _get(u.format(id=pub["publicationId"]), 300, h)
        except Exception as e:
            err = str(e)
            continue
        if zipfile.is_zipfile(io.BytesIO(data)):
            data = _gpc_from_zip(data) or data
        if is_gpc(data):
            return data, pub.get("publicationName") or pub.get("version") or ""
        err = "not a GPC JSON file"
    return None, f"GPC download: {err}"


def _gpc_from_zip(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for m in z.namelist():
            if m.lower().endswith((".json", ".xml")):
                b = z.read(m)
                if is_gpc(b):
                    return b
    return None


def _read_local(path):
    """('voc' | 'gpc' | None, bytes) for a saved file."""
    with open(path, "rb") as f:
        data = f.read()
    if zipfile.is_zipfile(path):
        g = _gpc_from_zip(data)
        if g:
            return "gpc", g
        with zipfile.ZipFile(path) as z:
            for m in z.namelist():
                if m.lower().endswith(".jsonld"):
                    b = z.read(m)
                    if is_web_vocabulary(b):
                        return "voc", b
        return None, data
    if is_web_vocabulary(data):
        return "voc", data
    if is_gpc(data):
        return "gpc", data
    return None, data


def _gpc_date(g):
    return re.sub(r"[^\w.-]+", "_", g.version or "undated")


def store(zip_path, voc_bytes=None, gpc_bytes=None):
    """Write the Web Vocabulary and/or GPC file into zip_path, keeping the
    member not given."""
    keep = {}
    if os.path.exists(zip_path) and zipfile.is_zipfile(zip_path):
        with zipfile.ZipFile(zip_path) as z:
            keep = {m: z.read(m) for m in z.namelist()}
    if voc_bytes is not None:
        keep[VOC_MEMBER] = voc_bytes
    if gpc_bytes is not None:
        # Each GPC publication is kept under its date (gpc_2026-11-30.json),
        # so codes that a newer one drops stay in GS1_FBT as obsolete; a
        # file of the same date replaces the one there.
        new = parse_gpc(gpc_bytes)
        others = {}
        for m in [m for m in keep if _GPC_MEMBER_RE.match(m)]:
            b = keep.pop(m)
            old = parse_gpc(b)
            if _gpc_date(old) != _gpc_date(new):
                others[f"gpc_{_gpc_date(old)}.{old.format}"] = b
        keep.update(others)
        keep[f"gpc_{_gpc_date(new)}.{new.format}"] = gpc_bytes
    os.makedirs(os.path.dirname(zip_path) or ".", exist_ok=True)
    tmp = zip_path + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for m, b in keep.items():
            z.writestr(m, b)
    os.replace(tmp, zip_path)


def _versions(zip_path):
    voc, gpcs = read_zip(zip_path)
    gpc = gpcs[0] if gpcs else None
    return _version(voc, gpc), _title(voc, gpc)


def fetch_gs1_source(key, source, config_file=MENU_CONFIG):
    zip_path = f"sources/{key}.zip"
    url = (source.get("reachable_from") or {}).get("source_ontology") or VOC_URL
    voc_bytes = None
    if re.match(r"^https?://", url):
        try:
            voc_bytes = _get(url)
            if not is_web_vocabulary(voc_bytes):
                print(f"  Error: {url} is not the GS1 Web Vocabulary JSON-LD",
                      file=sys.stderr)
                voc_bytes = None
        except Exception as e:
            print(f"  Error fetching {url}: {e}; keeping {zip_path}", file=sys.stderr)
    gpc_url = source.get("gpc_url")
    gpc_bytes, note = None, ""
    if gpc_url and os.path.exists(gpc_url):
        kind, b = _read_local(gpc_url)
        gpc_bytes = b if kind == "gpc" else None
    elif gpc_url:
        try:
            gpc_bytes = _get(gpc_url)
            if zipfile.is_zipfile(io.BytesIO(gpc_bytes)):
                gpc_bytes = _gpc_from_zip(gpc_bytes)
        except Exception as e:
            note = str(e)
    else:
        gpc_bytes, note = fetch_gpc_json()
    if gpc_bytes is None:
        print(f"  {key}: could not download GPC ({note}); keeping the GPC file in "
              f"{zip_path} if any. Download the JSON from {GPC_BROWSER} and run -a "
              "with its path.", file=sys.stderr)
    if voc_bytes is not None or gpc_bytes is not None:
        store(zip_path, voc_bytes, gpc_bytes)
        version, title = _versions(zip_path)
        fields = {"download_date": datetime.date.today().isoformat(), "version": version}
        update_source_config(key, fields, config_file)
        source = dict(source, **fields)
    process_gs1_source(key, source, config_file)


def match_gs1(url, config_file=MENU_CONFIG):
    """Return True if url is GS1 (a shorthand word, the Web Vocabulary JSON-LD
    URL, or a saved Web Vocabulary or GPC file) and was handled."""
    url = url.strip()
    kind = data = None
    if os.path.isfile(url):
        if not url.lower().endswith((".json", ".jsonld", ".xml", ".zip")):
            return False
        kind, data = _read_local(url)
        if kind is None:
            return False
    elif not (url.upper() in _WORDS or _URL_RE.match(url)):
        return False
    key = DEFAULT_KEY
    try:
        with open(config_file) as f:
            config = yaml.safe_load(f) or {}
    except FileNotFoundError:
        config = {}
    exists = key in (config.get("sources") or {})
    zip_path = f"sources/{key}.zip"
    if exists and not kind:
        print(f"  Skipping {url}: source key '{key}' already exists in {config_file}",
              file=sys.stderr)
        return True
    voc_url = VOC_URL
    if kind == "voc":
        store(zip_path, voc_bytes=data)
        print(f"  Stored GS1 Web Vocabulary from {url}")
    elif kind == "gpc":
        store(zip_path, gpc_bytes=data)
        print(f"  Stored GS1 GPC file from {url}")
    else:
        if _URL_RE.match(url):
            voc_url = url
        try:
            data = _get(voc_url)
        except Exception as e:
            print(f"  Error fetching {voc_url}: {e}", file=sys.stderr)
            return True
        if not is_web_vocabulary(data):
            print(f"  Error: {voc_url} is not the GS1 Web Vocabulary JSON-LD",
                  file=sys.stderr)
            return True
        gpc_bytes, note = fetch_gpc_json()
        store(zip_path, voc_bytes=data, gpc_bytes=gpc_bytes)
        if gpc_bytes is None:
            print(f"  Could not download GPC ({note}). Download the GPC JSON from "
                  f"{GPC_BROWSER} and run -a with its path to add GS1_FBT.",
                  file=sys.stderr)
    if os.path.exists(zip_path):
        with zipfile.ZipFile(zip_path) as z:
            if VOC_MEMBER not in z.namelist() and kind == "gpc":
                print(f"  {zip_path} has no Web Vocabulary yet; -f {key} fetches it.")
    version, title = _versions(zip_path)
    if exists:
        entry = config["sources"][key]
        entry["version"] = version
        entry["title"] = title
        entry["download_date"] = datetime.date.today().isoformat()
    else:
        entry = make_source_entry(key, voc_url, CONTENT_TYPE, "zip", title=title,
                                  version=version or None, description=_DESCRIPTION)
        entry["see_also"] = [VOC_PAGE, GPC_PAGE]
        entry["segments"] = list(DEFAULT_SEGMENTS)
        entry["extra_properties"] = list(EXTRA_PROPERTIES)
        entry["prefixes"] = dict(PREFIXES)
        entry["slots"] = "all"
        config.setdefault("sources", {})[key] = entry
        print(f"  Added source '{key}' to {config_file}")
    if kind == "gpc":
        entry["gpc_url"] = os.path.abspath(url)
    write_config(config, config_file)
    process_gs1_source(key, entry, config_file)
    return True


# ---------------------------------------------------------------------------
# Command line: a summary
# ---------------------------------------------------------------------------

def _main(argv):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("files", nargs="+",
                    help="gs1Voc.jsonld and/or a GPC JSON or XML download")
    ap.add_argument("--segments", nargs="*", default=DEFAULT_SEGMENTS)
    a = ap.parse_args(argv)
    for path in a.files:
        kind, data = _read_local(path)
        if kind == "gpc":
            gpc = parse_gpc(data)
            fbt, types, values, bc, unknown = build_fbt(gpc, a.segments)
            levels = collections.Counter(pv["annotations"]["gpc_level"] for pv in fbt.values())
            states = collections.Counter(pv["annotations"].get("gpc_state") for pv in fbt.values()
                                         if pv["annotations"]["gpc_level"] == "brick")
            attr = build_fbt_attributes(types, values, bc)
            print(f"GPC {gpc.version} ({gpc.language}): {dict(levels)}; "
                  f"bricks by state {dict(states)}; {len(types)} attribute types, "
                  f"{len(values)} values; GS1_FBT_Attribute {len(attr)}"
                  + (f"; unknown segments {unknown}" if unknown else ""))
        elif kind == "voc":
            voc = Vocabulary(data)
            classes, props, code_lists, extra = food_model(voc, EXTRA_PROPERTIES)
            nut = build_nutrients(voc, props)
            print(f"Web Vocabulary {voc.version}: {len(classes)} classes, "
                  f"{len(props)} properties ({len(extra)} extra), {len(nut)} nutrients, "
                  f"{len(code_lists)} code lists: "
                  + ", ".join(f"{local(c)} {len(voc.members[c])}" for c in code_lists))
        else:
            print(f"{path}: neither a GS1 Web Vocabulary nor a GPC file")


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    _main(sys.argv[1:])
