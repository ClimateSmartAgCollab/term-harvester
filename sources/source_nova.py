"""NOVA food classification (NOVA) source for term_harvester.py.

NOVA sorts foods into four groups by the extent and purpose of the
industrial processing they have been through (Monteiro et al., University of
Sao Paulo NUPENS):

    1  Unprocessed or minimally processed foods
    2  Processed culinary ingredients
    3  Processed foods
    4  Ultra-processed foods

There is no machine-readable release of NOVA from its authors, so the four
groups, their descriptions, examples and processes are written into this
module (GROUPS), in Term Harvester's own words, from the authors' papers:

    Monteiro CA, Cannon G, Levy RB, et al. (2019) Ultra-processed foods:
    what they are and how to identify them.  Public Health Nutrition 22(5),
    936-941.  https://doi.org/10.1017/S1368980018003762
    Monteiro CA, Cannon G, Moubarac J-C, et al. (2018) The UN Decade of
    Nutrition, the NOVA food classification and the trouble with
    ultra-processing.  Public Health Nutrition 21(1), 5-17.
    https://doi.org/10.1017/S1368980017000234

Names in other languages come from Open Food Facts' NOVA taxonomy,
taxonomies/nova_groups.txt in openfoodfacts/openfoodfacts-server (OFF_URL).
-a NOVA and -f store that file in sources/{key}.zip; -c reads it when it is
there (English only otherwise).  The file's "Not applicable" and "Unknown"
entries are Open Food Facts' own product states, not NOVA groups, and are
left out.

Values (one enum, NOVA, in group order, no hierarchy):

    key           nova:<group number> (nova:1 ... nova:4).  NOVA has no page
                  per group, so the nova: prefix is a stub under this
                  repository (NOVA_PREFIX, as INFOODS's) until one is chosen;
                  the entry's prefixes: nova: overrides it.
    title         the group's name (Monteiro et al. 2019)
    description   what the group holds and the processes it allows
    examples      foods the authors name for the group
    aliases       other English names (the 2016-2018 papers', Open Food
                  Facts')
    exact_mappings  the Open Food Facts nova_groups tag, without the "en:"
                  locale prefix (English is the default)
                  (off_nova_groups:4-ultra-processed-food-and-drink-products;
                  prefix OFF_PREFIX, Open Food Facts' NOVA group pages)
    annotations   nova_group: the group number (an integer, as Open Food
                  Facts' nova_group field holds it)
    see_also      the papers' DOIs (on the enum and the source)

No value has a meaning: NOVA's groups are not terms of an OBO Foundry
ontology (FoodOn has no NOVA classes).

Other languages: for each language in the entry's locales: (else the ones
-c passes, else the config file's top-level locales:) that Open Food Facts
names the groups in, -c writes extensions.locales.<lang> with the group's
title in that language (the "N - " number in front dropped) and its other
names there as aliases.

Public API used by term_harvester.py:
    process_nova_source(key, source, config_file=MENU_CONFIG, locales=None)
    fetch_nova_source(key, source, config_file=MENU_CONFIG)
    match_nova(url, config_file=MENU_CONFIG)
"""

import datetime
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
    log_extraction,
    make_config_schema,
    make_source_entry,
    update_source_config,
    write_config,
)

CONTENT_TYPE = "NOVA"
DEFAULT_KEY = "NOVA"
OFF_URL = ("https://raw.githubusercontent.com/openfoodfacts/"
           "openfoodfacts-server/main/taxonomies/nova_groups.txt")
OFF_PAGE = ("https://github.com/openfoodfacts/openfoodfacts-server/blob/main/"
            "taxonomies/nova_groups.txt")
_ZIP_MEMBER = "nova_groups.txt"

# STUB: NOVA has no web page per group, so nova: is a stub prefix under this
# repository, as source_infoods.py and source_usda_fdc.py do, until one is
# chosen (or a project's config sets prefixes: nova:).
STUB = "https://github.com/ClimateSmartAgCollab/term-harvester/"
NOVA_PREFIX = STUB + "NOVA/"
# Open Food Facts' page for the products of one NOVA group tag.  The local
# part leaves out the "en:" of Open Food Facts' own tag ids, English being the
# default locale (Damion, 2026-12-30).
OFF_PREFIX = "https://world.openfoodfacts.org/nova-group/"
PREFIXES = {"nova": NOVA_PREFIX, "off_nova_groups": OFF_PREFIX}

