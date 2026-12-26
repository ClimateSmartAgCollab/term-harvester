# USDA FDC Reference Terms source (`USDA_FDC`)

This note documents what `sources/USDA_FDC_Reference_Terms.yaml` contains, as written
by `sources/source_usda_fdc.py` (`-c`), and lists the cross-mappings between its
enumerations for later review.  The main [README](../README.md#usda-fdc-reference-terms-fooddata-central-usda_fdc)
covers configuration and the command-line phases.

Figures and tables below are from the USDA FoodData Central (FDC) Foundation Foods
CSV release of 2026-10-29 and the Compositional Dietary Nutrition Ontology (CDNO)
release of 2026-11-17.  Regenerating with newer releases can change them.

## Contents of the YAML file

| Enumeration | Values | Keyed by | Built from |
|---|---|---|---|
| `USDA_FDC_Nutrient` | 484 (468 nutrients + 3 branches + 13 groups) | FDC nutrient id (`1222`) | `nutrient.csv` |
| `USDA_SR_Nutrient` | 456 | legacy SR nutrient number (`513`) | `nutrient.csv` (`nutrient_nbr`) |
| `CDNO_Nutrient` | 265 (254 chemicals + branches and groups) | ontology code (`CHEBI_16449`) | `nutrient.csv` + CDNO `cdno.owl` |
| `USDA_Food_Category` | 28 | FDC food category code (`0100`) | `food_category.csv` |
| `USDA_FDC_Derivation` | 74 (64 derivations + 10 sources) | FDC derivation code (`NC`) | `food_nutrient_derivation.csv`, `food_nutrient_source.csv` (SR Legacy zip) |
| `USDA_Single_Taxon_Food` | 4330 (4307 foods + 23 food categories) | NDB number (`1138`) | FoodOn / USDA mapping sheet, Complete Mappings tab |
| `USDA_Multi_Component_Food` | 21 (13 foods + 8 food categories) | NDB number (`4025`) | the same sheet (single taxon 0) and the Engineering ToolBox tables |
| `Reference_Enumeration` | 10 (8 variables + 2 groups) | variable name (`ph`) | built by hand |

The three nutrient enums carry `enum_uri: CHEBI:33284` (nutrient).  `USDA_Food_Category`
`USDA_Single_Taxon_Food` and `USDA_Multi_Component_Food` have none unless the config sets
`food_category_uri`, `single_taxon_uri` or `multi_component_uri`.

### `USDA_FDC_Nutrient`

Every row of the FDC nutrient table except FDC's 9 group-header rows (Proximates,
Minerals, ...).  Each nutrient sits with `is_a` under a group, and each group under
one of three branches:

| Branch (`meaning`) | Groups |
|---|---|
| `macronutrient` (`CHEBI:33937`) | amino acid, carbohydrate, lipid, protein |
| `micronutrient` (`CHEBI:27027`) | mineral, vitamin |
| `other food component` (`CHEBI:78295`) | carotenoid, composition measure, flavonoid, organic acid, other bioactive compound, other compound, other element |

A value's `title` is the FDC nutrient name, `exact_mappings` its SR number as a
`USDA_SR_Nutrient` CURIE, and `unit.ucum_code` the FDC unit in UCUM.  FDC rows marked
"DO NOT USE" are kept with `status: obsolete`.

```yaml
      '1222':
        title: Alanine
        is_a: amino acid
        exact_mappings:
          - USDA_SR_Nutrient:513
        unit:
          ucum_code: g
```

`sources/USDA_FDC_Reference_Terms_nutrient_classification.tsv` lists each nutrient
with the branch and group it was given and the rule that placed it.

### `USDA_SR_Nutrient`

One flat value per legacy SR nutrient number, in numeric order.  `title` is the FDC
nutrient name, `exact_mappings` the FDC nutrient id as a `USDA_FDC_Nutrient` CURIE, and
`unit` as above.

```yaml
      '513':
        title: Alanine
        exact_mappings:
          - USDA_FDC_Nutrient:1222
        unit:
          ucum_code: g
```

### `CDNO_Nutrient`

An ontology view of the same nutrients: one value per ChEBI chemical (or CDNO
component class where CDNO has no ChEBI term) that an FDC nutrient maps to through
CDNO.  `title` is the ontology label, `meaning` the CURIE, `description` the ontology
definition, `related_mappings` the CDNO "concentration of ... in material entity"
term, and the FDC nutrient(s) appear as `USDA_FDC_Nutrient` CURIEs in
`exact_mappings`, `broad_mappings` or `narrow_mappings` (see below).  Branches and
groups are those of `USDA_FDC_Nutrient`, keyed by their ChEBI codes where ChEBI has
one (`CHEBI_33709` amino acid) and by name otherwise (`composition measure`).

```yaml
      CHEBI_16449:
        title: alanine
        is_a: CHEBI_33709
        meaning: CHEBI:16449
        related_mappings:
          - CDNO:0200047
        exact_mappings:
          - USDA_FDC_Nutrient:1222
```

`sources/USDA_FDC_Reference_Terms_cdno_mapping.tsv` lists every FDC nutrient with its
CDNO match (or none).

### `USDA_Food_Category`

One flat value per row of the FDC food category table, keyed by its 4-digit category
code (the legacy SR food group code); `title` is the category name.

```yaml
      '0100':
        title: Dairy and Egg Products
```

### `USDA_FDC_Derivation`

How FDC obtained a nutrient value: each derivation code (`food_nutrient_derivation.csv`)
with `is_a` its source (`food_nutrient_source.csv`, keyed by its code: `1` Analytical or
derived from analytical, `4` Calculated or imputed, and others).  The Foundation Foods
release has neither table, so they come from the SR Legacy zip in `nutrient_value_zips`.
The cells of the derivation data tables are these codes.

```yaml
      '1':
        title: Analytical or derived from analytical
      A:
        title: Analytical
        is_a: '1'
      NC:
        title: Calculated
        is_a: '4'
```

### `USDA_Single_Taxon_Food`

USDA SR Legacy and Foundation Foods items made from a single organism, from the
Complete Mappings tab of the [FoodOn / USDA mapping sheet](https://docs.google.com/spreadsheets/d/1K3kwFqRYzQxJHssfdq7vTPOlq3TphnnENieJrseU27U).
Each food is keyed by its `ndb_id`; `title` is the sheet's curated `object_label`,
which corrects some USDA names.  Foods sit with `is_a` under their USDA food
category, the sheet's `object_category`.  Those names are FDC food category names, so
each category value has the FDC category code as its key, the category name as its
title, and `exact_mappings` to the same `USDA_Food_Category` value.  The sheet writes
"legumes and legume products" in lower case on 17 rows; it is matched without regard
to case.

| Category value | Title | Foods |
|---|---|---|
| `0100` | Dairy and Egg Products | 70 |
| `0200` | Spices and Herbs | 53 |
| `0300` | Baby Foods | 48 |
| `0400` | Fats and Oils | 88 |
| `0500` | Poultry Products | 294 |
| `0600` | Soups, Sauces, and Gravies | 1 |
| `0700` | Sausages and Luncheon Meats | 18 |
| `0800` | Breakfast Cereals | 54 |
| `0900` | Fruits and Fruit Juices | 274 |
| `1000` | Pork Products | 318 |
| `1100` | Vegetables and Vegetable Products | 735 |
| `1200` | Nut and Seed Products | 130 |
| `1300` | Beef Products | 954 |
| `1400` | Beverages | 64 |
| `1500` | Finfish and Shellfish Products | 223 |
| `1600` | Legumes and Legume Products | 202 |
| `1700` | Lamb, Veal, and Game Products | 456 |
| `1800` | Baked Products | 4 |
| `1900` | Sweets | 16 |
| `2000` | Cereal Grains and Pasta | 159 |
| `2500` | Snacks | 5 |
| `3500` | American Indian/Alaska Native Foods | 139 |
| `3600` | Restaurant Foods | 2 |

Each food also carries its level on the sheet's `single taxon` scale as the annotation
`single_taxon`.  The scale is described at the top of the sheet's Stats tab.  Levels 0
(multi-taxon) and "?" (uncertain) are left out.

| `single_taxon` | Title | Meaning | Foods |
|---|---|---|---|
| 1 | Single taxon / varietal / cultivar, raw | Includes organism parts (possibly chilled). | 1438 |
| 2 | Single taxon & dried / frozen / blanched + frozen | Material preserved without fermentation or preservatives; gross mechanical operations like chopping. | 117 |
| 3 | Single taxon & slight processing | Simple extraction and processing of body fluids: milk (without added ingredients and additives), light pasteurization of milk, eggs, blood. | 52 |
| 4 | Essentially single taxon & some processing | More significant physical transformations, and additives: milled material, mashed, cooked, boiled, drained, ground beef, milk with additives, fortifications. | 2038 |
| 5 | Essentially single taxon & more processing | Further transformation or addition of secondary derivatives like syrup: canned, material in heavy syrup. | 557 |
| 6 | Fermented | Material subject to microorganism activity. | 32 |
| 7 | Organism extract | Extracts no longer representative of organism part material: oil, juice, refined product. | 73 |

```yaml
      '0100':
        title: Dairy and Egg Products
        exact_mappings:
          - USDA_Food_Category:0100
      '1138':
        title: Egg, duck, whole, fresh, raw
        is_a: '0100'
        broad_mappings:
          - FOODON:02020117
        annotations:
          single_taxon: 1
```

#### Engineering ToolBox (ETB) tables

Foods that match a material in one of the four Engineering ToolBox tables of the
Engineers_Toolbox source (`ETB_BD`, `ETB_SHC_Isobaric_Food`, `ETB_PH`, `ETB_WATER`) also carry it as a
CURIE under the table's own prefix.  The tables have no ids, so the local id is the
material name in lower case with other characters turned into `_` ("Grain, Corn - shelled"
is `ETB_BD:grain_corn_shelled`).  The matches were checked by hand (`_ETB_MAPPINGS`,
`_ETB_SHC_MAPPINGS`, `_ETB_PH_MAPPINGS`, `_ETB_WATER_MAPPINGS`).  A mapping is exact only
where the ETB material and the USDA food are the same food in the same state, and only
exact mappings say the table's values hold for the food.  Close means a near match (another
variety, a canned or cooked form, a related animal); broad, an ETB material broader than
the USDA food; narrow, one narrower.

