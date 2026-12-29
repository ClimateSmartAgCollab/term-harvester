"""FoodOn reference ingredients ("FOODON_Reference_Ingredient") source for term_harvester.py.

FoodOn is the hub that ties the food reference sources together: each FoodOn
term lists the USDA FoodData Central foods (USDA_FDC source) and the
Engineering ToolBox table rows (ETB source) it covers, and sits under its
FoodOn parent.  Its reference_table: option (source_foodon_tables.py) joins
their values on FoodOn ids.

Where FoodOn comes from
-----------------------
FoodOn's own edit file and its imports on GitHub, which are newer than the
released ``foodon.owl``:

  https://raw.githubusercontent.com/FoodOntology/foodon/master/src/ontology/foodon-edit.ofn

``-f`` downloads that file, ``catalog-v001.xml`` beside it, and every file the
catalog maps an import to (``components/*.ofn``, ``imports/*.owl``; all are
OWL functional syntax), into ``sources/{key}.zip``.  ``reachable_from.
source_ontology`` may name another branch, a fork, or a local copy of the
edit file (its catalog and imports are then read from the same folder).
No ontology service is used: ``-c`` reads labels, synonyms, ``SubClassOf``
parents (and the named classes of ``EquivalentClasses`` intersections) and
``owl:deprecated`` from the zip itself.

Only two branches are searched for terms (``reachable_from.source_nodes``):
food material FOODON:00002403 and organism material FOODON:03420116, leaving
out agency food product type FOODON:03400361 (EFSA FoodEx2 terms) inside food
material (``exclude_nodes``).  Deprecated classes and labels starting
"obsolete" are left out too.

ETB rows to FoodOn
------------------
Engineering ToolBox names are generic ("Apples", "Figs, fresh"), so each ETB
row maps to FoodOn directly.  ``-c`` matches every row of every table in
``sources/ETB.zip`` against FoodOn labels and synonyms in the searched branches
(see ``_Matcher``), following natural semantics:

- No state named ("Apples"), or raw / fresh named: the raw form,
  ``apple (raw)``.  FoodOn's plain ``apple`` assumes no state, so it is kept
  only where FoodOn has no raw form.
- Another state named (dried, cooked, roasted, canned, smoked, ground, ...):
  the matching FoodOn state term, ``fig (dried)``; where FoodOn has none, a
  broad match to the state category of the food's group, ``fish (smoked)``.
  A state is never guessed.
- Processed products (milk, cream, juice, honey, flour, oil, sugar, ...): no
  raw form is assumed; milk, cream and juice take their usual liquid form,
  ``cow milk (liquid)``, where FoodOn has it.
- Qualifiers are kept: "Tomatoes, mature green" maps to ``green tomato (raw)``.
- Curated overrides win (``_ETB_FOODON_OVERRIDES`` plus the config's
  ``etb_foodon_overrides``), including draft FoodOn terms not yet in the
  edit file.

Every row's best match, its predicate, a confidence (high, medium, low), the
state words found and up to four other candidates are written to the review
table ``sources/{key}_etb_candidates.tsv`` on every ``-c``.

The curated mapping file
------------------------
``sources/{key}_mappings.tsv`` (``mapping_file:`` to rename it) holds the ETB
to FoodOn mappings actually used, as SSSOM columns: subject_id (the ETB
CURIE), subject_label, predicate_id (skos:exactMatch, skos:broadMatch: FoodOn
is broader, skos:closeMatch, skos:narrowMatch), object_id (FoodOn CURIE),
object_label, mapping_justification, confidence, comment.  When it does not
exist, ``-c`` seeds it from the candidates: curated overrides
(semapv:ManualMappingCuration) and high and medium confidence matches
(semapv:LexicalMatching).  After that ``-c`` only reads it, so it can be
edited by hand: delete a row to drop a mapping, change object_id to repoint
one, or add one.  The Engineers_Toolbox source reads the same file and puts
each ETB value's FoodOn term in its own mapping lists.

USDA foods to FoodOn
--------------------
The USDA side comes from the FoodOn / USDA SR Legacy mapping sheet as the
USDA_FDC source reads it (its USDA_Single_Taxon_Food and
USDA_Multi_Component_Food foods, with the same re-judged match types and
repairs); the source key is named in ``uses:``.  NDB numbers are reused
across SR Legacy and Foundation Foods for different foods (9501 is
"Apples, raw, golden delicious" in SR Legacy and "Apples, honeycrisp" in
Foundation Foods), so foods are named here by dataset: ``usda_sr_food:9003``,
``usda_ff_food:9501``.  The Foundation Foods rows that USDA_Single_Taxon_Food
leaves out because SR Legacy uses the same number for another food are kept
here with their own FoodOn terms.

Enumerations
------------
FOODON_Reference_Food
    One permissible value per FoodOn term that a USDA food or an ETB row maps
    to, keyed as FoodOn names the class (``FOODON_03301710``), with
    ``meaning`` its CURIE, ``title`` its FoodOn label, ``is_a`` its FoodOn
    parent (other parents in ``mixins``) and every connecting ancestor up to
    the searched branches, so the values form one tree.  Mappings are seen
    from the FoodOn term: a USDA food or ETB row whose FoodOn term is broader
    is in the term's ``narrow_mappings``, and so on.  Terms outside the
    searched branches have no ``is_a`` and say so in ``comments``; deprecated
    FoodOn terms get ``status: obsolete``; draft terms (in an override but not
    yet in FoodOn) take the override's label.
FOODON_FDC_Map
    USDA_Single_Taxon_Food and USDA_Multi_Component_Food turned around, as
    the USDA_FDC source used to build it: one value per FoodOn term, the
    foods listed as ``USDA_Single_Taxon_Food`` / ``USDA_Multi_Component_Food``
    CURIEs, titled with the sheet's FoodOn label, flat.

Config entry (see README.md):

    FOODON_Reference_Ingredient:
      content_type: FOODON_REF
      reachable_from:
        source_ontology: https://raw.githubusercontent.com/FoodOntology/foodon/master/src/ontology/foodon-edit.ofn
        source_nodes: [FOODON:03420116, FOODON:00002403]
        exclude_nodes: [FOODON:03400361]
      uses: [USDA_FDC_Reference_Terms, ETB]
      enums: [FOODON_Reference_Food, FOODON_FDC_Map]
      slots: all
"""

import collections
import csv
import datetime
import io
import os
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

import yaml

import source_engineers_toolbox as etb
import source_usda_fdc as usda
from source_utils import (
    MENU_CONFIG,
    IndentedDumper,
    log_extraction,
    make_config_schema,
    update_source_config,
    write_config,
)

CONTENT_TYPE = "FOODON_REF"
DEFAULT_KEY = "FOODON_Reference_Ingredient"
FOODON_EDIT_URL = ("https://raw.githubusercontent.com/FoodOntology/foodon/master/"
                   "src/ontology/foodon-edit.ofn")
CATALOG = "catalog-v001.xml"
FOOD_MATERIAL = "FOODON:00002403"
ORGANISM_MATERIAL = "FOODON:03420116"
AGENCY_PRODUCT_TYPE = "FOODON:03400361"
DEFAULT_SOURCE_NODES = [ORGANISM_MATERIAL, FOOD_MATERIAL]
DEFAULT_EXCLUDE_NODES = [AGENCY_PRODUCT_TYPE]

_TITLE = "FoodOn Reference Ingredients"
_DESCRIPTION = (
    "FoodOn terms for foods and food materials, each with the USDA FoodData Central "
    "foods (SR Legacy and Foundation Foods) and Engineering ToolBox table rows it "
    "covers, and its FoodOn parent, read from FoodOn's foodon-edit.ofn and imports."
)
_CLASS_NAME = "FOODONReferenceIngredient"
_CLASS_TITLE = "FoodOn Reference Ingredient"

_OBO = "http://purl.obolibrary.org/obo/"
_TH = "https://github.com/ClimateSmartAgCollab/term-harvester/"
PREFIXES = {
    "FOODON": _OBO + "FOODON_",
    "usda_sr_food": _TH + "USDA_SR_Food/",
    "usda_ff_food": _TH + "USDA_FF_Food/",
}
_FDC_MAP_PREFIXES = {
    "FOODON": _OBO + "FOODON_",
    "usda_single_taxon_food": _TH + "USDA_Single_Taxon_Food/",
    "usda_multi_component_food": _TH + "USDA_Multi_Component_Food/",
}

_ENUMS = ("FOODON_Reference_Food", "FOODON_FDC_Map")

# Curated ETB -> FoodOn terms (Damion, 2026-12-15 and 2026-12-16).  They win
# over the matcher.  Draft terms are not in foodon-edit.ofn yet, so their
# label is given here.  The config's etb_foodon_overrides (same keys) adds to
# or replaces these.
_ETB_FOODON_OVERRIDES = [
    {"subject_id": "etb_bd:coffee_ground", "object_id": "FOODON:00005828",
     "object_label": "ground coffee",
     "comment": "Damion, 2026-12-15: draft FoodOn term, not yet in foodon-edit.ofn"},
    {"subject_id": "etb_density:coffee_ground", "object_id": "FOODON:00005828",
     "object_label": "ground coffee",
     "comment": "Damion, 2026-12-15: draft FoodOn term, not yet in foodon-edit.ofn"},
    {"subject_id": "etb_bd:brewers_grain_spent_dry", "object_id": "FOODON:03305501",
     "object_label": "spent brewers grain (dry)",
     "comment": "Damion, 2026-12-15: existing term, renamed (label here is his wording)"},
    {"subject_id": "etb_bd:brewers_grain_spent_wet", "object_id": "FOODON:00005829",
     "object_label": "spent brewers grain (wet)",
     "comment": "Damion, 2026-12-15: draft FoodOn term, not yet in foodon-edit.ofn"},
    {"subject_id": "etb_density:brewers_grain", "object_id": "FOODON:00005829",
     "object_label": "spent brewers grain (wet)",
     "comment": "Damion, 2026-12-16: plain Brewers grain density row maps to the wet draft term"},
]

# ---------------------------------------------------------------------------
# ETB↔USDA food mapping tables and helpers
# ---------------------------------------------------------------------------
# Hand-checked matches of ETB bulk density materials to USDA foods: (ETB
# material, NDB number, mapping slot on the USDA food).  exact_mappings where the ETB
# material and the USDA food are the same food in the same state; any other
# slot reads from the USDA food's side (broad_mappings: the ETB material is
# broader).  Single taxon foods go in USDA_Single_Taxon_Food, multi-component
# foods (single taxon 0 in the sheet) in USDA_Multi_Component_Food.  A config
# entry's etb_mappings list (the same three fields, and a fourth, the table's
# prefix, for a table other than ETB_BD) adds to or replaces these by table,
# ETB material and NDB number.
# ETB materials with no matching USDA food: Beans (no generic USDA food),
# Brewers grain and Grain, distillery spent (not in SR Legacy), Coffee beans,
# Coffee ground and roasted (only brewed and instant coffee in SR Legacy),
# Corn syrup (USDA has dark and light), Grain, Corn - ear, Grain, Rice rough,
# Grain, Rice, hulled and Rice, clean (state unclear), Mustard seed (USDA has
# only ground), Oil, vegetable (a class, not one oil), Peanuts in shells,
# Rapeseed, Soybeans, cracked, Sugar, raw cane, Sugar, sucrose (crystal
# density of the chemical), Walnut shells, crushed, Wheat and Grain, Wheat
# (USDA has six wheat classes, no generic wheat).
_ETB_MAPPINGS = [
    ("Barley", "20004", "exact_mappings"),
    ("Grain, Barley", "20004", "exact_mappings"),
    ("Beets, whole", "11080", "exact_mappings"),
    ("Butter", "1001", "exact_mappings"),
    ("Cashew nuts", "12087", "exact_mappings"),
    ("Corn, shelled", "20014", "exact_mappings"),
    ("Grain, Corn - shelled", "20014", "exact_mappings"),
    ("Corn starch, loosely packed", "20027", "exact_mappings"),
    ("Corn starch, tightly packed", "20027", "exact_mappings"),
    ("Flour, wheat", "20081", "exact_mappings"),
    ("Grain, Flax", "12220", "exact_mappings"),
    ("Grain, Millet", "20031", "exact_mappings"),
    ("Oats", "20038", "exact_mappings"),
    ("Grain, Oats", "20038", "exact_mappings"),
    ("Rye", "20062", "exact_mappings"),
    ("Grain, Rye", "20062", "exact_mappings"),
    ("Honey", "19296", "exact_mappings"),
    ("Milk, whole dried", "1212", "exact_mappings"),
    ("Peanuts, shelled", "16087", "exact_mappings"),
    ("Peas, dried", "16085", "exact_mappings"),
    ("Salt, Sodium Chloride", "2047", "exact_mappings"),
    ("Soybeans, whole", "16108", "exact_mappings"),
    ("Sugar, granulated", "19335", "exact_mappings"),
    # Multi-component foods
    ("Mayonnaise", "4025", "exact_mappings"),
    ("Mayonnaise, light", "4641", "exact_mappings"),
    ("Coconut, shredded", "12179", "broad_mappings"),   # USDA's is sweetened
]

