"""Open Food Facts taxonomies source for term_harvester.py.

Open Food Facts (OFF) keeps its controlled vocabularies as plain-text
taxonomy files in the taxonomies/ folder of its server repository
https://github.com/openfoodfacts/openfoodfacts-server: categories,
ingredients, additives, allergens, labels, NOVA groups, packaging and some
thirty more.  Each file is a set of entries separated by blank lines:

    < en:Dairies                     parent (by any of its names), 0 or more
    en:Yogurts, yoghurts, yoghourts  English name, then synonyms
    fr:Yaourts, yoghourts            one line per language (xx: = any language)
    wikidata:en: Q13317              property:language: value

The first name line gives the entry's id, OFF's "canonical tag id": its
language code and the name made into an id (lowercase, punctuation and spaces
to "-", accents removed for en, fr, es, ... as Product Opener does):
en:yogurts.  Blocks that start with synonyms: or stopwords: are matching aids,
not entries, and are skipped.

-a takes the word OFF (or OPEN_FOOD_FACTS), OFF_BEAUTY, OFF_PETFOOD or
OFF_PRODUCT (Open Beauty Facts, Open Pet Food Facts, Open Products Facts), the
GitHub URL of the taxonomies folder (tree/<branch>/taxonomies), or a saved
copy (the taxonomies folder of a clone, or a zip of it).  -f downloads the
files again, from the newest commit of the branch, into sources/{key}.zip
(taxonomies/<path> plus manifest.json with the commit).

Which files: Product Opener reads taxonomy <t> from taxonomies/<t>.txt and,
for the flavor (food, beauty, petfood, product), from taxonomies/<flavor>/<t>.txt
(food/categories.txt, food/ingredients.txt), both when both exist.  The
entry's flavor: (default food) picks the folder.

-c writes one source with one enum per taxonomy file, named from the key:

  OFF_Categories, OFF_Ingredients, OFF_Additives, OFF_Additives_Classes,
  OFF_Allergens, OFF_Labels, OFF_NOVA_Groups, OFF_Food_Groups, ...

(TAXONOMIES below; config enums: lists the taxonomies to build, by enum name
or taxonomy name, all when empty).  OFF builds some of its product fields from
several files (origins = countries + origins; ingredients = additives classes,
additives, minerals, vitamins, amino acids, nucleotides, other nutritional
substances + ingredients; packaging = materials + shapes + recycling +
preservation; traces = allergens); here each file stays its own enum and the
product field slots take the enums together (any_of).

Each value is keyed off_<taxonomy>:<canonical tag id>, an English id without
its en: (off_categories:yogurts) and any other language's with its code
(off_categories:fr:yaourts-a-boire),
the prefix being the taxonomy's Open Food Facts facet page
(https://world.openfoodfacts.org/category/) or, for taxonomies without facet
pages, OFF's taxonomy API (a stub: it returns JSON, not a web page).
title = English name (else the language-neutral xx: name, else the first
name), aliases = the other English and xx: names; other languages go to
extensions.locales.<lang> (title, aliases, description) for the entry's
locales: or the config's top-level locales:.  is_a = first parent in the same
file, mixins = the others; a parent in another taxonomy file (an origin under
a country, an ingredient under an additive class) is a broad_mappings link to
that file's value.  No value gets a meaning: OFF links to no OBO Foundry
ontology.

Properties: description:en -> description; comment:en -> comments;
wikipedia, web and other links -> see_also; wikidata -> exact_mappings wd:Q...;
foodex2_code -> exact_mappings foodex2:<code> (EFSA_FOODEX2 source);
gpc_category_code -> exact_mappings gpc:<code> (GS1 source); usda_ndb_code
(an SR Legacy NDB number) -> exact_mappings usda_ndb:<NDB number> (the USDA_FDC
and FOODON_REF sources' food keys),
usda_ndb_2_code, usda_ndb_3_code and usda_ndb_proxy_code -> close_mappings.
Properties that name entries of a taxonomy (additives_classes, food_groups,
origins, labels, allergens, ingredients_processing, packaging_materials,
opposite, ...) become annotations holding the keys of those entries.  Every
other property with language en or xx is kept as an annotation under its own
name (ciqual_food_code, vegan, e_number, efsa_evaluation, ...); properties in
other languages are left out (description is the exception, to locales).

include.concepts / minus.concepts name branches by value key (off_categories:dairies), applied at -c
per enum, like EFSA_FOODEX2's.

Licence: Open Food Facts states that its database is under the Open Database
License (ODbL 1.0) and its contents under the Database Contents License;
the taxonomy files sit in the server repository (code AGPL-3.0) with no
licence of their own.

Public API used by term_harvester.py:
    process_open_food_facts_source(key, source, config_file, locales=None)
    fetch_open_food_facts_source(key, source, config_file)
    match_open_food_facts(url, config_file)
"""

import collections
import datetime
import io
import json
import os
import re
import sys
import unicodedata
import urllib.error
import urllib.parse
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
from source_efsa_foodex2 import FOODEX2_PREFIX, filter_branches
from source_usda_fdc import NDB_PREFIX, NDB_PREFIX_URL

CONTENT_TYPE = "OFF"
REPO = "openfoodfacts/openfoodfacts-server"
REPO_PAGE = f"https://github.com/{REPO}"
DEFAULT_REF = "main"
TAXONOMY_PAGE = f"{REPO_PAGE}/tree/{DEFAULT_REF}/taxonomies"
WIKI_PAGE = "https://wiki.openfoodfacts.org/Global_taxonomies"
SITE = "https://world.openfoodfacts.org/"
API_STUB = SITE + "api/v2/taxonomy?tagtype={t}&tags="
LICENSE = "https://opendatacommons.org/licenses/odbl/1-0/"