PAPERS = [
    "https://doi.org/10.1017/S1368980018003762",   # Monteiro et al. 2019
    "https://doi.org/10.1017/S1368980017000234",   # Monteiro et al. 2018
]

_DESCRIPTION = (
    "NOVA food classification: four groups of foods by the extent and "
    "purpose of the industrial processing they have been through, from "
    "unprocessed or minimally processed foods to ultra-processed foods "
    "(Monteiro et al., University of Sao Paulo).")

_LICENCE = (
    "Group descriptions and examples written for Term Harvester from "
    "Monteiro et al. 2019 and 2018 (Public Health Nutrition); names in other "
    "languages from Open Food Facts' nova_groups taxonomy "
    "(openfoodfacts-server repository, AGPL-3.0; Open Food Facts data is "
    "under the Open Database License)")

# The four groups.  off_tag is Open Food Facts' tag for the group (its
# English name, lower-cased, runs of other characters as "-", without the
# "en:" locale prefix of Open Food Facts' own ids);
# -c checks it
# against the stored taxonomy file when there is one.
GROUPS = [
    {
        "number": 1,
        "title": "Unprocessed or minimally processed foods",
        "aliases": [],
        "off_tag": "1-unprocessed-or-minimally-processed-foods",
        "description": (
            "Edible parts of plants (seeds, fruits, leaves, stems, roots), of "
            "animals (muscle, offal, eggs, milk), fungi and algae, and water, "
            "once separated from nature (unprocessed), and these foods "
            "altered by processes that keep them close to their natural "
            "state (minimally processed): removal of inedible or unwanted "
            "parts, drying, crushing, grinding, fractioning, filtering, "
            "roasting, boiling, non-alcoholic fermentation, pasteurization, "
            "refrigeration, chilling, freezing, placing in containers and "
            "vacuum-packaging.  None of these processes adds salt, sugar, "
            "oils, fats or other food substances to the food.  Their purpose "
            "is to make the food last longer, to allow it to be stored, or to "
            "make its preparation easier or more varied."),
        "examples": [
            "fresh, chilled, frozen or dried fruits and vegetables",
            "grains such as rice, wheat and corn",
            "beans, lentils, chickpeas and other legumes",
            "fresh, chilled or frozen meat, poultry, fish and seafood",
            "eggs",
            "pasteurized or powdered milk; plain yoghurt",
            "nuts and seeds without added salt or sugar",
            "dried herbs and spices",
            "flours, grits and pasta made from flour and water",
            "tea, coffee and drinking water",
        ],
    },
    {
        "number": 2,
        "title": "Processed culinary ingredients",
        "aliases": [],
        "off_tag": "2-processed-culinary-ingredients",
        "description": (
            "Substances obtained directly from group 1 foods or from nature "
            "by processes such as pressing, refining, grinding, milling and "
            "drying, used in homes and restaurants to prepare, season and "
            "cook group 1 foods and rarely eaten on their own.  They may hold "
            "additives that keep the product's original properties, such as "
            "antioxidants in vegetable oil or anti-caking agents in salt.  "
            "Products made of two group 2 items, such as salted butter, stay "
            "in this group."),
        "examples": [
            "vegetable oils pressed from seeds, nuts or fruits",
            "butter and lard",
            "sugar and molasses from cane or beet",
            "honey extracted from combs and syrup from maple trees",
            "starches extracted from corn and other plants",
            "salt mined or from seawater",
            "vinegar",
        ],
    },
    {
        "number": 3,
        "title": "Processed foods",
        "aliases": [],
        "off_tag": "3-processed-foods",
        "description": (
            "Relatively simple products made by adding salt, sugar, oil or "
            "other group 2 substances to group 1 foods, by preservation or "
            "cooking methods and, for breads and cheese, non-alcoholic "
            "fermentation.  Most have two or three ingredients and are "
            "recognizable as modified versions of group 1 foods.  Their "
            "purpose is to make group 1 foods last longer or to change their "
            "taste.  Beer, cider and wine, made by alcoholic fermentation of "
            "group 1 foods, are also in this group."),
        "examples": [
            "canned or bottled vegetables and legumes in brine",
            "salted or sugared nuts and seeds",
            "salted, dried, cured or smoked meats and fish",
            "canned fish",
            "fruits in syrup",
            "cheeses",
            "freshly made, unpackaged breads",
            "beer, cider and wine",
        ],
    },
    {
        "number": 4,
        "title": "Ultra-processed foods",
        "aliases": ["Ultra-processed food and drink products"],
        "off_tag": "4-ultra-processed-food-and-drink-products",
        "description": (
            "Formulations of ingredients, mostly of exclusive industrial "
            "use, made by a series of industrial processes (hence "
            "ultra-processed), many needing sophisticated equipment and "
            "technology: fractioning whole foods into substances, chemical "
            "modification of some of these (such as hydrogenation and "
            "hydrolysis), and assembling modified and unmodified food "
            "substances by techniques such as extrusion, moulding and "
            "pre-frying, often with additives that make the product "
            "palatable or attractive (flavours, colours, emulsifiers, "
            "non-sugar sweeteners) and in sophisticated packaging.  Group 1 "
            "foods are a small part of them or absent.  They are identified "
            "by food substances never or rarely used in kitchens (such as "
            "high-fructose corn syrup, hydrogenated or interesterified oils, "
            "hydrolysed proteins, soy protein isolate, maltodextrin, invert "
            "sugar) or by classes of these cosmetic additives in their "
            "ingredient lists.  Distilled alcoholic drinks are also in this "
            "group."),
        "examples": [
            "carbonated soft drinks and energy drinks",
            "sweet or savoury packaged snacks",
            "ice cream, chocolate and confectionery",
            "mass-produced packaged breads and buns, cookies, pastries and "
            "cakes",
            "margarines and other spreads",
            "breakfast cereals, cereal and energy bars",
            "fruit yoghurts and fruit drinks",
            "pre-prepared pies, pasta and pizza dishes",
            "poultry and fish nuggets and sticks, sausages, burgers, hot dogs "
            "and other reconstituted meat products",
            "powdered and packaged instant soups, noodles and desserts",
            "infant formulas",
            "whisky, gin, rum, vodka and other distilled alcoholic drinks",
        ],
    },
]