# The specific heat, pH and water content tables matched the same way.  Only
# exact_mappings say the ETB values hold for the USDA food; close_mappings
# name a near match (another variety, a cooked or canned form, a related
# animal) that should not lend its values.
# ETB_SHC_Isobaric_Food materials with no USDA food: cuts and carcasses that USDA splits
# by grade and trim (Beef cuts, Beef, hamburger, Lamb, carcass, Veal, carcass,
# flank and quarter), organs and fish named without a species (Brains,
# Kidneys, Gizzards, Crabs, Cod Roe, Fish, canned / fresh, Perch, Pickerel,
# Porgy, Reindeer, Salmon, Sand dab, Sardines, Terrapin, Trout, Whitefish),
# mixed foods with no single USDA match (Candy, Chocolate, Cream, Cheese,
# cottage, Ice cream, Figs, candied, Pickles, mixed and sour and dill, Pig's
# feet, pickled, Sausages but frankfurter, Tomato soup, concentrate, Tripe,
# pickled), juices USDA does not list fresh (Grape, Loganberry, Peach,
# Raspberry, Strawberry juice), and Coconut, Currants, Dates, Flour, Lettuce,
# Mushrooms, dried, Persimmons, Raspberries, black, Rice, 10% moisture,
# Starch (more than one USDA food each, or the state is unclear).
_ETB_SHC_MAPPINGS = [
    ("Apples", "9003", "exact_mappings"),
    ("Apricots, fresh", "9021", "exact_mappings"),
    ("Artichokes", "11007", "exact_mappings"),
    ("Asparagus", "11011", "exact_mappings"),
    ("Asparagus beans", "11199", "exact_mappings"),     # yardlong bean
    ("Avocados", "9037", "exact_mappings"),
    ("Bacon", "10123", "exact_mappings"),
    ("Bananas", "9040", "exact_mappings"),
    ("Bass", "15003", "broad_mappings"),
    ("Beef, corned", "13346", "exact_mappings"),
    ("Beets", "11080", "exact_mappings"),
    ("Blackberry", "9042", "exact_mappings"),
    ("Blueberries", "9050", "exact_mappings"),
    ("Broccoli", "11090", "exact_mappings"),
    ("Brussels sprouts", "11098", "exact_mappings"),
    ("Butter", "1001", "exact_mappings"),
    ("Butter-fish", "15007", "exact_mappings"),
    ("Cabbage", "11109", "exact_mappings"),
    ("Carp", "15008", "exact_mappings"),
    ("Carrots", "11124", "exact_mappings"),
    ("Cauliflower", "11135", "exact_mappings"),
    ("Celery", "11143", "exact_mappings"),
    ("Chard", "11147", "exact_mappings"),
    ("Cherries, sour", "9063", "exact_mappings"),
    ("Cherries, sweet", "9070", "exact_mappings"),
    ("Chicken, squab", "5160", "close_mappings"),      # squab is pigeon
    ("Chicken, broilers", "5006", "exact_mappings"),
    ("Chicken, fryers", "5006", "exact_mappings"),
    ("Chicken, hens", "5123", "close_mappings"),       # USDA: stewing chicken
    ("Chicken, capons", "5135", "exact_mappings"),
    ("Clams, meat only", "15157", "exact_mappings"),
    ("Codfish", "15015", "exact_mappings"),
    ("Cow-peas, fresh", "11191", "exact_mappings"),
    ("Cow-peas, dry", "16062", "exact_mappings"),
    ("Crab apples", "9077", "exact_mappings"),
    ("Cranberries", "9078", "exact_mappings"),
    ("Cucumber", "11205", "exact_mappings"),
    ("Dandelion greens", "11207", "exact_mappings"),
    ("Eels", "15025", "exact_mappings"),
    ("Eggs", "1123", "exact_mappings"),
    ("Eggplant", "11209", "exact_mappings"),
    ("Endive", "11213", "exact_mappings"),
    ("Figs, fresh", "9089", "exact_mappings"),
    ("Figs, dried", "9094", "exact_mappings"),
    ("Flounders", "15028", "exact_mappings"),
    ("Frogs, legs", "80200", "exact_mappings"),
    ("Garlic", "11215", "exact_mappings"),
    ("Goose", "5146", "exact_mappings"),
    ("Gooseberry", "9107", "exact_mappings"),
    ("Granadilla", "9231", "close_mappings"),          # USDA: purple passion-fruit
    ("Grapefruit", "9111", "exact_mappings"),
    ("Grapes", "9132", "close_mappings"),              # USDA: European type
    ("Guavas", "9139", "exact_mappings"),
    ("Guinea hen", "5151", "exact_mappings"),
    ("Haddock", "15033", "exact_mappings"),
    ("Halibut", "15036", "exact_mappings"),
    ("Herring, smoked", "15042", "close_mappings"),    # USDA: kippered
    ("Horseradish, prepared", "2055", "exact_mappings"),
    ("Kale", "11233", "exact_mappings"),
    ("Kidney beans, dried", "16027", "exact_mappings"),
    ("Kohlrabi", "11241", "exact_mappings"),
    ("Kumquats", "9149", "exact_mappings"),
    ("Lamb, leg", "17011", "exact_mappings"),
    ("Lamb, rib cut", "17029", "exact_mappings"),
    ("Lamb, shoulder", "17035", "exact_mappings"),
    ("Lard", "4002", "exact_mappings"),
    ("Leeks", "11246", "exact_mappings"),
    ("Lemons", "9150", "close_mappings"),              # USDA: without peel
    ("Lemon juice", "9152", "exact_mappings"),
    ("Lima beans", "11031", "exact_mappings"),
    ("Limes", "9159", "exact_mappings"),
    ("Lime juice", "9160", "exact_mappings"),
    ("Litchi fruits, dried", "9165", "exact_mappings"),
    ("Liver, raw beef", "13325", "exact_mappings"),
    ("Lobsters", "15147", "exact_mappings"),
    ("Loganberries", "9167", "close_mappings"),        # USDA: frozen
    ("Milk, cow - whole pasteurized", "1211", "exact_mappings"),
    ("Milk, dry no fat", "1091", "exact_mappings"),
    ("Milk, skim", "1151", "exact_mappings"),
    ("Skim milk", "1151", "exact_mappings"),
    ("Mushrooms, fresh", "11260", "close_mappings"),   # USDA: white mushrooms
    ("Muskmelons", "9181", "exact_mappings"),          # cantaloupe
    ("Nectarines", "9191", "exact_mappings"),
    ("Nuts, Almonds", "12061", "exact_mappings"),
    ("Nuts, Peanuts raw", "16087", "exact_mappings"),
    ("Nuts, Peanuts roasted salted", "16090", "close_mappings"),
    ("Nuts, Pecans", "12142", "exact_mappings"),
    ("Nuts, Walnuts", "12155", "exact_mappings"),
    ("Olives, green", "9195", "exact_mappings"),
    ("Onions", "11282", "exact_mappings"),
    ("Onion, Welsh", "11293", "exact_mappings"),
    ("Oranges, fresh", "9200", "exact_mappings"),
    ("Orange juice", "9206", "exact_mappings"),
    ("Oysters", "15167", "close_mappings"),            # USDA: eastern, wild
    ("Peaches, Georgina", "9236", "exact_mappings"),   # origin only
    ("Peaches, North Carolina", "9236", "exact_mappings"),
    ("Peaches, Maryland", "9236", "exact_mappings"),
    ("Peaches, New Jersey", "9236", "exact_mappings"),
    ("Pears, Bartlet", "9252", "narrow_mappings"),
    ("Pears, Beurre Bosc", "9414", "exact_mappings"),
    ("Pears. dried", "9259", "exact_mappings"),
    ("Peas, young", "11304", "narrow_mappings"),
    ("Peas, medium", "11304", "narrow_mappings"),
    ("Peas, old", "11304", "narrow_mappings"),
    ("Peas, split", "16085", "exact_mappings"),
    ("Peppers, ripe", "11821", "close_mappings"),      # USDA: sweet red
    ("Pheasant", "5153", "exact_mappings"),
    ("Pickles, sweet", "11940", "exact_mappings"),
    ("Pike", "15062", "broad_mappings"),
    ("Pineapple, fresh", "9266", "exact_mappings"),
    ("Pineapple, juice", "9273", "close_mappings"),
    ("Plums", "9279", "exact_mappings"),
    ("Pomegranate", "9286", "exact_mappings"),
    ("Pompano", "15068", "exact_mappings"),
    ("Pork, bacon", "10123", "exact_mappings"),
    ("Pork, ham", "10008", "exact_mappings"),
    ("Pork, loin", "10020", "exact_mappings"),
    ("Pork, shoulder", "10070", "exact_mappings"),
    ("Pork, spareribs", "10088", "exact_mappings"),
    ("Pork, salted", "10165", "exact_mappings"),
    ("Potato", "11352", "exact_mappings"),
    ("Prickly pears", "9287", "exact_mappings"),
    ("Prunes", "9291", "exact_mappings"),
    ("Pumpkin", "11422", "exact_mappings"),
    ("Quinces", "9296", "exact_mappings"),
    ("Rabbit", "17177", "close_mappings"),
    ("Radishes", "11429", "exact_mappings"),
    ("Raisins", "9298", "close_mappings"),             # USDA: dark, seedless
    ("Raspberries, red", "9302", "exact_mappings"),
    ("Rhubarb", "9307", "exact_mappings"),
    ("Rose Apple", "9312", "exact_mappings"),
    ("Rutabagas", "11435", "exact_mappings"),
    ("Sapodilla", "9313", "exact_mappings"),
    ("Sapote", "9314", "close_mappings"),              # USDA: mamey sapote
    ("Sauerkraut", "11439", "exact_mappings"),
    ("Sausage, Frankfurter", "7950", "exact_mappings"),
    ("Shad", "15094", "exact_mappings"),
    ("Shrimp", "15270", "exact_mappings"),
    ("Spanish mackerel", "15051", "exact_mappings"),
    ("Strawberries", "9316", "exact_mappings"),
    ("String beans", "11052", "exact_mappings"),
    ("Sturgeon, raw", "15104", "exact_mappings"),
    ("Sturgeon, smoked", "15106", "exact_mappings"),
    ("Sugar apple, fresh", "9321", "exact_mappings"),
    ("Sweet potatoes", "11507", "exact_mappings"),
    ("Swordfish", "15110", "exact_mappings"),
    ("Tomatoes, red", "11529", "exact_mappings"),
    ("Tomatoes, green", "11527", "exact_mappings"),
    ("Tomato, juice", "11886", "close_mappings"),      # USDA: canned
    ("Tongue, beef", "13339", "exact_mappings"),
    ("Tongue, calf", "17222", "exact_mappings"),
    ("Tongue, lamb", "17220", "exact_mappings"),
    ("Tongue, pork", "10121", "exact_mappings"),
    ("Tongue, sheep", "17220", "close_mappings"),
    ("Tripe, beef", "13341", "exact_mappings"),
    ("Turkey", "5165", "exact_mappings"),
    ("Turnips", "11564", "exact_mappings"),
    ("Turtle", "93600", "broad_mappings"),
    ("Veal, loin", "17104", "exact_mappings"),
    ("Veal, rib", "17110", "exact_mappings"),
    ("Veal, shank", "17435", "exact_mappings"),
    ("Venison", "17164", "exact_mappings"),
    ("Watercress", "11591", "exact_mappings"),
    ("Watermelon", "9326", "exact_mappings"),
    ("Yams", "11601", "exact_mappings"),
]

# ETB_PH materials with no USDA food: Aloe Vera, Apricots, canned, Bass, sea,
# broiled, Beans, Beers, Cheese, Cherries, Chili sauce, Cider, Cod liver,
# Crab meat, Crackers, Cranberry juice, Curry sauce, Dates, Fruit cocktail,
# Jams, Jellies, Strawberry jam, Melons, Salmon, Sardines, Sherry, Soft
# drinks, Soybean milk, Squash, Tea, Tuna, Vegetable juice, Vinegar, Wines.
_ETB_PH_MAPPINGS = [
    ("Abalone", "15155", "exact_mappings"),
    ("Apples", "9003", "exact_mappings"),
    ("Apricots", "9021", "exact_mappings"),
    ("Apricots, nectar", "9036", "close_mappings"),    # USDA: added vitamin C
    ("Artichokes", "11007", "exact_mappings"),
    ("Asparagus", "11011", "exact_mappings"),
    ("Avocados", "9037", "exact_mappings"),
    ("Bananas", "9040", "exact_mappings"),
    ("Beets", "11080", "exact_mappings"),
    ("Beets, canned", "11082", "close_mappings"),
    ("Blackberries", "9042", "exact_mappings"),
    ("Blueberries", "9050", "exact_mappings"),
    ("Bread, white", "18069", "exact_mappings"),
    ("Broccoli, cooked", "11091", "exact_mappings"),
    ("Butter", "1001", "exact_mappings"),
    ("Buttermilk", "1230", "close_mappings"),
    ("Cabbage", "11109", "exact_mappings"),
    ("Cactus", "11963", "close_mappings"),             # USDA: nopales
    ("Calamari (squid)", "15175", "exact_mappings"),
    ("Capers", "2054", "exact_mappings"),
    ("Carp", "15008", "exact_mappings"),
    ("Carrots", "11124", "exact_mappings"),
    ("Celery", "11143", "exact_mappings"),
    ("Coconut", "12104", "exact_mappings"),
    ("Coconut milk", "12117", "exact_mappings"),
    ("Corn", "11167", "close_mappings"),               # USDA: sweet, yellow
    ("Cuttlefish", "15163", "exact_mappings"),
    ("Eel", "15025", "exact_mappings"),
    ("Eggs, fresh", "1123", "exact_mappings"),
    ("Flour, wheat", "20081", "exact_mappings"),
    ("Gooseberries", "9107", "exact_mappings"),
    ("Grapefruit", "9111", "exact_mappings"),
    ("Grapes", "9132", "close_mappings"),
    ("Herring", "15039", "broad_mappings"),
    ("Hominy (lye)", "20030", "close_mappings"),
    ("Horseradish", "2055", "close_mappings"),
    ("Ketchup", "11935", "exact_mappings"),
    ("Leeks", "11246", "exact_mappings"),
    ("Lemons", "9150", "close_mappings"),
    ("Lemon juice", "9152", "exact_mappings"),
    ("Limes", "9159", "exact_mappings"),
    ("Lime juice", "9160", "exact_mappings"),
    ("Mango", "9176", "exact_mappings"),
    ("Maple syrup", "19353", "exact_mappings"),
    ("Milk, cows", "1211", "close_mappings"),
    ("Molasses", "19304", "exact_mappings"),
    ("Mustard", "2046", "close_mappings"),             # USDA: prepared, yellow
    ("Nectarines", "9191", "exact_mappings"),
    ("Olives, green, fermented", "9195", "exact_mappings"),
    ("Olives, black", "9193", "close_mappings"),
    ("Oranges", "9200", "exact_mappings"),
    ("Oysters", "15167", "close_mappings"),
    ("Peaches", "9236", "exact_mappings"),
    ("Peanut butter", "16398", "close_mappings"),
    ("Pears", "9252", "exact_mappings"),
    ("Peas", "11304", "close_mappings"),
    ("Pickles, sour", "11941", "exact_mappings"),
    ("Pickles, dill", "11937", "exact_mappings"),
    ("Pimento", "11943", "exact_mappings"),
    ("Plums", "9279", "exact_mappings"),
    ("Potatoes", "11352", "exact_mappings"),
    ("Pumpkin", "11422", "exact_mappings"),
    ("Raspberries", "9302", "exact_mappings"),
    ("Rhubarb", "9307", "exact_mappings"),
    ("Sauerkraut", "11439", "exact_mappings"),
    ("Shrimp", "15270", "exact_mappings"),
    ("Soy sauce", "16123", "close_mappings"),
    ("Spinach", "11457", "exact_mappings"),
    ("Strawberries", "9316", "exact_mappings"),
    ("Sweet potatoes", "11507", "exact_mappings"),
    ("Tomatoes", "11529", "exact_mappings"),
    ("Tomatoes, juice", "11886", "close_mappings"),
    ("Tomatoes, puree", "11547", "close_mappings"),
    ("Turnips", "11564", "exact_mappings"),
    ("Vinegar, cider", "2048", "exact_mappings"),
    ("Water, drinking", "14411", "exact_mappings"),
    ("Watermelon", "9326", "exact_mappings"),
    ("Yams cooked", "11602", "exact_mappings"),
]