# -a words -> (source key, flavor).
FLAVORS = {
    "OFF": ("OFF", "food"),
    "OPEN_FOOD_FACTS": ("OFF", "food"),
    "OFF_FOOD": ("OFF", "food"),
    "OFF_BEAUTY": ("OFF_BEAUTY", "beauty"),
    "OBF": ("OFF_BEAUTY", "beauty"),
    "OFF_PETFOOD": ("OFF_PETFOOD", "petfood"),
    "OPFF": ("OFF_PETFOOD", "petfood"),
    "OFF_PRODUCT": ("OFF_PRODUCT", "product"),
    "OPF": ("OFF_PRODUCT", "product"),
}
FLAVOR_SITES = {
    "food": "https://world.openfoodfacts.org/",
    "beauty": "https://world.openbeautyfacts.org/",
    "petfood": "https://world.openpetfoodfacts.org/",
    "product": "https://world.openproductsfacts.org/",
}

# Taxonomy name -> (facet page path or None, product field is a list,
# what the taxonomy holds).  Order: the order the enums are written in.
TAXONOMIES = collections.OrderedDict([
    ("categories", ("category", True, "product categories")),
    ("ingredients", ("ingredient", True, "ingredients")),
    ("additives", ("additive", True, "food additives (E numbers)")),
    ("additives_classes", (None, True, "functional classes of additives (colour, preservative, ...)")),
    ("allergens", ("allergen", True, "allergens (also used for traces)")),
    ("labels", ("label", True, "labels, certifications and claims")),
    ("nova_groups", ("nova-group", False, "NOVA food processing groups")),
    ("food_groups", ("food-group", True, "food groups")),
    ("ingredients_analysis", ("ingredients-analysis", True,
                              "ingredients analysis results (vegan, palm oil free, ...)")),
    ("ingredients_processing", (None, True, "processing that an ingredient underwent")),
    ("nutrients", (None, True, "nutrients of the nutrition facts table")),
    ("nutrient_levels", ("nutrient-level", True, "nutrient levels (fat in high quantity, ...)")),
    ("vitamins", ("vitamin", True, "vitamins")),
    ("minerals", ("mineral", True, "minerals")),
    ("amino_acids", ("amino-acid", True, "amino acids")),
    ("nucleotides", ("nucleotide", True, "nucleotides")),
    ("other_nutritional_substances", ("other-nutritional-substance", True,
                                      "other nutritional substances")),
    ("origins", ("origin", True, "origins of products and ingredients (regions, places)")),
    ("origins_adjectives", (None, True, "adjectives of origin")),
    ("countries", ("country", True, "countries")),
    ("languages", ("language", True, "languages")),
    ("packaging_materials", ("packaging-materials", True, "packaging materials")),
    ("packaging_shapes", ("packaging-shape", True, "packaging shapes")),
    ("packaging_recycling", ("packaging-recycling", True, "packaging recycling instructions")),
    ("preservation", (None, True, "preservation methods")),
    ("storage_conditions", ("storage-condition", True, "storage conditions")),
    ("periods_after_opening", ("period-after-opening", False, "periods after opening")),
    ("states", ("state", True, "states of a product page's completeness")),
    ("data_quality", ("data-quality", True, "data quality checks")),
    ("improvements", ("possible-improvement", True, "possible improvements")),
    ("misc", ("misc", True, "miscellaneous tags")),
    ("brands", ("brand", True, "brands")),
    ("units", (None, False, "units")),
    ("sizes", (None, False, "sizes")),
])

# Words that stay in capitals in enum names.
_UPPER_WORDS = {"nova": "NOVA"}

# OFF's product fields built from several taxonomy files (Config_off.pm and
# Tags.pm build_tags_taxonomy): slot name -> taxonomies, in OFF's order.
COMBINED_FIELDS = collections.OrderedDict([
    ("origins", ["origins", "countries"]),
    ("ingredients", ["ingredients", "additives_classes", "additives", "minerals", "vitamins",
                     "amino_acids", "nucleotides", "other_nutritional_substances"]),
    ("packaging", ["packaging_materials", "packaging_shapes", "packaging_recycling",
                   "preservation"]),
    ("traces", ["allergens"]),
])

# Where a parent of another file is looked for first (OFF combines these).
_LINKED = {
    "origins": ["countries"],
    "countries": ["origins"],
    "ingredients": COMBINED_FIELDS["ingredients"][1:],
    "packaging_materials": ["packaging_shapes", "packaging_recycling"],
    "packaging_shapes": ["packaging_materials", "packaging_recycling"],
    "packaging_recycling": ["packaging_materials", "packaging_shapes"],
}

# Properties whose values name entries of a taxonomy ("en:colour, en:..."):
# property -> taxonomy (None = the entry's own taxonomy).  Kept as
# annotations holding the keys of those entries.
REF_PROPERTIES = {
    "additives_classes": "additives_classes",
    "mandatory_additive_class": "additives_classes",
    "default_additive_class": "additives_classes",
    "food_groups": "food_groups",
    "origins": "origins",
    "origin": "origins",
    "country": "countries",
    "labels": "labels",
    "allergens": "allergens",
    "likely_allergens": "allergens",
    "ingredients": "ingredients",
    "ingredients_processing": "ingredients_processing",
    "packaging_materials": "packaging_materials",
    "packaging_shapes": "packaging_shapes",
    "storage_conditions": "storage_conditions",
    "opposite": None,
    "incompatible_with": None,
}

