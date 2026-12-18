"""Statistics Canada Standard Geographical Classification 2021 ("STATCAN_SGC") source.

One enum, ``STATCAN_SGC``, holds the SGC 2021 tree and the units of its five
official variants, so that every census subdivision (CSD) can be placed in
each of StatCan's regional structures at once.

Hierarchy: is_a and mixins
--------------------------
``is_a`` is the SGC itself, the one structure in which every unit has exactly
one parent (and the 7-digit code already holds it)::

    geographical region (1) > province or territory (2) > census division (4)
        > census subdivision (7)

The variants group the same CSDs in other ways:

=====  ==========================================================  =======  ========
key    variant (IMDB TVD)                                          values    source
=====  ==========================================================  =======  ========
SAC    Statistical area classification (1348193)                    SAC_      IMDB
SACP   Statistical area classification by province and territory   SACP_     IMDB
       (1348372)
ER     Economic regions (1368923)                                  ER_       builtin
CAR    Agricultural regions (1368814): CARs and census             CAR_,     IMDB
       consolidated subdivisions                                   CCS_
NS     North and South (1372103)                                   NS_       builtin
=====  ==========================================================  =======  ========

**Builtin variants** (ER and NS) are built from hardcoded lookup tables derived
from SGC 2021 data; they require no IMDB crawl and no extra download time.
**IMDB variants** (SAC, SACP, CAR) require the IMDB crawl described below.

Units found only in a variant become values of the same enum, keyed with the
prefix above and the StatCan code (``ER_1010``), because their codes repeat
SGC codes (ER and CD codes are both 4 digits; a CCS has the code of its main
CSD).  Each one's ``is_a`` is its parent in its own variant (an economic
region is_a its province, a CCS is_a its census division, a CMA part is_a its
census metropolitan category), so each variant's own tree stays whole.

SGC units then point up to the variant units that contain them with
``mixins``.  A mixin goes on the highest unit that lies wholly inside the
variant unit: a census division whose every CSD is in one economic region
gets ``mixins: [ER_...]``; where a variant splits a division (Saskatchewan's
agricultural regions are built from CCSs), the mixin goes on the CCS or the
CSDs instead.  So every mixin means "part of", and every CSD reaches each of
its variant units through is_a and mixins.  Redundant mixins (a parent already
reachable another way) are dropped.

LinkML lets a permissible value name one is_a parent and any number of
mixins, both among the values of the same enum, which is why this is one
enum rather than one per variant.

Files
-----
``-f`` writes ``sources/{key}.zip`` holding:

- ``sgc-cgt-2021-structure-eng.csv`` (Level, Hierarchical structure, Code,
  Class title) and ``sgc-cgt-2021-element-eng.csv`` (the place names inside
  each CSD), from the SGC 2021 page, or from local copies named in
  ``reachable_from.structure_file`` / ``element_file`` or lying in
  ``sources/`` or the working folder.  French copies (``-fra.csv``) are
  fetched too when ``fr`` is in ``locales``, if StatCan serves them.
- ``pages/manifest.json`` and ``pages/NNNN.html`` (only when IMDB variants
  are requested): the StatCan IMDB pages for each IMDB variant (SAC, SACP,
  CAR), crawled with ``source_statcan.crawl_statcan_pages``.  The base SGC
  IMDB pages are crawled only as a fallback when the structure CSV is absent.
  Builtin variants (ER, NS) never trigger an IMDB crawl.

``-c`` reads only the zip.  The SGC tree comes from the structure CSV (or
from the SGC's IMDB structure pages when the CSV is absent); IMDB variants
from their structure pages; builtin variants (ER, NS) from hardcoded tables.
CSDs list their place names in ``comments`` (``place_names: false`` to omit).

Config entry
------------
::

    STATCAN_SGC:
      title: Statistics Canada Standard Geographical Classification (SGC) 2021
      name: STATCAN_SGC
      content_type: STATCAN_SGC
      reachable_from:
        source_ontology: https://www.statcan.gc.ca/en/subjects/standard/sgc/2021/index
      variants: []           # default: no variants; add NS/ER (builtin) or SAC/SACP/CAR (IMDB)
      place_names: true
      download_date:

``variants`` may also be a mapping, to correct a variant's TVD or its level
list without editing this file::

      variants:
        ER: {tvd: '1368923', levels: [region, province, ER, division, subdivision]}

A level named ``region``, ``province``, ``division`` or ``subdivision`` is an
SGC level; any other level name is the prefix for that level's values.

Compilation time
----------------
``-a`` and ``-f`` with the default ``variants: []`` only download four CSVs
(structure and element, EN and FR) and complete in seconds — no IMDB crawl.

Adding builtin variants (``variants: [NS]``, ``variants: [ER]``, or both)
still requires no IMDB crawl; lookup tables are hardcoded in this module.

Adding IMDB variants (SAC, SACP, CAR) triggers a crawl of approximately
25–50 IMDB pages per variant (EN and FR).  StatCan's IMDB pages are generated
dynamically; expect **5–15 minutes** per IMDB variant depending on server
load.  Some ``getVDStruct`` pages may return HTTP 504 (Gateway Time-out);
the crawler retries each failed page twice (3 s apart) before moving on, and
logs any that still fail.  Re-run ``-f`` to pick up missed pages.
``-c`` reads only the local zip and completes in seconds.
"""

import collections
import csv
import datetime
import html
import io
import json
import os
import re
import sys
import urllib.parse
import urllib.request
import zipfile

import yaml

from source_utils import (
    IndentedDumper,
    MENU_CONFIG,
    _make_locale_extensions,
    add_permissible_value,
    fetch_html,
    log_extraction,
    make_config_schema,
    normalize_text,
    strip_tags,
    update_source_config,
    write_config,
)
from source_statcan import (
    crawl_statcan_pages,
    parse_statcan_definitions,
    parse_statcan_structure,
    statcan_fr_url,
)

CONTENT_TYPE = "STATCAN_SGC"
DEFAULT_KEY = "STATCAN_SGC"
_TITLE = "Statistics Canada Standard Geographical Classification (SGC) 2021"
_DESCRIPTION = (
    "Geographical regions, provinces and territories, census divisions and census "
    "subdivisions of the Standard Geographical Classification (SGC) 2021 (is_a), "
    "with the units of its variants (statistical area classification, by province "
    "and territory, economic regions, census agricultural regions and census "
    "consolidated subdivisions, North and South) as further values that census "
    "divisions and subdivisions point to with mixins.")

SGC_INDEX_URL = "https://www.statcan.gc.ca/en/subjects/standard/sgc/2021/index"
_DOC = "https://www.statcan.gc.ca/en/statistical-programs/document/"
_DOC_FR = "https://www.statcan.gc.ca/fr/programmes-statistiques/document/"
STRUCTURE_CSV = "sgc-cgt-2021-structure-eng.csv"
ELEMENT_CSV = "sgc-cgt-2021-element-eng.csv"
STRUCTURE_CSV_FR = "sgc-cgt-2021-structure-fra.csv"
ELEMENT_CSV_FR = "sgc-cgt-2021-element-fra.csv"
_CSV_URLS = {
    STRUCTURE_CSV: _DOC + STRUCTURE_CSV,
    ELEMENT_CSV: _DOC + ELEMENT_CSV,
    STRUCTURE_CSV_FR: _DOC_FR + STRUCTURE_CSV_FR,
    ELEMENT_CSV_FR: _DOC_FR + ELEMENT_CSV_FR,
}
IMDB = "https://www23.statcan.gc.ca/imdb/p3VD.pl?Function=getVD&TVD="
SGC_TVD = "1346772"

# SGC levels, by code length.
_SGC_LEVELS = ("region", "province", "division", "subdivision")
_LEVEL_LABEL = {
    "region": "Geographical region of Canada",
    "province": "Province and territory",
    "division": "Census division",
    "subdivision": "Census subdivision",
}
_LEVEL_BY_LEN = {1: "region", 2: "province", 4: "division", 7: "subdivision"}