# ETB_WATER materials with no USDA food: Cherries, Grain, Macaroni, Pasta,
# Starch, and the materials that are not food (coal, cork, earth, glue,
# hides, peat, rubber, soap, wood, yarn).
_ETB_WATER_MAPPINGS = [
    ("Apple", "9003", "exact_mappings"),
    ("Apricot", "9021", "exact_mappings"),
    ("Banana", "9040", "exact_mappings"),
    ("Blueberries", "9050", "exact_mappings"),
    ("Broccoli", "11090", "exact_mappings"),
    ("Cabbage (green)", "11109", "exact_mappings"),
    ("Cabbage (red)", "11112", "exact_mappings"),
    ("Cantaloupe", "9181", "exact_mappings"),
    ("Carrots", "11124", "exact_mappings"),
    ("Cauliflower", "11135", "exact_mappings"),
    ("Celery", "11143", "exact_mappings"),
    ("Cranberries", "9078", "exact_mappings"),
    ("Cucumber", "11205", "exact_mappings"),
    ("Eggplant", "11209", "exact_mappings"),
    ("Grapefruit", "9111", "exact_mappings"),
    ("Grapes", "9132", "close_mappings"),
    ("Lettuce (iceberg)", "11252", "exact_mappings"),
    ("Orange", "9200", "exact_mappings"),
    ("Peach", "9236", "exact_mappings"),
    ("Pear", "9252", "exact_mappings"),
    ("Peas (green)", "11304", "exact_mappings"),
    ("Peppers (sweet)", "11333", "broad_mappings"),
    ("Pineapple", "9266", "exact_mappings"),
    ("Plum", "9279", "exact_mappings"),
    ("Potato (white)", "11354", "exact_mappings"),
    ("Radish", "11429", "exact_mappings"),
    ("Raspberries", "9302", "exact_mappings"),
    ("Spinach", "11457", "exact_mappings"),
    ("Strawberries", "9316", "exact_mappings"),
    ("Tomato (green)", "11527", "exact_mappings"),
    ("Tomato (red)", "11529", "exact_mappings"),
    ("Watermelon", "9326", "exact_mappings"),
    ("Zucchini", "11477", "exact_mappings"),
]

_ETB_ALL_MAPPINGS = (
    [("ETB_BD",) + m for m in _ETB_MAPPINGS]
    + [("ETB_SHC_Isobaric_Food",) + m for m in _ETB_SHC_MAPPINGS]
    + [("ETB_PH",) + m for m in _ETB_PH_MAPPINGS]
    + [("ETB_WATER",) + m for m in _ETB_WATER_MAPPINGS])


def _etb_rules(source):
    """{(prefix, material lower case, ndb): (material, slot)} from the lists above
    and the config's etb_mappings ([material, ndb, slot] or [material, ndb,
    slot, prefix]; the prefix defaults to ETB_BD)."""
    rules = {}
    extra = [(str(x[3]) if len(x) > 3 else "ETB_BD",) + tuple(x[:3])
             for x in (source.get("etb_mappings") or [])]
    for item in _ETB_ALL_MAPPINGS + extra:
        prefix, material, ndb, slot = (str(x).strip() for x in item[:4])
        if prefix not in etb.TABLES:
            print(f"  Warning: etb_mappings prefix '{prefix}' for '{material}' is not "
                  f"one of {', '.join(etb.TABLES)}; skipped", file=sys.stderr)
            continue
        if slot not in _MAPPING_SLOTS:
            print(f"  Warning: etb_mappings slot '{slot}' for '{material}' is not a "
                  f"mapping slot; skipped", file=sys.stderr)
            continue
        rules[(prefix, material.lower(), usda._ndb_key(ndb))] = (material, slot)
    return rules


def _etb_mappings(source):
    """{ndb: [(slot, ETB CURIE), ...]} for every ETB table."""
    out = {}
    for (prefix, _m, ndb), (material, slot) in _etb_rules(source).items():
        out.setdefault(ndb, []).append((slot, etb.etb_id(material, prefix)))
    return out


def _add_etb(foods, etb_maps):
    """Add each food's ETB CURIEs to its mapping lists; return the number added."""
    n = 0
    for ndb, maps in etb_maps.items():
        if ndb in foods:
            for slot, curie in maps:
                if curie not in foods[ndb]["maps"][slot]:
                    foods[ndb]["maps"][slot].append(curie)
                    n += 1
    return n


# SSSOM predicate on an ETB row -> (its mapping list on the ETB value, the
# reverse list on the FoodOn term).
_PREDICATE_SLOTS = {
    "skos:exactMatch": ("exact_mappings", "exact_mappings"),
    "skos:closeMatch": ("close_mappings", "close_mappings"),
    "skos:broadMatch": ("broad_mappings", "narrow_mappings"),
    "skos:narrowMatch": ("narrow_mappings", "broad_mappings"),
    "skos:relatedMatch": ("related_mappings", "related_mappings"),
}
_MAPPING_SLOTS = ("exact_mappings", "broad_mappings", "narrow_mappings",
                  "close_mappings", "related_mappings")

_MAPPING_COLUMNS = ["subject_id", "subject_label", "predicate_id", "object_id",
                    "object_label", "mapping_justification", "confidence", "comment"]
_CANDIDATE_COLUMNS = ["table", "subject_id", "subject_label", "state_named",
                      "predicate_id", "object_id", "object_label", "confidence",
                      "match_method", "branch", "other_candidates", "via_usda",
                      "agrees_with_usda_route"]
_USDA_MAPPING_COLUMNS = _MAPPING_COLUMNS + ["reviewer_label"]
_USDA_CANDIDATE_COLUMNS = ["subject_id", "subject_label", "object_id", "object_label",
                           "confidence", "match_method", "other_candidates",
                           "sheet_mappings", "in_mapping_file"]