| Prefix | Table | Single taxon mappings | Multi-component mappings |
|---|---|---|---|
| `ETB_BD` | [bulk density](https://www.engineeringtoolbox.com/foods-materials-bulk-density-d_1819.html) (kg/m3) | 23 | 3 |
| `ETB_SHC_Isobaric_Food` | [specific heat](https://www.engineeringtoolbox.com/specific-heat-capacity-food-d_295.html) (kJ/(kg K), above and below freezing) | 161 | 4 |
| `ETB_PH` | [pH](https://www.engineeringtoolbox.com/food-ph-d_403.html) (approximate) | 71 | 7 |
| `ETB_WATER` | [water content](https://www.engineeringtoolbox.com/water-content-d_131.html) (%, before and after drying) | 33 | 0 |

##### `ETB_BD`: bulk density

| ETB material | USDA food | Mapping |
|---|---|---|
| `ETB_BD:butter` | 1001 Butter, salted | exact |
| `ETB_BD:milk_whole_dried` | 1212 Milk, dry, whole, without added vitamin D | exact |
| `ETB_BD:salt_sodium_chloride` | 2047 Salt, table | exact |
| `ETB_BD:beets_whole` | 11080 Beets, raw | exact |
| `ETB_BD:cashew_nuts` | 12087 Nuts, cashew nuts, raw | exact |
| `ETB_BD:grain_flax` | 12220 Seeds, flaxseed | exact |
| `ETB_BD:peanuts_shelled` | 16087 Peanuts, raw | exact |
| `ETB_BD:peas_dried` | 16085 Peas, green, split, mature seeds, raw | exact |
| `ETB_BD:soybeans_whole` | 16108 Soybeans, mature seeds, raw | exact |
| `ETB_BD:honey` | 19296 Honey | exact |
| `ETB_BD:sugar_granulated` | 19335 Sugars, granulated | exact |
| `ETB_BD:barley` | 20004 Barley, hulled | exact |
| `ETB_BD:grain_barley` | 20004 Barley, hulled | exact |
| `ETB_BD:corn_shelled` | 20014 Corn grain, yellow | exact |
| `ETB_BD:grain_corn_shelled` | 20014 Corn grain, yellow | exact |
| `ETB_BD:corn_starch_loosely_packed` | 20027 Cornstarch | exact |
| `ETB_BD:corn_starch_tightly_packed` | 20027 Cornstarch | exact |
| `ETB_BD:grain_millet` | 20031 Millet, raw | exact |
| `ETB_BD:oats` | 20038 Oats (Includes foods for USDA's Food Distribution Program) | exact |
| `ETB_BD:grain_oats` | 20038 Oats (Includes foods for USDA's Food Distribution Program) | exact |
| `ETB_BD:rye` | 20062 Rye grain | exact |
| `ETB_BD:grain_rye` | 20062 Rye grain | exact |
| `ETB_BD:flour_wheat` | 20081 Wheat flour, white, all-purpose, enriched, bleached | exact |
| `ETB_BD:mayonnaise` | 4025 Salad dressing, mayonnaise, regular | exact |
| `ETB_BD:mayonnaise_light` | 4641 Salad dressing, mayonnaise, light | exact |
| `ETB_BD:coconut_shredded` | 12179 Nuts, coconut meat, dried (desiccated), sweetened, shredded | broad |

##### `ETB_SHC_Isobaric_Food`: specific heat

| ETB material | USDA food | Mapping |
|---|---|---|
| `ETB_SHC_Isobaric_Food:butter` | 1001 Butter, salted | exact |
| `ETB_SHC_Isobaric_Food:milk_dry_no_fat` | 1091 Milk, dry, nonfat, regular, without added vitamin A and vitamin D | exact |
| `ETB_SHC_Isobaric_Food:eggs` | 1123 Egg, whole, raw, fresh | exact |
| `ETB_SHC_Isobaric_Food:milk_skim` | 1151 Milk, nonfat, fluid, without added vitamin A and vitamin D (fat free or skim) | exact |
| `ETB_SHC_Isobaric_Food:skim_milk` | 1151 Milk, nonfat, fluid, without added vitamin A and vitamin D (fat free or skim) | exact |
| `ETB_SHC_Isobaric_Food:milk_cow_whole_pasteurized` | 1211 Milk, whole, 3.25% milkfat, without added vitamin A and vitamin D | exact |
| `ETB_SHC_Isobaric_Food:horseradish_prepared` | 2055 Horseradish, prepared | exact |
| `ETB_SHC_Isobaric_Food:lard` | 4002 Lard | exact |
| `ETB_SHC_Isobaric_Food:chicken_broilers` | 5006 Chicken, broilers or fryers, meat and skin, raw | exact |
| `ETB_SHC_Isobaric_Food:chicken_fryers` | 5006 Chicken, broilers or fryers, meat and skin, raw | exact |
| `ETB_SHC_Isobaric_Food:chicken_hens` | 5123 Chicken, stewing, meat and skin, raw | close |
| `ETB_SHC_Isobaric_Food:chicken_capons` | 5135 Chicken, capons, meat and skin, raw | exact |
| `ETB_SHC_Isobaric_Food:goose` | 5146 Goose, domesticated, meat and skin, raw | exact |
| `ETB_SHC_Isobaric_Food:guinea_hen` | 5151 Guinea hen, meat and skin, raw | exact |
| `ETB_SHC_Isobaric_Food:pheasant` | 5153 Pheasant, raw, meat and skin | exact |
| `ETB_SHC_Isobaric_Food:chicken_squab` | 5160 Squab, (pigeon), meat and skin, raw | close |
| `ETB_SHC_Isobaric_Food:turkey` | 5165 Turkey, whole, meat and skin, raw | exact |
| `ETB_SHC_Isobaric_Food:apples` | 9003 Apples, raw, with skin (Includes foods for USDA's Food Distribution Program) | exact |
| `ETB_SHC_Isobaric_Food:apricots_fresh` | 9021 Apricots, raw | exact |
| `ETB_SHC_Isobaric_Food:avocados` | 9037 Avocados, raw, all commercial varieties | exact |
| `ETB_SHC_Isobaric_Food:bananas` | 9040 Bananas, raw | exact |
| `ETB_SHC_Isobaric_Food:blackberry` | 9042 Blackberries, raw | exact |
| `ETB_SHC_Isobaric_Food:blueberries` | 9050 Blueberries, raw | exact |
| `ETB_SHC_Isobaric_Food:cherries_sour` | 9063 Cherries, sour, red, raw | exact |
| `ETB_SHC_Isobaric_Food:cherries_sweet` | 9070 Cherries, sweet, raw | exact |
| `ETB_SHC_Isobaric_Food:crab_apples` | 9077 Crabapples, raw | exact |
| `ETB_SHC_Isobaric_Food:cranberries` | 9078 Cranberries, raw | exact |
| `ETB_SHC_Isobaric_Food:figs_fresh` | 9089 Figs, raw | exact |
| `ETB_SHC_Isobaric_Food:figs_dried` | 9094 Figs, dried, uncooked | exact |
| `ETB_SHC_Isobaric_Food:gooseberry` | 9107 Gooseberries, raw | exact |
| `ETB_SHC_Isobaric_Food:grapefruit` | 9111 Grapefruit, raw, pink and red and white, all areas | exact |
| `ETB_SHC_Isobaric_Food:grapes` | 9132 Grapes, red or green (European type, such as Thompson seedless), raw | close |
| `ETB_SHC_Isobaric_Food:guavas` | 9139 Guavas, common, raw | exact |
| `ETB_SHC_Isobaric_Food:kumquats` | 9149 Kumquats, raw | exact |
| `ETB_SHC_Isobaric_Food:lemons` | 9150 Lemons, raw, without peel | close |
| `ETB_SHC_Isobaric_Food:lemon_juice` | 9152 Lemon juice, raw | exact |
| `ETB_SHC_Isobaric_Food:limes` | 9159 Limes, raw | exact |
| `ETB_SHC_Isobaric_Food:lime_juice` | 9160 Lime juice, raw | exact |
| `ETB_SHC_Isobaric_Food:litchi_fruits_dried` | 9165 Litchis, dried | exact |
| `ETB_SHC_Isobaric_Food:loganberries` | 9167 Loganberries, frozen | close |
| `ETB_SHC_Isobaric_Food:muskmelons` | 9181 Melons, cantaloupe, raw | exact |
| `ETB_SHC_Isobaric_Food:nectarines` | 9191 Nectarines, raw | exact |
| `ETB_SHC_Isobaric_Food:olives_green` | 9195 Olives, pickled, canned or bottled, green | exact |
| `ETB_SHC_Isobaric_Food:oranges_fresh` | 9200 Oranges, raw, all commercial varieties | exact |
| `ETB_SHC_Isobaric_Food:orange_juice` | 9206 Orange juice, raw (Includes foods for USDA's Food Distribution Program) | exact |
| `ETB_SHC_Isobaric_Food:granadilla` | 9231 Passion-fruit, (granadilla), purple, raw | close |
| `ETB_SHC_Isobaric_Food:peaches_georgina` | 9236 Peaches, yellow, raw | exact |
| `ETB_SHC_Isobaric_Food:peaches_north_carolina` | 9236 Peaches, yellow, raw | exact |
| `ETB_SHC_Isobaric_Food:peaches_maryland` | 9236 Peaches, yellow, raw | exact |
| `ETB_SHC_Isobaric_Food:peaches_new_jersey` | 9236 Peaches, yellow, raw | exact |
| `ETB_SHC_Isobaric_Food:pears_bartlet` | 9252 Pears, raw | narrow |
| `ETB_SHC_Isobaric_Food:pears_dried` | 9259 Pears, dried, sulfured, uncooked | exact |
| `ETB_SHC_Isobaric_Food:pineapple_fresh` | 9266 Pineapple, raw, all varieties | exact |
| `ETB_SHC_Isobaric_Food:pineapple_juice` | 9273 Pineapple juice, canned or bottled, unsweetened, without added ascorbic acid | close |
| `ETB_SHC_Isobaric_Food:plums` | 9279 Plums, raw | exact |
| `ETB_SHC_Isobaric_Food:pomegranate` | 9286 Pomegranates, raw | exact |
| `ETB_SHC_Isobaric_Food:prickly_pears` | 9287 Prickly pears, raw | exact |
| `ETB_SHC_Isobaric_Food:prunes` | 9291 Plums, dried (prunes), uncooked | exact |
| `ETB_SHC_Isobaric_Food:quinces` | 9296 Quinces, raw | exact |
| `ETB_SHC_Isobaric_Food:raisins` | 9298 Raisins, dark, seedless (Includes foods for USDA's Food Distribution Program) | close |
| `ETB_SHC_Isobaric_Food:raspberries_red` | 9302 Raspberries, raw | exact |
| `ETB_SHC_Isobaric_Food:rhubarb` | 9307 Rhubarb, raw | exact |
| `ETB_SHC_Isobaric_Food:rose_apple` | 9312 Rose-apples, raw | exact |
| `ETB_SHC_Isobaric_Food:sapodilla` | 9313 Sapodilla, raw | exact |
| `ETB_SHC_Isobaric_Food:sapote` | 9314 Sapote, mamey, raw | close |
| `ETB_SHC_Isobaric_Food:strawberries` | 9316 Strawberries, raw | exact |
| `ETB_SHC_Isobaric_Food:sugar_apple_fresh` | 9321 Sugar-apples, (sweetsop), raw | exact |
| `ETB_SHC_Isobaric_Food:watermelon` | 9326 Watermelon, raw | exact |
| `ETB_SHC_Isobaric_Food:pears_beurre_bosc` | 9414 Pears, raw, bosc (Includes foods for USDA's Food Distribution Program) | exact |
| `ETB_SHC_Isobaric_Food:pork_ham` | 10008 Pork, fresh, leg (ham), whole, separable lean and fat, raw | exact |
| `ETB_SHC_Isobaric_Food:pork_loin` | 10020 Pork, fresh, loin, whole, separable lean and fat, raw | exact |
| `ETB_SHC_Isobaric_Food:pork_shoulder` | 10070 Pork, fresh, shoulder, whole, separable lean and fat, raw | exact |
| `ETB_SHC_Isobaric_Food:pork_spareribs` | 10088 Pork, fresh, spareribs, separable lean and fat, raw | exact |
| `ETB_SHC_Isobaric_Food:tongue_pork` | 10121 Pork, fresh, variety meats and by-products, tongue, raw | exact |
| `ETB_SHC_Isobaric_Food:bacon` | 10123 Pork, cured, bacon, unprepared | exact |
| `ETB_SHC_Isobaric_Food:pork_bacon` | 10123 Pork, cured, bacon, unprepared | exact |
| `ETB_SHC_Isobaric_Food:pork_salted` | 10165 Pork, cured, salt pork, raw | exact |
| `ETB_SHC_Isobaric_Food:artichokes` | 11007 Artichokes, (globe or french), raw | exact |
| `ETB_SHC_Isobaric_Food:asparagus` | 11011 Asparagus, raw | exact |
| `ETB_SHC_Isobaric_Food:lima_beans` | 11031 Lima beans, immature seeds, raw | exact |
| `ETB_SHC_Isobaric_Food:string_beans` | 11052 Beans, snap, green, raw | exact |
| `ETB_SHC_Isobaric_Food:beets` | 11080 Beets, raw | exact |
| `ETB_SHC_Isobaric_Food:broccoli` | 11090 Broccoli, raw | exact |
| `ETB_SHC_Isobaric_Food:brussels_sprouts` | 11098 Brussels sprouts, raw | exact |
| `ETB_SHC_Isobaric_Food:cabbage` | 11109 Cabbage, raw | exact |
| `ETB_SHC_Isobaric_Food:carrots` | 11124 Carrots, raw | exact |
| `ETB_SHC_Isobaric_Food:cauliflower` | 11135 Cauliflower, raw | exact |
| `ETB_SHC_Isobaric_Food:celery` | 11143 Celery, raw | exact |
| `ETB_SHC_Isobaric_Food:chard` | 11147 Chard, swiss, raw | exact |
| `ETB_SHC_Isobaric_Food:cow_peas_fresh` | 11191 Cowpeas (blackeyes), immature seeds, raw | exact |
| `ETB_SHC_Isobaric_Food:asparagus_beans` | 11199 Yardlong bean, raw | exact |
| `ETB_SHC_Isobaric_Food:cucumber` | 11205 Cucumber, with peel, raw | exact |
| `ETB_SHC_Isobaric_Food:dandelion_greens` | 11207 Dandelion greens, raw | exact |
| `ETB_SHC_Isobaric_Food:eggplant` | 11209 Eggplant, raw | exact |
| `ETB_SHC_Isobaric_Food:endive` | 11213 Endive, raw | exact |
| `ETB_SHC_Isobaric_Food:garlic` | 11215 Garlic, raw | exact |
| `ETB_SHC_Isobaric_Food:kale` | 11233 Kale, raw | exact |
| `ETB_SHC_Isobaric_Food:kohlrabi` | 11241 Kohlrabi, raw | exact |
| `ETB_SHC_Isobaric_Food:leeks` | 11246 Leeks, (bulb and lower leaf-portion), raw | exact |
| `ETB_SHC_Isobaric_Food:mushrooms_fresh` | 11260 Mushrooms, white, raw | close |
| `ETB_SHC_Isobaric_Food:onions` | 11282 Onions, raw | exact |
| `ETB_SHC_Isobaric_Food:onion_welsh` | 11293 Onions, welsh, raw | exact |
| `ETB_SHC_Isobaric_Food:peas_young` | 11304 Peas, green, raw | narrow |
| `ETB_SHC_Isobaric_Food:peas_medium` | 11304 Peas, green, raw | narrow |
| `ETB_SHC_Isobaric_Food:peas_old` | 11304 Peas, green, raw | narrow |
| `ETB_SHC_Isobaric_Food:potato` | 11352 Potatoes, flesh and skin, raw | exact |
| `ETB_SHC_Isobaric_Food:pumpkin` | 11422 Pumpkin, raw | exact |
| `ETB_SHC_Isobaric_Food:radishes` | 11429 Radishes, raw | exact |
| `ETB_SHC_Isobaric_Food:rutabagas` | 11435 Rutabagas, raw | exact |
| `ETB_SHC_Isobaric_Food:sauerkraut` | 11439 Sauerkraut, canned, solids and liquids | exact |
| `ETB_SHC_Isobaric_Food:sweet_potatoes` | 11507 Sweet potato, raw, unprepared (Includes foods for USDA's Food Distribution Program) | exact |
| `ETB_SHC_Isobaric_Food:tomatoes_green` | 11527 Tomatoes, green, raw | exact |
| `ETB_SHC_Isobaric_Food:tomatoes_red` | 11529 Tomatoes, red, ripe, raw, year round average | exact |
| `ETB_SHC_Isobaric_Food:turnips` | 11564 Turnips, raw | exact |
| `ETB_SHC_Isobaric_Food:watercress` | 11591 Watercress, raw | exact |
| `ETB_SHC_Isobaric_Food:yams` | 11601 Yam, raw | exact |
| `ETB_SHC_Isobaric_Food:peppers_ripe` | 11821 Peppers, sweet, red, raw | close |
| `ETB_SHC_Isobaric_Food:tomato_juice` | 11886 Tomato juice, canned, without salt added | close |
| `ETB_SHC_Isobaric_Food:nuts_almonds` | 12061 Nuts, almonds | exact |
| `ETB_SHC_Isobaric_Food:nuts_pecans` | 12142 Nuts, pecans | exact |
| `ETB_SHC_Isobaric_Food:nuts_walnuts` | 12155 Nuts, walnuts, english | exact |
| `ETB_SHC_Isobaric_Food:nuts_peanuts_raw` | 16087 Peanuts, raw | exact |
| `ETB_SHC_Isobaric_Food:liver_raw_beef` | 13325 Beef, variety meats and by-products, liver, raw | exact |
| `ETB_SHC_Isobaric_Food:tongue_beef` | 13339 Beef, variety meats and by-products, tongue, raw | exact |
| `ETB_SHC_Isobaric_Food:tripe_beef` | 13341 Beef, variety meats and by-products, tripe, raw | exact |
| `ETB_SHC_Isobaric_Food:beef_corned` | 13346 Beef, cured, corned beef, brisket, raw | exact |
| `ETB_SHC_Isobaric_Food:bass` | 15003 Fish, bass, fresh water, mixed species, raw | broad |
| `ETB_SHC_Isobaric_Food:butter_fish` | 15007 Fish, butterfish, raw | exact |
| `ETB_SHC_Isobaric_Food:carp` | 15008 Fish, carp, raw | exact |
| `ETB_SHC_Isobaric_Food:codfish` | 15015 Fish, cod, Atlantic, raw | exact |
| `ETB_SHC_Isobaric_Food:flounders` | 15028 Fish, flatfish (flounder and sole species), raw | exact |
| `ETB_SHC_Isobaric_Food:haddock` | 15033 Fish, haddock, raw | exact |
| `ETB_SHC_Isobaric_Food:halibut` | 15036 Fish, halibut, Atlantic and Pacific, raw | exact |
| `ETB_SHC_Isobaric_Food:herring_smoked` | 15042 Fish, herring, Atlantic, kippered | close |
| `ETB_SHC_Isobaric_Food:spanish_mackerel` | 15051 Fish, mackerel, spanish, raw | exact |
| `ETB_SHC_Isobaric_Food:pike` | 15062 Fish, pike, northern, raw | broad |
| `ETB_SHC_Isobaric_Food:pompano` | 15068 Fish, pompano, florida, raw | exact |
| `ETB_SHC_Isobaric_Food:shad` | 15094 Fish, shad, american, raw | exact |
| `ETB_SHC_Isobaric_Food:sturgeon_raw` | 15104 Fish, sturgeon, mixed species, raw | exact |
| `ETB_SHC_Isobaric_Food:sturgeon_smoked` | 15106 Fish, sturgeon, mixed species, smoked | exact |
| `ETB_SHC_Isobaric_Food:swordfish` | 15110 Fish, swordfish, raw | exact |
| `ETB_SHC_Isobaric_Food:lobsters` | 15147 Crustaceans, lobster, northern, raw | exact |
| `ETB_SHC_Isobaric_Food:clams_meat_only` | 15157 Mollusks, clam, mixed species, raw | exact |
| `ETB_SHC_Isobaric_Food:oysters` | 15167 Mollusks, oyster, eastern, wild, raw | close |
| `ETB_SHC_Isobaric_Food:shrimp` | 15270 Crustaceans, shrimp, raw | exact |
| `ETB_SHC_Isobaric_Food:frogs_legs` | 80200 Frog legs, raw | exact |
| `ETB_SHC_Isobaric_Food:turtle` | 93600 Turtle, green, raw | broad |
| `ETB_SHC_Isobaric_Food:kidney_beans_dried` | 16027 Beans, kidney, all types, mature seeds, raw | exact |
| `ETB_SHC_Isobaric_Food:cow_peas_dry` | 16062 Cowpeas, common (blackeyes, crowder, southern), mature seeds, raw | exact |
| `ETB_SHC_Isobaric_Food:peas_split` | 16085 Peas, green, split, mature seeds, raw | exact |
| `ETB_SHC_Isobaric_Food:lamb_leg` | 17011 Lamb, leg, whole (shank and sirloin), separable lean and fat, trimmed to 1/4" fat, choice, raw | exact |
| `ETB_SHC_Isobaric_Food:lamb_rib_cut` | 17029 Lamb, rib, separable lean and fat, trimmed to 1/4" fat, choice, raw | exact |
| `ETB_SHC_Isobaric_Food:lamb_shoulder` | 17035 Lamb, shoulder, whole (arm and blade), separable lean and fat, trimmed to 1/4" fat, choice, raw | exact |
| `ETB_SHC_Isobaric_Food:veal_loin` | 17104 Veal, loin, separable lean and fat, raw | exact |
| `ETB_SHC_Isobaric_Food:veal_rib` | 17110 Veal, rib, separable lean and fat, raw | exact |
| `ETB_SHC_Isobaric_Food:venison` | 17164 Game meat, deer, raw | exact |
| `ETB_SHC_Isobaric_Food:rabbit` | 17177 Game meat, rabbit, domesticated, composite of cuts, raw | close |
| `ETB_SHC_Isobaric_Food:tongue_lamb` | 17220 Lamb, variety meats and by-products, tongue, raw | exact |
| `ETB_SHC_Isobaric_Food:tongue_sheep` | 17220 Lamb, variety meats and by-products, tongue, raw | close |
| `ETB_SHC_Isobaric_Food:tongue_calf` | 17222 Veal, variety meats and by-products, tongue, raw | exact |
| `ETB_SHC_Isobaric_Food:veal_shank` | 17435 Veal, shank, separable lean and fat, raw | exact |
| `ETB_SHC_Isobaric_Food:sausage_frankfurter` | 7950 Frankfurter, meat | exact |
| `ETB_SHC_Isobaric_Food:pickles_sweet` | 11940 Pickles, cucumber, sweet (includes bread and butter pickles) | exact |
| `ETB_SHC_Isobaric_Food:eels` | 15025 Fish, eel, mixed species, raw | exact |
| `ETB_SHC_Isobaric_Food:nuts_peanuts_roasted_salted` | 16090 Peanuts, all types, dry-roasted, with salt | close |

##### `ETB_PH`: pH

| ETB material | USDA food | Mapping |
|---|---|---|
| `ETB_PH:butter` | 1001 Butter, salted | exact |
| `ETB_PH:eggs_fresh` | 1123 Egg, whole, raw, fresh | exact |
| `ETB_PH:milk_cows` | 1211 Milk, whole, 3.25% milkfat, without added vitamin A and vitamin D | close |
| `ETB_PH:mustard` | 2046 Mustard, prepared, yellow | close |
| `ETB_PH:vinegar_cider` | 2048 Vinegar, cider | exact |
| `ETB_PH:capers` | 2054 Capers, canned | exact |
| `ETB_PH:horseradish` | 2055 Horseradish, prepared | close |
| `ETB_PH:apples` | 9003 Apples, raw, with skin (Includes foods for USDA's Food Distribution Program) | exact |
| `ETB_PH:apricots` | 9021 Apricots, raw | exact |
| `ETB_PH:apricots_nectar` | 9036 Apricot nectar, canned, with added ascorbic acid | close |
| `ETB_PH:avocados` | 9037 Avocados, raw, all commercial varieties | exact |
| `ETB_PH:bananas` | 9040 Bananas, raw | exact |
| `ETB_PH:blackberries` | 9042 Blackberries, raw | exact |
| `ETB_PH:blueberries` | 9050 Blueberries, raw | exact |
| `ETB_PH:gooseberries` | 9107 Gooseberries, raw | exact |
| `ETB_PH:grapefruit` | 9111 Grapefruit, raw, pink and red and white, all areas | exact |
| `ETB_PH:grapes` | 9132 Grapes, red or green (European type, such as Thompson seedless), raw | close |
| `ETB_PH:lemons` | 9150 Lemons, raw, without peel | close |
| `ETB_PH:lemon_juice` | 9152 Lemon juice, raw | exact |
| `ETB_PH:limes` | 9159 Limes, raw | exact |
| `ETB_PH:lime_juice` | 9160 Lime juice, raw | exact |
| `ETB_PH:mango` | 9176 Mangos, raw | exact |
| `ETB_PH:nectarines` | 9191 Nectarines, raw | exact |
| `ETB_PH:olives_black` | 9193 Olives, ripe, canned (small-extra large) | close |
| `ETB_PH:olives_green_fermented` | 9195 Olives, pickled, canned or bottled, green | exact |
| `ETB_PH:oranges` | 9200 Oranges, raw, all commercial varieties | exact |
| `ETB_PH:peaches` | 9236 Peaches, yellow, raw | exact |
| `ETB_PH:pears` | 9252 Pears, raw | exact |
| `ETB_PH:plums` | 9279 Plums, raw | exact |
| `ETB_PH:raspberries` | 9302 Raspberries, raw | exact |
| `ETB_PH:rhubarb` | 9307 Rhubarb, raw | exact |
| `ETB_PH:strawberries` | 9316 Strawberries, raw | exact |
| `ETB_PH:watermelon` | 9326 Watermelon, raw | exact |
| `ETB_PH:artichokes` | 11007 Artichokes, (globe or french), raw | exact |
| `ETB_PH:asparagus` | 11011 Asparagus, raw | exact |
| `ETB_PH:beets` | 11080 Beets, raw | exact |
| `ETB_PH:beets_canned` | 11082 Beets, canned, regular pack, solids and liquids | close |
| `ETB_PH:broccoli_cooked` | 11091 Broccoli, cooked, boiled, drained, without salt | exact |
| `ETB_PH:cabbage` | 11109 Cabbage, raw | exact |
| `ETB_PH:carrots` | 11124 Carrots, raw | exact |
| `ETB_PH:celery` | 11143 Celery, raw | exact |
| `ETB_PH:corn` | 11167 Corn, sweet, yellow, raw | close |
| `ETB_PH:leeks` | 11246 Leeks, (bulb and lower leaf-portion), raw | exact |
| `ETB_PH:peas` | 11304 Peas, green, raw | close |
| `ETB_PH:potatoes` | 11352 Potatoes, flesh and skin, raw | exact |
| `ETB_PH:pumpkin` | 11422 Pumpkin, raw | exact |
| `ETB_PH:sauerkraut` | 11439 Sauerkraut, canned, solids and liquids | exact |
| `ETB_PH:spinach` | 11457 Spinach, raw | exact |
| `ETB_PH:sweet_potatoes` | 11507 Sweet potato, raw, unprepared (Includes foods for USDA's Food Distribution Program) | exact |
| `ETB_PH:tomatoes` | 11529 Tomatoes, red, ripe, raw, year round average | exact |
| `ETB_PH:tomatoes_puree` | 11547 Tomato products, canned, puree, without salt added | close |
| `ETB_PH:turnips` | 11564 Turnips, raw | exact |
| `ETB_PH:yams_cooked` | 11602 Yam, cooked, boiled, drained, or baked, without salt | exact |
| `ETB_PH:tomatoes_juice` | 11886 Tomato juice, canned, without salt added | close |
| `ETB_PH:pimento` | 11943 Pimento, canned | exact |
| `ETB_PH:cactus` | 11963 Nopales, raw | close |
| `ETB_PH:coconut` | 12104 Nuts, coconut meat, raw | exact |
| `ETB_PH:coconut_milk` | 12117 Nuts, coconut milk, raw (liquid expressed from grated meat and water) | exact |
| `ETB_PH:water_drinking` | 14411 Beverages, water, tap, drinking | exact |
| `ETB_PH:carp` | 15008 Fish, carp, raw | exact |
| `ETB_PH:herring` | 15039 Fish, herring, Atlantic, raw | broad |
| `ETB_PH:abalone` | 15155 Mollusks, abalone, mixed species, raw | exact |
| `ETB_PH:cuttlefish` | 15163 Mollusks, cuttlefish, mixed species, raw | exact |
| `ETB_PH:oysters` | 15167 Mollusks, oyster, eastern, wild, raw | close |
| `ETB_PH:calamari_squid` | 15175 Mollusks, squid, mixed species, raw | exact |
| `ETB_PH:shrimp` | 15270 Crustaceans, shrimp, raw | exact |
| `ETB_PH:peanut_butter` | 16398 Peanut butter, smooth style, without salt | close |
| `ETB_PH:molasses` | 19304 Molasses | exact |
| `ETB_PH:maple_syrup` | 19353 Syrups, maple | exact |
| `ETB_PH:hominy_lye` | 20030 Hominy, canned, white | close |
| `ETB_PH:flour_wheat` | 20081 Wheat flour, white, all-purpose, enriched, bleached | exact |
| `ETB_PH:buttermilk` | 1230 Milk, buttermilk, fluid, whole | close |
| `ETB_PH:ketchup` | 11935 Catsup | exact |
| `ETB_PH:pickles_dill` | 11937 Pickles, cucumber, dill or kosher dill | exact |
| `ETB_PH:pickles_sour` | 11941 Pickles, cucumber, sour | exact |
| `ETB_PH:eel` | 15025 Fish, eel, mixed species, raw | exact |
| `ETB_PH:soy_sauce` | 16123 Soy sauce made from soy and wheat (shoyu) | close |
| `ETB_PH:bread_white` | 18069 Bread, white, commercially prepared | exact |

##### `ETB_WATER`: water content

| ETB material | USDA food | Mapping |
|---|---|---|
| `ETB_WATER:apple` | 9003 Apples, raw, with skin (Includes foods for USDA's Food Distribution Program) | exact |
| `ETB_WATER:apricot` | 9021 Apricots, raw | exact |
| `ETB_WATER:banana` | 9040 Bananas, raw | exact |
| `ETB_WATER:blueberries` | 9050 Blueberries, raw | exact |
| `ETB_WATER:cranberries` | 9078 Cranberries, raw | exact |
| `ETB_WATER:grapefruit` | 9111 Grapefruit, raw, pink and red and white, all areas | exact |
| `ETB_WATER:grapes` | 9132 Grapes, red or green (European type, such as Thompson seedless), raw | close |
| `ETB_WATER:cantaloupe` | 9181 Melons, cantaloupe, raw | exact |
| `ETB_WATER:orange` | 9200 Oranges, raw, all commercial varieties | exact |
| `ETB_WATER:peach` | 9236 Peaches, yellow, raw | exact |
| `ETB_WATER:pear` | 9252 Pears, raw | exact |
| `ETB_WATER:pineapple` | 9266 Pineapple, raw, all varieties | exact |
| `ETB_WATER:plum` | 9279 Plums, raw | exact |
| `ETB_WATER:raspberries` | 9302 Raspberries, raw | exact |
| `ETB_WATER:strawberries` | 9316 Strawberries, raw | exact |
| `ETB_WATER:watermelon` | 9326 Watermelon, raw | exact |
| `ETB_WATER:broccoli` | 11090 Broccoli, raw | exact |
| `ETB_WATER:cabbage_green` | 11109 Cabbage, raw | exact |
| `ETB_WATER:cabbage_red` | 11112 Cabbage, red, raw | exact |
| `ETB_WATER:carrots` | 11124 Carrots, raw | exact |
| `ETB_WATER:cauliflower` | 11135 Cauliflower, raw | exact |
| `ETB_WATER:celery` | 11143 Celery, raw | exact |
| `ETB_WATER:cucumber` | 11205 Cucumber, with peel, raw | exact |
| `ETB_WATER:eggplant` | 11209 Eggplant, raw | exact |
| `ETB_WATER:lettuce_iceberg` | 11252 Lettuce, iceberg (includes crisphead types), raw | exact |
| `ETB_WATER:peas_green` | 11304 Peas, green, raw | exact |
| `ETB_WATER:peppers_sweet` | 11333 Peppers, sweet, green, raw | broad |
| `ETB_WATER:potato_white` | 11354 Potatoes, white, flesh and skin, raw | exact |
| `ETB_WATER:radish` | 11429 Radishes, raw | exact |
| `ETB_WATER:spinach` | 11457 Spinach, raw | exact |
| `ETB_WATER:zucchini` | 11477 Squash, summer, zucchini, includes skin, raw | exact |
| `ETB_WATER:tomato_green` | 11527 Tomatoes, green, raw | exact |
| `ETB_WATER:tomato_red` | 11529 Tomatoes, red, ripe, raw, year round average | exact |

ETB materials with no USDA food of the same kind and state are left unmapped; each list's
comment in `source_usda_fdc.py` names them and says why.  For bulk density: beans,
brewers and distillery spent grain, coffee (USDA lists only brewed and instant coffee),
corn syrup (USDA has dark and light), corn on the ear, rough, hulled and clean rice, mustard
seed (USDA has only ground), vegetable oil, peanuts in shells, rapeseed, cracked soybeans,
raw cane sugar, sucrose, crushed walnut shells and wheat (USDA has six wheat classes).
For specific heat: beef, lamb and veal cuts that USDA splits by grade and trim, organs and
fish named without a species, mixed foods such as candy, chocolate and ice cream, and
juices USDA does not list fresh.  For pH: beer, wine, cheese, jams, sauces, soft drinks
and other foods with no single USDA match.  For water content: cherries, grain, pasta,
starch and the materials that are not food (coal, cork, earth, wood and others).

### `USDA_Multi_Component_Food`

Multi-component foods (single taxon 0 in the sheet) that an Engineering ToolBox table names, keyed
and grouped under their USDA food category like `USDA_Single_Taxon_Food`, with the
annotation `single_taxon: 0`.  Every single taxon 0 food that an ETB list names joins it.
Where the sheet gives no FoodOn term, `_MULTI_COMPONENT_FOODS` gives one, found by
searching FoodOn on OLS (December 2026):

| Food | FoodOn | ETB |
|---|---|---|
| 1230 Milk, buttermilk, fluid, whole | FOODON:03301501 (close) | `ETB_PH:buttermilk` (close) |
| 4025 Salad dressing, mayonnaise, regular | FOODON:03301440 (exact) | `ETB_BD:mayonnaise` (exact) |
| 4641 Salad dressing, mayonnaise, light | FOODON:03311842 (close) | `ETB_BD:mayonnaise_light` (exact) |
| 7950 Frankfurter, meat | FOODON:03302012 (broad) | `ETB_SHC_Isobaric_Food:sausage_frankfurter` (exact) |
| 11935 Catsup | FOODON:03301460 (exact) | `ETB_PH:ketchup` (exact) |
| 11937 Pickles, cucumber, dill or kosher dill | FOODON:00001793 (close) | `ETB_PH:pickles_dill` (exact) |
| 11940 Pickles, cucumber, sweet (includes bread and butter pickles) | FOODON:03306940 (broad) | `ETB_SHC_Isobaric_Food:pickles_sweet` (exact) |
| 11941 Pickles, cucumber, sour | FOODON:03301146 (broad) | `ETB_PH:pickles_sour` (exact) |
| 12179 Nuts, coconut meat, dried (desiccated), sweetened, shredded | FOODON:03303087 (broad); FOODON:03315780 (broad) | `ETB_BD:coconut_shredded` (broad) |
| 15025 Fish, eel, mixed species, raw | FOODON:03309522 (close) | `ETB_SHC_Isobaric_Food:eels` (exact); `ETB_PH:eel` (exact) |
| 16090 Peanuts, all types, dry-roasted, with salt | FOODON:03306859 (close) | `ETB_SHC_Isobaric_Food:nuts_peanuts_roasted_salted` (close) |
| 16123 Soy sauce made from soy and wheat (shoyu) | FOODON:03301115 (broad) | `ETB_PH:soy_sauce` (close) |
| 18069 Bread, white, commercially prepared | FOODON:03301055 (close) | `ETB_PH:bread_white` (exact) |

Light mayonnaise is a close match to FoodOn's mayonnaise (reduced calorie, reduced fat),
and USDA's shredded coconut is sweetened, so FoodOn's coconut (sweetened, dried) and
coconut (shredded), and the ETB material, are each broader.  FoodOn's frankfurter, sweet
pickle, cucumber pickle and soy sauce are broader than USDA's meat frankfurter, sweet and
sour cucumber pickles and shoyu, and its cultured cow buttermilk and dry roasted peanuts
are close to USDA's whole buttermilk and salted dry-roasted peanuts.

```yaml
      '0400':
        title: Fats and Oils
        exact_mappings:
          - USDA_Food_Category:0400
      '4025':
        title: Salad dressing, mayonnaise, regular
        is_a: '0400'
        exact_mappings:
          - FOODON:03301440
          - ETB_BD:mayonnaise
        annotations:
          single_taxon: 0
```

### `FOODON_FDC_Map`

`USDA_Single_Taxon_Food` and `USDA_Multi_Component_Food` keyed by FoodOn term are built
by the FoodOn reference ingredients source (`FOODON_Reference_Ingredient`,
`source_foodon_reference.py`), which reads these foods; see the main README.

### `Reference_Enumeration`

The physical variables that the reference data tables give values in, each with its unit
as a UCUM code and, where OLS gave one, an ontology term in `meaning`.  Variables of one
kind sit under a group value (`is_a`).  No OBO ontology on OLS has a specific heat
capacity class (NCIT has only its unit), so that group takes AGROVOC's "specific heat".

| Key | Title | Group | Unit | meaning |
|---|---|---|---|---|
| `specific_heat_capacity` | specific heat capacity |  |  | AGROVOC:c_7282 |
| `specific_heat_capacity_ambient` | specific heat capacity at ambient room temperature | specific_heat_capacity | `kJ/(kg.K)` |  |
| `specific_heat_capacity_below_freezing` | specific heat capacity just below freezing | specific_heat_capacity | `kJ/(kg.K)` |  |
| `specific_heat_capacity_boiling` | specific heat capacity at boiling point | specific_heat_capacity | `kJ/(kg.K)` |  |
| `bulk_density` | bulk density |  | `kg/m3` | NCIT:C134260 |
| `household_density` | household measure density |  | `g/mL` |  |
| `ph` | pH |  | `[pH]` | NCIT:C45997 |
| `water_content` | water content |  |  | AGROVOC:c_4886 |
| `water_content_before_drying` | water content before drying | water_content | `%` |  |
| `water_content_after_drying` | water content after drying | water_content | `%` |  |
| `true_nutrient_retention_factor` | true nutrient retention factor |  | `%` | FOODON:00003843 |

```yaml
      ph:
        title: pH
        meaning: NCIT:C45997
        description: Acidity of the food (approximate values in the ETB table).
        unit:
          ucum_code: '[pH]'
        see_also:
          - https://www.engineeringtoolbox.com/food-ph-d_403.html
```

#### Data tables

`-c` also writes these TSVs into `sources/USDA_FDC_Reference_Terms.zip` when their inputs
are at hand; the config's `data_tables:` list picks some (default: all nine).

| Table | Rows | Columns | Read from |
|---|---|---|---|
| `USDA_FF_Analytic_Nutrients.tsv` | Foundation Foods foods, one per NDB number | one per nutrient, its mean amount per 100 g where that value is analytic | this zip, or a Foundation Foods CSV zip in `nutrient_value_zips` |
| `USDA_FF_Derived_Nutrients.tsv` | the same | the same, the values that are not analytic | the same |
| `USDA_FF_Derivation.tsv` | the same | the same, the `USDA_FDC_Derivation` code of each value | the same, codes from the SR Legacy zip |
| `USDA_SR_Analytic_Nutrients.tsv` | SR Legacy foods that `USDA_Single_Taxon_Food` gives a FoodOn term | one per nutrient, its amount per 100 g where that value is analytic | the SR Legacy CSV download, in `nutrient_value_zips` |
| `USDA_SR_Derived_Nutrients.tsv` | the same | the same, the values that are not analytic | the same |
| `USDA_SR_Derivation.tsv` | the same | the same, the `USDA_FDC_Derivation` code of each value | the same |
| `USDA_NRF.tsv` (USDA Nutrient Retention Factors) | retention codes (a food and cooking method), with the FDC food category | one per nutrient, true retention % | `retn06.txt` in this zip (`-f` downloads it), or `retention_factors_file` |
| `USDA_FF_Portions.tsv` | Foundation Foods household measures (portions), one per row | amount, measure unit and modifier, gram weight; for a volume measure its UCUM code, volume (mL) and household density (g/mL) | this zip's `food_portion.csv` |
| `USDA_SR_Portions.tsv` | SR Legacy portions of the foods that `USDA_Single_Taxon_Food` gives a FoodOn term | the same | the SR Legacy CSV download, in `nutrient_value_zips` |

All nine sit in `sources/USDA_FDC_Reference_Terms.zip`, beside the FDC files they
are built from.  The food category column holds the FDC food category code (`0100`),
the key of its `USDA_Food_Category` value.  The nutrient and derivation tables have
four header rows: the column's group (`food`, or the nutrient's group in
`USDA_FDC_Nutrient`), its title (`rdfs:label` over the description), its ontology id
(the nutrient's ChEBI `meaning` where it has one, else its `USDA_FDC_Nutrient` CURIE)
and its UCUM unit (`mg/(100.g)`; empty in a derivation table).  `USDA_NRF` has no
group row: its title carries `%` and the FDC nutrient id (`Calcium, Ca %, ID:1087`),
then the ontology id and the unit (`%`).
Food rows are sorted by food category then description.  A Foundation Foods value is
the mean FDC gives for the food over the samples `input_food.csv` lists for it.  The
three tables of a database have the same rows and columns, and each value is in
exactly one of the two nutrient tables, by the source of its `USDA_FDC_Derivation`
code: sources `1`, `6`, `12` and `13` (analytical) make it analytic; any other source
(`4` Calculated or imputed, `7` Assumed zero, label claims) or no derivation makes it
derived.  In the 2026-10-29 Foundation Foods release, `A` (Analytical) and `AS`
(Summed) give 20,222 analytic values, `NC` (Calculated: protein, energy, carbohydrate
by difference) 1,661 derived ones, and 409 more have no derivation.
SR Legacy rows are only the `USDA_Single_Taxon_Food` foods with a FoodOn term
(`sr_legacy_foods: all` keeps all 7793).  `USDA_NRF` reads the USDA Table of
Nutrient Retention Factors, Release 6 (270 retention codes, 26 nutrients), links each SR
nutrient number to its FDC nutrient through `nutrient.csv`'s `nutrient_nbr`, and turns its
two-digit food group into the FDC food category code (`01` is `0100`).
The Engineering ToolBox values are
data tables of the Engineers_Toolbox source, in `sources/ETB.zip`.

The portion tables, `USDA_FF_Portions.tsv` and `USDA_SR_Portions.tsv`, list
FDC's household measures (`food_portion.csv`): one row per portion of a food,
with its amount, measure unit and modifier as FDC gives them, and its gram
weight.  Where the measure is a volume (cup, tablespoon, teaspoon, fl oz,
pint, quart, gallon, liter, milliliter, cubic inch, cubic centimeter),
`measure unit UCUM` gives its UCUM code (`[cup_us]`), `measure volume` the
volume in mL (US customary measures: a cup is 236.59 mL, not the 240 mL
labelling cup) and `household density` the gram weight divided by that
volume, in g/mL.  SR Legacy portions name their measure only in the modifier
(`cup, chopped`, `tbsp`), so the measure is read from its first words.  No
density is given where the modifier says the measure holds something other
than the food weighed: what the food makes (`cup (makes 1 cup reconstituted
milk)`, `cup, dry, yields`) or the food with its refuse (`cup, with pits,
yields`, `cup, in shell, edible yield`); `cup, fluid (yields 2 cups whipped)`
keeps its density.  A household density is a bulk density for pieces and
powders, loose in the measure, so it changes with how the food is cut (compare
`cup, chopped` and `cup, sliced`), and a mass density for liquids.  The
portion tables have three header rows: title, ontology id (`rdfs:label` over
the description) and unit (`g`, `mL`, `g/mL`).  The Foundation Foods table
has the portions of the foods in `foundation_food.csv` only (2026-10-29
release: 123 portions of 83 foods, 48 with a density); FDC's other portions
in that zip weigh single sample items.  SR Legacy rows follow
`sr_legacy_foods:` as the nutrient tables do: 7645 portions of 3889 foods,
2289 densities for 1646 foods (all foods: 14,449 portions, 4384 densities for
3214 foods).

```
NDB_number	fdc_id	description	food category	seq_num	amount	measure unit	measure unit UCUM	modifier	portion description	gram weight	measure volume	household density	data points	footnote
		rdfs:label
										g	mL	g/mL
1001	173410	Butter, salted	0100	2	1	tablespoon	[tbs_us]	tbsp		14.2	14.79	0.96
1001	173410	Butter, salted	0100	4	1			stick		113
```

### Prefixes, slots and class

| Prefix | Expansion |
|---|---|
| `AGROVOC` | `http://aims.fao.org/aos/agrovoc/` |
| `CDNO` | `http://purl.obolibrary.org/obo/CDNO_` |
| `CHEBI` | `http://purl.obolibrary.org/obo/CHEBI_` |
| `ETB_BD` | `https://www.engineeringtoolbox.com/foods-materials-bulk-density-d_1819.html#` |
| `ETB_DENSITY` | `https://www.engineeringtoolbox.com/density-materials-d_1652.html#` |
| `ETB_PH` | `https://www.engineeringtoolbox.com/food-ph-d_403.html#` |
| `ETB_SHC_Isobaric_Food` | `https://www.engineeringtoolbox.com/specific-heat-capacity-food-d_295.html#` |
| `ETB_SHC_Isobaric_Liquid` | `https://www.engineeringtoolbox.com/specific-heat-fluids-d_151.html#` |
| `ETB_SHC_Isobaric_Solid` | `https://www.engineeringtoolbox.com/specific-heat-solids-d_154.html#` |
| `ETB_SHC_Isobaric_Water` | `https://www.engineeringtoolbox.com/specific-heat-capacity-water-d_660.html#` |
| `ETB_STORAGE` | `https://www.engineeringtoolbox.com/fruits-vegetables-storage-conditions-d_710.html#` |
| `ETB_WATER` | `https://www.engineeringtoolbox.com/water-content-d_131.html#` |
| `FOODON` | `http://purl.obolibrary.org/obo/FOODON_` |
| `NCIT` | `http://purl.obolibrary.org/obo/NCIT_` |
| `USDA_FDC_Nutrient` | `https://github.com/ClimateSmartAgCollab/term-harvester/USDA_FDC_Nutrient/` |
| `USDA_Food_Category` | `https://github.com/ClimateSmartAgCollab/term-harvester/USDA_Food_Category/` |
| `USDA_Multi_Component_Food` | `https://github.com/ClimateSmartAgCollab/term-harvester/USDA_Multi_Component_Food/` |
| `USDA_Single_Taxon_Food` | `https://github.com/ClimateSmartAgCollab/term-harvester/USDA_Single_Taxon_Food/` |
| `USDA_SR_Nutrient` | `https://github.com/ClimateSmartAgCollab/term-harvester/USDA_SR_Nutrient/` |
| `ENVO` | `http://purl.obolibrary.org/obo/ENVO_` |

`FOODON`, `USDA_Food_Category` and the four ETB prefixes are added when
`USDA_Single_Taxon_Food` or `USDA_Multi_Component_Food` is built, and `AGROVOC`, `NCIT` and `FOODON` when `Reference_Enumeration` is.

USDA publishes no IRIs for FDC nutrient ids, SR numbers or food category codes, so
`USDA_FDC_Nutrient`, `USDA_SR_Nutrient` and `USDA_Food_Category` expand under
term-harvester namespaces by default; `prefix_dict` in the config entry overrides them.

With `slots: all` (set by `-a`), the file also has one single-valued menu slot per
enum, `usda_fdc_nutrient`, `usda_sr_nutrient`, `cdno_nutrient`, `usda_food_category`, `usda_single_taxon_food`, `usda_multi_component_food` and `reference_enumeration`,
each with its enum as `range`, and a `USDAFDCReferenceTerms` class (title "USDA FDC
Reference Terms") listing them.  `-b` gathers the slots into the `SlotLibrary`
class of `schema.yaml`.

## Mappings

Two kinds of cross-mapping link the nutrient enums, and the food enums map foods to FoodOn and ETB:

- **`USDA_FDC_Nutrient` and `USDA_SR_Nutrient`** map to each other one-to-one, in both
  directions, through `exact_mappings` only.  There are no broad or narrow mappings
  between them, because each SR number is the same FDC row seen by another key.
- **`CDNO_Nutrient` to `USDA_FDC_Nutrient`**: each chemical lists the FDC nutrient(s)
  it stands for, using `exact_mappings`, `broad_mappings` or `narrow_mappings`.  These
  mappings go one way only: `USDA_FDC_Nutrient` values do not point back to
  `CDNO_Nutrient`.

### FDC nutrient and SR nutrient

456 of the 468 FDC nutrients have an SR number; each such pair
maps exactly both ways (`USDA_FDC_Nutrient:1222` and `USDA_SR_Nutrient:513`).  The
12 FDC nutrients below are newer than SR, have no SR number and so no
`USDA_SR_Nutrient` value:

| FDC id | FDC name |
|---|---|
| 2052 | Delta-7-Stigmastenol |
| 2053 | Stigmastadiene |
| 2054 | Total Tocotrienols |
| 2055 | Total Tocopherols |
| 2057 | Ergothioneine |
| 2058 | Beta-glucan |
| 2059 | Vitamin D4 |
| 2060 | Ergosta-7-enol |
| 2061 | Ergosta-7,22-dienol |
| 2062 | Ergosta-5,7-dienol |
| 2063 | Verbascose |
| 2064 | Oligosaccharides |

These pairs are kept although FDC marks the nutrient obsolete (`status: obsolete` on
both values):

| FDC id | SR number | FDC name |
|---|---|---|
| 1006 | 206 | Fiber, crude (DO NOT USE - Archived) |
| 1066 | 273 | Fiber, neutral detergent (DO NOT USE - Archived) |
| 1148 | 374 | Fluoride - DO NOT USE; use 313 |

### CDNO nutrient and FDC nutrient

285 of the 468 FDC nutrients map to 254 chemicals; 183 have no CDNO match
and are left out of `CDNO_Nutrient` (see the mapping TSV).  An FDC nutrient is linked by,
in order: CDNO's own `USDA_fdc_id` cross-reference; a built-in crosswalk for
individual fatty acids, which CDNO does not cross-reference; and a match of the FDC
name, or the part before its first comma, to a chemical's label.

| Slot | Mappings | Meaning |
|---|---|---|
| `exact_mappings` | 257 | the FDC nutrient is the chemical |
| `broad_mappings` | 16 | the FDC nutrient is broader than the chemical |
| `narrow_mappings` | 12 | the FDC nutrient is narrower than the chemical |

`close_match` in the config entry moves the broad and narrow ones to `close_mappings`,
`exact_mappings` or `comments` instead.

#### Broad mappings

Each FDC fatty acid row names a carbon count and bond configuration (`MUFA 18:1 c`,
all cis 18:1 isomers), not one compound, so it is broader than the chemical it is
mapped to (oleic acid, the main cis 18:1 isomer).

| `CDNO_Nutrient` value | `broad_mappings` | FDC name | CDNO term |
|---|---|---|---|
| `CHEBI_131693` 7,10,13,16-docosatetraenoic acid | `USDA_FDC_Nutrient:1411` | PUFA 22:4 | `CDNO:0200110` |
| `CHEBI_32425` (11Z)-icos-11-enoic acid | `USDA_FDC_Nutrient:2012` | MUFA 20:1 c | `CDNO:0200089` |
| `CHEBI_44247` (15Z)-tetracosenoic acid | `USDA_FDC_Nutrient:1312` | MUFA 24:1 c | `CDNO:0200091` |
| `CHEBI_32389` all-cis-octadeca-6,9,12,15-tetraenoic acid | `USDA_FDC_Nutrient:1276` | PUFA 18:4 | `CDNO:0200093` |
| `CHEBI_36005` docosahexaenoic acid | `USDA_FDC_Nutrient:1272` | PUFA 22:6 n-3 (DHA) | `CDNO:0200100` |
| `CHEBI_61204` docosapentaenoic acid | `USDA_FDC_Nutrient:1280` | PUFA 22:5 n-3 (DPA) | `CDNO:0200099` |
| `CHEBI_27997` elaidic acid | `USDA_FDC_Nutrient:1304` | TFA 18:1 t | `CDNO:0200087` |
| `CHEBI_72850` icosadienoic acid | `USDA_FDC_Nutrient:1313` | PUFA 20:2 n-6 c,c | `CDNO:0200107` |
| `CHEBI_36006` icosapentaenoic acid | `USDA_FDC_Nutrient:1278` | PUFA 20:5 n-3 (EPA) | `CDNO:0200098` |
| `CHEBI_25048` linolenic acid | `USDA_FDC_Nutrient:1270` | PUFA 18:3 | `CDNO:0200102` |
| `CHEBI_27781` myristoleic acid | `USDA_FDC_Nutrient:2009` | MUFA 14:1 c | `CDNO:0200083` |
| `CHEBI_16196` oleic acid | `USDA_FDC_Nutrient:1315` | MUFA 18:1 c | `CDNO:0200085` |
| `CHEBI_59265` palmitelaidic acid | `USDA_FDC_Nutrient:1303` | TFA 16:1 t | `CDNO:0200086` |
| `CHEBI_28716` palmitoleic acid | `USDA_FDC_Nutrient:1314` | MUFA 16:1 c | `CDNO:0200084` |
| `CHEBI_36023` vaccenic acid | `USDA_FDC_Nutrient:1412` | MUFA 18:1-11 t (18:1t n-7) | `CDNO:0200088` |
| `CHEBI_36023` vaccenic acid | `USDA_FDC_Nutrient:1413` | MUFA 18:1-11 c (18:1c n-7) | `CDNO:0200088` |

To review: `MUFA 18:1-11 c` (1413) is cis-vaccenic acid, while `CHEBI:36023` vaccenic
acid is the trans isomer; a separate cis-vaccenic term may fit it better.

#### Narrow mappings

Each of these FDC rows reports one fraction, form or source of a nutrient (vitamin C
added to the food, or only its reduced form), so it is narrower than the chemical.

| `CDNO_Nutrient` value | `narrow_mappings` | FDC name | CDNO term |
|---|---|---|---|
| `CHEBI_15354` choline | `USDA_FDC_Nutrient:1195` | Choline, from phosphocholine | `CDNO:0200448` |
| `CHEBI_15354` choline | `USDA_FDC_Nutrient:1196` | Choline, from phosphotidyl choline | `CDNO:0200448` |
| `CHEBI_15354` choline | `USDA_FDC_Nutrient:1197` | Choline, from glycerophosphocholine | `CDNO:0200448` |
| `CHEBI_15354` choline | `USDA_FDC_Nutrient:1199` | Choline, from sphingomyelin | `CDNO:0200448` |
| `CHEBI_17015` riboflavin | `USDA_FDC_Nutrient:1244` | Riboflavin, added | `CDNO:0200185` |
| `CHEBI_17015` riboflavin | `USDA_FDC_Nutrient:1250` | Riboflavin, intrinsic | `CDNO:0200185` |
| `CHEBI_176783` vitamin C | `USDA_FDC_Nutrient:1163` | Vitamin C, reduced ascorbic acid | `CDNO:0200192` |
| `CHEBI_176783` vitamin C | `USDA_FDC_Nutrient:1164` | Vitamin C, dehydro ascorbic acid | `CDNO:0200192` |
| `CHEBI_176783` vitamin C | `USDA_FDC_Nutrient:1241` | Vitamin C, added | `CDNO:0200192` |
| `CHEBI_176783` vitamin C | `USDA_FDC_Nutrient:1247` | Vitamin C, intrinsic | `CDNO:0200192` |
| `CHEBI_33234` vitamin E | `USDA_FDC_Nutrient:1242` | Vitamin E, added | `CDNO:0200203` |
| `CHEBI_33234` vitamin E | `USDA_FDC_Nutrient:1248` | Vitamin E, intrinsic | `CDNO:0200203` |

For example, `CHEBI_176783` vitamin C has `exact_mappings: [USDA_FDC_Nutrient:1162]`
(Vitamin C, total ascorbic acid) and the four fractions above in `narrow_mappings`.

#### Several exact mappings on one chemical

These chemicals carry more than one FDC nutrient in `exact_mappings`, mostly because
CDNO cross-references several FDC rows that measure the same compound by another
method or unit (vitamin A in IU and as RAE).  They are worth a look for the same review:

| `CDNO_Nutrient` value | FDC nutrients |
|---|---|
| `CHEBI_16646` carbohydrate | 1005 Carbohydrate, by difference; 1050 Carbohydrate, by summation; 1072 Carbohydrate, other |
| `CDNO_0000005` dietary fibre | 1079 Fiber, total dietary; 2033 Total dietary fiber (AOAC 2011.25) |
| `CDNO_0000008` insoluble dietary fibre | 1084 Fiber, insoluble; 2034 Insoluble dietary fiber (IDF) |
| `CHEBI_50699` oligosaccharide | 1069 Oligosaccharides; 2064 Oligosaccharides |
| `CDNO_0000006` soluble dietary fibre | 1082 Fiber, soluble; 2035 Soluble dietary fiber (SDFP+SDFS); 2036 Soluble dietary fiber (SDFP); 2037 Soluble dietary fiber (SDFS) |
| `CHEBI_18059` lipid | 1004 Total lipid (fat); 1085 Total fat (NLEA) |
| `CHEBI_15354` choline | 1180 Choline, total; 1194 Choline, free |
| `CHEBI_12777` vitamin A | 1104 Vitamin A, IU; 1106 Vitamin A, RAE; 1156 Vitamin A, RE; 2067 Vitamin A |
| `CHEBI_176842` vitamin B9 | 1177 Folate, total; 1187 Folate, food |
| `CHEBI_27300` vitamin D | 1110 Vitamin D (D2 + D3), International Units; 1114 Vitamin D (D2 + D3) |
| `CHEBI_33234` vitamin E | 1124 Vitamin E (label entry primarily); 1158 Vitamin E; 2068 Vitamin E |
| `CHEBI_23053` catechin | 1363 Catechins, total; 1364 Catechin |

#### Repairs to CDNO cross-references

Two of CDNO's own `USDA_fdc_id` cross-references are wrong, and repair rules in
`source_usda_fdc.py` (`_CDNO_XREF_REPAIRS`) block them as soon as `cdno.owl` is
parsed, so they never reach the YAML.  The FDC nutrient then goes on to the next
kind of evidence.  Both xrefs are in `cdno.owl` at commit e62f9dd (2026-11-17).

| FDC nutrient | Blocked CDNO xref | Reason | Result |
|---|---|---|---|
| 1048 Ursolic acid | `CDNO:0200438` concentration of tartaric acid | a different compound | label match to `CHEBI_9908` ursolic acid (`CDNO:0200967`) |
| 1216 Cystine | `CDNO:0200051` concentration of cysteine | the disulfide dimer of cysteine, not cysteine | no CDNO match; CDNO has no cystine term |

`cdno_xref_repairs` in the config entry adds rules of the same shape.  `-c` prints
each blocked xref, reports a rule whose xref is no longer in `cdno.owl` so it can
be retired once CDNO is fixed, and lists blocked terms in the mapping TSV's
`blocked_cdno_xrefs` column.

### USDA food and FoodOn

The sheet gives each FoodOn term (`subject:id`) a SKOS `match_type` in SSSOM
direction, FoodOn term first.  On the USDA food it is turned around:
`skos:exactMatch` goes to `exact_mappings`, `skos:broadMatch` (the USDA food is
broader) to `narrow_mappings`, `skos:narrowMatch` to `broad_mappings` and
`skos:relatedMatch` to `related_mappings`.  `skos:closeMatch` and blank rows are
re-judged by comparing the words of the two labels.  Country of origin parts of the USDA
name ("New Zealand", "Australian", "imported") are not compared.


- every FoodOn word is in the USDA name, which adds more: FoodOn is broader (`broad_mappings`)
- the USDA name's words are all in the FoodOn label, or the USDA name gives alternatives
  ("chops or roasts", "crookneck and straightneck") and FoodOn names one: FoodOn is
  narrower (`narrow_mappings`)
- the labels have the same words: exact (`exact_mappings`), unless several of the food's
  FoodOn terms match that way, which stay close for a repair rule to settle
- otherwise `close_mappings`: each label has words the other lacks (ambiguous)

American Indian/Alaska Native foods, and foods with a regional note in their USDA name
("(Navajo)", "(Southwest)"), are never exact: FoodOn does not mark its classes as such
foods, and their varieties and growing practices can set their nutrient profile apart, so
an exact match there becomes `broad_mappings`.  Repair rules (`_SINGLE_TAXON_REPAIRS`)
then map the USDA celery foods, which are celery stalk, to celery stalk only and drop
celery leaf, and map plain USDA taro to taro root only, since USDA has separate taro
leaf and taro shoot foods.

Mappings by list:

| List | FoodOn terms |
|---|---|
| `exact_mappings` | 584 |
| `broad_mappings` | 2823 |
| `narrow_mappings` | 110 |
| `close_mappings` | 971 |
| `related_mappings` | 0 |

Sheet `match_type` against the list each mapping went to:

| Sheet `match_type` | List | Mappings |
|---|---|---|
| (none) | `broad_mappings` | 1762 |
| (none) | `close_mappings` | 562 |
| (none) | `exact_mappings` | 56 |
| (none) | `narrow_mappings` | 16 |
| (repair) | `broad_mappings` | 1 |
| skos:broadMatch | `narrow_mappings` | 58 |
| skos:closeMatch | `broad_mappings` | 1055 |
| skos:closeMatch | `close_mappings` | 376 |
| skos:closeMatch | `exact_mappings` | 194 |
| skos:closeMatch | `narrow_mappings` | 32 |
| skos:exactMatch | `exact_mappings` | 88 |

187 foods have no FoodOn mapping.  186 of them carry the sheet's proposed label
in `comments` because their `subject:id` is "New FoodOn ID"; the rest give an ENVO,
UBERON or ChEBI id or none.  The review TSV lists these rows with an empty `slot`,
along with second rows for an NDB number, which are left out.

254 mappings have the same words on both sides; most are in `exact_mappings`.
Beef cut names are compared by the names of the USDA Institutional Meat Purchase
Specifications (IMPS) 100 series, which FoodOn follows for its beef cuts: "top loin"
as strip loin, "rib eye" as ribeye, "tip round" and "knuckle" as sirloin tip,
"clod" as shoulder, and a few more listed in the main README.  Source: USDA AMS,
IMPS 100 series, draft 2020,
https://www.ams.usda.gov/sites/default/files/media/IMPS100SeriesDraft2020.pdf

Every mapping, with the reason for its list, is in
`sources/USDA_FDC_Reference_Terms_single_taxon_mapping.tsv` for review.