# Each variant: IMDB TVD, title, and its levels from the top (an SGC level
# name, or the prefix for the variant's own values).  Taken from each
# variant's "Hierarchical structure" note on IMDB.
VARIANTS = {
    "SAC": {
        "tvd": "1348193",
        "title": "Statistical area classification",
        "levels": ["SAC", "SAC", "subdivision"],
        "labels": {"SAC": "Census metropolitan category, census metropolitan area, "
                          "census agglomeration or census metropolitan influenced zone"},
    },
    "SACP": {
        "tvd": "1348372",
        "title": "Statistical area classification by province and territory",
        "levels": ["region", "province", "SACP", "SACP", "subdivision"],
        "labels": {"SACP": "Census metropolitan category, census metropolitan area, "
                           "census agglomeration or census metropolitan influenced "
                           "zone, by province and territory"},
    },
    "ER": {
        "tvd": "1368923",
        "source": "builtin",
        "title": "Economic regions",
        "levels": ["region", "province", "ER", "division", "subdivision"],
        "labels": {"ER": "Economic region"},
    },
    "CAR": {
        "tvd": "1368814",
        "title": "Agricultural regions",
        "levels": ["region", "province", "CAR", "division", "CCS", "subdivision"],
        "labels": {"CAR": "Census agricultural region",
                   "CCS": "Census consolidated subdivision"},
    },
    "NS": {
        "tvd": "1372103",
        "source": "builtin",
        "title": "North and South",
        "levels": ["NS", "province", "division", "subdivision"],
        "labels": {"NS": "North or South"},
    },
}
DEFAULT_VARIANTS = list(VARIANTS)
_IMDB_VARIANTS = [v for v, s in VARIANTS.items() if not s.get("source")]

# Standard two-letter province/territory abbreviations, keyed by SGC province code.
_PROV_ABBR = {
    "10": "NL", "11": "PE", "12": "NS", "13": "NB", "24": "QC",
    "35": "ON", "46": "MB", "47": "SK", "48": "AB", "59": "BC",
    "60": "YT", "61": "NT", "62": "NU",
}


# ---------------------------------------------------------------------------
# Built-in variant tables (NS and ER): no IMDB crawl needed.
# Derived from SGC 2021 data; mixins placed at the CD level (4-digit codes)
# except for the Halton split (ER only, CSD-level 7-digit keys).
# ---------------------------------------------------------------------------

# North and South: 11 nodes; NS_S is the implicit default (no mixin assigned).
_NS_NODES = {
    "NS":     ("North and South", None,
               "Statistics Canada North and South (NS) grouping of provinces and territories"
               " in the SGC 2021."),
    "NS_N":   ("North", "NS",
               "Northern group: the territories and the northern portions of provinces in"
               " the SGC 2021 North and South variant."),
    "NS_S":   ("South", "NS",
               "Southern group: the southern portions of provinces in the SGC 2021"
               " North and South variant."),
    "NS_T":   ("Territories", "NS_N",
               "Canada's three territories (Yukon, Northwest Territories, Nunavut),"
               " classified as North in the SGC 2021 North and South variant."),
    "NS_PN":  ("Provincial North", "NS_N",
               "Northern portions of provinces that Statistics Canada classifies as North"
               " in the SGC 2021 North and South variant."),
    "NS_10N": ("Northern Newfoundland and Labrador", "NS_PN"),
    "NS_24N": ("Northern Quebec",                   "NS_PN"),
    "NS_35N": ("Northern Ontario",                  "NS_PN"),
    "NS_46N": ("Northern Manitoba",                 "NS_PN"),
    "NS_47N": ("Northern Saskatchewan",             "NS_PN"),
    "NS_48N": ("Northern Alberta",                  "NS_PN"),
    "NS_59N": ("Northern British Columbia",         "NS_PN"),
}

# SGC code (region "6" or 4-digit CD) → NS node key.
_NS_CD_MIXINS = {
    "6":    "NS_T",   # all three territories (60, 61, 62)
    "1010": "NS_10N", "1011": "NS_10N",
    "2491": "NS_24N", "2492": "NS_24N", "2493": "NS_24N", "2494": "NS_24N",
    "2495": "NS_24N", "2496": "NS_24N", "2497": "NS_24N", "2498": "NS_24N",
    "2499": "NS_24N",
    "3548": "NS_35N", "3549": "NS_35N", "3551": "NS_35N", "3552": "NS_35N",
    "3553": "NS_35N", "3554": "NS_35N", "3556": "NS_35N", "3557": "NS_35N",
    "3558": "NS_35N", "3559": "NS_35N", "3560": "NS_35N",
    "4619": "NS_46N", "4620": "NS_46N", "4621": "NS_46N", "4622": "NS_46N",
    "4623": "NS_46N",
    "4718": "NS_47N",
    "4812": "NS_48N", "4813": "NS_48N", "4816": "NS_48N", "4817": "NS_48N",
    "4818": "NS_48N", "4819": "NS_48N",
    "5941": "NS_59N", "5945": "NS_59N", "5947": "NS_59N", "5949": "NS_59N",
    "5951": "NS_59N", "5953": "NS_59N", "5955": "NS_59N", "5957": "NS_59N",
    "5959": "NS_59N",
}

# Economic regions: 78 primary nodes + 2 Halton sub-nodes (CSD-level split).
# ER_3524T (Halton, Toronto part) is_a ER_3530-ER; ER_3524H is_a ER_3550-ER.
_ER_NODES = {
    "ER_1010-ER": ("Avalon Peninsula", "10"),
    "ER_1020-ER": ("South Coast--Burin Peninsula", "10"),
    "ER_1030-ER": ("West Coast--Northern Peninsula--Labrador", "10"),
    "ER_1040-ER": ("Notre Dame--Central Bonavista Bay", "10"),
    "ER_1110-ER": ("Prince Edward Island", "11"),
    "ER_1210-ER": ("Cape Breton", "12"),
    "ER_1220-ER": ("North Shore", "12"),
    "ER_1230-ER": ("Annapolis Valley", "12"),
    "ER_1240-ER": ("Southern", "12"),
    "ER_1250-ER": ("Halifax", "12"),
    "ER_1310-ER": ("Campbellton--Miramichi", "13"),
    "ER_1320-ER": ("Moncton--Richibucto", "13"),
    "ER_1330-ER": ("Saint John--St. Stephen", "13"),
    "ER_1340-ER": ("Fredericton--Oromocto", "13"),
    "ER_1350-ER": ("Edmundston--Woodstock", "13"),
    "ER_2410-ER": ("Gaspésie--Îles-de-la-Madeleine", "24"),
    "ER_2415-ER": ("Bas-Saint-Laurent", "24"),
    "ER_2420-ER": ("Capitale-Nationale", "24"),
    "ER_2425-ER": ("Chaudière-Appalaches", "24"),
    "ER_2430-ER": ("Estrie", "24"),
    "ER_2433-ER": ("Centre-du-Québec", "24"),
    "ER_2435-ER": ("Montérégie", "24"),
    "ER_2440-ER": ("Montréal", "24"),
    "ER_2445-ER": ("Laval", "24"),
    "ER_2450-ER": ("Lanaudière", "24"),
    "ER_2455-ER": ("Laurentides", "24"),
    "ER_2460-ER": ("Outaouais", "24"),
    "ER_2465-ER": ("Abitibi-Témiscamingue", "24"),
    "ER_2470-ER": ("Mauricie", "24"),
    "ER_2475-ER": ("Saguenay--Lac-Saint-Jean", "24"),
    "ER_2480-ER": ("Côte-Nord", "24"),
    "ER_2490-ER": ("Nord-du-Québec", "24"),
    "ER_3510-ER": ("Ottawa", "35"),
    "ER_3515-ER": ("Kingston--Pembroke", "35"),
    "ER_3520-ER": ("Muskoka--Kawarthas", "35"),
    "ER_3524H":   ("Halton (Hamilton--Niagara Peninsula part)", "ER_3550-ER"),
    "ER_3524T":   ("Halton (Toronto part)", "ER_3530-ER"),
    "ER_3530-ER": ("Toronto", "35"),
    "ER_3540-ER": ("Kitchener--Waterloo--Barrie", "35"),
    "ER_3550-ER": ("Hamilton--Niagara Peninsula", "35"),
    "ER_3560-ER": ("London", "35"),
    "ER_3570-ER": ("Windsor--Sarnia", "35"),
    "ER_3580-ER": ("Stratford--Bruce Peninsula", "35"),
    "ER_3590-ER": ("Northeast", "35"),
    "ER_3595-ER": ("Northwest", "35"),
    "ER_4610-ER": ("Southeast", "46"),
    "ER_4620-ER": ("South Central", "46"),
    "ER_4630-ER": ("Southwest", "46"),
    "ER_4640-ER": ("North Central", "46"),
    "ER_4650-ER": ("Winnipeg", "46"),
    "ER_4660-ER": ("Interlake", "46"),
    "ER_4670-ER": ("Parklands", "46"),
    "ER_4680-ER": ("North", "46"),
    "ER_4710-ER": ("Regina--Moose Mountain", "47"),
    "ER_4720-ER": ("Swift Current--Moose Jaw", "47"),
    "ER_4730-ER": ("Saskatoon--Biggar", "47"),
    "ER_4740-ER": ("Yorkton--Melville", "47"),
    "ER_4750-ER": ("Prince Albert", "47"),
    "ER_4760-ER": ("Northern", "47"),
    "ER_4810-ER": ("Lethbridge--Medicine Hat", "48"),
    "ER_4820-ER": ("Camrose--Drumheller", "48"),
    "ER_4830-ER": ("Calgary", "48"),
    "ER_4840-ER": ("Banff--Jasper--Rocky Mountain House", "48"),
    "ER_4850-ER": ("Red Deer", "48"),
    "ER_4860-ER": ("Edmonton", "48"),
    "ER_4870-ER": ("Athabasca--Grande Prairie--Peace River", "48"),
    "ER_4880-ER": ("Wood Buffalo--Cold Lake", "48"),
    "ER_5910-ER": ("Vancouver Island and Coast", "59"),
    "ER_5920-ER": ("Lower Mainland--Southwest", "59"),
    "ER_5930-ER": ("Thompson--Okanagan", "59"),
    "ER_5940-ER": ("Kootenay", "59"),
    "ER_5950-ER": ("Cariboo", "59"),
    "ER_5960-ER": ("North Coast", "59"),
    "ER_5970-ER": ("Nechako", "59"),
    "ER_5980-ER": ("Northeast", "59"),
    "ER_6010-ER": ("Yukon", "60"),
    "ER_6110-ER": ("Northwest Territories", "61"),
    "ER_6210-ER": ("Nunavut", "62"),
}