# USDA foods with nutrient data whose exact FoodOn term the FoodOn / USDA
# mapping sheet does not give (Damion, 2026-12-29: "Blueberries, raw" has
# "blueberry (raw)"), judged one at a time where the description is one word
# away from a FoodOn label or synonym: (USDA food, predicate, FoodOn term, its
# label, why).  Reviewed by Claude (an LLM) on 2026-12-29 for Damion to check;
# -c seeds them into the curated USDA mapping file, which then remembers them.
# A word dropped only says where a sample came from (restaurant, commercial,
# bottled, a region) or names a variety, ripeness or cut that FoodOn has no
# term for: those foods stay narrower than the term and are left out here.
_USDA_FOODON_REVIEWED = [
    ('usda_ff_food:1001', 'skos:exactMatch', 'FOODON:03302643', 'butter (salted)',
     "stick is the product's shape"),
    ('usda_ff_food:1137', 'skos:exactMatch', 'FOODON:03305042', 'chicken egg yolk (dried)',
     'USDA egg is chicken egg'),
    ('usda_ff_food:1145', 'skos:exactMatch', 'FOODON:03301777', 'butter (unsalted)',
     "stick is the product's shape"),
    ('usda_ff_food:1173', 'skos:exactMatch', 'FOODON:03305612', 'chicken egg white (dried)',
     'USDA egg is chicken egg'),
    ('usda_ff_food:7022', 'skos:exactMatch', 'FOODON:03310577', 'beef frankfurter',
     'unheated: as sold'),
    ('usda_ff_food:9094', 'skos:exactMatch', 'FOODON:03305104', 'fig (dried)',
     'uncooked repeats dried'),
    ('usda_ff_food:9181', 'skos:exactMatch', 'FOODON:03302805', 'cantaloupe (raw)',
     'melons is the category'),
    ('usda_ff_food:9297', 'skos:exactMatch', 'FOODON:00004264', 'seedless golden raisin (dried)',
     'raisins are dried'),
    ('usda_ff_food:11090', 'skos:exactMatch', 'FOODON:03301713', 'broccoli floret (raw)',
     'same term as SR Broccoli, raw (11090)'),
    ('usda_ff_food:11112', 'skos:exactMatch', 'FOODON:03304685', 'red cabbage head (raw)',
     'cabbage is eaten as the head'),
    ('usda_ff_food:11130', 'skos:exactMatch', 'FOODON:03304759', 'carrot (frozen)',
     'unprepared repeats frozen'),
    ('usda_ff_food:11135', 'skos:exactMatch', 'FOODON:03302732', 'cauliflower floret (raw)',
     'the edible part is the floret'),
    ('usda_ff_food:11143', 'skos:exactMatch', 'FOODON:03301727', 'celery stalk (raw)',
     'the edible part is the stalk'),
    ('usda_ff_food:11161', 'skos:exactMatch', 'FOODON:03304860', 'collard leaf (raw)',
     'the edible part is the leaf'),
    ('usda_ff_food:11215', 'skos:exactMatch', 'FOODON:03305208', 'garlic bulb (raw)',
     'the edible part is the bulb'),
    ('usda_ff_food:11233', 'skos:exactMatch', 'FOODON:03304859', 'kale leaf (raw)',
     'the edible part is the leaf'),
    ('usda_ff_food:11333', 'skos:exactMatch', 'FOODON:03306726', 'sweet green bell pepper (raw)',
     'bell peppers are sweet peppers'),
    ('usda_ff_food:11482', 'skos:exactMatch', 'FOODON:03315223', 'acorn squash (raw)',
     'winter is the category'),
    ('usda_ff_food:11485', 'skos:exactMatch', 'FOODON:00002981', 'butternut squash (raw)',
     'winter is the category'),
    ('usda_ff_food:11952', 'skos:exactMatch', 'FOODON:00004564', 'radicchio head (raw)',
     'radicchio is eaten as the head'),
    ('usda_ff_food:11960', 'skos:exactMatch', 'FOODON:03309388', 'baby carrot root (raw)',
     'the edible part is the root'),
    ('usda_ff_food:12014', 'skos:exactMatch', 'FOODON:00005613', 'pumpkin seed (raw)',
     'pepitas is a synonym'),
    ('usda_ff_food:12120', 'skos:exactMatch', 'FOODON:03310015', 'filbert nut (raw)',
     'hazelnut is a synonym'),
    ('usda_ff_food:12142', 'skos:exactMatch', 'FOODON:03315232', 'pecan nut (raw)',
     'halves is the cut'),
    ('usda_ff_food:17224', 'skos:exactMatch', 'FOODON:02021206', 'lamb meat (ground, raw)',
     'ground lamb is lamb meat'),
    ('usda_ff_food:100299', 'skos:exactMatch', 'FOODON:00002543', 'oaxaca cheese',
     'solid: not shredded'),
    ('usda_ff_food:100301', 'skos:exactMatch', 'FOODON:00002542', 'cotija cheese',
     'solid: not shredded'),
    ('usda_ff_food:100332', 'skos:exactMatch', 'FOODON:03309596', 'yellow summer squash (raw)',
     'includes skin: whole fruit'),
    ('usda_ff_food:100348', 'skos:exactMatch', 'FOODON:00005193', 'hass avocado (raw)',
     'peeled: edible portion'),
    ('usda_ff_food:100359', 'skos:exactMatch', 'FOODON:00004923', 'Tommy Atkins mango (raw)',
     'peeled: edible portion'),
    ('usda_ff_food:100376', 'skos:exactMatch', 'FOODON:02020857', 'bison meat (ground, raw)',
     'ground bison is bison meat'),
    ('usda_ff_food:100387', 'skos:exactMatch', 'FOODON:03309574', 'rutabaga (raw)',
     'peeled: edible portion'),
    ('usda_ff_food:100388', 'skos:exactMatch', 'FOODON:03309584', 'tomatillo (raw)',
     'dehusked: edible portion'),
    ('usda_ff_food:100397', 'skos:exactMatch', 'FOODON:03000023', 'jalapeno pepper (raw)',
     'seeded: edible portion'),
    ('usda_ff_food:100399', 'skos:exactMatch', 'FOODON:03000129', 'serrano pepper (raw)',
     'seeded: edible portion'),
    ('usda_sr_food:1003', 'skos:exactMatch', 'FOODON:03302508', 'butter oil',
     'butter oil is anhydrous'),
    ('usda_sr_food:1052', 'skos:exactMatch', 'FOODON:03301796', 'light whipping cream',
     'fluid repeats cream'),
    ('usda_sr_food:1095', 'skos:exactMatch', 'FOODON:03304384', 'sweetened condensed milk',
     'canned is the package'),
    ('usda_sr_food:1112', 'skos:exactMatch', 'FOODON:00005579', 'acid whey',
     'fluid: liquid whey'),
    ('usda_sr_food:1114', 'skos:exactMatch', 'FOODON:00005580', 'sweet whey',
     'fluid: liquid whey'),
    ('usda_sr_food:1137', 'skos:exactMatch', 'FOODON:03305042', 'chicken egg yolk (dried)',
     'USDA egg is chicken egg'),
    ('usda_sr_food:1153', 'skos:exactMatch', 'FOODON:00005485', 'evaporated milk (with added vitamin A)',
     'canned is the package'),
    ('usda_sr_food:1173', 'skos:exactMatch', 'FOODON:03305612', 'chicken egg white (dried)',
     'USDA egg is chicken egg'),
    ('usda_sr_food:1323', 'skos:exactMatch', 'FOODON:00005495', 'clarified butter',
     'ghee is a synonym'),
    ('usda_sr_food:4001', 'skos:exactMatch', 'FOODON:00005487', 'beef tallow',
     'fat is the category'),
    ('usda_sr_food:4513', 'skos:exactMatch', 'FOODON:03310486', 'palm kernel oil',
     'vegetable oil is the category'),
    ('usda_sr_food:4572', 'skos:exactMatch', 'FOODON:00003223', 'nutmeg butter',
     'oil is the category'),
    ('usda_sr_food:4588', 'skos:closeMatch', 'FOODON:03311725', 'oat bran oil',
     'oat oil is pressed from the whole kernel, not only the bran'),
    ('usda_sr_food:4589', 'skos:exactMatch', 'FOODON:03000463', 'cod liver oil',
     'fish oil is the category'),
    ('usda_sr_food:4590', 'skos:exactMatch', 'FOODON:00005460', 'herring oil',
     'fish oil is the category'),
    ('usda_sr_food:4591', 'skos:exactMatch', 'FOODON:03000465', 'menhaden oil',
     'fish oil is the category'),
    ('usda_sr_food:4593', 'skos:exactMatch', 'FOODON:03311599', 'salmon oil',
     'fish oil is the category'),
    ('usda_sr_food:4594', 'skos:exactMatch', 'FOODON:03000464', 'sardine oil',
     'fish oil is the category'),
    ('usda_sr_food:5143', 'skos:exactMatch', 'FOODON:02020137', 'duck liver (raw)',
     'domesticated duck'),
    ('usda_sr_food:5643', 'skos:exactMatch', 'FOODON:02000382', 'ostrich fan fillet (raw)',
     'the fan is a fillet'),
    ('usda_sr_food:5655', 'skos:exactMatch', 'FOODON:02000394', 'ostrich tip (raw)',
     'trimmed is the cut'),
    ('usda_sr_food:9048', 'skos:exactMatch', 'FOODON:03305149', 'blackberry (frozen)',
     'unsweetened: plain frozen'),
    ('usda_sr_food:9054', 'skos:exactMatch', 'FOODON:03302120', 'blueberry (frozen)',
     'unsweetened: plain frozen'),
    ('usda_sr_food:9063', 'skos:exactMatch', 'FOODON:00004218', 'sour cherry (raw)',
     'sour cherries are red'),
    ('usda_sr_food:9085', 'skos:exactMatch', 'FOODON:03303395', 'zante currant',
     'zante currants are dried grapes'),
    ('usda_sr_food:9094', 'skos:exactMatch', 'FOODON:03305104', 'fig (dried)',
     'uncooked repeats dried'),
    ('usda_sr_food:9139', 'skos:exactMatch', 'FOODON:03305317', 'guava (raw)',
     'common guava'),
    ('usda_sr_food:9143', 'skos:exactMatch', 'FOODON:00005513', 'guava sauce',
     'guava sauce is cooked'),
    ('usda_sr_food:9175', 'skos:exactMatch', 'FOODON:00004200', 'mamey apple (raw)',
     'mammy-apple is a spelling of mamey'),
    ('usda_sr_food:9181', 'skos:exactMatch', 'FOODON:03302805', 'cantaloupe (raw)',
     'melons is the category'),
    ('usda_sr_food:9214', 'skos:exactMatch', 'FOODON:03301829', 'orange juice concentrate (frozen, unsweetened)',
     'undiluted: as sold'),
    ('usda_sr_food:9297', 'skos:exactMatch', 'FOODON:00004264', 'seedless golden raisin (dried)',
     'raisins are dried'),
    ('usda_sr_food:9309', 'skos:exactMatch', 'FOODON:03304643', 'rhubarb (frozen)',
     'uncooked repeats frozen'),
    ('usda_sr_food:9311', 'skos:exactMatch', 'FOODON:00004244', 'roselle calyx (raw)',
     'the edible part is the calyx'),
    ('usda_sr_food:10004', 'skos:exactMatch', 'FOODON:00005413', 'pork backfat (raw)',
     'fresh: not cured'),
    ('usda_sr_food:10005', 'skos:exactMatch', 'FOODON:02000282', 'pork belly (raw)',
     'fresh: not cured'),
    ('usda_sr_food:11018', 'skos:exactMatch', 'FOODON:03301366', 'asparagus (frozen)',
     'unprepared repeats frozen'),
    ('usda_sr_food:11031', 'skos:exactMatch', 'FOODON:03000188', 'lima bean (raw, immature)',
     'immature seeds'),
    ('usda_sr_food:11100', 'skos:exactMatch', 'FOODON:03301385', 'brussels sprout (frozen)',
     'unprepared repeats frozen'),
    ('usda_sr_food:11130', 'skos:exactMatch', 'FOODON:03304759', 'carrot (frozen)',
     'unprepared repeats frozen'),
    ('usda_sr_food:11137', 'skos:exactMatch', 'FOODON:03305392', 'cauliflower (frozen)',
     'unprepared repeats frozen'),
    ('usda_sr_food:11149', 'skos:exactMatch', 'FOODON:03311502', 'chayote (raw)',
     'the chayote is the fruit'),
    ('usda_sr_food:11156', 'skos:exactMatch', 'FOODON:03311167', 'chive leaf (raw)',
     'the edible part is the leaf'),
    ('usda_sr_food:11161', 'skos:exactMatch', 'FOODON:03304860', 'collard leaf (raw)',
     'the edible part is the leaf'),
    ('usda_sr_food:11235', 'skos:exactMatch', 'FOODON:03311034', 'kale (frozen)',
     'unprepared repeats frozen'),
    ('usda_sr_food:11272', 'skos:exactMatch', 'FOODON:03310955', 'mustard greens (frozen)',
     'unprepared repeats frozen'),
    ('usda_sr_food:11442', 'skos:exactMatch', 'FOODON:00005239', 'agar (raw)',
     'seaweed is the category'),
    ('usda_sr_food:11445', 'skos:exactMatch', 'FOODON:00004358', 'kelp (raw)',
     'seaweed is the category'),
    ('usda_sr_food:11446', 'skos:exactMatch', 'FOODON:00005353', 'laver (raw)',
     'seaweed is the category'),
    ('usda_sr_food:11482', 'skos:exactMatch', 'FOODON:03315223', 'acorn squash (raw)',
     'winter is the category'),
    ('usda_sr_food:11485', 'skos:exactMatch', 'FOODON:00002981', 'butternut squash (raw)',
     'winter is the category'),
    ('usda_sr_food:11489', 'skos:exactMatch', 'FOODON:03000076', 'hubbard squash (raw)',
     'winter is the category'),
    ('usda_sr_food:11492', 'skos:exactMatch', 'FOODON:03000078', 'spaghetti squash (raw)',
     'winter is the category'),
    ('usda_sr_food:11507', 'skos:exactMatch', 'FOODON:03301717', 'sweet potato (raw)',
     'unprepared repeats raw'),
    ('usda_sr_food:11574', 'skos:exactMatch', 'FOODON:03310956', 'turnip greens (frozen)',
     'unprepared repeats frozen'),
    ('usda_sr_food:11595', 'skos:exactMatch', 'FOODON:03000163', 'winged bean (raw, immature)',
     'immature seeds'),
    ('usda_sr_food:11663', 'skos:exactMatch', 'FOODON:00005238', 'agar (dried)',
     'seaweed is the category'),
    ('usda_sr_food:11667', 'skos:exactMatch', 'FOODON:00005240', 'spirulina (dried)',
     'seaweed is the category'),
    ('usda_sr_food:11978', 'skos:exactMatch', 'FOODON:00002994', 'ancho pepper',
     'anchos are dried'),
    ('usda_sr_food:11982', 'skos:exactMatch', 'FOODON:00005363', 'pasilla pepper',
     'pasillas are dried'),
    ('usda_sr_food:12120', 'skos:exactMatch', 'FOODON:03310015', 'filbert nut (raw)',
     'hazelnut is a synonym; raw form, no state named'),
    ('usda_sr_food:12169', 'skos:exactMatch', 'FOODON:03304154', 'sesame seed paste',
     'sesame butter is the paste'),
    ('usda_sr_food:13348', 'skos:exactMatch', 'FOODON:03305825', 'corned beef (canned)',
     'corned beef is cured'),
    ('usda_sr_food:16001', 'skos:exactMatch', 'FOODON:00005276', 'adzuki bean (raw, mature)',
     'mature seeds'),
    ('usda_sr_food:16016', 'skos:exactMatch', 'FOODON:00005277', 'black turtle bean (raw, mature)',
     'mature seeds'),
    ('usda_sr_food:16024', 'skos:exactMatch', 'FOODON:00005278', 'great northern bean (raw, mature)',
     'mature seeds'),
    ('usda_sr_food:16030', 'skos:exactMatch', 'FOODON:00005270', 'Red California kidney bean (raw, mature)',
     'mature seeds'),
    ('usda_sr_food:16032', 'skos:exactMatch', 'FOODON:00005280', 'red kidney bean (raw, mature)',
     'mature seeds'),
    ('usda_sr_food:16037', 'skos:exactMatch', 'FOODON:03000191', 'navy bean (raw, mature)',
     'mature seeds'),
    ('usda_sr_food:16040', 'skos:exactMatch', 'FOODON:03000192', 'pink bean (raw, mature)',
     'mature seeds'),
    ('usda_sr_food:16042', 'skos:exactMatch', 'FOODON:03000193', 'pinto bean (raw, mature)',
     'mature seeds'),
    ('usda_sr_food:16047', 'skos:exactMatch', 'FOODON:03000195', 'yellow bean (raw, mature)',
     'mature seeds'),
    ('usda_sr_food:16049', 'skos:exactMatch', 'FOODON:03000194', 'white bean (raw, mature)',
     'mature seeds'),
    ('usda_sr_food:16067', 'skos:exactMatch', 'FOODON:03000199', 'hyacinth bean (raw, mature)',
     'mature seeds'),
    ('usda_sr_food:16080', 'skos:exactMatch', 'FOODON:03000197', 'mung bean (raw, mature)',
     'mature seeds'),
    ('usda_sr_food:16108', 'skos:exactMatch', 'FOODON:03000207', 'soybean (raw, mature)',
     'mature seeds'),
    ('usda_sr_food:16135', 'skos:exactMatch', 'FOODON:03000198', 'winged bean (raw, mature)',
     'mature seeds'),
    ('usda_sr_food:16144', 'skos:exactMatch', 'FOODON:03000116', 'pink lentil (raw)',
     'pink and red lentil are one food'),
    ('usda_sr_food:17330', 'skos:exactMatch', 'FOODON:02020857', 'bison meat (ground, raw)',
     'game meat is the category'),
    ('usda_sr_food:17338', 'skos:exactMatch', 'FOODON:02021430', 'elk meat (ground, raw)',
     'game meat is the category'),
    ('usda_sr_food:17343', 'skos:exactMatch', 'FOODON:02022294', 'deer meat (ground, raw)',
     'game meat is the category'),
    ('usda_sr_food:19034', 'skos:exactMatch', 'FOODON:00005504', 'popcorn (air-popped)',
     'snacks is the category'),
    ('usda_sr_food:20037', 'skos:exactMatch', 'FOODON:00004373', 'long-grain brown rice kernel (cooked)',
     'rice is the kernel'),
    ('usda_sr_food:20060', 'skos:exactMatch', 'FOODON:03306185', 'rice bran',
     'crude: unprocessed bran'),
    ('usda_sr_food:20068', 'skos:exactMatch', 'FOODON:00003146', 'tapioca pearls',
     'tapioca pearls are sold dry'),
    ('usda_sr_food:20071', 'skos:exactMatch', 'FOODON:03309946', 'hard red spring wheat kernel',
     'wheat is the kernel'),
    ('usda_sr_food:20076', 'skos:exactMatch', 'FOODON:00003416', 'durum wheat kernel',
     'wheat is the kernel (not the plant)'),
    ('usda_sr_food:20077', 'skos:exactMatch', 'FOODON:03304608', 'wheat bran',
     'crude: unprocessed bran'),
    ('usda_sr_food:20078', 'skos:exactMatch', 'FOODON:03301595', 'wheat germ',
     'crude: unprocessed germ'),
    ('usda_sr_food:20080', 'skos:exactMatch', 'FOODON:03302340', 'whole wheat flour',
     'whole-grain wheat flour is whole wheat flour'),
    ('usda_sr_food:20089', 'skos:exactMatch', 'FOODON:00005623', 'wild rice kernel (cooked)',
     'rice is the kernel'),
    ('usda_sr_food:35063', 'skos:exactMatch', 'FOODON:03000183', 'alaska wild-rhubarb leaf',
     'Alaska Native is the data source'),
    ('usda_sr_food:48052', 'skos:exactMatch', 'FOODON:03310809', 'wheat gluten',
     'vital wheat gluten is wheat gluten'),
]


# ---------------------------------------------------------------------------
# Paths and config
# ---------------------------------------------------------------------------

def _zip_path(key):
    return f"sources/{key}.zip"


def mapping_file(key=DEFAULT_KEY, source=None):
    """Path of the curated ETB -> FoodOn SSSOM file."""
    name = (source or {}).get("mapping_file") or f"{key}_mappings.tsv"
    return name if os.path.dirname(name) else os.path.join("sources", name)


def usda_mapping_file(key=DEFAULT_KEY, source=None):
    """Path of the curated USDA food -> FoodOn SSSOM file."""
    name = (source or {}).get("usda_mapping_file") or f"{key}_usda_mappings.tsv"
    return name if os.path.dirname(name) else os.path.join("sources", name)


def _reachable(source):
    return source.get("reachable_from") or {}


def _edit_url(source):
    return _reachable(source).get("source_ontology") or FOODON_EDIT_URL