# ---------------------------------------------------------------------------
# Open Food Facts taxonomy
# ---------------------------------------------------------------------------

_NUMBER_RE = re.compile(r"^\s*(\d)\s*-\s*")


def _slug(name):
    """A name lower-cased, every run of characters other than letters and
    digits as one "-"."""
    return re.sub(r"[^0-9a-z]+", "-", name.lower()).strip("-")


def off_tag(name):
    """Open Food Facts' tag for an English name, without its "en:" locale
    prefix: the name lower-cased, runs of other characters as "-"
    (4-ultra-processed-food-and-drink-products)."""
    return _slug(name)


def parse_off_taxonomy(text):
    """{group number: {lang: [names]}} from Open Food Facts' nova_groups.txt.

    Entries are blocks of "lang: name, name, ..." lines between blank lines;
    a block is a NOVA group when its English line's first name starts with
    "<n> - ".  Bare numbers (synonyms Open Food Facts keeps for matching) and
    repeats are dropped, and the "<n> - " number is taken off each name."""
    groups = {}
    for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n")):
        names = {}
        for line in block.split("\n"):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            # A language line; property lines (wikidata:en: Q...) don't match.
            m = re.match(r"^([a-z]{2,3}(?:[-_][a-z]+)?):\s*(.*)$", line)
            if not m:
                continue
            names[m.group(1)] = [n.strip() for n in m.group(2).split(",")
                                 if n.strip()]
        en = names.get("en") or []
        m = _NUMBER_RE.match(en[0]) if en else None
        if not m:
            continue
        number = int(m.group(1))
        by_lang = {}
        for lang, ns in names.items():
            out = []
            for n in ns:
                n = _NUMBER_RE.sub("", n).strip()
                if n and not n.isdigit() and n.casefold() not in {
                        o.casefold() for o in out}:
                    out.append(n)
            if out:
                by_lang[lang] = out
        groups[number] = {"names": by_lang, "tag": off_tag(en[0])}
    return groups