# SGC code (4-digit CD, or 7-digit CSD for the Halton split) → ER node key.
_ER_CD_MIXINS = {
    "1001": "ER_1010-ER", "1002": "ER_1020-ER", "1003": "ER_1020-ER",
    "1004": "ER_1030-ER", "1005": "ER_1030-ER", "1006": "ER_1040-ER",
    "1007": "ER_1040-ER", "1008": "ER_1040-ER", "1009": "ER_1030-ER",
    "1010": "ER_1030-ER", "1011": "ER_1030-ER",
    "1101": "ER_1110-ER", "1102": "ER_1110-ER", "1103": "ER_1110-ER",
    "1201": "ER_1240-ER", "1202": "ER_1240-ER", "1203": "ER_1240-ER",
    "1204": "ER_1240-ER", "1205": "ER_1230-ER", "1206": "ER_1240-ER",
    "1207": "ER_1230-ER", "1208": "ER_1230-ER", "1209": "ER_1250-ER",
    "1210": "ER_1220-ER", "1211": "ER_1220-ER", "1212": "ER_1220-ER",
    "1213": "ER_1220-ER", "1214": "ER_1220-ER", "1215": "ER_1210-ER",
    "1216": "ER_1210-ER", "1217": "ER_1210-ER", "1218": "ER_1210-ER",
    "1301": "ER_1330-ER", "1302": "ER_1330-ER", "1303": "ER_1340-ER",
    "1304": "ER_1340-ER", "1305": "ER_1330-ER", "1306": "ER_1320-ER",
    "1307": "ER_1320-ER", "1308": "ER_1320-ER", "1309": "ER_1310-ER",
    "1310": "ER_1340-ER", "1311": "ER_1350-ER", "1312": "ER_1350-ER",
    "1313": "ER_1350-ER", "1314": "ER_1310-ER", "1315": "ER_1310-ER",
    "2401": "ER_2410-ER", "2402": "ER_2410-ER", "2403": "ER_2410-ER",
    "2404": "ER_2410-ER", "2405": "ER_2410-ER", "2406": "ER_2410-ER",
    "2407": "ER_2415-ER", "2408": "ER_2415-ER", "2409": "ER_2415-ER",
    "2410": "ER_2415-ER", "2411": "ER_2415-ER", "2412": "ER_2415-ER",
    "2413": "ER_2415-ER", "2414": "ER_2415-ER", "2415": "ER_2420-ER",
    "2416": "ER_2420-ER", "2417": "ER_2425-ER", "2418": "ER_2425-ER",
    "2419": "ER_2425-ER", "2420": "ER_2420-ER", "2421": "ER_2420-ER",
    "2422": "ER_2420-ER", "2423": "ER_2420-ER", "2425": "ER_2425-ER",
    "2426": "ER_2425-ER", "2427": "ER_2425-ER", "2428": "ER_2425-ER",
    "2429": "ER_2425-ER", "2430": "ER_2430-ER", "2431": "ER_2425-ER",
    "2432": "ER_2433-ER", "2433": "ER_2425-ER", "2434": "ER_2420-ER",
    "2435": "ER_2470-ER", "2436": "ER_2470-ER", "2437": "ER_2470-ER",
    "2438": "ER_2433-ER", "2439": "ER_2433-ER", "2440": "ER_2430-ER",
    "2441": "ER_2430-ER", "2442": "ER_2430-ER", "2443": "ER_2430-ER",
    "2444": "ER_2430-ER", "2445": "ER_2430-ER", "2446": "ER_2435-ER",
    "2447": "ER_2435-ER", "2448": "ER_2435-ER", "2449": "ER_2433-ER",
    "2450": "ER_2433-ER", "2451": "ER_2470-ER", "2452": "ER_2450-ER",
    "2453": "ER_2435-ER", "2454": "ER_2435-ER", "2455": "ER_2435-ER",
    "2456": "ER_2435-ER", "2457": "ER_2435-ER", "2458": "ER_2435-ER",
    "2459": "ER_2435-ER", "2460": "ER_2450-ER", "2461": "ER_2450-ER",
    "2462": "ER_2450-ER", "2463": "ER_2450-ER", "2464": "ER_2450-ER",
    "2465": "ER_2445-ER", "2466": "ER_2440-ER", "2467": "ER_2435-ER",
    "2468": "ER_2435-ER", "2469": "ER_2435-ER", "2470": "ER_2435-ER",
    "2471": "ER_2435-ER", "2472": "ER_2455-ER", "2473": "ER_2455-ER",
    "2474": "ER_2455-ER", "2475": "ER_2455-ER", "2476": "ER_2455-ER",
    "2477": "ER_2455-ER", "2478": "ER_2455-ER", "2479": "ER_2455-ER",
    "2480": "ER_2460-ER", "2481": "ER_2460-ER", "2482": "ER_2460-ER",
    "2483": "ER_2460-ER", "2484": "ER_2460-ER", "2485": "ER_2465-ER",
    "2486": "ER_2465-ER", "2487": "ER_2465-ER", "2488": "ER_2465-ER",
    "2489": "ER_2465-ER", "2490": "ER_2470-ER", "2491": "ER_2475-ER",
    "2492": "ER_2475-ER", "2493": "ER_2475-ER", "2494": "ER_2475-ER",
    "2495": "ER_2480-ER", "2496": "ER_2480-ER", "2497": "ER_2480-ER",
    "2498": "ER_2480-ER", "2499": "ER_2490-ER",
    "3501": "ER_3510-ER", "3502": "ER_3510-ER", "3506": "ER_3510-ER",
    "3507": "ER_3510-ER", "3509": "ER_3510-ER", "3510": "ER_3515-ER",
    "3511": "ER_3515-ER", "3512": "ER_3515-ER", "3513": "ER_3515-ER",
    "3514": "ER_3520-ER", "3515": "ER_3520-ER", "3516": "ER_3520-ER",
    "3518": "ER_3530-ER", "3519": "ER_3530-ER", "3520": "ER_3530-ER",
    "3521": "ER_3530-ER", "3522": "ER_3540-ER", "3523": "ER_3540-ER",
    # Halton (CD 3524) is split between Toronto and Hamilton ERs at the CSD level:
    "3524001": "ER_3524T", "3524009": "ER_3524T", "3524015": "ER_3524T",
    "3524002": "ER_3524H",
    "3525": "ER_3550-ER", "3526": "ER_3550-ER", "3528": "ER_3550-ER",
    "3529": "ER_3550-ER", "3530": "ER_3540-ER", "3531": "ER_3580-ER",
    "3532": "ER_3560-ER", "3534": "ER_3560-ER", "3536": "ER_3570-ER",
    "3537": "ER_3570-ER", "3538": "ER_3570-ER", "3539": "ER_3560-ER",
    "3540": "ER_3580-ER", "3541": "ER_3580-ER", "3542": "ER_3580-ER",
    "3543": "ER_3540-ER", "3544": "ER_3520-ER", "3546": "ER_3520-ER",
    "3547": "ER_3515-ER", "3548": "ER_3590-ER", "3549": "ER_3590-ER",
    "3551": "ER_3590-ER", "3552": "ER_3590-ER", "3553": "ER_3590-ER",
    "3554": "ER_3590-ER", "3556": "ER_3590-ER", "3557": "ER_3590-ER",
    "3558": "ER_3595-ER", "3559": "ER_3595-ER", "3560": "ER_3595-ER",
    "4601": "ER_4610-ER", "4602": "ER_4610-ER", "4603": "ER_4620-ER",
    "4604": "ER_4620-ER", "4605": "ER_4630-ER", "4606": "ER_4630-ER",
    "4607": "ER_4630-ER", "4608": "ER_4640-ER", "4609": "ER_4640-ER",
    "4610": "ER_4640-ER", "4611": "ER_4650-ER", "4612": "ER_4610-ER",
    "4613": "ER_4660-ER", "4614": "ER_4660-ER", "4615": "ER_4630-ER",
    "4616": "ER_4670-ER", "4617": "ER_4670-ER", "4618": "ER_4660-ER",
    "4619": "ER_4680-ER", "4620": "ER_4670-ER", "4621": "ER_4680-ER",
    "4622": "ER_4680-ER", "4623": "ER_4680-ER",
    "4701": "ER_4710-ER", "4702": "ER_4710-ER", "4703": "ER_4720-ER",
    "4704": "ER_4720-ER", "4705": "ER_4740-ER", "4706": "ER_4710-ER",
    "4707": "ER_4720-ER", "4708": "ER_4720-ER", "4709": "ER_4740-ER",
    "4710": "ER_4740-ER", "4711": "ER_4730-ER", "4712": "ER_4730-ER",
    "4713": "ER_4730-ER", "4714": "ER_4750-ER", "4715": "ER_4750-ER",
    "4716": "ER_4750-ER", "4717": "ER_4750-ER", "4718": "ER_4760-ER",
    "4801": "ER_4810-ER", "4802": "ER_4810-ER", "4803": "ER_4810-ER",
    "4804": "ER_4820-ER", "4805": "ER_4820-ER", "4806": "ER_4830-ER",
    "4807": "ER_4820-ER", "4808": "ER_4850-ER", "4809": "ER_4840-ER",
    "4810": "ER_4820-ER", "4811": "ER_4860-ER", "4812": "ER_4880-ER",
    "4813": "ER_4870-ER", "4814": "ER_4840-ER", "4815": "ER_4840-ER",
    "4816": "ER_4880-ER", "4817": "ER_4870-ER", "4818": "ER_4870-ER",
    "4819": "ER_4870-ER",
    "5901": "ER_5940-ER", "5903": "ER_5940-ER", "5905": "ER_5940-ER",
    "5907": "ER_5930-ER", "5909": "ER_5920-ER", "5915": "ER_5920-ER",
    "5917": "ER_5910-ER", "5919": "ER_5910-ER", "5921": "ER_5910-ER",
    "5923": "ER_5910-ER", "5924": "ER_5910-ER", "5926": "ER_5910-ER",
    "5927": "ER_5910-ER", "5929": "ER_5920-ER", "5931": "ER_5920-ER",
    "5933": "ER_5930-ER", "5935": "ER_5930-ER", "5937": "ER_5930-ER",
    "5939": "ER_5930-ER", "5941": "ER_5950-ER", "5943": "ER_5910-ER",
    "5945": "ER_5910-ER", "5947": "ER_5960-ER", "5949": "ER_5960-ER",
    "5951": "ER_5970-ER", "5953": "ER_5950-ER", "5955": "ER_5980-ER",
    "5957": "ER_5970-ER", "5959": "ER_5980-ER",
    "6001": "ER_6010-ER",
    "6101": "ER_6110-ER", "6102": "ER_6110-ER", "6103": "ER_6110-ER",
    "6104": "ER_6110-ER", "6105": "ER_6110-ER", "6106": "ER_6110-ER",
    "6204": "ER_6210-ER", "6205": "ER_6210-ER", "6208": "ER_6210-ER",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _zip_path(key):
    return f"sources/{key}.zip"


def _config(config_file):
    try:
        with open(config_file) as f:
            return yaml.safe_load(f) or {}
    except OSError:
        return {}


def _locales(config_file, locales=None):
    return locales or _config(config_file).get("locales") or ["en"]


def _decode(data):
    """StatCan CSVs are Windows-1252, not UTF-8."""
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1")


def _read_csv(data):
    return list(csv.DictReader(io.StringIO(_decode(data))))


def _col(row, *names):
    """Value of the first column whose name (case-insensitive) is in *names*."""
    low = {k.strip().lower(): v for k, v in row.items() if k}
    for n in names:
        if n.lower() in low:
            return (low[n.lower()] or "").strip()
    return ""


def variant_specs(source):
    """{variant key: spec} for the variants this source uses."""
    want = source.get("variants", DEFAULT_VARIANTS)
    specs = {}
    if isinstance(want, dict):
        for v, over in want.items():
            spec = dict(VARIANTS.get(v, {"title": v, "levels": [], "labels": {}}))
            spec.update(over or {})
            specs[v] = spec
    else:
        for v in want or []:
            if v in VARIANTS:
                specs[v] = dict(VARIANTS[v])
            else:
                print(f"  Warning: unknown SGC variant {v!r}; give its tvd and levels "
                      f"in variants:", file=sys.stderr)
    for v, spec in specs.items():
        if not spec.get("tvd"):
            print(f"  Warning: SGC variant {v} has no tvd", file=sys.stderr)
    return {v: s for v, s in specs.items() if s.get("tvd")}


# ---------------------------------------------------------------------------
# -f: CSVs and IMDB pages into sources/{key}.zip
# ---------------------------------------------------------------------------

_HTTP_HEADERS = {
    "User-Agent": "term-harvester (+https://github.com/ClimateSmartAgCollab/term-harvester)",
}


def _local_copy(name, source):
    reach = source.get("reachable_from") or {}
    cfg = {STRUCTURE_CSV: "structure_file", ELEMENT_CSV: "element_file",
           STRUCTURE_CSV_FR: "structure_file_fr", ELEMENT_CSV_FR: "element_file_fr"}[name]
    for p in (reach.get(cfg), os.path.join("sources", name), name):
        if p and os.path.exists(p):
            return p
    return None


def _download(url, timeout=120):
    req = urllib.request.Request(url, headers=_HTTP_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def fetch_statcan_sgc_source(key, source, config_file=MENU_CONFIG, locales=None):
    """Write the SGC CSVs and the IMDB pages of the SGC and its variants to the zip."""
    locales = _locales(config_file, locales)
    members = {}
    names = [STRUCTURE_CSV, ELEMENT_CSV]
    if "fr" in locales:
        names += [STRUCTURE_CSV_FR, ELEMENT_CSV_FR]
    for name in names:
        local = _local_copy(name, source)
        if local:
            with open(local, "rb") as f:
                members[name] = f.read()
            print(f"  {name}: {len(members[name]):,} bytes from {local}")
            continue
        try:
            members[name] = _download(_CSV_URLS[name])
            print(f"  {name}: {len(members[name]):,} bytes")
        except Exception as e:
            level = "Note" if name in (STRUCTURE_CSV_FR, ELEMENT_CSV_FR) else "Warning"
            print(f"  {level}: could not download {_CSV_URLS[name]} ({e})", file=sys.stderr)

    pages = {}
    # Base SGC: only need IMDB pages when the structure CSV was not downloaded.
    if STRUCTURE_CSV not in members:
        if crawl_statcan_pages(IMDB + SGC_TVD, locales, pages=pages,
                                label=f"SGC (TVD {SGC_TVD})") is None:
            print(f"  Warning: SGC pages not fetched", file=sys.stderr)
    # Variants: builtin variants (NS, ER) need no IMDB crawl.
    for v, spec in variant_specs(source).items():
        if spec.get("source") == "builtin":
            continue
        if crawl_statcan_pages(IMDB + spec["tvd"], locales, pages=pages,
                                label=f"{v} (TVD {spec['tvd']})") is None:
            print(f"  Warning: {v} pages not fetched", file=sys.stderr)
    if STRUCTURE_CSV not in members and not pages.get(IMDB + SGC_TVD):
        print(f"  Error: neither {STRUCTURE_CSV} nor the SGC's IMDB pages could be "
              f"read; {_zip_path(key)} not written", file=sys.stderr)
        return False

    os.makedirs("sources", exist_ok=True)
    path = _zip_path(key)
    tmp = path + ".tmp"
    manifest = {}
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in members.items():
            z.writestr(name, data)
        for i, (u, h) in enumerate(pages.items()):
            entry = f"pages/{i:04d}.html"
            z.writestr(entry, (h or "").encode("utf-8"))
            manifest[u] = entry
        z.writestr("pages/manifest.json", json.dumps(manifest, indent=2))
    os.replace(tmp, path)
    ok = sum(1 for h in pages.values() if h)
    print(f"  Wrote {path}: {len(members)} CSV file(s), {ok}/{len(pages)} IMDB pages")
    update_source_config(key, {"download_date": datetime.date.today().isoformat(),
                               "file_format": "zip"}, config_file)
    return True


def read_zip(path):
    """(csv members {name: bytes}, IMDB pages {url: html})."""
    members, pages = {}, {}
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        for n in names:
            if n.lower().endswith(".csv"):
                members[os.path.basename(n)] = z.read(n)
        if "pages/manifest.json" in names:
            manifest = json.loads(z.read("pages/manifest.json").decode("utf-8"))
            for u, entry in manifest.items():
                if entry in names:
                    h = z.read(entry).decode("utf-8", errors="replace")
                    if h:
                        pages[u] = h
    return members, pages


# ---------------------------------------------------------------------------
# The SGC tree
# ---------------------------------------------------------------------------

def sgc_parent(code):
    """Parent SGC code of an SGC code, from the code itself."""
    n = len(code)
    if n == 7:
        return code[:4]
    if n == 4:
        return code[:2]
    if n == 2:
        return code[0]
    return None


class Sgc:
    """The SGC 2021 tree: code -> title, level, parent, children."""

    def __init__(self):
        self.title = {}
        self.level = {}
        self.parent = {}
        self.children = collections.defaultdict(list)
        self.place_names = collections.defaultdict(list)

    def add(self, code, title, level=None):
        if code in self.title:
            return
        self.title[code] = normalize_text(title)
        self.level[code] = level or _LEVEL_BY_LEN.get(len(code), "")
        p = sgc_parent(code)
        self.parent[code] = p
        if p:
            self.children[p].append(code)

    def csds(self, code):
        """Set of CSD codes in (or equal to) an SGC unit."""
        memo = self.__dict__.setdefault("_csds", {})
        if code not in memo:
            if self.level.get(code) == "subdivision":
                memo[code] = frozenset([code])
            else:
                memo[code] = frozenset().union(
                    *[self.csds(c) for c in self.children.get(code, [])])
        return memo[code]


def read_sgc_csv(data):
    sgc = Sgc()
    for row in _read_csv(data):
        code = _col(row, "Code")
        title = _col(row, "Class title", "Titre de la classe", "Titre")
        if not code or not re.match(r"^\d+$", code):
            continue
        lvl = _LEVEL_BY_LEN.get(len(code))
        if not lvl:
            print(f"  Warning: SGC code {code!r} has an unexpected length", file=sys.stderr)
            continue
        sgc.add(code, title, lvl)
    missing = [c for c, p in sgc.parent.items() if p and p not in sgc.title]
    if missing:
        print(f"  Warning: {len(missing)} SGC codes have no parent row: "
              f"{', '.join(missing[:5])}", file=sys.stderr)
    return sgc


def read_place_names(sgc, data):
    for row in _read_csv(data):
        code = _col(row, "Code")
        name = normalize_text(_col(row, "Element Description English",
                                   "Element Description French", "Description"))
        kind = _col(row, "Element Type Label English", "Element Type Label French")
        if code in sgc.title and name and name != sgc.title[code]:
            if kind and not kind.lower().startswith(("place name", "nom")):
                name = f"{kind}: {name}"
            if name not in sgc.place_names[code]:
                sgc.place_names[code].append(name)


def read_titles_csv(data):
    """{code: title} from a (French) structure CSV."""
    out = {}
    for row in _read_csv(data):
        code = _col(row, "Code")
        title = _col(row, "Class title",
                     "Titres de classes",   # FR SGC 2021 column name
                     "Titre de la classe", "Titre de classe", "Titre")
        if code and title:
            out[code] = normalize_text(title)
    return out


# ---------------------------------------------------------------------------
# IMDB variant pages
# ---------------------------------------------------------------------------

_CPV_LINK = re.compile(r'href=["\']([^"\']*Function=getVD[^"\']*&amp;CPV=[^"\']+)["\']', re.I)
_STRUCT_LINK = re.compile(r'href=["\']([^"\']*Function=getVDStruct[^"\']*)["\']', re.I)
_DEF_LINK = re.compile(r'href=["\']([^"\']*Function=getVD[^"\']*&amp;D=1[^"\']*)["\']', re.I)


def _cpv_code(url):
    m = re.search(r"[?&]CPV=([^&]+)", url)
    return urllib.parse.unquote(m.group(1)) if m else ""


def _top_titles(index_html):
    """{CPV code: title} from the rows of a variant's main page table."""
    out = {}
    for tr in re.finditer(r"<tr\b[^>]*>(.*?)</tr>", index_html, re.I | re.S):
        link = _CPV_LINK.search(tr.group(1))
        if not link:
            continue
        code = _cpv_code(html.unescape(link.group(1)))
        cells = [normalize_text(html.unescape(strip_tags(c)))
                 for c in re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", tr.group(1), re.I | re.S)]
        cells = [c for c in cells if c and c != code]
        if cells:
            t = cells[0]
            out[code] = t[len(code):].strip() if t.startswith(code) and t != code else t
    return out


def variant_trees(pages, tvd, fr=False):
    """Occurrence trees of one IMDB classification or variant.

    Returns (tops, definitions) where tops is a list of trees, one per
    top-level category: [code, title, [child trees]]; or (None, {}) when the
    variant's main page is not in *pages*.  With fr=True the French pages are
    read, found from the English links (as the crawler fetched them).
    """
    loc = statcan_fr_url if fr else (lambda u: u)
    index_html = pages.get(IMDB + tvd)
    if not index_html or not pages.get(loc(IMDB + tvd)):
        return None, {}
    titles = _top_titles(pages[loc(IMDB + tvd)])

    def page(link_match):
        return pages.get(loc(html.unescape(link_match.group(1)))) if link_match else None

    defs = {}
    d = page(_DEF_LINK.search(index_html))
    if d:
        defs.update(parse_statcan_definitions(d))
    tops, seen = [], set()
    for m in _CPV_LINK.finditer(index_html):
        cpv_url = html.unescape(m.group(1))
        if cpv_url in seen:
            continue
        seen.add(cpv_url)
        code = _cpv_code(cpv_url)
        cpv_html = pages.get(cpv_url) or ""
        items = []
        st = page(_STRUCT_LINK.search(cpv_html))
        if st:
            items = parse_statcan_structure(st)
        d = page(_DEF_LINK.search(cpv_html))
        if d:
            defs.update(parse_statcan_definitions(d))
        # The structure page may list the category itself at indent 1, or
        # start with its children.
        top = [code, titles.get(code, ""), []]
        start = 0
        if items and items[0][0] == code:
            top[1] = top[1] or items[0][1]
            base_indent = items[0][2]
            start = 1
        else:
            base_indent = (min(i[2] for i in items) - 1) if items else 0
        stack = [(base_indent, top)]
        for c, t, ind in items[start:]:
            node = [c, t, []]
            while len(stack) > 1 and stack[-1][0] >= ind:
                stack.pop()
            stack[-1][1][2].append(node)
            stack.append((ind, node))
        tops.append(top)
    return tops, defs


# ---------------------------------------------------------------------------
# Weaving the variants onto the SGC
# ---------------------------------------------------------------------------

def _norm_title(t):
    return re.sub(r"\W+", " ", (t or "").casefold()).strip()


class Woven:
    """The enum's values: SGC units and variant units, with is_a and mixins."""

    def __init__(self, sgc):
        self.sgc = sgc
        self.title = dict(sgc.title)
        self.is_a = dict(sgc.parent)
        self.mixins = collections.defaultdict(list)
        self.description = {c: _LEVEL_LABEL[l] for c, l in sgc.level.items()}
        self.variant_of = {}             # variant value key -> variant key
        self.code_of = {}                # variant value key -> StatCan code
        self.counts = collections.Counter()

    def ancestors(self, key):
        """Every value reachable from *key* by is_a and mixins."""
        out, todo = set(), [key]
        while todo:
            k = todo.pop()
            for p in [self.is_a.get(k)] + self.mixins.get(k, []):
                if p and p not in out:
                    out.add(p)
                    todo.append(p)
        return out

    def add_mixin(self, key, parent):
        if parent == key or parent in self.ancestors(key):
            return False
        if key in self.ancestors(parent):
            return False                 # would make a cycle
        self.mixins[key].append(parent)
        return True

    def weave(self, vkey, spec, tops, defs):
        """Add one variant's units and the mixins that place SGC units in them."""
        levels = list(spec.get("levels") or [])
        labels = spec.get("labels") or {}
        sgc = self.sgc
        own = {}                          # value key -> depth (variant units)
        parents = collections.defaultdict(list)
        csd_anc = collections.defaultdict(set)   # CSD -> variant units above it
        unit_csds = collections.defaultdict(set)
        unit_anc = {}                     # variant unit -> variant units above it
        problems = collections.Counter()

        def value_key(code, title, depth):
            """(value key, prefix) of a structure item; prefix None for SGC units.

            A level the spec gives a prefix for is always the variant's own.
            Otherwise an item is the SGC unit with its code when the spec puts
            that SGC level there, or, failing that, when the titles agree.
            """
            lvl = levels[depth - 1] if 0 < depth <= len(levels) else None
            if lvl in _SGC_LEVELS or lvl is None:
                if code in sgc.title and (
                        sgc.level[code] == lvl or not title
                        or _norm_title(title) == _norm_title(sgc.title[code])):
                    return code, None
                if lvl is not None:
                    problems[f"items at the {lvl} level that are not SGC units "
                             f"(kept as {vkey}_ values)"] += 1
                lvl = None
            tag = lvl or vkey
            return f"{tag}_{code}", tag

        def walk(node, depth, parent_key, above):
            code, title, kids = node
            key, tag = value_key(code, title, depth)
            if tag:
                if key not in own:
                    own[key] = depth
                    self.title.setdefault(key, normalize_text(title) or code)
                    self.variant_of[key] = vkey
                    self.code_of[key] = code
                    d = defs.get(code)
                    if d:
                        self.description.setdefault(key, normalize_text(d))
                    unit_anc[key] = set(above)
                else:
                    unit_anc[key] &= set(above)
                if parent_key and parent_key not in parents[key]:
                    parents[key].append(parent_key)
                above = above + [key]
            elif sgc.level.get(key) == "subdivision":
                csd_anc[key] |= set(above)
                for u in above:
                    unit_csds[u].add(key)
            elif kids == [] and sgc.level.get(key) != "subdivision":
                # A unit with no CSDs listed under it: its SGC CSDs count.
                for c in sgc.csds(key):
                    csd_anc[c] |= set(above)
                    for u in above:
                        unit_csds[u].add(c)
            for k in kids:
                walk(k, depth + 1, key, above)

        for top in tops:
            walk(top, 1, None, [])

        # is_a of variant units: their first parent; further parents as mixins.
        # A root node for the variant itself is added so that all top-level
        # variant units (would otherwise have is_a=None) cluster under it.
        root_key = vkey
        if root_key not in self.title:
            self.title[root_key] = spec.get("title") or vkey
            self.is_a[root_key] = None
            self.variant_of[root_key] = vkey
            self.code_of[root_key] = vkey
            self.description[root_key] = (
                f"Statistics Canada {spec.get('title', vkey)} variant of the SGC 2021."
            )
        for key in sorted(own, key=lambda k: own[k]):
            ps = parents.get(key) or []
            self.is_a[key] = ps[0] if ps else root_key
            for p in ps[1:]:
                self.mixins[key].append(p)

        # Which variant units must each SGC unit reach?  Those holding all its CSDs.
        order = sorted(own, key=lambda k: -own[k])          # deepest first
        for key in sorted(own, key=lambda k: own[k]):
            for g in sorted(unit_anc.get(key, ()), key=lambda k: -own[k]):
                if g not in self.ancestors(key) and self.add_mixin(key, g):
                    self.counts["mixins"] += 1
        for code in sgc.title:                               # SGC order: top down
            cs = sgc.csds(code)
            if not cs or any(c not in csd_anc for c in cs):
                if sgc.level[code] == "subdivision" and code not in csd_anc:
                    problems["CSDs missing from the variant"] += 1
                continue
            need = set.intersection(*[csd_anc[c] for c in cs])
            for g in [u for u in order if u in need]:
                if g not in self.ancestors(code) and self.add_mixin(code, g):
                    self.counts["mixins"] += 1
        self.counts[f"{vkey} units"] = len(own)
        for p, n in problems.items():
            print(f"  Warning: {vkey}: {n} x {p}", file=sys.stderr)
        return len(own)

    def _weave_builtin(self, vkey, nodes, cd_mixins):
        """Shared core for builtin variant weaving (NS).

        Each entry in *nodes* is ``(title, is_a)`` or ``(title, is_a, description)``.
        """
        spec = VARIANTS[vkey]
        label = (spec.get("labels") or {}).get(vkey, "Unit")
        default_desc = f"{label} in the SGC 2021 variant for {spec.get('title', vkey)}."
        for key, node_data in nodes.items():
            title, is_a = node_data[0], node_data[1]
            custom_desc = node_data[2] if len(node_data) > 2 else None
            self.title[key] = title
            self.is_a[key] = is_a
            self.variant_of[key] = vkey
            # Strip prefix and trailing "-XX" for a clean code (used by _fr_titles).
            code = key
            if "_" in code:
                code = code.split("_", 1)[1]
            if "-" in code:
                code = code.rsplit("-", 1)[0]
            self.code_of[key] = code
            if custom_desc:
                self.description[key] = custom_desc
        for sgc_code, variant_key in cd_mixins.items():
            if sgc_code in self.title:
                self.add_mixin(sgc_code, variant_key)
        self.counts[f"{vkey} units"] = len(nodes)
        return len(nodes)

    def weave_builtin_ns(self):
        """Add the North/South variant from the hardcoded tables (no IMDB crawl)."""
        return self._weave_builtin("NS", _NS_NODES, _NS_CD_MIXINS)

    def weave_builtin_er(self):
        """Add the Economic Regions variant from the hardcoded tables (no IMDB crawl).

        Unlike NS, ER units are children of "ER" (the variant root) rather than
        of province nodes directly.  Province codes from ``_ER_NODES`` become mixins
        on each ER unit so the provincial grouping is still navigable.
        """
        spec = VARIANTS["ER"]
        prov_titles = {c: t for c, t in self.sgc.title.items() if len(c) == 2}
        # Root node for the ER variant.
        self.title["ER"] = spec.get("title", "Economic regions")
        self.is_a["ER"] = None
        self.variant_of["ER"] = "ER"
        self.code_of["ER"] = "ER"
        self.description["ER"] = (
            "Statistics Canada Economic Regions (ER) variant of the SGC 2021; "
            "groups census subdivisions into economic regions within each province or territory."
        )
        for key, (title, orig_is_a) in _ER_NODES.items():
            self.title[key] = title
            self.variant_of[key] = "ER"
            code = key
            if "_" in code:
                code = code.split("_", 1)[1]
            if "-" in code:
                code = code.rsplit("-", 1)[0]
            self.code_of[key] = code
            # Province codes (2-digit) become mixins; "ER" is the universal parent.
            if orig_is_a and len(orig_is_a) == 2 and orig_is_a.isdigit():
                self.is_a[key] = "ER"
                self.add_mixin(key, orig_is_a)
                # No description: province (mixin) + title already convey everything.
            else:
                # Halton sub-nodes: is_a is another ER unit; description explains the split.
                self.is_a[key] = orig_is_a
                self.description[key] = (
                    "Economic region sub-unit (Halton CSD-level split) in the SGC 2021 "
                    "Economic Regions variant."
                )
        for sgc_code, variant_key in _ER_CD_MIXINS.items():
            if sgc_code in self.title:
                self.add_mixin(sgc_code, variant_key)
        total = len(_ER_NODES) + 1  # +1 for the ER root node
        self.counts["ER units"] = total
        return total

    def dedup_titles(self):
        """Append a parenthetical qualifier to any two values that share a title.

        Passes (escalating specificity, applied until no collisions remain):
          1. Province abbreviation               "Aberdeen (NB)" vs "Aberdeen (SK)"
          2. Province + census-division name     "Alberton (PE, Kings)" vs ...
          3. Province + level-type abbreviation  "Holyrood (NL, CSD)" vs "(NL, CCS)"
          4. SGC key (last resort)               "Murray Harbour (1101002)" vs "(1101003)"

        Returns the number of titles changed.
        """
        sgc = self.sgc
        cd_titles = {c: t for c, t in sgc.title.items() if len(c) == 4}

        def _prov_code(key):
            """Return the 2-digit province code for any SGC or variant key."""
            code = key
            for pfx in ("ER_", "NS_", "SAC_", "SACP_", "CAR_", "CCS_"):
                if code.startswith(pfx):
                    code = code[len(pfx):]
                    break
            if "-" in code:
                code = code.rsplit("-", 1)[0]
            if len(code) >= 2 and code[:2].isdigit():
                return code[:2]
            # Walk is_a chain as fallback (e.g., for NS_ nodes)
            seen, cur = set(), self.is_a.get(key)
            while cur and cur not in seen:
                seen.add(cur)
                if len(cur) == 2 and cur.isdigit():
                    return cur
                cur = self.is_a.get(cur)
            return None

        def _cd_name(key):
            """Return the census-division title for a CSD or CCS key, or None."""
            code = key
            if code.startswith("CCS_"):
                code = code[4:].split("-")[0]
            if len(code) >= 4 and code[:4].isdigit():
                return cd_titles.get(code[:4])
            return None

        def _level_abbr(key):
            lv = sgc.level.get(key)
            if lv == "subdivision": return "CSD"
            if lv == "division":    return "CD"
            if lv == "province":    return "prov."
            if lv == "region":      return "region"
            if key.startswith("CCS_"): return "CCS"
            return self.variant_of.get(key) or "?"

        # Variant overlay nodes (NS_N, ER_1010-ER, SAC_A, …) are classification
        # labels, not place names — exclude them so they never get "(NB)" suffixes.
        place_keys = {k for k in self.title if not self.variant_of.get(k)}

        # orig: original titles (never modified here); qual: accumulates qualifier text.
        orig = {k: self.title[k] for k in place_keys}
        qual = {k: "" for k in place_keys}

        def current(k):
            q = qual[k]
            return f"{orig[k]} ({q})" if q else orig[k]

        for _pass in range(4):
            inv = collections.defaultdict(list)
            for k in place_keys:
                inv[current(k)].append(k)
            conflicts = [(t, ks) for t, ks in inv.items() if len(ks) > 1]
            if not conflicts:
                break
            for t, ks in conflicts:
                ks = [k for k in ks if current(k) == t]
                if len(ks) < 2:
                    continue
                if _pass == 0:
                    for k in ks:
                        p = _prov_code(k)
                        qual[k] = _PROV_ABBR.get(p, p) if p else "?"
                elif _pass == 1:
                    for k in ks:
                        p = _prov_code(k)
                        abbr = _PROV_ABBR.get(p, p) if p else "?"
                        cd = _cd_name(k)
                        qual[k] = f"{abbr}, {cd}" if cd else abbr
                elif _pass == 2:
                    for k in ks:
                        p = _prov_code(k)
                        abbr = _PROV_ABBR.get(p, p) if p else "?"
                        qual[k] = f"{abbr}, {_level_abbr(k)}"
                else:
                    for k in ks:
                        qual[k] = k

        changed = sum(1 for k in place_keys if qual[k])
        for k in place_keys:
            if qual[k]:
                self.title[k] = current(k)
        return changed

    def reduce(self):
        """Drop each mixin whose parent is reachable through the value's other parents."""
        dropped = 0
        for key in list(self.mixins):
            for m in list(self.mixins[key]):
                others = [self.is_a.get(key)] + [x for x in self.mixins[key] if x != m]
                if any(o and (o == m or m in self.ancestors(o)) for o in others):
                    self.mixins[key].remove(m)
                    dropped += 1
            if not self.mixins[key]:
                del self.mixins[key]
        return dropped


# ---------------------------------------------------------------------------
# -c
# ---------------------------------------------------------------------------

def _sgc_from_pages(pages):
    tops, _ = variant_trees(pages, SGC_TVD)
    if not tops:
        return None
    sgc = Sgc()

    def walk(n):
        code, title, kids = n
        if re.match(r"^\d+$", code) and len(code) in _LEVEL_BY_LEN:
            sgc.add(code, title)
        for k in kids:
            walk(k)
    for t in tops:
        walk(t)
    return sgc


def _fr_titles(pages, tvd, en_tops, prefix_of):
    """{value key: French title}, matching FR structure items to EN ones by position."""
    fr_tops, fr_defs = variant_trees(pages, tvd, fr=True)
    out = {}
    if not fr_tops or len(fr_tops) != len(en_tops):
        return out

    def walk(en, fr, depth):
        if en[0] != fr[0]:
            return
        k = prefix_of(en, depth)
        if k and fr[1]:
            out[k] = normalize_text(fr[1])
        for a, b in zip(en[2], fr[2]):
            walk(a, b, depth + 1)
    for a, b in zip(en_tops, fr_tops):
        walk(a, b, 1)
    return out


def build(key, source, members, pages, locales):
    """Return (Woven, French titles {value key: title})."""
    if STRUCTURE_CSV in members:
        sgc = read_sgc_csv(members[STRUCTURE_CSV])
        print(f"  SGC from {STRUCTURE_CSV}: " + ", ".join(
            f"{n} {l}" for l, n in collections.Counter(sgc.level.values()).items()))
    else:
        sgc = _sgc_from_pages(pages)
        if not sgc:
            print(f"  Error: no {STRUCTURE_CSV} and no SGC IMDB pages in "
                  f"{_zip_path(key)}", file=sys.stderr)
            return None, {}
        print(f"  SGC from IMDB pages (no {STRUCTURE_CSV}): {len(sgc.title)} units")
    if source.get("place_names", True) and ELEMENT_CSV in members:
        read_place_names(sgc, members[ELEMENT_CSV])

    woven = Woven(sgc)
    fr = {}
    if "fr" in locales:
        if STRUCTURE_CSV_FR in members:
            fr.update(read_titles_csv(members[STRUCTURE_CSV_FR]))
        else:
            sgc_tops, _ = variant_trees(pages, SGC_TVD)
            if sgc_tops:
                fr.update(_fr_titles(pages, SGC_TVD, sgc_tops,
                                     lambda n, d: n[0] if n[0] in sgc.title else None))

    for vkey, spec in variant_specs(source).items():
        if spec.get("source") == "builtin":
            if vkey == "NS":
                n = woven.weave_builtin_ns()
            elif vkey == "ER":
                n = woven.weave_builtin_er()
            else:
                print(f"  Warning: unknown builtin variant {vkey!r}", file=sys.stderr)
                continue
            print(f"  {vkey} ({spec.get('title', '')}): {n} units (builtin)")
            continue
        tops, defs = variant_trees(pages, spec["tvd"])
        if not tops:
            print(f"  Warning: no IMDB pages for variant {vkey} (TVD {spec['tvd']}) in "
                  f"{_zip_path(key)}; run -f {key}", file=sys.stderr)
            continue
        n = woven.weave(vkey, spec, tops, defs)
        print(f"  {vkey} ({spec.get('title', '')}): {n} units of its own")
        if "fr" in locales:
            keys_by_code = collections.defaultdict(list)
            for k, v in woven.variant_of.items():
                if v == vkey:
                    keys_by_code[woven.code_of[k]].append(k)

            def prefix_of(node, depth, _k=keys_by_code):
                ks = _k.get(node[0]) or []
                return ks[0] if len(ks) == 1 else None
            fr.update(_fr_titles(pages, spec["tvd"], tops, prefix_of))
    dropped = woven.reduce()
    if dropped:
        print(f"  Dropped {dropped} mixins already implied by other parents")
    deduped = woven.dedup_titles()
    if deduped:
        print(f"  Disambiguated {deduped} duplicate titles with province/CD/level qualifiers")
    return woven, fr


def permissible_values(woven, place_names=True):
    pvs = {}
    sgc = woven.sgc
    for k in list(woven.title):
        comments = None
        if place_names and sgc.place_names.get(k):
            comments = "Place names: " + "; ".join(sgc.place_names[k])
        add_permissible_value(
            pvs, k, title=woven.title[k], description=woven.description.get(k),
            is_a=woven.is_a.get(k), mixins=woven.mixins.get(k), comments=comments)
    return pvs


def process_statcan_sgc_source(key, source, config_file=MENU_CONFIG, locales=None):
    """Build sources/{key}.yaml from sources/{key}.zip."""
    path = _zip_path(key)
    if not os.path.exists(path):
        print(f"Skipping {key}: {path} not found — run -f {key} to fetch first",
              file=sys.stderr)
        return
    locales = _locales(config_file, locales)
    members, pages = read_zip(path)
    woven, fr = build(key, source, members, pages, locales)
    if woven is None:
        return
    pvs = permissible_values(woven, source.get("place_names", True))
    title = source.get("title") or _TITLE
    description = source.get("description") or _DESCRIPTION
    enum_name = source.get("enum_name") or key
    schema = make_config_schema(
        id=(source.get("reachable_from") or {}).get("source_ontology") or SGC_INDEX_URL,
        name=key, title=title, description=description,
        version=source.get("version") or "2021",
        prefixes={"statcan": IMDB},
        enums={enum_name: {"name": enum_name, "title": title, "description": description,
                           "permissible_values": pvs}},
    )
    if fr:
        fr_pvs = {k: {"title": t} for k, t in fr.items() if k in pvs}
        schema["extensions"] = _make_locale_extensions(
            statcan_fr_url(IMDB + SGC_TVD), key, schema["version"], "fr",
            enums={enum_name: {"permissible_values": fr_pvs}})
    yaml_path = f"sources/{key}.yaml"
    with open(yaml_path, "w", encoding="utf-8") as f:
        yaml.dump(schema, f, Dumper=IndentedDumper, default_flow_style=False, sort_keys=False)
    n_mix = sum(len(v) for v in woven.mixins.values())
    print(f"  Written {len(pvs):,} values ({len(woven.sgc.title):,} SGC, "
          f"{len(pvs) - len(woven.sgc.title):,} variant units; {n_mix:,} mixins) "
          f"to {yaml_path}")
    log_extraction(key, count=len(pvs),
                   lang_counts={"fr": len(fr)} if fr else None)


# ---------------------------------------------------------------------------
# -a
# ---------------------------------------------------------------------------

_SGC_URL_RE = re.compile(
    r"statcan\.gc\.ca/(en|fr)/(subjects|sujets)/(standard|norme)/(sgc|cgt)/2021/|"
    r"(^|/)sgc-cgt-2021-structure-(eng|fra)\.csv$", re.I)

# "STATCAN_SGC_NS", "STATCAN_SGC_ER", "STATCAN_SGC_SAC", etc.
_SGC_VARIANT_RE = re.compile(
    r"^STATCAN_SGC_(" + "|".join(re.escape(v) for v in VARIANTS) + r")$", re.I)


def new_entry(url=SGC_INDEX_URL):
    entry = {
        "title": _TITLE,
        "name": DEFAULT_KEY,
        "content_type": CONTENT_TYPE,
        "reachable_from": {"source_ontology": SGC_INDEX_URL},
        "variants": [],
        "place_names": True,
        "download_date": None,
    }
    if os.path.exists(url):
        entry["reachable_from"]["structure_file"] = url
        el = os.path.join(os.path.dirname(url), ELEMENT_CSV)
        if os.path.exists(el):
            entry["reachable_from"]["element_file"] = el
    return entry


def fetch_statcan_sgc_variant(key, source, variant, config_file=MENU_CONFIG, locales=None):
    """Add one IMDB variant's pages to an existing zip without re-downloading CSVs.

    If the zip does not yet exist, falls back to a full ``fetch_statcan_sgc_source``
    call.  Builtin variants (NS, ER) need no IMDB crawl; this returns True immediately
    for them.
    """
    spec = VARIANTS.get(variant, {})
    if spec.get("source") == "builtin":
        return True  # nothing to fetch; builtin tables are in memory
    if not spec.get("tvd"):
        print(f"  Warning: variant {variant!r} has no tvd; cannot fetch", file=sys.stderr)
        return False

    locales = _locales(config_file, locales)
    path = _zip_path(key)
    if not os.path.exists(path):
        print(f"  {path} not found; running full fetch")
        return fetch_statcan_sgc_source(key, source, config_file, locales)

    # Read existing zip content so we keep CSVs and previously crawled IMDB pages.
    members, existing_pages = read_zip(path)
    pages = dict(existing_pages)

    tvd = spec["tvd"]
    if crawl_statcan_pages(IMDB + tvd, locales, pages=pages,
                            label=f"{variant} (TVD {tvd})") is None:
        print(f"  Warning: {variant} pages not fetched", file=sys.stderr)

    # Re-write zip merging old + new pages.
    tmp = path + ".tmp"
    manifest = {}
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in members.items():
            z.writestr(name, data)
        for i, (u, h) in enumerate(pages.items()):
            entry = f"pages/{i:04d}.html"
            z.writestr(entry, (h or "").encode("utf-8"))
            manifest[u] = entry
        z.writestr("pages/manifest.json", json.dumps(manifest, indent=2))
    os.replace(tmp, path)
    new_pages = sum(1 for u, h in pages.items() if u not in existing_pages and h)
    print(f"  Updated {path}: +{new_pages} {variant} pages "
          f"({len(pages)} total IMDB pages)")
    update_source_config(key, {"download_date": datetime.date.today().isoformat()},
                         config_file)
    return True


def _add_sgc_variant(variant, config_file=MENU_CONFIG):
    """Add *variant* to the STATCAN_SGC source; fetch if needed; reprocess.

    Called by ``match_statcan_sgc`` when the user passes ``STATCAN_SGC_NS``,
    ``STATCAN_SGC_ER``, ``STATCAN_SGC_SAC``, etc. to ``-a``.  Creates the
    base STATCAN_SGC source if it does not yet exist.
    """
    variant = variant.upper()
    if variant not in VARIANTS:
        print(f"  Unknown SGC variant {variant!r}; known: {', '.join(VARIANTS)}",
              file=sys.stderr)
        return False

    locales = _locales(config_file)
    config = _config(config_file)
    sources = config.setdefault("sources", {})

    # Ensure the base STATCAN_SGC entry exists (creates zip if absent).
    if DEFAULT_KEY not in sources:
        entry = new_entry()
        sources[DEFAULT_KEY] = entry
        write_config(config, config_file)
        print(f"  Added '{DEFAULT_KEY}' to {config_file}")
        if not fetch_statcan_sgc_source(DEFAULT_KEY, entry, config_file, locales):
            return False
        config = _config(config_file)

    # Add the variant to the variants list.
    source = config["sources"][DEFAULT_KEY]
    want = source.get("variants") or []
    if isinstance(want, dict):
        want = list(want)
    if variant in [str(v).upper() for v in want]:
        print(f"  Variant {variant!r} already in {DEFAULT_KEY} variants; reprocessing")
    else:
        want = list(want) + [variant]
        update_source_config(DEFAULT_KEY, {"variants": want}, config_file)
        print(f"  Added variant {variant!r} to {DEFAULT_KEY} (variants: {want})")
        config = _config(config_file)

    source = config["sources"][DEFAULT_KEY]
    spec = VARIANTS[variant]

    if spec.get("source") == "builtin":
        print(f"  {variant} is a builtin variant (no IMDB crawl needed)")
    else:
        # Fetch only the new variant's IMDB pages, preserving the existing zip.
        fetch_statcan_sgc_variant(DEFAULT_KEY, source, variant, config_file, locales)
        config = _config(config_file)
        source = config["sources"][DEFAULT_KEY]

    process_statcan_sgc_source(DEFAULT_KEY, source, config_file, locales)
    return True


def match_statcan_sgc(url, config_file=MENU_CONFIG):
    """Return True if *url* is an SGC 2021 page, structure CSV, bare alias
    (``STATCAN_SGC``), or variant shortcut (``STATCAN_SGC_NS``, etc.) and was handled."""
    url = url.strip()

    # Bare alias: "STATCAN_SGC" → treat as the canonical SGC 2021 index URL.
    if url.upper() == "STATCAN_SGC":
        url = "https://www.statcan.gc.ca/en/subjects/standard/sgc/2021/index"

    # Variant shortcut: "STATCAN_SGC_NS", "STATCAN_SGC_SAC", etc.
    m = _SGC_VARIANT_RE.match(url)
    if m:
        return _add_sgc_variant(m.group(1), config_file)

    if not _SGC_URL_RE.search(url):
        return False
    config = _config(config_file)
    if DEFAULT_KEY in (config.get("sources") or {}):
        print(f"  Skipping {url}: source key '{DEFAULT_KEY}' already exists in {config_file}")
        return True
    entry = new_entry(url)
    config.setdefault("sources", {})[DEFAULT_KEY] = entry
    write_config(config, config_file)
    print(f"  Added '{DEFAULT_KEY}' to {config_file}")
    if fetch_statcan_sgc_source(DEFAULT_KEY, entry, config_file):
        process_statcan_sgc_source(DEFAULT_KEY, _config(config_file)["sources"][DEFAULT_KEY],
                                    config_file)
    return True