def _config(config_file):
    try:
        with open(config_file) as f:
            return yaml.safe_load(f) or {}
    except OSError:
        return {}


# ---------------------------------------------------------------------------
# -f: download foodon-edit.ofn and its imports into sources/{key}.zip
# ---------------------------------------------------------------------------

_HTTP_HEADERS = {
    "User-Agent": "term-harvester (+https://github.com/ClimateSmartAgCollab/term-harvester)",
}


def _read_url(url, timeout=300):
    if os.path.exists(url):
        with open(url, "rb") as f:
            return f.read()
    req = urllib.request.Request(url, headers=_HTTP_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _join(base, rel):
    if os.path.exists(base) or not re.match(r"^[a-z]+://", base):
        return os.path.join(os.path.dirname(base), rel)
    return urllib.parse.urljoin(base, rel)


def _catalog_uris(xml_bytes):
    """Local file names the catalog maps import IRIs to, in order, once each."""
    out = []
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        return out
    for el in root.iter():
        uri = el.attrib.get("uri")
        if el.tag.endswith("uri") and uri and uri not in out:
            out.append(uri)
    return out


def fetch_foodon_reference_source(key, source, config_file=MENU_CONFIG):
    """Download foodon-edit.ofn, its catalog and imports into sources/{key}.zip."""
    url = _edit_url(source)
    name = os.path.basename(urllib.parse.urlparse(url).path) or "foodon-edit.ofn"
    members = {}
    try:
        members[name] = _read_url(url)
    except Exception as e:
        print(f"  Error reading {url}: {e}", file=sys.stderr)
        return False
    print(f"  {name}: {len(members[name]):,} bytes")
    try:
        catalog = _read_url(_join(url, CATALOG))
        members[CATALOG] = catalog
    except Exception as e:
        catalog = b""
        print(f"  Warning: no {CATALOG} beside {url} ({e}); imports not fetched",
              file=sys.stderr)
    failed = []
    for uri in _catalog_uris(catalog):
        if re.match(r"^[a-z]+://", uri):
            continue                       # an import mapped to a web address
        try:
            members[uri] = _read_url(_join(url, uri))
        except Exception as e:
            failed.append(f"{uri} ({e})")
    if failed:
        print("  Warning: imports not fetched: " + "; ".join(failed), file=sys.stderr)
    os.makedirs("sources", exist_ok=True)
    path = _zip_path(key)
    tmp = path + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for m, data in members.items():
            z.writestr(m, data)
    os.replace(tmp, path)
    print(f"  Wrote {path}: {name} and {len(members) - 1 - bool(catalog)} imports")
    update_source_config(key, {"download_date": datetime.date.today().isoformat()},
                         config_file)
    return True


# ---------------------------------------------------------------------------
# Reading FoodOn (OWL functional syntax, one axiom per line)
# ---------------------------------------------------------------------------

_TOK = re.compile(r'<[^>]+>|[A-Za-z_][\w\-]*:[\w\-\.]*|"(?:[^"\\]|\\.)*"'
                  r'(?:@[\w\-]+|\^\^[\w:]+|\^\^<[^>]+>)?|[()]|[^\s()]+')
_PREFIX_RE = re.compile(r"Prefix\(([\w\-]*):=<([^>]+)>\)")
_AXIOM_RE = re.compile(r"(SubClassOf|EquivalentClasses|AnnotationAssertion)\(")
_OBO_IRI_RE = re.compile(r"http://purl\.obolibrary\.org/obo/([A-Za-z]+)_(\w+)$")
_SYNONYMS = {"hasExactSynonym", "hasNarrowSynonym", "hasBroadSynonym",
             "hasRelatedSynonym", "IAO_0000118"}


def _parse_expr(toks, i):
    """(node, next index); a node is a token or (head, [children])."""
    t = toks[i]
    if i + 1 < len(toks) and toks[i + 1] == "(":
        i += 2
        kids = []
        while toks[i] != ")":
            n, i = _parse_expr(toks, i)
            kids.append(n)
        return (t, kids), i + 1
    return t, i + 1


class FoodOn:
    """Labels, synonyms, parents and deprecations read from FoodOn OFN files."""

    def __init__(self):
        self.label = {}
        self.synonyms = collections.defaultdict(set)
        self.parents = collections.defaultdict(set)
        self.deprecated = set()
        self._kids = None

    def read(self, name, text):
        prefixes = {}

        def curie(x):
            if not isinstance(x, str):
                return None
            if x.startswith("<"):
                v = x[1:-1]
            elif ":" in x and not x.startswith('"'):
                p, local = x.split(":", 1)
                if p not in prefixes:
                    return None
                v = prefixes[p] + local
            else:
                return None
            m = _OBO_IRI_RE.match(v)
            return f"{m.group(1)}:{m.group(2)}" if m else v

        n = 0
        for line in text.splitlines():
            m = _PREFIX_RE.match(line)
            if m:
                prefixes[m.group(1)] = m.group(2)
                continue
            if not _AXIOM_RE.match(line):
                continue
            try:
                (head, kids), _ = _parse_expr(_TOK.findall(line.strip()), 0)
            except Exception:
                continue
            kids = [k for k in kids if not (isinstance(k, tuple) and k[0] == "Annotation")]
            n += 1
            if head == "SubClassOf" and len(kids) == 2:
                a, b = curie(kids[0]), curie(kids[1])
                if a and b:
                    self.parents[a].add(b)
            elif head == "EquivalentClasses" and len(kids) == 2:
                a, e = curie(kids[0]), kids[1]
                if a and isinstance(e, tuple) and e[0] == "ObjectIntersectionOf":
                    for g in e[1]:
                        b = curie(g)
                        if b:
                            self.parents[a].add(b)
            elif head == "AnnotationAssertion" and len(kids) == 3:
                prop, s, lit = kids[0], curie(kids[1]), kids[2]
                if not s or not isinstance(lit, str) or not lit.startswith('"'):
                    continue
                val = re.match(r'"((?:[^"\\]|\\.)*)"', lit).group(1).replace('\\"', '"')
                local = prop.split(":")[-1]
                if local == "label":
                    if s not in self.label or lit.endswith("@en"):
                        self.label[s] = val
                elif local in _SYNONYMS:
                    self.synonyms[s].add(val)
                elif local == "deprecated" and val == "true":
                    self.deprecated.add(s)
        return n

    @property
    def kids(self):
        if self._kids is None:
            self._kids = collections.defaultdict(set)
            for c, ps in self.parents.items():
                for p in ps:
                    self._kids[p].add(c)
        return self._kids

    def descendants(self, root):
        seen, stack = {root}, [root]
        while stack:
            for k in self.kids.get(stack.pop(), ()):
                if k not in seen:
                    seen.add(k)
                    stack.append(k)
        return seen

    def ancestors(self, term):
        seen, stack = set(), [term]
        while stack:
            for p in self.parents.get(stack.pop(), ()):
                if p not in seen:
                    seen.add(p)
                    stack.append(p)
        return seen


def read_foodon(zip_path):
    """A FoodOn object read from every OFN member of *zip_path*."""
    fo = FoodOn()
    with zipfile.ZipFile(zip_path) as z:
        for name in z.namelist():
            if not name.lower().endswith((".ofn", ".owl")):
                continue
            text = z.read(name).decode("utf-8", errors="replace")
            if not text.lstrip().startswith("Prefix("):
                print(f"  Warning: {name} is not OWL functional syntax; skipped",
                      file=sys.stderr)
                continue
            fo.read(name, text)
    return fo


# ---------------------------------------------------------------------------
# Matching ETB names to FoodOn
# ---------------------------------------------------------------------------

_IRREGULAR = {
    "leaves": "leaf", "loaves": "loaf", "potatoes": "potato", "tomatoes": "tomato",
    "berries": "berry", "cherries": "cherry", "peaches": "peach", "radishes": "radish",
    "molasses": "molasses", "asparagus": "asparagus", "hummus": "hummus",
    "citrus": "citrus", "grass": "grass", "swiss": "swiss", "lentils": "lentil",
    "oats": "oat", "peas": "pea", "beans": "bean", "glass": "glass", "gas": "gas",
}


def _singular(w):
    if w in _IRREGULAR:
        return _IRREGULAR[w]
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 4 and w.endswith(("ches", "shes", "sses", "xes", "oes")):
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
        return w[:-1]
    return w


def _norm(s):
    s = s.lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9() ]+", " ", s)
    return " ".join(_singular(w) for w in s.split())


def _variants(name):
    """Normalised forms of an ETB name: as written, turned around, the head word."""
    name = re.sub(r"\s+", " ", name.replace(".", ",")).strip()
    parts = [p.strip() for p in name.split(",") if p.strip()]
    v = [" ".join(parts)]
    if len(parts) > 1:
        v.append(" ".join(parts[1:] + parts[:1]))
        v.append(parts[0] + " (" + ", ".join(parts[1:]) + ")")
        v.append(parts[0])
    return [_norm(x) for x in dict.fromkeys(v)]


def _strip_paren(label):
    return re.sub(r"\s*\([^)]*\)\s*$", "", label).strip()


# Words naming a state, and the FoodOn state they stand for.
_STATE_WORDS = {
    "raw": "raw", "fresh": "raw", "dried": "dried", "dry": "dried",
    "dehydrated": "dried", "freeze-dried": "freeze-dried", "cooked": "cooked",
    "boiled": "boiled", "fried": "fried", "roasted": "roasted", "baked": "baked",
    "canned": "canned", "frozen": "frozen", "smoked": "smoked", "salted": "salted",
    "cured": "cured", "pickled": "pickled", "steamed": "steamed", "grilled": "grilled",
    "broiled": "broiled", "ground": "ground", "powdered": "powdered",
    "pasteurized": "pasteurized", "pasteurised": "pasteurized",
}
_STATE_ALTERNATIVES = {"raw": ["raw", "fresh"], "dried": ["dried", "dehydrated", "dry"],
                       "ground": ["ground", "powdered"], "powdered": ["powdered", "ground"]}
_STATE_RE = re.compile(r"\b(" + "|".join(sorted(_STATE_WORDS, key=len, reverse=True))
                       + r")\b", re.I)
# Processed products: no raw form is assumed.
_PROCESSED_RE = re.compile(r"\b(milk|cream|cheese|butter|yogh?urt|honey|juice|flour|oil|"
                           r"sugar|syrup|wine|beer|starch|meal|bread|molasses)\b")
# ... of which these are liquid in their usual form.
_LIQUID_RE = re.compile(r"\b(milk|cream|juice|buttermilk|beverage|soup|syrup|tea|coffee)\b")
# Label endings tried after an ETB name.
_SUFFIXES = ["(raw)", "(whole)", "(whole, raw)", "(fresh)", "fruit", "fruit (raw)",
             "seed", "grain", "food product", "(dried)", "(powdered)"]
_FILLER = {"food", "product", "whole", "or", "pieces", "and", "of", "the", "in"}


