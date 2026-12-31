# Open Food Facts taxonomies (OFF)

[Open Food Facts](https://world.openfoodfacts.org/) keeps its controlled
vocabularies as plain-text taxonomy files in the `taxonomies/` folder of its
server repository
[openfoodfacts/openfoodfacts-server](https://github.com/openfoodfacts/openfoodfacts-server/tree/main/taxonomies):
categories, ingredients, additives, allergens, labels, NOVA groups,
packaging, origins and some thirty more
([OFF wiki: Global taxonomies](https://wiki.openfoodfacts.org/Global_taxonomies)).
On 2026-12-29 (commit 638a2d7) the food files hold 32,155 entries.

```bash
python term_harvester.py -a OFF        # the taxonomies on the main branch (also: OPEN_FOOD_FACTS)
python term_harvester.py -a https://github.com/openfoodfacts/openfoodfacts-server/tree/main/taxonomies
python term_harvester.py -a ~/openfoodfacts-server/taxonomies   # or a clone, or a zip of the folder
python term_harvester.py -a OFF_BEAUTY # Open Beauty Facts (also OFF_PETFOOD, OFF_PRODUCT)
python term_harvester.py -b
```

The source key is `OFF` (content type `OFF`), `version` the date and commit of
the files (`2026-12-29 (638a2d7)`), `see_also` the OFF wiki page.  `-a` and `-f`
keep the files as `sources/OFF.zip` (`taxonomies/<path>` plus `manifest.json`
with the repository, branch, commit and date); `-f` downloads them again from
the branch's newest commit (raw GitHub files; the commit id comes from GitHub's
API, and without it the manifest records the download date).  `-a` also writes
`slots: all`, so `-b` copies the source's slots and class.

## Licence

Open Food Facts states that its database is available under the
[Open Database License](https://opendatacommons.org/licenses/odbl/1-0/) (ODbL
1.0) and its individual contents under the Database Contents License
([OFF API: license](https://openfoodfacts.github.io/openfoodfacts-server/api/tutorials/license-be-on-the-legal-side)).
The taxonomy files sit in the server repository, whose code is AGPL-3.0, and
state no licence of their own.  The source yaml's `license` is ODbL 1.0.

## The files

Each file is a set of entries separated by blank lines:

```
< en:Dairies                     parent, by any of its names (0 or more)
en:Yogurts, yoghurts, yoghourts  English name, then synonyms
fr:Yaourts, yoghourts            one line per language (xx: = any language)
wikidata:en: Q13317              property:language: value
```

The first name line gives the entry's id, OFF's *canonical tag id*: its
language code and the name made into an id as Product Opener does
(`get_string_id_for_lang`: lowercase, punctuation and spaces to `-`, accents
dropped for en, fr, ca, es, it, nl, pt, ro, sk and xx): `en:yogurts`.  Blocks
that start with `synonyms:` or `stopwords:` are matching aids and are skipped.

Product Opener reads taxonomy `<t>` from `taxonomies/<t>.txt` and, for the
product type ("flavor": food, beauty, petfood, product), from
`taxonomies/<flavor>/<t>.txt`, both when both exist (`food/categories.txt`,
`food/ingredients.txt`).  The entry's `flavor:` picks the folder (default
`food`; `-a OFF_BEAUTY` makes key `OFF_BEAUTY` with flavor `beauty`).

## Enums

One enum per taxonomy file, named from the key; config `enums:` (written by
`-a` with every enum) lists the ones to build, by enum name or taxonomy name:

| Enum | Values (2026-12-29) | Hierarchy |
|---|---:|---|
| `OFF_Categories` | 14,974 | 65 roots, 3,054 values with a second parent |
| `OFF_Ingredients` | 5,897 | 308 roots |
| `OFF_Additives` | 749 | E-number subtypes under their E number |
| `OFF_Additives_Classes` | 58 | |
| `OFF_Allergens` | 27 | flat |
| `OFF_Labels` | 3,059 | 707 roots |
| `OFF_NOVA_Groups` | 6 | flat |
| `OFF_Food_Groups` | 91 | two levels |
| `OFF_Origins` | 461 | regions under regions; under countries by `broad_mappings` |
| `OFF_Countries`, `OFF_Languages` | 268, 189 | flat |
| `OFF_Packaging_Materials`, `_Shapes`, `_Recycling` | 301, 125, 29 | |
| `OFF_Data_Quality` | 1,252 | bugs, info, warnings, errors |
| `OFF_Brands` | 3,596 | flat |

and `OFF_Ingredients_Analysis`, `OFF_Ingredients_Processing`, `OFF_Nutrients`,
`OFF_Nutrient_Levels`, `OFF_Vitamins`, `OFF_Minerals`, `OFF_Amino_Acids`,
`OFF_Nucleotides`, `OFF_Other_Nutritional_Substances`, `OFF_Origins_Adjectives`,
`OFF_Preservation`, `OFF_Storage_Conditions`, `OFF_Periods_After_Opening`,
`OFF_States`, `OFF_Improvements`, `OFF_Misc`, `OFF_Units`, `OFF_Sizes`.

OFF builds some product fields from several files: origins = countries +
origins; ingredients = additives classes, additives, minerals, vitamins, amino
acids, nucleotides, other nutritional substances + ingredients; packaging =
materials + shapes + recycling + preservation; traces = allergens.  Here each
file stays its own enum, and the slots below take them together.

## Values

- **key**: `off_<taxonomy>:<canonical tag id>`.  English is a tag's default
  language, so an English id drops its `en:` (`off_categories:yogurts`,
  `off_nova_groups:4-ultra-processed-food-and-drink-products`); an entry whose
  first name is in another language keeps its code
  (`off_categories:fr:petits-pots-pour-bebe`, `off_brands:xx:1664`,
  `off_nutrients:zz:energy-kj`), 10,949 of the 32,155 values on 2026-12-29.
  Tag ids hold no colon, so the two forms cannot clash.  The prefix
  is the taxonomy's facet page on the OFF site
  (`off_categories: https://world.openfoodfacts.org/category/`), so a key
  expands to the value's page.  Taxonomies without facet pages
  (additives classes, ingredients processing, nutrients, origins adjectives,
  preservation, units, sizes) get a stub prefix, OFF's taxonomy API
  (`https://world.openfoodfacts.org/api/v2/taxonomy?tagtype=<t>&tags=`),
  which returns the value as JSON.  Neither was checked from Term Harvester's
  build machine (the OFF site was not reachable there).
- **no `meaning`**: OFF links to no OBO Foundry ontology.
- **title**: the English name (else the language-neutral `xx:` name, else the
  first name); **aliases**: the other English and `xx:` names.
- **is_a**: the first parent in the same file; **mixins**: its other parents
  there.  A parent in another file (a region under a country, an ingredient
  under an additive) is a `broad_mappings` link to that file's value
  (`off_countries:japan`).  Two parents OFF's files name are not found
  (kept in annotation `off_parents_not_found`).
- **description** from `description:en`, **comments** from `comment:en`,
  **see_also** from `wikipedia`, `web`, `website`, `auth_url`,
  `efsa_evaluation_url`.
- **exact_mappings**: `wikidata` as `wd:Q…` (8,982), `foodex2_code` as
  `foodex2:<code>` (541, the EFSA_FOODEX2 source's keys), `gpc_category_code`
  as `gpc:<code>` (216, the GS1 source's keys), `usda_ndb_code` (an SR Legacy
  NDB number) as `usda_ndb:<NDB number>` (672, the USDA_FDC and FOODON_REF
  sources' food keys; OFF gives no Foundation Foods numbers, so none takes the
  `FF` suffix); **close_mappings**: `usda_ndb_2_code`, `usda_ndb_3_code` and
  `usda_ndb_proxy_code` (159).
- **annotations**: properties that name entries of a taxonomy
  (`additives_classes`, `food_groups`, `origins`, `country`, `labels`,
  `allergens`, `ingredients_processing`, `packaging_materials`,
  `packaging_shapes`, `storage_conditions`, `opposite`, `incompatible_with`,
  ...) hold those entries' keys (`additives_classes: [off_additives_classes:colour]`);
  every other property in English or `xx:` is kept under its own name
  (`ciqual_food_code`, `agribalyse_food_code`, `e_number`, `vegan`,
  `efsa_evaluation`, `foodex2_implicit_facets`, ...).  Properties in other
  languages are left out (descriptions go to the locales).
  `additives.properties.txt` (Wikipedia abstracts) is not read.
- **locales**: names in the languages of the entry's `locales:` or the config's
  top-level `locales:` go to `extensions.locales.<lang>` (title = first name,
  aliases = synonyms, description).
- values are written in tree order (each after its `is_a` parent, children in
  file order).  OFF marks no entry obsolete.

## Slots and class

Like ETB's and GS1's, the source writes its own slots and class
(`_OWN_SCHEMA_TYPES`): one slot per taxonomy, `off_<taxonomy>`, with the enum as
range, multivalued where the OFF product field is a list (single for NOVA
group, period after opening, units and sizes).  The slots for OFF's combined
fields take the enums together with `any_of` (`off_origins`: `OFF_Origins`,
`OFF_Countries`; `off_ingredients`: ingredients and the seven files OFF adds
to it), plus `off_packaging` and `off_traces` (`OFF_Allergens`).  Class
`OFFProduct` holds them all.

## Filtering

`include.concepts` / `minus.concepts` name branches by value key
(`off_categories:dairies`); each keeps or drops everything under it by
`is_a` or `mixins` (and include keeps the values above), in every enum built.
They are applied at `-c`, not at `-b`, like EFSA_FOODEX2's.  An enum left empty
is not written.

## Command line

```bash
python sources/source_open_food_facts.py ~/openfoodfacts-server/taxonomies [--flavor food]
```

prints each enum's size, roots and values with mixins, and how many parents
and references were not found.