# Properties that are links to the same thing elsewhere: property ->
# (mapping slot, prefix, value pattern).
MAPPED_PROPERTIES = {
    "wikidata": ("exact_mappings", "wd", r"Q\d+"),
    "foodex2_code": ("exact_mappings", "foodex2", r"[A-Z0-9]{5}"),
    "gpc_category_code": ("exact_mappings", "gpc", r"\d{8}"),
    "usda_ndb_code": ("exact_mappings", NDB_PREFIX, r"\d+"),
    "usda_ndb_2_code": ("close_mappings", NDB_PREFIX, r"\d+"),
    "usda_ndb_3_code": ("close_mappings", NDB_PREFIX, r"\d+"),
    "usda_ndb_proxy_code": ("close_mappings", NDB_PREFIX, r"\d+"),
    "usda_ndb_proxy_2_code": ("close_mappings", NDB_PREFIX, r"\d+"),
}
MAPPING_PREFIXES = {
    "wd": "http://www.wikidata.org/entity/",       # as the E-number source
    "foodex2": FOODEX2_PREFIX,                     # as EFSA_FOODEX2 (placeholder)
    "gpc": "https://gs1.org/gpc/",                 # as GS1
    NDB_PREFIX: NDB_PREFIX_URL,                    # as USDA_FDC (usda_ndb:<NDB number>)
}

# Properties whose values are web links (see_also).
LINK_PROPERTIES = ("wikipedia", "wikipedia_url", "web", "website", "auth_url",
                   "efsa_evaluation_url")

# Product Opener's string normalization (Config_off.pm
# %string_normalization_for_lang): languages whose ids drop accents.
_UNACCENT_LANGS = {"en", "fr", "ca", "es", "it", "nl", "pt", "ro", "sk", "xx"}
_UNACCENT = str.maketrans("àáâãäåçèéêëìíîïñòóôõöùúûüýÿășțşţ",
                          "aaaaaaceeeeiiiinooooouuuuyyastst")
_PUNCT_RE = re.compile(r"[\s!\"#$%&'()*+,/:;<=>?@\[\\\]^_`{|}~¡¢£¤¥¦§¨©ª«¬®¯°±²³´µ¶·¸¹º»"
                       r"¼⅓½⅔¾¿×ˆ˜–—‘’‚“”„†‡•…‰‹›€™\t]")