class _Matcher:
    """Finds the FoodOn term for an ETB name within the allowed classes."""

    def __init__(self, fo, allowed, food_material):
        self.fo, self.allowed, self.fm = fo, allowed, food_material
        self._has_raw = {}
        self.index = collections.defaultdict(set)
        self.by_label = set()
        self.words = collections.defaultdict(set)
        for t in allowed:
            label = fo.label.get(t, "")
            for n in [label, *fo.synonyms.get(t, ())]:
                if n:
                    self.index[_norm(n)].add(t)
            if label:
                self.by_label.add((_norm(label), t))
            for w in set(_norm(_strip_paren(label)).split()):
                self.words[w].add(t)
        # State categories "X (state)": food (dried), fish (smoked) ...
        states = set(_STATE_WORDS.values()) | {"fresh", "dehydrated", "preserved"}
        self.categories = collections.defaultdict(dict)
        for t in allowed:
            m = re.match(r"^([a-z ]+) \(([a-z -]+)\)$", fo.label.get(t, "").lower())
            if m and m.group(2) in states and len(m.group(1).split()) <= 2:
                self.categories[m.group(2)][m.group(1)] = t

    def label(self, t):
        return self.fo.label.get(t, "")

    def rank(self, t):
        # Ties on label length go to a term with a raw or fresh form below it
        # (an ETB name with no state means the raw food), then to the id, so
        # the result does not depend on set order.
        return (0 if t in self.fm else 1, 0 if t.startswith("FOODON") else 1,
                len(self.label(t)), 0 if self.has_raw(t) else 1, t)

    def has_raw(self, t):
        if t not in self._has_raw:
            self._has_raw[t] = any(
                k in self.allowed and re.search(r"\((raw|fresh)\)$", self.label(k))
                for k in self.fo.kids.get(t, ()))
        return self._has_raw[t]

    def candidates(self, name):
        """[(term, method, predicate)] for *name*, best first."""
        out = []
        vs = _variants(name)
        for i, v in enumerate(vs):
            head_only = i == len(vs) - 1 and len(vs) > 2
            for t in sorted(self.index.get(v, ()), key=self.rank):
                kind = "label" if (v, t) in self.by_label else "synonym"
                if head_only:
                    out.append((t, f"head word {kind}", "skos:broadMatch"))
                else:
                    out.append((t, f"exact {kind}", "skos:exactMatch"
                                if t.startswith("FOODON") else "skos:closeMatch"))
            for s in _SUFFIXES:
                for t in sorted(self.index.get(_norm(v + " " + s), ()), key=self.rank):
                    out.append((t, f'label + "{s}"', "skos:closeMatch"))
        seen, res = set(), []
        for t, m, p in out:
            if t not in seen:
                seen.add(t)
                res.append((t, m, p))
        return res

    def state_terms(self, bases, states):
        """[(term, label|synonym, form)] naming one of *bases* in one of *states*."""
        out = []
        for b in bases:
            for s in states:
                for s2 in _STATE_ALTERNATIVES.get(s, [s]):
                    for form in (f"{b} ({s2})", f"{s2} {b}", f"{b} {s2}", f"{b}, {s2}"):
                        nf = _norm(form)
                        for t in sorted(self.index.get(nf, ()), key=self.rank):
                            out.append((t, "label" if (nf, t) in self.by_label else "synonym",
                                        form))
        return out

    def heads_of(self, t):
        hs = set()
        for a in self.fo.ancestors(t) | {t}:
            h = _strip_paren(self.label(a).lower())
            hs.add(re.sub(r" (food product|species|product|\(whole or pieces\))$", "", h))
        return hs

    def pick(self, name):
        """(term, predicate, method, confidence, states, other terms) for *name*."""
        label = self.label
        states = list(dict.fromkeys(_STATE_WORDS[w.lower()] for w in _STATE_RE.findall(name)))
        base = _STATE_RE.sub(" ", name)
        base = re.sub(r"\s*,\s*(,\s*)*", ", ", base).strip(" ,.")
        base = re.sub(r"\s+", " ", base)
        c = self.candidates(base) if base else []

        def _suffix_state(method):
            return method[9:-2].strip("()") if method.startswith('label + "(') else None
        # A state is matched only when named.
        c = [x for x in c if not (
            _suffix_state(x[1]) in _STATE_WORDS
            and _suffix_state(x[1]) not in ("raw", "whole", "whole, raw", "fresh")
            and _STATE_WORDS.get(_suffix_state(x[1])) not in states)]
        if _PROCESSED_RE.search(base.lower()):
            c = [x for x in c if x[1] not in ('label + "fruit"', 'label + "fruit (raw)"',
                                              'label + "seed"')]
        strong = [x for x in c if not x[1].startswith("head word")]
        parts = [p.strip() for p in re.split(r"[,.]", base) if p.strip()]
        if len(parts) > 1 and not any(x[1].startswith("exact") for x in strong):
            # "Nuts, Peanuts": the tail names the food when it sits under the head.
            heads = [x[0] for x in self.candidates(parts[0])[:3]]
            hw = _norm(parts[0])
            tail = [x for x in self.candidates(" ".join(parts[1:]))
                    if x[1].startswith("exact")
                    and (hw in _norm(label(x[0]))
                         or any(h in self.fo.ancestors(x[0]) for h in heads))]
            if tail:
                strong, c = tail + strong, tail + c
        pool = strong or c
        basenames = list(_variants(base))
        basenames += [_norm(_strip_paren(label(t))) for t, _, _ in pool[:3]]
        basenames = list(dict.fromkeys(basenames))
        others = [t for t, _, _ in c]
        weak = not strong

        if states and states != ["raw"]:
            hit = self.state_terms(basenames, [s for s in states if s != "raw"])
            if len(states) > 1:     # roasted salted: prefer a term naming both
                hit = sorted(hit, key=lambda h: -sum(s in label(h[0]).lower() for s in states))
            if hit:
                t, k, form = hit[0]
                return (t, "skos:exactMatch", f'state term {k} "{form}"',
                        "low" if weak else ("high" if k == "label" else "medium"),
                        states, others)
            if pool:
                b = pool[0][0]
                hs = self.heads_of(b)
                for s in states:
                    if s == "raw":
                        continue
                    for s2 in _STATE_ALTERNATIVES.get(s, [s]):
                        for head, cat in sorted(self.categories.get(s2, {}).items(),
                                                key=lambda x: (x[0] == "food", len(x[0]))):
                            if head in hs or head == "food":
                                return (cat, "skos:broadMatch",
                                        f'state category "{label(cat)}" (no '
                                        f'"{_strip_paren(label(b))} ({s})" term in FoodOn)',
                                        "low" if weak else "medium", states, [b] + others)
                return (b, "skos:broadMatch",
                        f'base term only; state "{",".join(states)}" not in FoodOn',
                        "low", states, others)
            return "", "", "", "", states, []

        # No state named, or raw / fresh named: the raw form by default.
        if not pool:
            return "", "", "", "", states, []
        p, meth, pred = pool[0]
        named = "raw form named" if states else "raw form by default"
        conf_of = (lambda: "low" if weak else ("high" if "label" in meth else "medium"))
        if re.search(r"\((raw|fresh)\)", label(p)):
            return p, "skos:exactMatch", f"{named} ({meth})", conf_of(), states, others
        pl = label(p).lower()
        if "raw" in states and _PROCESSED_RE.search(pl):
            rs = self.state_terms([_norm(_strip_paren(pl))] + basenames, ["raw"])
            if rs:
                t, k, form = rs[0]
                return (t, "skos:exactMatch", f'state term {k} "{form}"',
                        "high" if k == "label" else "medium", states, [p] + others)
        if _PROCESSED_RE.search(pl) or re.search(r"\([^)]*\)$", pl):
            why = ("processed product, raw not assumed" if _PROCESSED_RE.search(pl)
                   else "term already names a form")
            if _LIQUID_RE.search(pl) and not re.search(r"\([^)]*\)$", pl):
                stem = re.sub(r" food product$", "", pl)
                lq = [x for x in self.state_terms([_norm(stem)] + basenames, ["liquid"])
                      if x[2].endswith(")")]
                if lq:
                    t, k, form = lq[0]
                    return (t, "skos:exactMatch",
                            f'usual form "{label(t)}" (liquid by default, raw not assumed)',
                            "high" if (meth.startswith("exact label") and k == "label")
                            else "medium", states, [p] + others)
            return p, pred, f"{meth}; {why}", conf_of(), states, others
        stem = re.sub(r" food product$", "", _strip_paren(pl))
        raws = [x for x in self.state_terms([_norm(stem)], ["raw"]) if x[2].endswith(")")]
        if not raws:
            for t, m2, _ in c:
                if m2.startswith("head word") and "(" not in label(t):
                    raws = [(x, "head", f) for x, k, f in
                            self.state_terms([_norm(label(t))], ["raw"]) if f.endswith(")")]
                    if raws:
                        break
        raws += [(k, "label", "child") for k in sorted(self.fo.kids.get(p, ()), key=self.rank)
                 if k in self.allowed and re.search(r"\((raw|fresh)\)$", label(k))]
        if raws and not weak:
            t, k, form = raws[0]
            return (t, "skos:exactMatch", f'{named} of "{label(p)}"',
                    "high" if (meth.startswith("exact label") and k == "label") else "medium",
                    states, [p] + others)
        return (p, pred, meth + ("; no raw form in FoodOn" if not weak else ""),
                conf_of(), states, others)

    def refine(self, name, res):
        """Keep the name's qualifiers: "Tomatoes, mature green" -> green tomato (raw)."""
        t, pred, meth, conf, states, others = res
        label = self.label
        if (not t or "head word" in meth or "via USDA" in meth
                or re.search(r"\band\b", name.lower())):
            return res
        head = set(_norm(_strip_paren(label(t))).split()) - _FILLER
        words = set(_norm(_STATE_RE.sub(" ", name)).replace("(", " ").replace(")", " ").split())
        quals = words - head - _FILLER
        if not quals or not head:
            return res
        want = {s for s in states if s != "raw"}
        best = None
        for q in quals:
            for c in self.words.get(q, ()):
                lw = set(_norm(_strip_paren(label(c))).split()) - _FILLER
                if not head <= lw:
                    continue
                extra = lw - head
                if not extra or not extra <= quals:
                    continue
                paren = re.search(r"\(([^)]*)\)$", label(c).lower())
                pw = set(re.split(r"[ ,]+", paren.group(1))) if paren else set()
                if want and not any(s in pw for s in want):
                    continue
                if not want and pw and not pw <= {"raw", "fresh", "whole", "liquid"} | quals:
                    continue
                score = (len(extra), "raw" in pw or "liquid" in pw, -len(label(c)), c)
                if best is None or score > best[0]:
                    best = (score, c)
        if not best:
            return res
        c = best[1]
        if (not want and not re.search(r"\((raw|fresh|liquid)", label(c).lower())
                and not _PROCESSED_RE.search(label(c).lower())):
            rs = [x for x in self.state_terms([_norm(_strip_paren(label(c)))], ["raw"])
                  if x[2].endswith(")")]
            if rs:
                c = rs[0][0]
        return c, pred, f'qualifier kept: "{label(c)}" (from {meth})', conf, states, [t] + others


# ---------------------------------------------------------------------------
# ETB rows, USDA foods
# ---------------------------------------------------------------------------

def _etb_rows():
    """[(table, ETB CURIE, material name)] for every row of every ETB table."""
    rows = []
    for t in etb.TABLES:
        for r in etb.read_table(t):
            if r.get("id"):
                rows.append((t, r["id"], r.get("material") or ""))
    return rows


def _usda_source(source, config_file):
    """(key, entry) of the USDA_FDC source named in uses:, or (None, None)."""
    srcs = _config(config_file).get("sources") or {}
    names = source.get("uses") or [k for k, v in srcs.items()
                                   if (v or {}).get("content_type") == "USDA_FDC"]
    for k in names:
        if (srcs.get(k) or {}).get("content_type") == "USDA_FDC":
            return k, srcs[k]
    return None, None


def _usda_foods(ukey, usrc):
    """(single taxon foods, Foundation Foods rows SR Legacy shadows, multi-component foods)."""
    zip_path = f"sources/{ukey}.zip"
    if ukey not in usda._ST_FOODS:
        usda._build_usda_single_taxon(ukey, usrc, zip_path)
    if ukey not in usda._MC_FOODS:
        usda._build_usda_multi_component(ukey, usrc, zip_path)
    return (usda._ST_FOODS.get(ukey) or {}, usda._ST_OTHER_FOODS.get(ukey) or {},
            usda._MC_FOODS.get(ukey) or {})


def _usda_curie(nkey, food):
    return f"usda_{'ff' if food.get('db') == 'Foundation Foods' else 'sr'}_food:{nkey}"


def _via_usda(foods, mc_foods):
    """{ETB CURIE: {(FoodOn CURIE, match kind, NDB)}} through ETB-exact USDA foods."""
    via = collections.defaultdict(set)
    for group in (foods, mc_foods):
        for nkey, food in group.items():
            maps = food["maps"]
            fos = [(slot.split("_")[0], m) for slot in _MAPPING_SLOTS
                   for m in maps.get(slot) or [] if m.startswith("FOODON:")]
            for m in maps.get("exact_mappings") or []:
                if m.startswith("etb"):
                    for kind, f in fos:
                        via[m].add((f, kind, str(nkey)))
    return via


# ---------------------------------------------------------------------------
# Candidates and the curated mapping file
# ---------------------------------------------------------------------------

def _overrides(source):
    ov = {o["subject_id"]: dict(o) for o in _ETB_FOODON_OVERRIDES}
    for o in source.get("etb_foodon_overrides") or []:
        if o.get("subject_id"):
            ov[o["subject_id"]] = dict(o)
    return ov


def etb_candidates(fo, allowed, food_material, etb_rows, via, overrides):
    """Review rows: each ETB row's best FoodOn term and the others found."""
    m = _Matcher(fo, allowed, food_material)
    label = m.label
    rows = []
    for table, sid, name in etb_rows:
        pid, pred, meth, conf, states, others = m.refine(name, m.pick(name))
        v = sorted(via.get(sid, ()))
        vtxt = "; ".join(f"{f} {label(f) or '?'} ({kind} of USDA {k}"
                         f"{'' if f in allowed else ', outside searched branches'})"
                         for f, kind, k in v)
        if not pid and any(f in allowed for f, _, _ in v):
            f, kind, k = [x for x in v if x[0] in allowed][0]
            pid, meth, conf = f, f"via USDA {k} ({kind})", "low"
            pred = "skos:broadMatch" if kind == "broad" else "skos:closeMatch"
        agree = (("yes" if pid in {x[0] for x in v} else "no") if pid and v else "")
        others = [t for t in dict.fromkeys(others) if t != pid][:4]
        row = {"table": table, "subject_id": sid, "subject_label": name,
               "state_named": ",".join(states), "predicate_id": pred, "object_id": pid,
               "object_label": label(pid), "confidence": conf.strip(),
               "match_method": meth,
               "branch": ("food material" if pid in food_material else "organism material")
               if pid else "",
               "other_candidates": "; ".join(f"{t} {label(t)}" for t in others),
               "via_usda": vtxt, "agrees_with_usda_route": agree}
        o = overrides.get(sid)
        if o:
            prev = f"{pid} {label(pid)}".strip()
            oid = o["object_id"]
            row.update({
                "object_id": oid, "object_label": label(oid) or o.get("object_label", ""),
                "predicate_id": o.get("predicate_id") or "skos:exactMatch",
                "confidence": "high", "match_method": "curated: " + (o.get("comment") or ""),
                "branch": ("food material" if oid in food_material else
                           "organism material" if oid in allowed else
                           "not in FoodOn yet" if oid not in fo.label else "outside"),
                "other_candidates": "; ".join(x for x in (prev, row["other_candidates"]) if x),
                "agrees_with_usda_route": (("yes" if oid in vtxt else "no") if vtxt else "")})
            if o.get("object_label") and oid not in fo.label:
                row["object_label"] = o["object_label"]
        rows.append(row)
    return rows


