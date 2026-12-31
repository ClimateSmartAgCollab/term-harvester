# USDA Food and Nutrient Database for Dietary Studies (USDA_FNDDS)

[FNDDS](https://www.ars.usda.gov/northeast-area/beltsville-md-bhnrc/beltsville-human-nutrition-research-center/food-surveys-research-group/docs/fndds/)
is the USDA Agricultural Research Service database behind What We Eat in
America (WWEIA), the dietary interview of NHANES.  Each food or beverage
people report eating has an 8-digit **food code** with its description, its
WWEIA food category, its nutrient values per 100 g, its household portions,
and the recipe of SR Legacy and Foundation Foods ingredients its values were
calculated from.  FNDDS 2021-2023 has 5,432 food codes and 65 nutrients.

This source reads FNDDS as FoodData Central (FDC) publishes it, the "Survey
Foods (FNDDS)" CSV download on the
[FDC download page](https://fdc.nal.usda.gov/download-datasets)
(`FoodData_Central_survey_food_csv_2024-10-31.zip` is FNDDS 2021-2023).

```bash
python term_harvester.py -a USDA_FNDDS        # the newest survey release on FDC's download page (also: FNDDS)
python term_harvester.py -a https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_survey_food_csv_2024-10-31.zip
python term_harvester.py -a FoodData_Central_survey_food_csv_2024-10-31.zip   # a saved copy
python term_harvester.py -a FoodData_Central_survey_food_csv_2022-10-28.zip   # adds an older cycle
python term_harvester.py -b
```

FNDDS foods sit under the WWEIA food categories, so when the config has no
`USDA_WWEIA` source, `-a` adds one from the same file first and names it in
the new entry's `uses:`.

The source key is `USDA_FNDDS` (content type `USDA_FNDDS`), `version` the
newest survey cycle (`2021-2023`).  `sources/USDA_FNDDS.zip` keeps every FDC
survey release zip it is given, unmodified; `-a` with another release adds it
(replacing one with the same file name), and `-f` adds the newest one from
the download page.  If FDC's site turns the download away, save the zip in a
browser and add it with `-a`.

**Licence.** FNDDS is a U.S. Government work in the public domain; data.gov
lists it with the [U.S. public domain label](https://www.usa.gov/publicdomain/label/1.0/).
ARS asks that it be cited: "U.S. Department of Agriculture, Agricultural
Research Service. 2024. USDA Food and Nutrient Database for Dietary Studies
2021-2023. Food Surveys Research Group Home Page,
www.ars.usda.gov/nea/bhnrc/fsrg".  The schema's `license` and each enum's
description carry this.

## Enums

| Enum | Values (2021-2023) |
|---|---|
| `USDA_FNDDS_Food` | 5,432 foods under 231 WWEIA values |
| `USDA_FNDDS_Portion` | 1,134 portion codes |

The entry's `enums:` list says which to build.

### USDA_FNDDS_Food

The WWEIA food category menu, with the FNDDS foods under it.  The WWEIA
values (9 groups, 50 subgroups and 172 categories in 2021-2023, keyed
`wweia:1002` and so on) are copied as they are from the
[USDA_WWEIA](usda_wweia.md) source's yaml, so the two modules share their
keys; run that source's `-c` first.  Without a USDA_WWEIA source, the WWEIA
module's code builds them from the release's `wweia_food_category.csv` and
its built-in hierarchy.  LinkML's enum `inherits` would say the same, but
`-b` does not resolve it, so the values are copied.

Each food is keyed by food code, `fndds_food:11111000`, titled with the
main food description, and `is_a` its WWEIA category.  FNDDS's additional
descriptions and common names go in `aliases`.

```yaml
      'wweia:1002':
        title: Milk, whole
        is_a: wweia:10
      'fndds_food:11111000':
        title: Milk, whole
        aliases:
          - leche fresca
        is_a: wweia:1002
        exact_mappings:
          - usda_ndb:1077
        close_mappings:
          - FOODON:03000467
        annotations:
          fdc_id: 2705385
          fndds_food_group: '11'
```

- **One-ingredient foods:** a food whose recipe is one ingredient, with no
  retention code (no cooking) and no moisture change, is that ingredient,
  so the ingredient goes in `exact_mappings` (1,488 foods in 2021-2023).
  FNDDS ingredient codes are NDB numbers of SR Legacy or of Foundation
  Foods, written `usda_ndb:1077` as the `USDA_FDC` source keys its foods.
  Foundation Foods reused a few numbers for a different food (9501 is golden
  delicious in SR Legacy and honeycrisp in Foundation Foods); its food is
  then `usda_ndb:9501FF` (`FF_NDB_CLASHES` in `source_usda_fdc.py`).  For
  those numbers the source compares the ingredient's FNDDS description with
  the FDC food lists, from the `USDA_FDC` source's zip and its
  `nutrient_value_zips` (or `fdc_food_zips:`).  Without the FDC lists they
  are taken as SR Legacy and `-c` warns.  In 2021-2023 two ingredients are
  Foundation Foods clashes: honeycrisp apple and raw portabella.
- **FoodOn:** FoodOn terms go in the mapping lists, not `meaning` (see
  below); `foodon_meaning: true` makes a food's one exact FoodOn term its
  `meaning`.
- **Annotations:** `fdc_id` (the food's FDC id in the newest release; it
  changes with each release, the food code does not), `fndds_food_group`
  (the food code's first two digits, its group in the FNDDS food coding
  scheme, documentation Appendix H) and, when not 0, `moisture_change` (% of
  weight gained or lost in cooking).
- **Discontinued codes:** FNDDS never reuses a food code.  A code found only
  in an older release in the zip is kept with `status: obsolete` and
  `fndds_last_cycle: 2019-2020`.

`include.concepts` / `minus.concepts` name values by key (a WWEIA value or a
food) and keep or drop everything under them; like ASFIS's, they are applied
at `-c`, not at `-b`.

### FoodOn mappings

FNDDS foods are mostly foods as eaten (cooked, mixed, branded), so few have
an exact FoodOn term: 568 of the 5,432 foods in 2021-2023.  Rather than give
those a `meaning`, the source keeps all its FoodOn links in an SSSOM file,
`sources/source_usda_fndds_foodon.sssom.tsv`, shipped with the module, and
puts them in the foods' mapping lists:

| Predicate | Foods (2021-2023) | Example |
|---|---|---|
| `skos:exactMatch` | 523 | Kefir = kefir |
| `skos:broadMatch` (FoodOn term broader) | 1,890 | Pizza, cheese, thin crust < pizza |

The matcher (`FoodOnMatcher`) compares the words of the FNDDS description,
without "NFS", "NS as to ..." and parentheses, with the labels and synonyms
of FoodOn's food material terms (FOODON:00002403, without agency product
types).  An exact match needs the same words; a broad match drops the
description's last comma parts until the rest matches.  It also checks that
the FoodOn term's head word is in the description's first part ("Tortilla,
flour" is not tortilla flour), that a synonym does not reach a term that is
narrower in another way ("Milk, human" is not cow milk), that a brand or
detail in parentheses makes the match broad, and that a description listing
several foods ("Corned beef, potatoes, and vegetables") gets no broad match.
I checked every exact row by hand (reviewer_label); the broad rows were
checked by sample.  Rows with a reviewer_label are kept when the file is
rebuilt, and `predicate_modifier: Not` marks a match turned down.

On top of the file, the FoodOn reference source named in `uses:`
(`FOODON_REF`, its `FOODON_Reference_Food`) adds the FoodOn links of a
one-ingredient food's USDA food (exact, close, broad, narrow).  An exact
FoodOn term drops a food's looser links.  `-c` writes
`sources/USDA_FNDDS_foodon.sssom.tsv` with every link used and where it came
from.  In all, 2,562 foods get a FoodOn link: 568 an exact term, 1,931 a broad
one, 101 a close one and 2 a narrow one.

To rebuild the file after a FoodOn or FNDDS release (FoodOn from the
FOODON_REF source's zip):

```bash
python sources/source_usda_fndds.py sources/USDA_FNDDS.zip --foodon sources/FOODON_Reference_Ingredient.zip
```

A project's own `sources/USDA_FNDDS_foodon_mappings.sssom.tsv` (or
`foodon_mapping_file:`) is read in place of the shipped file.

### USDA_FNDDS_Portion

FNDDS portion codes, the household measures foods are reported in ("1 cup",
"1 fl oz", "Quantity not specified"), keyed `fndds_portion:10205`, in
code order.

## Data tables

`-c` writes three tables into `sources/USDA_FNDDS.zip` (`data_tables:` picks
some):

| Table | Rows |
|---|---|
| `USDA_FNDDS_Nutrients.tsv` | one per food code, one column per nutrient: value per 100 g; four header rows (nutrient group, title, `usda_fdc_nutrient:` id, UCUM unit per 100 g) like the USDA_FDC nutrient tables |
| `USDA_FNDDS_Portions.tsv` | one per portion of a food: portion code and description, gram weight, and for a volume measure ("1 cup", "1 fl oz") its UCUM code, volume in mL and household density (g/mL); three header rows |
| `USDA_FNDDS_Ingredients.tsv` | one per recipe ingredient: ingredient CURIE (`usda_ndb:`, `fndds_food:` or, for FSRG's own 6-digit codes, `fndds_ingredient:`), description, amount and unit as FNDDS gives them, gram weight, share of the recipe (%), retention code (a `USDA_NRF` row of the USDA_FDC source); three header rows |

## Prefixes

USDA publishes no page per food code or portion code, so the
`fndds_*` prefixes are stubs pointing to the FDC download page base URL,
as USDA_FDC's are; the entry's `prefixes:` overrides any of them.

```yaml
fndds_food:       https://fdc.nal.usda.gov/download-datasets/
fndds_portion:    https://fdc.nal.usda.gov/download-datasets/
fndds_ingredient: https://fdc.nal.usda.gov/download-datasets/
wweia:    https://fdc.nal.usda.gov/download-datasets/   # the USDA_WWEIA source's
usda_ndb: https://fdc.nal.usda.gov/download-datasets/   # the USDA_FDC source's
```

## Config entry

```yaml
  USDA_FNDDS:
    title: USDA FNDDS 2021-2023 (Food and Nutrient Database for Dietary Studies)
    name: USDA_FNDDS
    version: 2021-2023
    content_type: USDA_FNDDS
    file_format: zip
    reachable_from:
      source_ontology: https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_survey_food_csv_2024-10-31.zip
    see_also: https://www.ars.usda.gov/northeast-area/beltsville-md-bhnrc/beltsville-human-nutrition-research-center/food-surveys-research-group/docs/fndds/
    enums: [USDA_FNDDS_Food, USDA_FNDDS_Portion]
    uses: [USDA_WWEIA, FOODON_Reference_Ingredient]   # the WWEIA menu; FoodOn links
    # fdc_food_zips: [...]                   # FDC CSV zips, if not the USDA_FDC source's
    # foodon_meaning: true                   # a food's one exact FoodOn term as meaning
    # data_tables: [USDA_FNDDS_Nutrients]
```

Set `reachable_from.source_ontology` to `https://fdc.nal.usda.gov/download-datasets`
to have `-f` pick the newest release.

## Limits

- FDC's survey download has no NutDesc tagnames (INFOODS tagnames are the
  INFOODS source's), no ingredient nutrient values (the ARS
  `FNDDS Ingredient Nutrient Values` workbook) and no list of discontinued
  codes with their replacements (an ARS resource file); none are read.
- The one-ingredient rule says nothing about foods made of several
  ingredients; their recipes are in `USDA_FNDDS_Ingredients.tsv`.