def tag_id(lc, name):
    """Product Opener's get_string_id_for_lang (Store.pm): the id of a name."""
    s = unicodedata.normalize("NFC", name or "")
    s = s.replace("\u1E9E", "\u00DF").lower().replace(".", "-")
    if lc in _UNACCENT_LANGS:
        s = s.translate(_UNACCENT).replace("œ", "oe").replace("æ", "ae").replace("ß", "ss")
    s = re.sub(r"[\x00-\x1f\u200b]", "-", s)
    s = re.sub(r"&(quot|lt|gt);", "-", s)
    s = _PUNCT_RE.sub("-", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s


def _sanitize(line):
    """Product Opener's sanitize_taxonomy_line: a comma between digits or an
    escaped comma is part of the name (kept as U+201A until display)."""
    line = line.rstrip("\r\n").replace("\u2019", "'")
    line = re.sub(r"(\d),(\d)", "\\1\u201a\\2", line)
    line = line.replace("\\,", "\u201a")
    line = re.sub(r"\(((?:i|v|x)+)\)", r"\1", line, count=1, flags=re.IGNORECASE)
    return line.rstrip()


def _display(name):
    return name.replace("\u201a", ",").strip()


# ---------------------------------------------------------------------------
# Reading a taxonomy file
# ---------------------------------------------------------------------------

class Entry:
    __slots__ = ("taxonomy", "canon", "names", "parents", "props", "line", "file")

    def __init__(self, taxonomy, file, line):
        self.taxonomy = taxonomy
        self.file = file
        self.line = line
        self.canon = None
        self.names = collections.OrderedDict()   # lc -> [names]
        self.parents = []                         # [(lc, name)]
        self.props = collections.OrderedDict()   # (property, lc) -> value

    def first_name(self, *langs):
        for lc in langs:
            if self.names.get(lc):
                return self.names[lc][0]
        return None


_NAME_RE = re.compile(r"^(\w\w):\s*(.*)$")
_PARENT_RE = re.compile(r"^<\s*(\w\w):\s*(.*)$")
_PROP_RE = re.compile(r"^([a-z0-9_\-.]+):(\w\w):\s*(.*)$")


def parse_taxonomy(text, taxonomy, file=""):
    """Entries of one taxonomy file (text), in file order."""
    entries = []
    cur = None
    skip = False
    for n, raw in enumerate(text.splitlines(), 1):
        line = _sanitize(raw)
        if not line.strip():
            cur, skip = None, False
            continue
        if line.startswith("#") or skip:
            continue
        if line.startswith(("synonyms:", "stopwords:")):
            if cur is None:
                skip = True
            continue
        m = _PARENT_RE.match(line)
        if m:
            if cur is None:
                cur = Entry(taxonomy, file, n)
                entries.append(cur)
            cur.parents.append((m.group(1), m.group(2).strip()))
            continue
        m = _PROP_RE.match(line)
        if m and not _NAME_RE.match(line):
            if cur is not None and cur.canon:
                cur.props[(m.group(1), m.group(2))] = m.group(3).strip()
            continue
        m = _NAME_RE.match(line)
        if m:
            lc, rest = m.group(1), m.group(2)
            names = [x for x in re.split(r"\s*,\s*", rest.strip()) if x]
            if not names:
                continue
            if cur is None:
                cur = Entry(taxonomy, file, n)
                entries.append(cur)
            if cur.canon is None:
                cur.canon = f"{lc}:{tag_id(lc, names[0])}"
            cur.names.setdefault(lc, [])
            for x in names:
                if x not in cur.names[lc]:
                    cur.names[lc].append(x)
    return [e for e in entries if e.canon and e.canon.split(":", 1)[1]]


def merge_entries(entries):
    """Entries with the same canonical id (from the common and the flavor
    file, or defined twice) merged into the first, as Product Opener does."""
    out = collections.OrderedDict()
    for e in entries:
        if e.canon not in out:
            out[e.canon] = e
            continue
        f = out[e.canon]
        for lc, names in e.names.items():
            f.names.setdefault(lc, [])
            f.names[lc].extend(x for x in names if x not in f.names[lc])
        f.parents.extend(p for p in e.parents if p not in f.parents)
        for k, v in e.props.items():
            f.props.setdefault(k, v)
    return out


class Index:
    """lc:tagid of every name of every entry -> canonical id, per taxonomy."""

    def __init__(self):
        self.by_tax = {}

    def add(self, taxonomy, entries):
        ix = {}
        for e in entries.values():
            ix.setdefault(e.canon, e.canon)
        for e in entries.values():
            for lc, names in e.names.items():
                for x in names:
                    ix.setdefault(f"{lc}:{tag_id(lc, x)}", e.canon)
        self.by_tax[taxonomy] = ix

    def find(self, taxonomy, lc, name):
        ix = self.by_tax.get(taxonomy) or {}
        if re.match(r"^\w\w:", name):          # "en:fair-trade" written as an id
            lc, name = name[:2], name[3:]
        tid = tag_id(lc, name)
        for k in (f"{lc}:{tid}", f"xx:{tid}"):
            if k in ix:
                return ix[k]
        return None


# ---------------------------------------------------------------------------
# Building enums
# ---------------------------------------------------------------------------

def enum_name(key, taxonomy):
    words = [_UPPER_WORDS.get(w, w.capitalize()) for w in taxonomy.split("_")]
    return f"{key}_" + "_".join(words)


def prefix_name(taxonomy):
    return "off_" + taxonomy


def prefix_url(taxonomy, flavor="food"):
    site = FLAVOR_SITES.get(flavor, SITE)
    path = TAXONOMIES.get(taxonomy, (None,))[0]
    if path:
        return f"{site}{path}/"
    return site + API_STUB[len(SITE):].format(t=taxonomy)


def item_key(taxonomy, canon):
    """off_<taxonomy>:<tag id>.  English is the default language of a tag, so
    an en: canonical id loses its en: (off_categories:yogurts); any other
    language keeps its code (off_categories:fr:yaourts-a-boire, xx:, zz:).
    Tag ids hold no colon, so the two forms cannot clash."""
    if canon.startswith("en:"):
        canon = canon[3:]
    return f"{prefix_name(taxonomy)}:{canon}"


def _split_refs(value):
    return [x.strip() for x in re.split(r"\s*,\s*", value or "") if x.strip()]


def _uri(url):
    return urllib.parse.quote(url.strip(), safe=":/?#[]@!$&'()*+,;=%~")


class Builder:
    def __init__(self, taxonomies, flavor="food", langs=()):
        self.tax = taxonomies          # taxonomy -> OrderedDict canon -> Entry
        self.flavor = flavor
        self.langs = [l for l in langs if l != "en"]
        self.index = Index()
        for t, entries in taxonomies.items():
            self.index.add(t, entries)
        self.stats = collections.Counter()

    def resolve(self, taxonomy, lc, name, own_first=True):
        """(taxonomy, canon) of a parent or reference, own taxonomy first, then
        the files OFF combines with it, then any other file."""
        order = ([taxonomy] if own_first else []) + _LINKED.get(taxonomy, []) + \
            [t for t in self.tax if t != taxonomy and t not in _LINKED.get(taxonomy, [])]
        for t in order:
            c = self.index.find(t, lc, name)
            if c:
                return t, c
        return None, None

    def ref_keys(self, taxonomy, prop, value):
        target = REF_PROPERTIES[prop] or taxonomy
        out = []
        for v in _split_refs(value):
            t = target
            m = re.match(r"^([a-z_]+):(\w\w:.*)$", v)     # labels:en:fair-trade
            if m and m.group(1) in TAXONOMIES:
                t, v = m.group(1), m.group(2)
            m = re.match(r"^(\w\w):\s*(.*)$", v)
            lc, name = (m.group(1), m.group(2)) if m else ("en", v)
            c = None
            for t2 in [t] + _LINKED.get(t, []):
                c = self.index.find(t2, lc, name) if t2 in self.tax else None
                if c:
                    t = t2
                    break
            if c:
                out.append(item_key(t, c))
            else:
                out.append(v)
                self.stats["unresolved references"] += 1
        return out

    def make_pv(self, taxonomy, e):
        pv = {}
        title = e.first_name("en", "xx") or next(iter(e.names.values()))[0]
        pv["title"] = _display(title)
        aliases = []
        for lc in ("en", "xx"):
            for x in e.names.get(lc, []):
                d = _display(x)
                if d.lower() != pv["title"].lower() and d.lower() not in (a.lower() for a in aliases):
                    aliases.append(d)
        if aliases:
            pv["aliases"] = aliases
        desc = e.props.get(("description", "en")) or e.props.get(("description", "xx"))
        if desc:
            pv["description"] = desc
        comment = e.props.get(("comment", "en"))
        if comment:
            pv["comments"] = [comment]
        # parents
        same, other, unresolved = [], [], []
        for lc, name in e.parents:
            t, c = self.resolve(taxonomy, lc, name)
            if c is None:
                unresolved.append(f"{lc}:{name}")
                self.stats["unresolved parents"] += 1
            elif t == taxonomy:
                if c != e.canon and c not in same:
                    same.append(c)
            else:
                k = item_key(t, c)
                if k not in other:
                    other.append(k)
        if same:
            pv["is_a"] = item_key(taxonomy, same[0])
            if len(same) > 1:
                pv["mixins"] = [item_key(taxonomy, c) for c in same[1:]]
        maps = collections.OrderedDict()
        if other:
            maps["broad_mappings"] = list(other)
        see_also, ann = [], collections.OrderedDict()
        for (prop, lc), value in e.props.items():
            if prop in ("description", "comment") or not value:
                continue
            if prop in MAPPED_PROPERTIES and lc in ("en", "xx"):
                slot, pfx, pat = MAPPED_PROPERTIES[prop]
                for v in _split_refs(value):
                    v = v.strip()
                    if re.fullmatch(pat, v):
                        maps.setdefault(slot, [])
                        k = f"{pfx}:{v}"
                        if k not in maps[slot]:
                            maps[slot].append(k)
                    else:
                        ann.setdefault(prop, value)
                continue
            if prop in LINK_PROPERTIES and lc in ("en", "xx"):
                if re.match(r"^https?://", value):
                    see_also.append(_uri(value))
                    continue
            if lc not in ("en", "xx"):
                continue
            if prop in REF_PROPERTIES:
                ann[prop] = self.ref_keys(taxonomy, prop, value)
                continue
            ann[prop] = value
        if unresolved:
            ann["off_parents_not_found"] = unresolved
        if see_also:
            pv["see_also"] = see_also
        for slot in ("exact_mappings", "close_mappings", "broad_mappings"):
            if maps.get(slot):
                pv[slot] = maps[slot]
        if ann:
            pv["annotations"] = dict(ann)
        return pv

    def build(self, taxonomy):
        """{key: pv} in tree order: each value after its is_a parent, children
        in file order."""
        entries = self.tax[taxonomy]
        pvs = {}
        for e in entries.values():
            pvs[item_key(taxonomy, e.canon)] = self.make_pv(taxonomy, e)
        kids = collections.defaultdict(list)
        roots = []
        for k, pv in pvs.items():
            p = pv.get("is_a")
            if p and p in pvs:
                kids[p].append(k)
            else:
                roots.append(k)
        out, seen = {}, set()

        def walk(k):
            stack = [k]
            while stack:
                x = stack.pop()
                if x in seen:
                    continue
                seen.add(x)
                out[x] = pvs[x]
                stack.extend(reversed(kids.get(x, [])))

        for r in roots:
            walk(r)
        for k in pvs:            # cycles by is_a
            if k not in seen:
                walk(k)
        return out

    def locales(self, taxonomy, ename, pvs):
        """{lang: {key: {title, aliases, description}}} for the languages asked."""
        out = {}
        entries = self.tax[taxonomy]
        for lang in self.langs:
            lp = {}
            for e in entries.values():
                k = item_key(taxonomy, e.canon)
                if k not in pvs or not e.names.get(lang):
                    continue
                names = [_display(x) for x in e.names[lang]]
                d = {"title": names[0]}
                if len(names) > 1:
                    d["aliases"] = names[1:]
                desc = e.props.get(("description", lang))
                if desc:
                    d["description"] = desc
                lp[k] = d
            if lp:
                out[lang] = lp
        return out


def _enum_description(taxonomy, files, flavor):
    path, multi, what = TAXONOMIES[taxonomy]
    src = " + ".join(f"taxonomies/{f}" for f in files)
    page = (f"Each key's prefix opens the value's Open Food Facts page ({prefix_url(taxonomy, flavor)}<key>)."
            if path else
            f"Open Food Facts has no web page per {taxonomy.replace('_', ' ')} value; the "
            "key's prefix is a stub that opens the value in OFF's taxonomy API (JSON).")
    return (f"Open Food Facts taxonomy of {what} ({src}), keyed "
            f"off_{taxonomy}:<OFF canonical tag id, without en: for English ones>, under its parents by is_a "
            f"(other parents in the same file as mixins, parents in other OFF "
            f"taxonomies as broad_mappings). {page}")


def build_slots_and_class(key, enums_built, flavor):
    """One slot per OFF product field (off_<taxonomy>, multivalued where OFF
    keeps a list), taking the enum, or the enums OFF combines for the field
    (any_of); and one class holding them all."""
    slots = collections.OrderedDict()
    for t, ename in enums_built.items():
        path, multi, what = TAXONOMIES[t]
        name = prefix_name(t) if key == "OFF" else f"{key.lower()}_{t}"
        parts = [x for x in COMBINED_FIELDS.get(t, [t]) if x in enums_built]
        s = {"name": name, "title": f"Open Food Facts {t.replace('_', ' ')}",
             "description": f"Open Food Facts {what} of a product.",
             "multivalued": multi}
        if len(parts) > 1:
            s["any_of"] = [{"range": enums_built[x]} for x in parts]
            s["comments"] = ["Open Food Facts builds this field's taxonomy from "
                             + ", ".join(f"taxonomies/{x}.txt" for x in parts)
                             + "; here each file is its own enum."]
        else:
            s["range"] = ename
        slots[name] = s
    for field, parts in COMBINED_FIELDS.items():
        if field in enums_built:
            continue
        parts = [x for x in parts if x in enums_built]
        if not parts:
            continue
        name = f"off_{field}" if key == "OFF" else f"{key.lower()}_{field}"
        s = {"name": name, "title": f"Open Food Facts {field}",
             "description": f"Open Food Facts {field} of a product.",
             "multivalued": True}
        if len(parts) > 1:
            s["any_of"] = [{"range": enums_built[x]} for x in parts]
        else:
            s["range"] = enums_built[parts[0]]
        if field == "traces":
            s["description"] = ("Allergens a product may contain as traces; Open "
                                "Food Facts' traces taxonomy is its allergens taxonomy.")
        slots[name] = s
    cname = "".join(w.capitalize() if not w.isupper() else w for w in key.split("_")) + "Product"
    cls = {cname: {"name": cname,
                   "title": "Open Food Facts product" if key == "OFF" else f"{key} product",
                   "description": ("A product as Open Food Facts describes it, with a "
                                   "slot for each taxonomy-based field."),
                   "slots": list(slots)}}
    return dict(slots), cls


# ---------------------------------------------------------------------------
# Reading the stored files
# ---------------------------------------------------------------------------

def files_for(taxonomy, flavor, available):
    """Product Opener's get_files_for_taxonomy: the common file and the
    flavor's file, those that exist."""
    out = []
    for f in (f"{taxonomy}.txt", f"{flavor}/{taxonomy}.txt"):
        if f in available:
            out.append(f)
    return out


def read_store(zip_path):
    """({relative path under taxonomies/: text}, manifest) from sources/{key}.zip."""
    files, manifest = {}, {}
    with zipfile.ZipFile(zip_path) as z:
        for n in z.namelist():
            if n == "manifest.json":
                manifest = json.loads(z.read(n).decode("utf-8"))
            elif n.startswith("taxonomies/") and n.endswith(".txt"):
                files[n[len("taxonomies/"):]] = z.read(n).decode("utf-8")
    return files, manifest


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


def _wanted(key, enums):
    if not enums:
        return list(TAXONOMIES), []
    want = [str(x) for x in enums]
    by_name = {enum_name(key, t): t for t in TAXONOMIES}
    out, unknown = [], []
    for w in want:
        t = w if w in TAXONOMIES else by_name.get(w)
        if t:
            if t not in out:
                out.append(t)
        else:
            unknown.append(w)
    return [t for t in TAXONOMIES if t in out], unknown


def process_open_food_facts_source(key, source, config_file=MENU_CONFIG, locales=None):
    """Write sources/{key}.yaml from sources/{key}.zip."""
    zip_path = f"sources/{key}.zip"
    if not os.path.exists(zip_path):
        print(f"  Skipping {key}: {zip_path} not found - run -f {key} first", file=sys.stderr)
        return
    files, manifest = read_store(zip_path)
    flavor = source.get("flavor") or manifest.get("flavor") or "food"
    wanted, unknown = _wanted(key, source.get("enums"))
    if unknown:
        print(f"  {key}: enums: entries that name no Open Food Facts taxonomy: "
              + ", ".join(unknown), file=sys.stderr)
    # Every taxonomy is read (for parents and references); enums are built
    # for the wanted ones.
    tax, used_files = collections.OrderedDict(), {}
    for t in TAXONOMIES:
        fs = files_for(t, flavor, files)
        if not fs:
            continue
        entries = []
        for f in fs:
            entries.extend(parse_taxonomy(files[f], t, f))
        tax[t] = merge_entries(entries)
        used_files[t] = fs
    if not tax:
        print(f"  Error: {zip_path} holds no Open Food Facts taxonomy file", file=sys.stderr)
        return
    langs = _locales(source, locales, config_file)
    b = Builder(tax, flavor, langs)
    include = keys_from_minus((source.get("include") or {}).get("concepts"))
    minus = keys_from_minus((source.get("minus") or {}).get("concepts"))
    enums, built, loc, counts = {}, collections.OrderedDict(), {}, {}
    unknown_all = None
    for t in wanted:
        if t not in tax:
            continue
        ename = enum_name(key, t)
        pvs = b.build(t)
        if include or minus:
            pvs, unk = filter_branches(pvs, include, minus)
            unknown_all = set(unk) if unknown_all is None else unknown_all & set(unk)
            if not pvs:
                continue
        enums[ename] = {
            "title": f"Open Food Facts {t.replace('_', ' ')}",
            "description": _enum_description(t, used_files[t], flavor),
            "permissible_values": pvs,
        }
        built[t] = ename
        counts[ename] = len(pvs)
        for lang, lp in b.locales(t, ename, pvs).items():
            loc.setdefault(lang, {})[ename] = {"permissible_values": lp}
    if unknown_all:
        print(f"  {key}: include/minus concepts that match no value: "
              + ", ".join(sorted(unknown_all)), file=sys.stderr)
    if not enums:
        print(f"  Error: {key}: no enum left to write, so sources/{key}.yaml was not written",
              file=sys.stderr)
        return
    version = str(source.get("version") or _version(manifest) or "")
    prefixes = {prefix_name(t): prefix_url(t, flavor) for t in tax}
    prefixes.update(MAPPING_PREFIXES)
    prefixes.update({k: v for k, v in (source.get("prefixes") or {}).items() if k in prefixes})
    slots, classes = build_slots_and_class(key, built, flavor)
    schema = make_config_schema(
        id=(source.get("reachable_from") or {}).get("source_ontology") or TAXONOMY_PAGE,
        name=key,
        title=source.get("title") or _title(manifest, flavor),
        description=source.get("description") or _DESCRIPTION,
        version=version,
        license=LICENSE,
        prefixes=prefixes,
        enums=enums,
        slots=slots,
        classes=classes,
    )
    schema["see_also"] = [WIKI_PAGE, _commit_page(manifest) or TAXONOMY_PAGE]
    if loc:
        sid = schema["id"]
        schema["extensions"] = {"locales": {"tag": "locales", "value": {
            lang: {"id": sid, "name": key, "version": version, "in_language": lang,
                   "enums": e} for lang, e in loc.items()}}}
    with open(f"sources/{key}.yaml", "w", encoding="utf-8") as f:
        yaml.dump(schema, f, Dumper=IndentedDumper, default_flow_style=False,
                  sort_keys=False, allow_unicode=True)
    total = sum(counts.values())
    log_extraction(key, doc_detail=f"{len(enums)} taxonomies {version}".strip(), count=total)
    for k in ("unresolved parents", "unresolved references"):
        if b.stats[k]:
            print(f"  {key}: {b.stats[k]} {k} (kept in annotations)")


def _version(manifest):
    d, sha = manifest.get("date"), manifest.get("sha")
    if d and sha:
        return f"{d[:10]} ({sha[:7]})"
    return d or ""


def _commit_page(manifest):
    sha = manifest.get("sha")
    return f"{REPO_PAGE}/tree/{sha}/taxonomies" if sha else None


def _title(manifest, flavor="food"):
    name = {"food": "Open Food Facts", "beauty": "Open Beauty Facts",
            "petfood": "Open Pet Food Facts", "product": "Open Products Facts"}.get(flavor, "Open Food Facts")
    v = _version(manifest)
    return f"{name} taxonomies" + (f" {v}" if v else "")


_DESCRIPTION = (
    "The controlled vocabularies of Open Food Facts (categories, ingredients, "
    "additives, allergens, labels, NOVA groups, packaging, origins and more), "
    "one enum per taxonomy file of the openfoodfacts-server repository, with "
    "OFF's hierarchy, names, synonyms, translations and properties. Open Food "
    "Facts states that its database is available under the Open Database "
    "License (ODbL 1.0) and its individual contents under the Database Contents "
    "License; the taxonomy files themselves state no licence.")


# ---------------------------------------------------------------------------
# Fetch (-f) and add (-a)
# ---------------------------------------------------------------------------

def _get(url, accept=None):
    headers = dict(BROWSER_HEADERS)
    if accept:
        headers["Accept"] = accept
    req = urllib.request.Request(url, headers=headers)
    return urllib.request.urlopen(req, timeout=120).read()


def _api(path):
    return json.loads(_get(f"https://api.github.com/repos/{REPO}/{path}",
                           "application/vnd.github+json").decode("utf-8"))


def _raw(ref, path):
    """Text of taxonomies/<path> at ref, following a symlink (raw GitHub
    gives a symlink's target path); None when the file is not there."""
    for _ in range(3):
        try:
            text = _get(f"https://raw.githubusercontent.com/{REPO}/{ref}/taxonomies/{path}").decode("utf-8")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise
        t = text.strip()
        if "\n" not in t and t.endswith(".txt") and len(t) < 200:
            path = os.path.normpath(os.path.join(os.path.dirname(path), t))
            continue
        return text
    return None


def download(ref, flavor):
    """({path: text}, manifest) of the taxonomy files at the newest commit of
    ref (branch, tag or commit).  The commit comes from GitHub's API; when
    the API cannot be reached the files are read from the branch itself and
    the manifest records the download date instead of the commit."""
    sha, date = None, ""
    try:
        c = _api(f"commits/{urllib.parse.quote(ref)}")
        sha = c["sha"]
        date = ((c.get("commit") or {}).get("committer") or {}).get("date", "")
    except Exception as e:
        print(f"  GitHub API not reached ({e}); reading {ref} without its commit id",
              file=sys.stderr)
    at = sha or ref
    files = {}
    for t in TAXONOMIES:
        for rel in (f"{t}.txt", f"{flavor}/{t}.txt"):
            text = _raw(at, rel)
            if text is not None:
                files[rel] = text
    if not files:
        raise ValueError(f"no taxonomy files found at {REPO} {at}")
    manifest = {"repository": REPO_PAGE, "ref": ref, "flavor": flavor, "files": sorted(files),
                "downloaded": datetime.date.today().isoformat()}
    if sha:
        manifest.update(sha=sha, date=date)
    else:
        manifest["date"] = manifest["downloaded"]
    return files, manifest


def read_local(path, flavor):
    """({path: text}, manifest) from a saved taxonomies folder (or a clone's
    root) or a zip of it."""
    files = {}
    if os.path.isdir(path):
        root = os.path.join(path, "taxonomies") if os.path.isdir(os.path.join(path, "taxonomies")) else path
        for t in TAXONOMIES:
            for rel in (f"{t}.txt", f"{flavor}/{t}.txt"):
                p = os.path.join(root, rel)
                if os.path.isfile(p):
                    with open(p, encoding="utf-8") as f:
                        files[rel] = f.read()
    elif zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            if "manifest.json" in names:
                fs, m = read_store(path)
                return fs, m
            for n in names:
                m = re.search(r"(?:^|/)taxonomies/(.+\.txt)$", n)
                if m:
                    files[m.group(1)] = z.read(n).decode("utf-8")
    manifest = {"repository": REPO_PAGE, "source": os.path.abspath(path), "flavor": flavor,
                "files": sorted(files), "date": datetime.datetime.fromtimestamp(
                    os.path.getmtime(path)).date().isoformat()}
    manifest.update(_git_commit(path))
    return files, manifest


def _git_commit(path):
    """{sha, date} of the checked-out commit when path is in a git clone."""
    import subprocess
    d = path if os.path.isdir(path) else os.path.dirname(os.path.abspath(path))
    try:
        out = subprocess.run(["git", "-C", d, "log", "-1", "--format=%H %cI"],
                             capture_output=True, text=True, timeout=30).stdout.split()
    except Exception:
        return {}
    return {"sha": out[0], "date": out[1]} if len(out) == 2 else {}


def store(files, manifest, zip_path):
    os.makedirs(os.path.dirname(zip_path) or ".", exist_ok=True)
    tmp = zip_path + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", json.dumps(manifest, indent=2))
        for rel, text in sorted(files.items()):
            z.writestr(f"taxonomies/{rel}", text)
    os.replace(tmp, zip_path)


def _ref_of(url):
    m = re.match(rf"^https?://github\.com/{re.escape(REPO)}/tree/([^/]+)/taxonomies/?$", url or "",
                 re.IGNORECASE)
    return m.group(1) if m else None


def fetch_open_food_facts_source(key, source, config_file=MENU_CONFIG):
    url = (source.get("reachable_from") or {}).get("source_ontology") or TAXONOMY_PAGE
    flavor = source.get("flavor") or "food"
    zip_path = f"sources/{key}.zip"
    ref = _ref_of(url)
    try:
        if ref:
            files, manifest = download(source.get("ref") or ref, flavor)
        elif os.path.exists(url):
            files, manifest = read_local(url, flavor)
        else:
            print(f"  {key}: {url} is not the openfoodfacts-server taxonomies folder; "
                  f"keeping {zip_path}", file=sys.stderr)
            files = None
    except Exception as e:
        print(f"  Error fetching Open Food Facts taxonomies: {e}\n  Clone or download "
              f"{TAXONOMY_PAGE} and run -a with the folder's path.", file=sys.stderr)
        files = None
    if files:
        store(files, manifest, zip_path)
        update_source_config(key, {"download_date": datetime.date.today().isoformat(),
                                   "version": _version(manifest)}, config_file)
        source = dict(source, version=_version(manifest))
    process_open_food_facts_source(key, source, config_file)


def _is_local_taxonomies(path):
    if os.path.isdir(path):
        root = os.path.join(path, "taxonomies") if os.path.isdir(os.path.join(path, "taxonomies")) else path
        return all(os.path.isfile(os.path.join(root, f)) for f in ("additives.txt", "allergens.txt"))
    if os.path.isfile(path) and zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            return any(re.search(r"(?:^|/)taxonomies/allergens\.txt$", n) for n in z.namelist())
    return False


def match_open_food_facts(url, config_file=MENU_CONFIG):
    """Return True if url names the Open Food Facts taxonomies (a word, the
    GitHub taxonomies folder URL, or a saved copy) and was handled."""
    url = url.strip()
    word = url.upper()
    local = not word in FLAVORS and _is_local_taxonomies(url)
    ref = _ref_of(url)
    if not (word in FLAVORS or ref or local):
        return False
    key, flavor = FLAVORS.get(word, ("OFF", "food"))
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
    try:
        if local:
            files, manifest = read_local(url, flavor)
        else:
            files, manifest = download(ref or DEFAULT_REF, flavor)
    except Exception as e:
        print(f"  Error fetching Open Food Facts taxonomies: {e}\n  Clone or download "
              f"{TAXONOMY_PAGE} and run -a with the folder's path.", file=sys.stderr)
        return True
    store(files, manifest, zip_path)
    print(f"  Stored {len(files)} Open Food Facts taxonomy files in {zip_path}")
    if key in (config.get("sources") or {}):
        entry = config["sources"][key]
    else:
        source_url = TAXONOMY_PAGE if (local or not ref) else url
        entry = make_source_entry(key, source_url, CONTENT_TYPE, "zip",
                                  title=_title(manifest, flavor),
                                  version=_version(manifest) or None,
                                  description=_DESCRIPTION)
        entry["see_also"] = WIKI_PAGE
        entry["flavor"] = flavor
        entry["slots"] = "all"
        entry["enums"] = [enum_name(key, t) for t in TAXONOMIES
                          if files_for(t, flavor, files)]
        config.setdefault("sources", {})[key] = entry
        write_config(config, config_file)
        print(f"  Added source '{key}' to {config_file}")
    process_open_food_facts_source(key, entry, config_file)
    return True


# ---------------------------------------------------------------------------
# Command line: a summary of a taxonomies folder or zip
# ---------------------------------------------------------------------------

def _main(argv):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("path", help="taxonomies folder, a clone of the repository, or sources/OFF.zip")
    ap.add_argument("--flavor", default="food")
    a = ap.parse_args(argv)
    files, manifest = (read_store(a.path) if zipfile.is_zipfile(a.path) and
                       "manifest.json" in zipfile.ZipFile(a.path).namelist()
                       else read_local(a.path, a.flavor))
    tax = collections.OrderedDict()
    for t in TAXONOMIES:
        fs = files_for(t, a.flavor, files)
        if fs:
            entries = []
            for f in fs:
                entries.extend(parse_taxonomy(files[f], t, f))
            tax[t] = merge_entries(entries)
    b = Builder(tax, a.flavor)
    for t in tax:
        pvs = b.build(t)
        roots = sum(1 for pv in pvs.values() if not pv.get("is_a"))
        mix = sum(1 for pv in pvs.values() if pv.get("mixins"))
        print(f"  {enum_name('OFF', t):40} {len(pvs):6} values, {roots} roots, {mix} with mixins")
    print(f"  {b.stats['unresolved parents']} parents and "
          f"{b.stats['unresolved references']} references not found")


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    _main(sys.argv[1:])