def _write_tsv(path, cols, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, delimiter="\t", lineterminator="\n",
                           extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def read_mappings(path):
    """Rows of the curated SSSOM file (comment lines starting # skipped); [] if missing."""
    if not path or not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        lines = [ln for ln in f if not ln.startswith("#")]
    return [r for r in csv.DictReader(lines, delimiter="\t")
            if (r.get("subject_id") or "").strip() and (r.get("object_id") or "").strip()]


def seed_mappings(candidates):
    """Curated SSSOM rows from candidates: overrides, then high / medium matches."""
    out = []
    for r in candidates:
        if not r["object_id"]:
            continue
        curated = r["match_method"].startswith("curated: ")
        if not curated and r["confidence"] not in ("high", "medium"):
            continue
        out.append({
            "subject_id": r["subject_id"], "subject_label": r["subject_label"],
            "predicate_id": r["predicate_id"], "object_id": r["object_id"],
            "object_label": r["object_label"],
            "mapping_justification": ("semapv:ManualMappingCuration" if curated
                                      else "semapv:LexicalMatching"),
            "confidence": r["confidence"],
            "comment": (r["match_method"][len("curated: "):] if curated
                        else r["match_method"]),
        })
    return out


def etb_foodon_mappings(path):
    """{ETB CURIE: {ETB value's mapping slot: [FoodOn CURIE]}} from the curated file.

    Used by the Engineers_Toolbox source to give each ETB value its FoodOn term.
    """
    out = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in read_mappings(path):
        slot = _PREDICATE_SLOTS.get(r["predicate_id"].strip(), (None, None))[0]
        if slot and r["object_id"] not in out[r["subject_id"]][slot]:
            out[r["subject_id"]][slot].append(r["object_id"].strip())
    return out


# ---------------------------------------------------------------------------
# Matching USDA food descriptions to FoodOn
# ---------------------------------------------------------------------------
# USDA descriptions put the food first and its qualifiers after commas
# ("Blueberries, raw", "Fish, haddock, raw").  A food maps exactly to a FoodOn
# term whose label (else synonym) has the same words in any order, singular,
# ignoring a leading category word ("Spices", "Nuts", "Fish", ...).  Where
# the description names no state and the term has a raw form, the raw form is
# taken (natural semantics, as for ETB rows), except for processed products.

_USDA_BOILER_RE = re.compile(r"\s*\(includes foods for usda's food distribution program\)",
                             re.I)
_USDA_CATEGORY_WORDS = {"spices", "nuts", "seeds", "fish", "beverages", "crustaceans",
                        "mollusks", "game meat"}
_BAG_STOP = {"and", "or", "of", "the", "in"}
_USDA_NUTRIENT_TABLES = ("USDA_FF_Analytic_Nutrients", "USDA_SR_Analytic_Nutrients",
                         "USDA_FF_Derived_Nutrients", "USDA_SR_Derived_Nutrients")


def _bag(text):
    text = _norm(text.replace("(", " ").replace(")", " "))
    return frozenset(w for w in text.split() if w not in _BAG_STOP)


def usda_table_foods(zip_path):
    """{usda_sr_food / usda_ff_food CURIE: description} of the foods in the USDA
    source's nutrient tables (4 header rows; NDB number and description columns).
    Table members are matched in any case (usda_ff_analytic_nutrients.tsv)."""
    out = {}
    if not zip_path or not os.path.exists(zip_path):
        return out
    with zipfile.ZipFile(zip_path) as z:
        names = {n.lower(): n for n in z.namelist()}
        for t in _USDA_NUTRIENT_TABLES:
            member = names.get(f"{t}.tsv".lower())
            if not member:
                continue
            dataset = "usda_ff_food" if t.startswith("USDA_FF") else "usda_sr_food"
            rows = list(csv.reader(io.StringIO(z.read(member).decode("utf-8")),
                                   delimiter="\t"))
            for r in rows[4:]:
                ndb = usda._ndb_key(r[0] if r else "")
                if ndb and len(r) > 2:
                    out.setdefault(f"{dataset}:{ndb}", r[2])
    return out


class _UsdaMatcher:
    """Exact FoodOn terms for USDA food descriptions, by word bags."""

    def __init__(self, fo, allowed):
        self.fo = fo
        self.label_idx = collections.defaultdict(set)
        self.syn_idx = collections.defaultdict(set)
        for t in allowed:
            if fo.label.get(t):
                self.label_idx[_bag(fo.label[t])].add(t)
            for n in fo.synonyms.get(t, ()):
                self.syn_idx[_bag(n)].add(t)

    def match(self, desc):
        """(terms, confidence, method) for a description; ([], "", "") if none."""
        d = _USDA_BOILER_RE.sub("", desc or "").strip()
        parts = [p.strip() for p in d.split(",") if p.strip()]
        bags = [_bag(d)]
        if len(parts) > 1 and parts[0].lower() in _USDA_CATEGORY_WORDS:
            bags.append(_bag(", ".join(parts[1:])))
        for idx, conf, how in ((self.label_idx, "high", "label"),
                               (self.syn_idx, "medium", "synonym")):
            for b in bags:
                ts = sorted(idx.get(b) or ())
                if ts:
                    if (len(ts) == 1 and not _STATE_RE.search(d)
                            and not _PROCESSED_RE.search(d.lower())):
                        raw = sorted(self.label_idx.get(_bag(self.fo.label.get(ts[0], ""))
                                                        | {"raw"}) or ())
                        if len(raw) == 1:
                            return raw, "medium", f"{how}, raw form (no state named)"
                    return ts, conf, how
        return [], "", ""


def usda_candidates(fo, allowed, table_foods, sheet_exact, sheet_maps, curated):
    """Review rows for USDA foods with nutrient data and no exact FoodOn term in
    the mapping sheet: the matcher's term (if one), and the sheet's mappings."""
    m = _UsdaMatcher(fo, allowed)
    rows = []
    for food in sorted(table_foods, key=lambda c: (c.split(":")[0], usda._natural_key(c))):
        if food in sheet_exact:
            continue
        ts, conf, how = m.match(table_foods[food])
        rows.append({
            "subject_id": food, "subject_label": table_foods[food],
            "object_id": ts[0] if len(ts) == 1 else "",
            "object_label": fo.label.get(ts[0], "") if len(ts) == 1 else "",
            "confidence": conf if len(ts) == 1 else ("low" if ts else ""),
            "match_method": how + (" (several terms)" if len(ts) > 1 else ""),
            "other_candidates": "; ".join(f"{t} {fo.label.get(t, '')}" for t in ts[1:]
                                          if len(ts) > 1) if len(ts) > 1 else "",
            "sheet_mappings": "; ".join(f"{p} {t}" for p, t in sheet_maps.get(food, ())),
            "in_mapping_file": "yes" if food in curated else "",
        })
    return rows


def seed_usda_mappings(candidates, fo):
    """Curated USDA SSSOM rows: the reviewed list, then unique label (high) and
    synonym or raw-form (medium) matches of foods the list leaves out."""
    out, seen = [], set()
    for sid, pred, oid, olabel, why in _USDA_FOODON_REVIEWED:
        seen.add(sid)
        out.append({"subject_id": sid, "subject_label": "", "predicate_id": pred,
                    "object_id": oid, "object_label": fo.label.get(oid, olabel),
                    "mapping_justification": "semapv:LexicalMatching",
                    "confidence": "medium", "comment": why,
                    "reviewer_label": "Claude (LLM) review, 2026-12-29"})
    labels = {r["subject_id"]: r["subject_label"] for r in candidates}
    for r in out:
        r["subject_label"] = labels.get(r["subject_id"], "")
    for r in candidates:
        if r["subject_id"] in seen or not r["object_id"]:
            continue
        if r["confidence"] not in ("high", "medium"):
            continue
        out.append({"subject_id": r["subject_id"], "subject_label": r["subject_label"],
                    "predicate_id": "skos:exactMatch", "object_id": r["object_id"],
                    "object_label": r["object_label"],
                    "mapping_justification": "semapv:LexicalMatching",
                    "confidence": r["confidence"], "comment": r["match_method"],
                    "reviewer_label": ""})
    out.sort(key=lambda r: (r["subject_id"].split(":")[0],
                            usda._natural_key(r["subject_id"])))
    return out


def usda_curated(path):
    """{USDA food CURIE: [(predicate, FoodOn CURIE, object label)]} from the file."""
    out = collections.defaultdict(list)
    for r in read_mappings(path):
        pred = r["predicate_id"].strip()
        if pred not in _PREDICATE_SLOTS:
            print(f"  Warning: {r['subject_id']}: unknown predicate {pred}", file=sys.stderr)
            continue
        out[r["subject_id"].strip()].append(
            (pred, r["object_id"].strip(), (r.get("object_label") or "").strip()))
    return out


def _sheet_usda_maps(foods, other_foods, mc_foods):
    """({food CURIE with an exact FoodOn term}, {food CURIE: [(match, FoodOn CURIE)]})."""
    exact, maps = set(), collections.defaultdict(list)
    for group in (foods, other_foods, mc_foods):
        for nkey, food in group.items():
            curie = _usda_curie(nkey, food)
            for slot in _MAPPING_SLOTS:
                for fid in food["maps"].get(slot) or []:
                    if fid.startswith("FOODON:"):
                        maps[curie].append((slot.split("_")[0], fid))
                        if slot == "exact_mappings":
                            exact.add(curie)
    return exact, maps


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------

def _term_key(curie):
    return curie.replace(":", "_")


def _build_reference_food(key, fo, allowed, roots, food_material, mappings,
                          foods, other_foods, mc_foods, draft_labels, usda_rows=None):
    """The FOODON_Reference_Food enum dict.  usda_rows (the curated USDA file:
    {food: [(predicate, FoodOn CURIE, label)]}) replaces the sheet's mapping of
    a food to the same FoodOn term and adds the rest."""
    usda_rows = usda_rows or {}
    terms = collections.defaultdict(lambda: collections.defaultdict(list))
    sheet_labels = {}
    n_usda = n_etb = 0
    for group in (foods, other_foods, mc_foods):
        for nkey in sorted(group, key=usda._natural_key):
            food = group[nkey]
            curie = _usda_curie(nkey, food)
            curated_terms = {fid for _p, fid, _l in usda_rows.get(curie, ())}
            for slot in _MAPPING_SLOTS:
                for fid in food["maps"].get(slot) or []:
                    if not fid.startswith("FOODON:") or fid in curated_terms:
                        continue
                    rslot = usda._FDC_MAP_REVERSE[slot]
                    if curie not in terms[fid][rslot]:
                        terms[fid][rslot].append(curie)
                        n_usda += 1
            for m in food.get("matches") or []:
                if m.get("subject_label"):
                    sheet_labels.setdefault(m["foodon_id"], m["subject_label"])
            for fid, lab in (food.get("labels") or {}).items():
                if lab:
                    sheet_labels.setdefault(fid, lab)
    for curie in sorted(usda_rows, key=lambda c: (c.split(":")[0], usda._natural_key(c))):
        for pred, fid, lab in usda_rows[curie]:
            rslot = _PREDICATE_SLOTS[pred][1]
            if curie not in terms[fid][rslot]:
                terms[fid][rslot].append(curie)
                n_usda += 1
            if lab:
                sheet_labels.setdefault(fid, lab)
    for r in mappings:
        rslot = _PREDICATE_SLOTS.get(r["predicate_id"].strip(), (None, None))[1]
        fid = r["object_id"].strip()
        if not rslot:
            print(f"  Warning: {r['subject_id']}: unknown predicate {r['predicate_id']}",
                  file=sys.stderr)
            continue
        if r["subject_id"] not in terms[fid][rslot]:
            terms[fid][rslot].append(r["subject_id"])
            n_etb += 1
        if r.get("object_label"):
            sheet_labels.setdefault(fid, r["object_label"])

    # Connecting ancestors inside the searched branches, so the values form a tree.
    used = set(terms)
    inside = {t for t in used if t in allowed}
    tree = set(inside) | set(roots)
    for t in inside:
        tree |= fo.ancestors(t) & allowed
    for r in roots:     # a root under another root (or under nothing searched)
        tree |= fo.ancestors(r) & set(roots)

    def title(t):
        return fo.label.get(t) or draft_labels.get(t) or sheet_labels.get(t) or t

    def rank(t):
        return (0 if t in food_material else 1, title(t).lower(), t)

    def parents_of(t):
        return sorted((p for p in fo.parents.get(t, ()) if p in tree and p != t), key=rank)

    def pv_for(t):
        pv = {"title": title(t), "meaning": t}
        ps = parents_of(t)
        if ps:
            pv["is_a"] = _term_key(ps[0])
            if len(ps) > 1:
                pv["mixins"] = [_term_key(p) for p in ps[1:]]
        for slot in _MAPPING_SLOTS:
            if terms.get(t, {}).get(slot):
                pv[slot] = terms[t][slot]
        notes = []
        if t in fo.deprecated or title(t).lower().startswith("obsolete"):
            pv["status"] = "obsolete"
            notes.append("Deprecated in FoodOn")
        if t not in fo.label:
            notes.append("Not in foodon-edit.ofn or its imports"
                         + (" (draft FoodOn term)" if t in draft_labels else ""))
        elif t not in tree and t not in fo.deprecated:
            notes.append("Outside the searched FoodOn branches")
        if notes:
            pv["comments"] = "; ".join(notes)
        return pv

    # Depth first from the roots, children by title; each term once, under its is_a.
    first_parent = {t: (parents_of(t) or [None])[0] for t in tree}
    children = collections.defaultdict(list)
    for t, p in first_parent.items():
        children[p].append(t)
    pvs = {}

    def walk(t):
        pvs[_term_key(t)] = pv_for(t)
        for k in sorted(children.get(t, ()), key=rank):
            if _term_key(k) not in pvs:
                walk(k)

    for t in sorted(children.get(None, ()), key=rank):
        walk(t)
    for t in sorted(used - tree, key=rank):
        pvs[_term_key(t)] = pv_for(t)

    outside = len(used - tree)
    print(f"  FOODON_Reference_Food: {len(pvs)} FoodOn terms ({len(used)} mapped, "
          f"{len(tree) - len(inside)} connecting ancestors"
          + (f", {outside} outside the searched branches or not in FoodOn" if outside else "")
          + f"); {n_usda} USDA food and {n_etb} ETB mappings")
    enum = {
        "name": "FOODON_Reference_Food",
        "title": "FoodOn reference food",
        "description": (
            "FoodOn terms that USDA FoodData Central foods (SR Legacy as usda_sr_food, "
            "Foundation Foods as usda_ff_food, by NDB number) and Engineering ToolBox "
            "table rows map to, under their FoodOn parents (is_a; further parents in "
            "mixins) up to food material and organism material. Mappings are seen from "
            "the FoodOn term: a food or row whose FoodOn term is broader is in "
            "narrow_mappings."),
        "see_also": [FOODON_EDIT_URL],
        "permissible_values": pvs,
    }
    log_extraction("FOODON_Reference_Food", doc_detail="foodon-edit.ofn", count=len(pvs))
    return enum


def _build_foodon_fdc_map(source, foods, mc_foods):
    """The FOODON_FDC_Map enum dict: USDA_Single_Taxon_Food (and multi-component) turned around."""
    if not foods:
        print("  Warning: no USDA_Single_Taxon_Food foods; FOODON_FDC_Map skipped",
              file=sys.stderr)
        return None
    terms = {}
    for nkey in sorted(foods, key=usda._natural_key):
        for m in foods[nkey]["matches"]:
            fid = m["foodon_id"]
            if not m["slot"] or not fid.startswith("FOODON:"):
                continue
            t = terms.setdefault(fid, {"labels": {}, "maps": {}})
            label = (m.get("subject_label") or "").strip()
            if label:
                t["labels"][label] = t["labels"].get(label, 0) + 1
            slot = usda._FDC_MAP_REVERSE[m["slot"]]
            curie = f"usda_single_taxon_food:{nkey}"
            if curie not in t["maps"].setdefault(slot, []):
                t["maps"][slot].append(curie)
    for nkey in sorted(mc_foods or {}, key=usda._natural_key):
        food = mc_foods[nkey]
        for fslot, fids in food["maps"].items():
            for fid in fids:
                if not fid.startswith("FOODON:"):
                    continue
                t = terms.setdefault(fid, {"labels": {}, "maps": {}})
                label = food["labels"].get(fid, "")
                if label:
                    t["labels"][label] = t["labels"].get(label, 0) + 1
                slot = usda._FDC_MAP_REVERSE[fslot]
                curie = f"usda_multi_component_food:{nkey}"
                if curie not in t["maps"].setdefault(slot, []):
                    t["maps"][slot].append(curie)

    def _title(fid):
        labels = terms[fid]["labels"]
        # The label the sheet gives most often; ties go to the first alphabetically.
        return min(labels, key=lambda l: (-labels[l], l)) if labels else fid

    pvs, several = {}, 0
    for fid in sorted(terms, key=lambda f: (_title(f).lower(), f)):
        t = terms[fid]
        if len(t["labels"]) > 1:
            several += 1
        pv = {"title": _title(fid), "meaning": fid}
        for slot in _MAPPING_SLOTS:
            if t["maps"].get(slot):
                pv[slot] = t["maps"][slot]
        pvs[_term_key(fid)] = pv
    print(f"  FOODON_FDC_Map: {len(pvs)} FoodOn terms mapped from "
          f"{sum(1 for f in foods.values() if f['matches'])} single taxon foods"
          + (f" and {len(mc_foods)} multi-component foods" if mc_foods else "")
          + (f" ({several} FoodOn terms carry more than one label in the sheet; "
             f"the most frequent is the title)" if several else ""))
    enum = {
        "name": "FOODON_FDC_Map",
        "title": "FoodOn FDC Map",
        "description": (
            "FoodOn terms that USDA SR Legacy and Foundation Foods single taxon items "
            "map to in the FoodOn / USDA SR Legacy mapping sheet: USDA_Single_Taxon_Food "
            "(and USDA_Multi_Component_Food) turned around. Each FoodOn term lists its "
            "USDA foods as exact, broad, narrow or close mappings, seen from the FoodOn side."
        ),
        "see_also": usda.SINGLE_TAXON_SHEET,
        "permissible_values": pvs,
    }
    if source.get("foodon_fdc_map_uri"):
        enum["enum_uri"] = source["foodon_fdc_map_uri"]
    log_extraction("FOODON_FDC_Map", doc_detail="USDA_Single_Taxon_Food", count=len(pvs))
    return enum


# ---------------------------------------------------------------------------
# -c
# ---------------------------------------------------------------------------

def _slots_mode(source, config_file):
    mode = source.get("slots") or _config(config_file).get("slots")
    return "all" if mode == "automatic" else mode


def _curie_prefixes(enums):
    out = set()
    for e in enums.values():
        for pv in (e.get("permissible_values") or {}).values():
            for k in ("meaning", *_MAPPING_SLOTS):
                v = pv.get(k)
                for x in ([v] if isinstance(v, str) else v or []):
                    if ":" in str(x) and not str(x).startswith("http"):
                        out.add(str(x).split(":", 1)[0])
    return out


def process_foodon_reference_source(key, source, config_file=MENU_CONFIG, locales=None):
    """Build sources/{key}.yaml, the ETB candidates table and (once) the mapping file."""
    zip_path = _zip_path(key)
    if not os.path.exists(zip_path):
        print(f"Skipping {key}: {zip_path} not found — run -f {key} to fetch first",
              file=sys.stderr)
        return
    wanted = list(source.get("enums") or _ENUMS)
    fo = read_foodon(zip_path)
    reach = _reachable(source)
    roots = list(reach.get("source_nodes") or DEFAULT_SOURCE_NODES)
    excluded = set()
    for x in reach.get("exclude_nodes") or ([] if "exclude_nodes" in reach
                                            else DEFAULT_EXCLUDE_NODES):
        excluded |= fo.descendants(x)
    searched = set()
    for r in roots:
        if r not in fo.label:
            print(f"  Warning: source node {r} is not in FoodOn", file=sys.stderr)
        searched |= fo.descendants(r)
    allowed = {t for t in searched - excluded
               if t not in fo.deprecated
               and not fo.label.get(t, "").lower().startswith("obsolete")}
    food_material = fo.descendants(FOOD_MATERIAL) - excluded
    print(f"  FoodOn: {len(fo.label):,} labelled classes; {len(allowed):,} usable in "
          f"{', '.join(f'{r} {fo.label.get(r, r)}' for r in roots)}")

    ukey, usrc = _usda_source(source, config_file)
    if ukey:
        foods, other_foods, mc_foods = _usda_foods(ukey, usrc)
    else:
        print("  Warning: no USDA_FDC source in uses:; USDA foods left out", file=sys.stderr)
        foods, other_foods, mc_foods = {}, {}, {}

    # Apply ETB↔USDA mappings so that _via_usda() and _build_reference_food()
    # see the full picture.  These tables live here (not in source_usda_fdc.py)
    # so that USDA_Single_Taxon_Food stays free of ETB CURIEs.
    if foods or mc_foods:
        etb_maps = _etb_mappings(source)
        n_etb_st = _add_etb(foods, etb_maps)
        n_etb_mc = _add_etb(mc_foods, etb_maps)
        if n_etb_st or n_etb_mc:
            print(f"  Added {n_etb_st + n_etb_mc} ETB mappings to USDA foods "
                  f"({n_etb_st} single taxon, {n_etb_mc} multi-component)")

    overrides = _overrides(source)
    draft_labels = {o["object_id"]: o.get("object_label", "") for o in overrides.values()
                    if o["object_id"] not in fo.label}
    rows = _etb_rows()
    mfile = mapping_file(key, source)
    mappings = []
    if rows:
        cands = etb_candidates(fo, allowed, food_material, rows,
                               _via_usda(foods, mc_foods), overrides)
        cpath = f"sources/{key}_etb_candidates.tsv"
        _write_tsv(cpath, _CANDIDATE_COLUMNS, cands)
        counts = collections.Counter(r["confidence"] or "none" for r in cands)
        print(f"  Wrote {cpath}: {len(cands)} ETB rows ("
              + ", ".join(f"{counts[c]} {c}" for c in ("high", "medium", "low", "none")) + ")")
        unmatched = [r for r in cands if not r["object_id"]]
        if unmatched:
            by_table = collections.defaultdict(list)
            for r in unmatched:
                by_table[r["table"]].append(r["subject_label"])
            print(f"  {len(unmatched)} ETB rows with no FoodOn match"
                  f" (add to etb_foodon_overrides or expand reachable_from.source_nodes):")
            for table in sorted(by_table):
                print(f"    {table}: " + ", ".join(by_table[table]))
        if not os.path.exists(mfile):
            seeded = seed_mappings(cands)
            _write_tsv(mfile, _MAPPING_COLUMNS, seeded)
            print(f"  Seeded {mfile} with {len(seeded)} ETB to FoodOn mappings "
                  f"(curated overrides and high or medium matches); edit it to review")
    else:
        print(f"  Warning: no ETB tables in {etb.ZIP_PATH}; run -f ETB first", file=sys.stderr)
    mappings = read_mappings(mfile)
    known = {sid for _t, sid, _n in rows}
    stale = sorted({r["subject_id"] for r in mappings} - known) if rows else []
    if stale:
        print(f"  Note: {len(stale)} rows of {mfile} name ETB rows not in "
              f"{etb.ZIP_PATH}: {', '.join(stale[:5])}{' ...' if len(stale) > 5 else ''}")

    # USDA foods with nutrient data that the sheet gives no exact FoodOn term:
    # matcher candidates (review table, every -c) and the curated USDA file
    # (seeded once, then only read).
    usda_rows = {}
    if ukey:
        table_foods = usda_table_foods(f"sources/{ukey}.zip")
        sheet_exact, sheet_maps = _sheet_usda_maps(foods, other_foods, mc_foods)
        ufile = usda_mapping_file(key, source)
        ucands = usda_candidates(fo, allowed, table_foods, sheet_exact, sheet_maps,
                                 usda_curated(ufile))
        upath = f"sources/{key}_usda_candidates.tsv"
        _write_tsv(upath, _USDA_CANDIDATE_COLUMNS, ucands)
        n_found = sum(1 for r in ucands if r["object_id"])
        print(f"  Wrote {upath}: {len(ucands)} USDA foods with nutrient data and no exact "
              f"FoodOn term in the mapping sheet; {n_found} with an exact candidate")
        if not os.path.exists(ufile):
            seeded = seed_usda_mappings(ucands, fo)
            _write_tsv(ufile, _USDA_MAPPING_COLUMNS, seeded)
            print(f"  Seeded {ufile} with {len(seeded)} USDA food to FoodOn mappings "
                  f"(reviewed list, then label, synonym and raw-form matches); edit it "
                  f"to review")
        usda_rows = usda_curated(ufile)
        new = [r for r in ucands if r["object_id"] and r["subject_id"] not in usda_rows]
        if new:
            print(f"  Note: {len(new)} exact candidates in {upath} are not in {ufile} "
                  f"(in_mapping_file empty); copy the ones you accept")
        if not table_foods:
            print(f"  Warning: no nutrient tables in sources/{ukey}.zip; USDA candidates "
                  f"skipped", file=sys.stderr)

    enums = {}
    if "FOODON_Reference_Food" in wanted:
        enums["FOODON_Reference_Food"] = _build_reference_food(
            key, fo, allowed, roots, food_material, mappings,
            foods, other_foods, mc_foods, draft_labels, usda_rows)
    if "FOODON_FDC_Map" in wanted:
        e = _build_foodon_fdc_map(source, foods, mc_foods)
        if e:
            enums["FOODON_FDC_Map"] = e

    used = _curie_prefixes(enums)
    prefixes = {p: u for p, u in {**PREFIXES, **_FDC_MAP_PREFIXES}.items() if p in used}
    prefixes.update({t: etb.PREFIXES[t] for t in etb.PREFIXES if t in used})
    for p in sorted(used - set(prefixes)):
        if re.match(r"^[A-Za-z]+$", p) and p not in ("http", "https"):
            prefixes[p] = f"{_OBO}{p}_"
    prefixes.update(source.get("prefix_dict") or {})
    schema = make_config_schema(
        id=_edit_url(source),
        name=key,
        title=source.get("title") or _TITLE,
        description=source.get("description") or _DESCRIPTION,
        version=source.get("version") or "",
        prefixes=prefixes,
        enums=enums,
    )
    if _slots_mode(source, config_file) in ("all", "enums"):
        # Keep "FOODON" in capitals; -c's auto-slots step fills in the slots.
        schema["classes"] = {_CLASS_NAME: {
            "name": _CLASS_NAME,
            "title": source.get("class_title") or _CLASS_TITLE,
            "description": schema.get("description") or "",
            "tree_root": True,
            "slots": [],
        }}
    yaml_path = f"sources/{key}.yaml"
    with open(yaml_path, "w", encoding="utf-8") as f:
        yaml.dump(schema, f, Dumper=IndentedDumper, default_flow_style=False, sort_keys=False)
    print(f"  Written {len(enums)} enum(s) to {yaml_path}")
    update_source_config(key, {"prefixes": dict(prefixes)}, config_file)
    if source.get("reference_table"):
        # FoodOn reference tables (source_foodon_tables.py), built from this
        # source's output: sources/{key}_Tables.zip.
        from source_foodon_tables import build_reference_tables
        build_reference_tables(key, source, config_file)


# ---------------------------------------------------------------------------
# -a
# ---------------------------------------------------------------------------

_FOODON_URL_RE = re.compile(r"(FoodOntology/foodon|/foodon/).*foodon-edit\.ofn$|"
                            r"(^|/)foodon-edit\.ofn$", re.I)


def new_entry(url=FOODON_EDIT_URL, config_file=MENU_CONFIG):
    srcs = _config(config_file).get("sources") or {}
    uses = [k for k, v in srcs.items() if (v or {}).get("content_type") == "USDA_FDC"][:1]
    uses += [k for k, v in srcs.items()
             if (v or {}).get("content_type") == "ETB" and k == etb.MAIN_KEY]
    return {
        "title": _TITLE,
        "name": DEFAULT_KEY,
        "content_type": CONTENT_TYPE,
        "reachable_from": {
            "source_ontology": url,
            "source_nodes": list(DEFAULT_SOURCE_NODES),
            "exclude_nodes": list(DEFAULT_EXCLUDE_NODES),
            "relationship_types": ["rdfs:subClassOf"],
        },
        "uses": uses,
        "enums": list(_ENUMS),
        "slots": "all",
        "download_date": None,
    }


def match_foodon_reference(url, config_file=MENU_CONFIG):
    """Return True if *url* is FoodOn's foodon-edit.ofn (web or local) and was handled."""
    if not _FOODON_URL_RE.search(url.strip()):
        return False
    config = _config(config_file)
    if DEFAULT_KEY in (config.get("sources") or {}):
        print(f"  Skipping {url}: source key '{DEFAULT_KEY}' already exists in {config_file}")
        return True
    entry = new_entry(url, config_file)
    config.setdefault("sources", {})[DEFAULT_KEY] = entry
    write_config(config, config_file)
    print(f"  Added '{DEFAULT_KEY}' to {config_file}")
    if fetch_foodon_reference_source(DEFAULT_KEY, entry, config_file):
        process_foodon_reference_source(DEFAULT_KEY, _config(config_file)["sources"][DEFAULT_KEY],
                                        config_file)
    return True