def _read_zip(zip_path):
    with zipfile.ZipFile(zip_path) as zf:
        return zf.read(_ZIP_MEMBER).decode("utf-8")


def _store_text(text, zip_path):
    os.makedirs(os.path.dirname(zip_path) or ".", exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(_ZIP_MEMBER, text)


def _download(url, zip_path):
    print(f"  Fetching {url} ...")
    try:
        req = urllib.request.Request(url, headers=BROWSER_HEADERS)
        text = urllib.request.urlopen(req, timeout=120).read().decode("utf-8")
    except Exception as e:
        print(f"  Error fetching {url}: {e}\n  Save the file in a browser "
              f"({OFF_PAGE}, Raw) and run -a with the saved file's path.",
              file=sys.stderr)
        return False
    if not parse_off_taxonomy(text):
        print(f"  Error: {url} holds no NOVA groups", file=sys.stderr)
        return False
    _store_text(text, zip_path)
    return True


# ---------------------------------------------------------------------------
# Build (-c)
# ---------------------------------------------------------------------------

def build_enum(off=None):
    """(permissible_values, warnings) for the four groups; off is
    parse_off_taxonomy's result or None."""
    off = off or {}
    pvs, warnings = {}, []
    for g in GROUPS:
        n = g["number"]
        pv = {"title": g["title"], "description": g["description"]}
        aliases = list(g["aliases"])
        o = off.get(n)
        if o:
            if o["tag"] != g["off_tag"]:
                warnings.append(f"Open Food Facts' tag for group {n} is now "
                                f"{o['tag']} (module has {g['off_tag']})")
            for name in o["names"].get("en", []):
                # "Ultra processed" and "Ultra-processed" count as one name.
                if _slug(name) not in {_slug(a) for a in
                                         aliases + [g["title"]]}:
                    aliases.append(name)
        if aliases:
            pv["aliases"] = aliases
        pv["examples"] = [{"value": e} for e in g["examples"]]
        pv["exact_mappings"] = [f"off_nova_groups:{o['tag'] if o else g['off_tag']}"]
        pv["annotations"] = {"nova_group": n}
        pvs[f"nova:{n}"] = pv
    missing = sorted(set(g["number"] for g in GROUPS) - set(off)) if off else []
    if missing:
        warnings.append("Open Food Facts' taxonomy has no entry for group(s) "
                        + ", ".join(map(str, missing)))
    extra = sorted(set(off) - set(g["number"] for g in GROUPS))
    if extra:
        warnings.append("Open Food Facts' taxonomy has groups this module does "
                        "not know: " + ", ".join(map(str, extra)))
    return pvs, warnings


def locale_extensions(off, langs, key, source_id, version):
    """extensions.locales for the languages asked for (other than en): each
    group's Open Food Facts name in that language as its title, any other
    names there as aliases."""
    value = {}
    for lang in langs:
        if lang == "en":
            continue
        lang_pvs = {}
        for g in GROUPS:
            names = ((off or {}).get(g["number"]) or {}).get("names", {}).get(lang)
            if names:
                pv = {"title": names[0]}
                if names[1:]:
                    pv["aliases"] = names[1:]
                lang_pvs[f"nova:{g['number']}"] = pv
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


def _see_also(source):
    sa = source.get("see_also") or PAPERS
    return list(sa) if isinstance(sa, (list, tuple)) else [sa]


def process_nova_source(key, source, config_file=MENU_CONFIG, locales=None):
    """Write sources/{key}.yaml: the four NOVA groups, with names in other
    languages from sources/{key}.zip when it is there."""
    zip_path = f"sources/{key}.zip"
    off = None
    if os.path.exists(zip_path):
        off = parse_off_taxonomy(_read_zip(zip_path))
    else:
        print(f"  {key}: {zip_path} not found, so English only "
              f"(run -f {key} for other languages)", file=sys.stderr)
    pvs, warnings = build_enum(off)
    for w in warnings:
        print(f"  {key}: {w}", file=sys.stderr)
    version = str(source.get("version") or "")
    prefixes = dict(PREFIXES)
    prefixes.update(source.get("prefixes") or {})
    see_also = _see_also(source)
    schema = make_config_schema(
        id=(source.get("reachable_from") or {}).get("source_ontology") or OFF_URL,
        name=key,
        title=source.get("title") or "NOVA food classification",
        description=source.get("description") or _DESCRIPTION,
        version=version,
        license=_LICENCE,
        prefixes=prefixes,
        enums={key: {
            "title": "NOVA food classification",
            "description": (
                "The four NOVA groups of foods by the extent and purpose of "
                "their industrial processing (Monteiro et al. 2019), keyed "
                "nova:<group number>, with Open Food Facts' nova_groups tag "
                "as exact mapping."),
            "see_also": list(see_also),
            "permissible_values": pvs}},
    )
    schema["see_also"] = list(see_also)
    langs = _locales(source, locales, config_file)
    ext = locale_extensions(off, langs, key, schema["id"], version)
    if ext:
        schema["extensions"] = ext
    with open(f"sources/{key}.yaml", "w", encoding="utf-8") as f:
        yaml.dump(schema, f, Dumper=IndentedDumper, default_flow_style=False,
                  sort_keys=False, allow_unicode=True)
    log_extraction(key, doc_detail="NOVA (Monteiro et al. 2019)",
                   count=len(pvs),
                   lang_counts={lang: len(v["enums"][key]["permissible_values"])
                                for lang, v in (ext.get("locales") or {})
                                .get("value", {}).items()})
    if off:
        langs_off = set().union(*(o["names"] for o in off.values()))
        print(f"  Open Food Facts names the groups in {len(langs_off)} languages")


# ---------------------------------------------------------------------------
# Fetch (-f) and add (-a)
# ---------------------------------------------------------------------------

def fetch_nova_source(key, source, config_file=MENU_CONFIG, locales=None):
    """Re-download Open Food Facts' nova_groups.txt into sources/{key}.zip
    (keeping the old zip on failure), then rebuild the YAML."""
    url = (source.get("reachable_from") or {}).get("source_ontology") or OFF_URL
    if url.startswith(("http://", "https://")) and _download(url, f"sources/{key}.zip"):
        update_source_config(
            key, {"download_date": datetime.date.today().isoformat()}, config_file)
    process_nova_source(key, source, config_file, locales=locales)


def _is_saved_taxonomy(path):
    if not (os.path.isfile(path) and path.lower().endswith(".txt")):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except (OSError, UnicodeDecodeError):
        return None
    return text if parse_off_taxonomy(text) else None


def match_nova(url, config_file=MENU_CONFIG):
    """Return True if url is NOVA (shorthand), Open Food Facts'
    nova_groups.txt URL or a saved copy of it, and was handled."""
    url = url.strip()
    saved = _is_saved_taxonomy(url)
    is_off_url = (url.startswith(("http://", "https://"))
                  and url.split("?")[0].endswith("/taxonomies/nova_groups.txt"))
    if url.upper() != CONTENT_TYPE and not is_off_url and saved is None:
        return False
    if url.upper() == CONTENT_TYPE:
        url = OFF_URL
    if "github.com/" in url and "/blob/" in url:
        url = (url.replace("https://github.com/", "https://raw.githubusercontent.com/")
               .replace("/blob/", "/"))
    key = DEFAULT_KEY

    try:
        with open(config_file) as f:
            config = yaml.safe_load(f) or {}
    except FileNotFoundError:
        config = {}
    zip_path = f"sources/{key}.zip"
    if saved is not None:
        _store_text(saved, zip_path)
        print(f"  Stored Open Food Facts' NOVA names from {url}")
    elif key in (config.get("sources") or {}):
        print(f"  Skipping {url}: source key '{key}' already exists in "
              f"{config_file} (-f {key} refreshes it)", file=sys.stderr)
        return True
    elif not _download(url, zip_path):
        print(f"  {key}: adding the entry anyway; its enum is English only "
              f"until -f {key} gets the file", file=sys.stderr)

    if key in (config.get("sources") or {}):
        entry = config["sources"][key]
    else:
        entry = make_source_entry(
            key, OFF_URL if saved is not None else url, CONTENT_TYPE, "zip",
            title="NOVA food classification",
            version="2019",
            description=_DESCRIPTION)
        entry["see_also"] = list(PAPERS)
        config.setdefault("sources", {})[key] = entry
        write_config(config, config_file)
        print(f"  Added source '{key}' to {config_file}")
    process_nova_source(key, entry, config_file)
    return True
