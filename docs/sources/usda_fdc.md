# USDA FDC Reference Terms (FoodData Central) (USDA_FDC)

Builds enumerations from the tables of the USDA FoodData Central (FDC)
Foundation Foods CSV release, rather than extracting text from a PDF.  The
release zip is kept unmodified as `sources/USDA_FDC_Reference_Terms.zip`, and
`-c` reads the FDC tables straight out of it.  The config entry's `enums` list
names which enumerations to build; `USDA_FDC_Nutrient` is the first.
See the [Enumeration and mapping reference](#enumeration-and-mapping-reference) section
for value counts and cross-mapping details.

```bash
# Shorthand — equivalent to the download-page URL below
python term_harvester.py -a USDA_FDC

# Newest Foundation Foods CSV release linked from the FDC download page
python term_harvester.py -a https://fdc.nal.usda.gov/download-datasets

# A specific release
python term_harvester.py -a https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_foundation_food_csv_2026-10-29.zip

# A zip already downloaded by hand
python term_harvester.py -a ~/Downloads/FoodData_Central_foundation_food_csv_2026-10-29.zip

python term_harvester.py -b
```

The source key is always `USDA_FDC_Reference_Terms`, and `version` is the
release date in the zip name.

**`USDA_FDC_Nutrient`** (`enum_uri: CHEBI:33284`, nutrient) holds every row of the FDC
`nutrient` table (`nutrient.csv`: `id`, `name`, `unit_name`, `nutrient_nbr`,
`rank`), apart from FDC's own group-header rows, in a three-level tree: branch,
group, nutrient.  Groups and nutrients are listed alphabetically under their
parent.

| Branch | `meaning` | Groups (`meaning`) |
|---|---|---|
| `macronutrient` | `CHEBI:33937` | amino acid (`CHEBI:33709`), carbohydrate (`CHEBI:16646`), lipid (`CHEBI:18059`), protein (`CHEBI:36080`) |
| `micronutrient` | `CHEBI:27027` | mineral (`CHEBI:167164`), vitamin (`CHEBI:33229`) |
| `other food component` | `CHEBI:78295` | carotenoid (`CHEBI:23044`), composition measure, flavonoid (`CHEBI:47916`), organic acid (`CHEBI:64709`), other bioactive compound, other compound, other element |

Each nutrient's key is its FDC nutrient id (e.g. `1222`), its `title` is the
FDC nutrient name (`Alanine`), its `is_a` is its group, its `exact_mappings`
gives the legacy SR nutrient number as a `USDA_SR_Nutrient` CURIE, and its `unit`
gives FDC's unit as a [UCUM](https://units-of-measurement.org/) code.  FDC
publishes no IRIs for nutrients, so no `meaning` is set on them.

```yaml
      '1222':
        title: Alanine
        is_a: amino acid
        exact_mappings:
          - usda_sr_nutrient:513
        unit:
          ucum_code: g
```

USDA publishes no IRIs for SR nutrient numbers either, so the `usda_sr_nutrient`
prefix expands to
`https://fdc.nal.usda.gov/download-datasets/USDA_SR_Nutrient/` by
default, and the `usda_fdc_nutrient` prefix used by the reverse mapping (below) to
`https://fdc.nal.usda.gov/download-datasets/USDA_FDC_Nutrient/`; set
`prefix_dict: {usda_sr_nutrient: ..., usda_fdc_nutrient: ...}` in the config entry to
use other namespaces.

FDC units map to UCUM as follows; units that FDC qualifies with an equivalence
basis use a UCUM annotation in braces, which UCUM computes as the base unit.
`ucum_codes: {MCG_RE: ug}` in the config entry overrides any of them.

| FDC `unit_name` | `ucum_code` | `descriptive_name` |
|---|---|---|
| `G`, `MG`, `UG` | `g`, `mg`, `ug` | |
| `KCAL`, `kJ` | `kcal`, `kJ` | |
| `IU` | `[IU]` | international unit |
| `MCG_RE` | `ug{RE}` | microgram retinol equivalent |
| `MG_ATE` | `mg{ATE}` | milligram alpha-tocopherol equivalent |
| `MG_GAE` | `mg{GAE}` | milligram gallic acid equivalent |
| `UMOL_TE` | `umol{TE}` | micromole Trolox equivalent |
| `PH` | `[pH]` | pH |
| `SP_GR` | `1` | specific gravity (dimensionless) |  Rows that
FDC marks "DO NOT USE" get `status: obsolete`.  `nutrient_nbr` is the legacy SR
nutrient number; it is not an E-number.

The FDC table has no macro/micro flag, so `classify_nutrient()` places each
nutrient by name:

- **macronutrient:** protein and amino acids; total lipid, fatty acids (SFA,
  MUFA, PUFA, TFA, "Fatty acids, ..."), cholesterol and phytosterols;
  carbohydrate, sugars, starch, fibre, sugar alcohols, inositol and
  oligosaccharides.
- **micronutrient:** minerals named `<Element>, <symbol>` with a nutritional
  role (Ca, Fe, Mg, P, K, Na, Zn, Cu, Mn, Se, I, F, Mo, Cr, Co, B, Ni, S, Cl),
  salt and heme/non-heme iron; vitamins and vitamers, folate and choline forms,
  and provitamin A carotenoids.
- **other food component:** composition measures (water, energy, ash,
  nitrogen, solids, ORAC, total phenolics); organic acids; flavonoids;
  carotenoids without vitamin A activity (lutein, zeaxanthin, lycopene, ...);
  other bioactives (caffeine, betaine, taurine, phenolic acids, ...); other
  elements (Pb, Cd, As, Hg, V, Si, ...); and a few other compounds.

Every nutrient, its branch, group and the rule that placed it are written to
`sources/USDA_FDC_Reference_Terms_nutrient_classification.tsv` for review.
Config options adjust the result:

```yaml
  USDA_FDC_Reference_Terms:
    enums: [USDA_FDC_Nutrient, USDA_SR_Nutrient, CDNO_Nutrient, USDA_Food_Category,
            USDA_FDC_Derivation, USDA_Single_Taxon_Food, USDA_Multi_Component_Food,
            Reference_Variable]
    slots: all                    # a menu slot per enum, gathered into SlotLibrary
    branches: [macronutrient, micronutrient]   # leave out "other food component"
    nutrient_classes:           # overrides, by FDC nutrient id or exact name
      lipid: [1253]             # group key; Cholesterol
      vitamin: ['Lutein + zeaxanthin']
      omit: ['Lead, Pb']
```

`-a` sets `slots: all` on the entry, so `-c` adds one single-valued menu slot
per enum to `sources/USDA_FDC_Reference_Terms.yaml` (`usda_fdc_nutrient`,
`usda_sr_nutrient`, `cdno_nutrient`, `usda_food_category`, `usda_single_taxon`, each with its enum
as `range`) plus a `USDAFDCReferenceTerms` class (title "USDA FDC
Reference Terms", or `class_title`) listing them, and `-b` gathers the slots into
the demo `SlotLibrary` class of `schema.yaml`.  Remove the line to get the
enumerations alone.

**`USDA_SR_Nutrient`** (`enum_uri: CHEBI:33284`) lists the same nutrients by
their legacy USDA Standard Reference (SR) nutrient number, the `nutrient_nbr`
column.  Each key is the number (e.g. `203`), its `title` is the FDC nutrient
name, its `exact_mappings` give the FDC nutrient id as a `usda_fdc_nutrient` CURIE
(`usda_fdc_nutrient:1003` on SR number `203`), and its `unit` the UCUM code
as above.  Values are in
numeric order with no hierarchy.  FDC's group-header rows and the newer FDC
nutrients that have no SR number are left out.

**`CDNO_Nutrient`** (`enum_uri: CHEBI:33284`) is an ontology view of the same
nutrients, built with the [Compositional Dietary Nutrition Ontology](https://github.com/CompositionalDietaryNutritionOntology/cdno)
(CDNO).  `-a` and `-f` also download CDNO's `cdno.owl` (from `cdno_url`) to
`sources/USDA_FDC_Reference_Terms_cdno.owl`; it is read with the standard
library, so no OWL package is needed.  Each value is a ChEBI chemical, or a
CDNO component class where CDNO has no ChEBI term:

```yaml
      "CHEBI:15756":
        title: hexadecanoic acid
        description: A straight-chain, sixteen-carbon, saturated long-chain fatty acid.
        is_a: CHEBI:18059
        related_mappings:
          - CDNO:0200076
        exact_mappings:
          - usda_fdc_nutrient:1265
          - usda_sr_nutrient:1080
```

The key is the CURIE itself (YAML quotes it since it contains `:`), so no
separate `meaning` attribute is needed.  `related_mappings` holds the CDNO
"concentration of ... in material entity" term, and `exact_mappings` the FDC
nutrient(s) mapped to the chemical, as `usda_fdc_nutrient` CURIEs, plus
their `usda_sr_nutrient` SR Legacy number where one exists.  Branches and
groups are those of `USDA_FDC_Nutrient`, keyed by their ChEBI codes.  An FDC
nutrient is linked to CDNO by, in order: CDNO's own `USDA_fdc_id` cross-references
(after the repair rules below; where there are several, the lowest CDNO id with
a ChEBI chemical, with two hand-picked exceptions); a built-in crosswalk for individual fatty acids, which
CDNO does not cross-reference; and an exact match of the FDC name to a chemical's
label.  Close matches are of two kinds: an FDC fatty acid isomer group that is
broader than the chemical (`MUFA 18:1 c` for oleic acid), and an FDC fraction
that is narrower (`Vitamin C, added` for vitamin C).  `close_match` says where
they go: `split` (the default: `broad_mappings` and `narrow_mappings`), `close`
(`close_mappings`), `exact` (`exact_mappings`) or `comments` (listed as "close
match").  FDC nutrients with no CDNO match are left out; every
nutrient and its match are listed in
`sources/USDA_FDC_Reference_Terms_cdno_mapping.tsv`.  `cdno_map` overrides a
match:

```yaml
    cdno_map:
      1087: CDNO:0200544        # Calcium -> dietary calcium (CDNO component class)
      1270: omit                # leave PUFA 18:3 out
```

Some of CDNO's own `USDA_fdc_id` cross-references are wrong.  Repair rules in
`source_usda_fdc.py` (`_CDNO_XREF_REPAIRS`) block them as soon as `cdno.owl` is
parsed, before any matching, so they never reach the source YAML; the FDC
nutrient then falls through to the crosswalk or a label match, or stays
unmatched.  Two rules ship with the module: FDC 1048 Ursolic acid off
`CDNO:0200438` (tartaric acid), after which it matches ursolic acid by label,
and FDC 1216 Cystine off `CDNO:0200051` (cysteine), after which it has no CDNO
match.  `-c` prints each blocked xref, notes a rule that no longer applies
(fixed in CDNO), and lists blocked terms in the mapping TSV's
`blocked_cdno_xrefs` column.  `cdno_xref_repairs` in the config entry adds
rules of the same shape:

```yaml
    cdno_xref_repairs:
      - fdc_id: 1048
        cdno: CDNO:0200438
        action: block
        reason: Ursolic acid is not tartaric acid
```

**`USDA_Food_Category`** lists the rows of FDC's food category table
(`food_category.csv`: id, code, description).  Each key is the 4-digit FDC
food category code (e.g. `0100`, the legacy SR food group code) and its
`title` the category name ("Dairy and Egg Products").  A row with no code is
keyed by its numeric id, with a warning.  Values are in code order with no
hierarchy.  The enum
has no `enum_uri` unless the config entry sets `food_category_uri`.  If the zip
has no `food_category.csv`, the enum is skipped with a warning.

```yaml
      '0100':
        title: Dairy and Egg Products
```

**`USDA_FDC_Derivation`** lists FDC's ways of obtaining a nutrient value,
the cells of the derivation data tables.  It reads `food_nutrient_derivation.csv`
(id, code, description, source) and `food_nutrient_source.csv` (id, code,
description) from this zip or, since the Foundation Foods release has neither,
from the SR Legacy zip in `nutrient_value_zips`.  Each source is a top value
keyed by its code (`1` "Analytical or derived from analytical", `4`
"Calculated or imputed", and eight more), and each derivation is keyed by its
code with `is_a` its source (`A` "Analytical", `AS` "Summed" and `PAK` under
`1`; `NC` "Calculated" and `BFFN` under `4`): 10 sources and 64 derivations.

```yaml
      '1':
        title: Analytical or derived from analytical
      A:
        title: Analytical
        is_a: '1'
```

**`USDA_Single_Taxon_Food`** (title "USDA Single Taxon Food") lists the USDA SR Legacy
and Foundation Foods items that are made from a single organism, with their
FoodOn terms.  It comes from the Complete Mappings tab of the FoodOn / USDA
mapping sheet
([Google Sheet](https://docs.google.com/spreadsheets/d/1K3kwFqRYzQxJHssfdq7vTPOlq3TphnnENieJrseU27U)),
not from the FDC zip.  `-a` and `-f` save that tab as
`sources/USDA_FDC_Reference_Terms_single_taxon.csv`; set `single_taxon_url` to
a local CSV or TSV export of the tab to use that instead.

Each food's key is its `ndb_id` (the NDB number) as a `usda_ndb` CURIE,
`usda_ndb:1138`.  Foundation Foods reuses SR Legacy's numbers, nearly always
for the same food, which shares the CURIE; a Foundation Foods food whose
number SR Legacy uses for a different food (`FF_NDB_CLASHES` in
`source_usda_fdc.py`: 9501 honeycrisp apple, 11243 raw portabella, 20140
spelt flour) is `usda_ndb:9501FF`.

The sheet's Foundation Foods rows (`db` 1) are checked against
`foundation_food.csv` in the Foundation Foods zip.  An FDC id given as
`ndb_id` (1750351) is read as that food's NDB number (100258).  A row whose
`ndb_id` is not a number, or not a Foundation Foods NDB number, is left out
with a warning, since SR Legacy may use the number for another food (1129 is
SR Legacy's hard-boiled egg); the warning names the number that
`foundation_food.csv` gives the row's label, when one food has it.  A label
that differs from the Foundation Foods description is listed in the review
table only.  Without a Foundation Foods zip nothing is checked.

Each food's
`title` is the curated `object_label` (which corrects some USDA names).  Foods are
grouped with `is_a` under their USDA food category, the sheet's
`object_category`.  Those names are the FDC food category names, matched
without regard to case, so each category value is keyed by its FDC category
code and title as in `USDA_Food_Category`, with `exact_mappings` to that value
(`usda_food_category:1300`).  A name that is not an FDC category is kept as its
own value, keyed by the name, with a warning.  The single taxon level goes on
each food as the annotation `single_taxon`.  The sheet's `single taxon` column
is a 0 to 7 scale, described at the top of its Stats tab:

| Level | Title | Meaning |
|---|---|---|
| 0 | Multi-taxon | Left out of this enum |
| 1 | Single taxon / varietal / cultivar, raw | Includes organism parts (possibly chilled) |
| 2 | Single taxon & dried / frozen / blanched + frozen | Material preserved without fermentation or preservatives; gross mechanical operations like chopping |
| 3 | Single taxon & slight processing | Simple extraction and processing of body fluids: milk without added ingredients and additives, light pasteurization of milk, eggs, blood |
| 4 | Essentially single taxon & some processing | More significant physical transformations, and additives: milled, mashed, cooked, boiled, drained, ground beef, milk with additives, fortifications |
| 5 | Essentially single taxon & more processing | Further transformation or secondary derivatives like syrup: canned, material in heavy syrup |
| 6 | Fermented | Material subject to microorganism activity |
| 7 | Organism extract | Extracts no longer representative of organism part material: oil, juice, refined product |
| ? | Uncertain | Left out of this enum |

The sheet's FoodOn term (`subject:id`, labelled `subject_label`) goes in one
of the food's mapping lists.  The sheet reads in SSSOM direction, FoodOn term
first, so its `match_type` is turned around for the USDA food:

| Sheet `match_type` | Mapping on the USDA food |
|---|---|
| `skos:exactMatch` | `exact_mappings` |
| `skos:broadMatch` (the USDA food is broader) | `narrow_mappings` |
| `skos:narrowMatch` (the USDA food is narrower) | `broad_mappings` |
| `skos:relatedMatch` | `related_mappings` |
| `skos:closeMatch` or blank | re-judged, see below |

A `closeMatch` or blank row is re-judged by comparing the words of the two
labels, after dropping preparation notes in the USDA name ("(includes ...)"),
a few synonyms (dehydrated = dried, skim = nonfat, pig = pork), country of
origin parts of the USDA name ("New Zealand", "Australian", "imported"; but
not "New Zealand spinach", which is a plant) and words that
FoodOn labels add for the part or kind of material (food, product, leaf,
fruit, ...).  If every FoodOn word is in the USDA name and the USDA name adds
words, the FoodOn term is broader (`broad_mappings`).  If the USDA name's words
are all in the FoodOn label, or the USDA name gives alternatives ("chops or
roasts", "crookneck and straightneck") and the FoodOn label names one, the
FoodOn term is narrower (`narrow_mappings`).  If the labels have the same
words, it is an exact match (`exact_mappings`), unless several of the food's
FoodOn terms match that way, in which case they stay in `close_mappings`
for a repair rule to settle.  Otherwise, when each
label has words the other lacks, it stays in `close_mappings` (ambiguous).

Beef cut names are compared by the names of the USDA Institutional Meat
Purchase Specifications (IMPS) 100 series (USDA AMS, draft 2020:
https://www.ams.usda.gov/sites/default/files/media/IMPS100SeriesDraft2020.pdf),
which FoodOn follows for its beef cuts.  Older USDA SR names add the IMPS
name before the words are compared (`_ST_CUT_PHRASES`):

| USDA name | Compared as | IMPS item |
|---|---|---|
| top loin | strip loin | 175, 180 Strip Loin |
| rib eye, "rib, eye" | ribeye | 112 Ribeye Roll |
| tip round, round tip, knuckle | sirloin tip | 167 Sirloin Tip (Knuckle) |
| clod | shoulder | 114 Shoulder (Clod) |
| shoulder tender | shoulder petite tender | 114F Shoulder, Tender |
| gooseneck | bottom round | 170 Bottom (Gooseneck) |
| flat iron | top blade | 114D Top Blade |
| hanger | hanging tender | 140 Hanging Tender |
| mock tender | chuck tender | 116B Chuck Tender |
| cube roll (New Zealand, Australian) | ribeye roll | 112 Ribeye Roll |

Spelling variants are joined too (striploin, shortribs, crosscuts).  Some
IMPS names are left out because they would claim a match the guide does not
make: an "under blade steak" is not always the Denver cut (IMPS 116G, the
centre cut), and a "top sirloin cap" is FoodOn's culotte only by common use.

Foods from the American Indian/Alaska Native Foods category, or with a
regional note in their USDA name ("(Navajo)", "(Southwest)", "(Shoshone
Bannock)"), are never an exact match: FoodOn does not mark its classes as
such foods, and their varieties and growing practices can set their nutrient
profile apart.  An exact match there, given or judged, becomes
`broad_mappings`.

Repair rules in `source_usda_fdc.py` (`_SINGLE_TAXON_REPAIRS`) then fix
mappings the sheet gets wrong.  Each rule names an NDB number and a FoodOn
term and either blocks it or sets the list it goes in.  The rules shipped
map the USDA celery foods, which are celery stalk, to celery stalk only,
and "Taro, raw" and "Taro, cooked, without salt" to taro root only (USDA has
separate taro leaf and taro shoot foods).
`single_taxon_repairs` in the config entry adds rules of the same shape:

```yaml
    single_taxon_repairs:
      - ndb_id: 11143
        foodon: FOODON:03311166
        action: block
        reason: USDA celery is the stalk
      - ndb_id: 11143
        foodon: FOODON:03301727
        action: set
        slot: exact_mappings
        label: celery stalk (raw)
```

```yaml
      '0100':
        title: Dairy and Egg Products
        exact_mappings:
          - usda_food_category:0100
      '1138':
        title: Egg, duck, whole, fresh, raw
        is_a: '0100'
        broad_mappings:
          - FOODON:02020117
        annotations:
          single_taxon: 1
```

Match types are read loosely (`skos: closeMatch`, `skos:BroadMatch` and the
`skos:exatMatch` typo count as the SKOS predicate).  A row whose `subject:id`
is "New FoodOn ID" has no FoodOn term yet; the food keeps its proposed FoodOn
label in `comments` ("Awaiting a new FoodOn term: piece of european anchovy
(raw)").  A few rows give an ENVO, UBERON or ChEBI id instead; those are left
out.  Every mapping, with its sheet `match_type`, the list it went to and the
reason, is written to
`sources/USDA_FDC_Reference_Terms_single_taxon_mapping.tsv` for review.  A
food listed twice in the sheet keeps its first row.  When the second row names a
different food (a Foundation Foods sample filed under an SR Legacy NDB number,
such as 1129), its FoodOn term is left out too, since it describes that other food.  The enum has no
`enum_uri` unless the config entry sets `single_taxon_uri`.  `-c` adds the
`FOODON` and `usda_food_category` prefixes to the source and schema.

**Engineering ToolBox (ETB) tables.**  Foods that match a material in one
of the four Engineering ToolBox food tables of the
[Engineers_Toolbox source](#engineering-toolbox-food-tables-engineers_toolbox-etb)
carry it as a CURIE under that table's prefix: `etb_bd:grain_barley` for "Grain,
Barley" in the bulk density table (the tables have no ids, so the local id is
the material name in lower case with other characters turned into `_`; the
prefix expands to the page URL plus `#`).  Each table has its own prefix
because the same material name is a different row in each table.  The matches
were checked by hand and are listed in `_ETB_MAPPINGS` (bulk density) and
`_ETB_SHC_MAPPINGS`, `_ETB_PH_MAPPINGS` and `_ETB_WATER_MAPPINGS`:

| Prefix | Table | Materials | Mapped | Exact (foods) |
|---|---|---|---|---|
| `etb_bd` | [bulk density](https://www.engineeringtoolbox.com/foods-materials-bulk-density-d_1819.html) (kg/m3) | 48 | 26 | 25 (20) |
| `etb_shc_isobaric_food` | [specific heat](https://www.engineeringtoolbox.com/specific-heat-capacity-food-d_295.html) above and below freezing (kJ/(kg K)) | 232 | 165 | 141 (135) |
| `etb_ph` | [pH](https://www.engineeringtoolbox.com/food-ph-d_403.html) (approximate) | 109 | 78 | 59 (59) |
| `etb_water` | [water content](https://www.engineeringtoolbox.com/water-content-d_131.html) before and after drying (%) | 54 | 33 | 31 (31) |

`exact_mappings` name the same food in the same state (where two ETB rows name
the same material, such as "Oats" and "Grain, Oats", both map);
`close_mappings` a near match that should not lend its values (another
variety, a canned or cooked form, a related animal: ETB "Grapes" is close to
USDA's European type grapes); `broad_mappings` an ETB material broader than
the USDA food (ETB "Pike" for northern pike); `narrow_mappings` one narrower
(ETB "Pears, Bartlet" for USDA's generic raw pears).  The unmatched materials
of each table, and why (coffee beans, spent grain, rough rice, generic wheat
and others have no USDA food of the same kind and state), are in a comment
above its list.  A config entry's `etb_mappings` (`[material, ndb, slot]`
rows, with a fourth field, the prefix, for a table other than `etb_bd`) adds
to the lists.

```yaml
      '20004':
        title: Barley, hulled
        is_a: '2000'
        exact_mappings:
          - FOODON:00004263
          - etb_bd:barley
          - etb_bd:grain_barley
```

**`USDA_Multi_Component_Food`** (title "USDA Multi-Component Food") holds
multi-component foods (single taxon 0 in the sheet) that an Engineering
ToolBox table names: the ETB tables' mayonnaise, light mayonnaise, shredded coconut, eel,
dill, sweet and sour pickles, catsup, white bread, buttermilk, frankfurter,
salted dry-roasted peanuts and soy sauce.  Every single taxon 0 food that an ETB
list names joins the enum.
They are keyed and grouped by food category like `USDA_Single_Taxon_Food`.  Where the
sheet gives no FoodOn term, `_MULTI_COMPONENT_FOODS` gives one, found by
searching FoodOn on OLS (for example mayonnaise (FOODON:03301440, exact), mayonnaise
(reduced calorie, reduced fat) (FOODON:03311842, close for "light") and, for
the sweetened shredded coconut, the broader coconut (sweetened, dried) and
coconut (shredded)).  A config entry's `multi_component_foods` adds foods.

```yaml
      '4025':
        title: Salad dressing, mayonnaise, regular
        is_a: '0400'
        exact_mappings:
          - FOODON:03301440
          - etb_bd:mayonnaise
        annotations:
          single_taxon: 0
```

The same foods keyed by FoodOn term, `FOODON_FDC_Map`, are built by the
[FoodOn reference ingredients source](#foodon-reference-ingredients-foodon_reference_ingredient-foodon_ref)
(`FOODON_Reference_Ingredient`), which reads this source's foods.

**`Reference_Variable`** (title "Reference Variable") lists the physical
variables that the reference data tables give values in, each with its unit as
a UCUM code and, where OLS gave one, an ontology term in `meaning`.  Variables
of one kind sit under a group value (`is_a`).

| Group | Variable | Unit | Ontology id | Filled from |
|---|---|---|---|---|
| specific heat capacity (OM:SpecificHeatCapacity) | at ambient room temperature | `kJ/(kg.K)` | | ETB value above freezing |
| | just below freezing | `kJ/(kg.K)` | | ETB value below freezing |
| | at boiling point | `kJ/(kg.K)` | | no source yet |
| | bulk density | `kg/m3` | NCIT:C134260 (Powder Bulk Density) | ETB bulk density |
| | household measure density | `g/mL` | | FDC portion tables (`USDA_FF_Portions`, `USDA_SR_Portions`) and their per-food medians (`USDA_FF_Household_Density`, `USDA_SR_Household_Density`) |
| | pH | `[pH]` | NCIT:C45997 | ETB pH |
| water content (AGROVOC:c_4886) | before drying | `%` | exact mapping `usda_fdc_nutrient:1051` (water, g per 100 g) | ETB water content; a [FoodOn reference table](foodon_tables.md) also draws on FDC water |
| | after drying | `%` | | ETB water content |
| | true nutrient retention factor | `%` | FOODON:00003843 | USDA Nutrient Retention Factor table (`USDA_NRF`) |

The group uses `OM:SpecificHeatCapacity` from the
[Ontology of Units of Measure](http://www.ontology-of-units-of-measure.org/resource/om-2/SpecificHeatCapacity)
(OM 2); note the URL does not resolve over HTTPS.  `-c` adds the `AGROVOC`,
`NCIT` and `OM` prefixes.

```yaml
      specific_heat_capacity_ambient:
        title: specific heat capacity at ambient room temperature
        is_a: specific_heat_capacity
        description: Specific heat capacity of the food at room temperature. Filled
          from the ETB table's value above freezing, which names no temperature.
        unit:
          ucum_code: kJ/(kg.K)
```

**Data tables.**  `-c` also writes these TSVs into `sources/USDA_FDC_Reference_Terms.zip`
when their inputs are at hand; the config's `data_tables:` list picks some
(default: all eleven).

| Table | Rows | Columns | Read from |
|---|---|---|---|
| `USDA_FF_Analytic_Nutrients.tsv` | Foundation Foods foods, one per NDB number | one per nutrient, its mean amount per 100 g where that value is analytic | this zip (or a Foundation Foods CSV zip in `nutrient_value_zips`) |
| `USDA_FF_Derived_Nutrients.tsv` | the same | the same, the values that are not analytic | the same |
| `USDA_FF_Derivation.tsv` | the same | the same, the `USDA_FDC_Derivation` code of each value | the same, with the codes from the SR Legacy zip |
| `USDA_SR_Analytic_Nutrients.tsv` | SR Legacy foods that `USDA_Single_Taxon_Food` gives a FoodOn term | one per nutrient, its amount per 100 g where that value is analytic | the SR Legacy CSV download, listed in `nutrient_value_zips` |
| `USDA_SR_Derived_Nutrients.tsv` | the same | the same, the values that are not analytic | the same |
| `USDA_SR_Derivation.tsv` | the same | the same, the `USDA_FDC_Derivation` code of each value | the same |
| `USDA_NRF.tsv` (USDA Nutrient Retention Factors) | retention codes (a food and cooking method), with the FDC food category | one per nutrient, true retention % | `retn06.txt` in this zip, or `retention_factors_file` |
| `USDA_FF_Portions.tsv` | Foundation Foods household measures (portions), one per row | amount, measure unit and modifier, gram weight; for a volume measure its UCUM code, volume (mL) and household density (g/mL) | this zip's `food_portion.csv` |
| `USDA_SR_Portions.tsv` | SR Legacy portions of the foods that `USDA_Single_Taxon_Food` gives a FoodOn term | the same | the SR Legacy CSV download, in `nutrient_value_zips` |
| `USDA_FF_Household_Density.tsv` | Foundation Foods foods with a household density, one per food | the median household density (g/mL) of its cup measures, else of its other volume measures, with min, max, count, basis and the modifiers measured | `USDA_FF_Portions` |
| `USDA_SR_Household_Density.tsv` | the same for SR Legacy | the same | `USDA_SR_Portions` |

All eleven sit in `sources/USDA_FDC_Reference_Terms.zip`, beside the FDC
files and `food_category.csv` they are built from.  The food category column
holds the FDC food category code (`0100`), the key of its `USDA_Food_Category`
value.  The nutrient and derivation tables have four header rows: the
column's group (`food`, or the nutrient's group in `USDA_FDC_Nutrient`), its
title (`rdfs:label` over the description), its ontology id (the nutrient's
ChEBI `meaning` where it has one, else its `usda_fdc_nutrient` CURIE), and
its UCUM unit (`mg/(100.g)`; empty in a derivation table).  `USDA_NRF` has
no group row, so three: a title with `%` and the FDC nutrient id
(`Calcium, Ca %, ID:1087`), the ontology id and the unit (`%`).  Nutrient
columns follow `USDA_FDC_Nutrient` order, and food rows are sorted by food
category then description.  A Foundation Foods value is the mean FDC gives for the food,
over the samples `input_food.csv` lists for it.

The three tables of a database have the same rows and columns, and each value
is in exactly one of the two nutrient tables.  Its `derivation_id` in
`food_nutrient.csv` gives its `USDA_FDC_Derivation` code, which the
derivation table shows, and that code's source decides the table: sources
`1` (Analytical or derived from analytical), `6` (aggregated from analytical
sources), `12` (manufacturer's analytical) and `13` (analytical data from the
literature) make it analytic (`analytic_sources:` changes the list); any
other source (`4` Calculated or imputed, `7` Assumed zero, label claims and
the rest), or no derivation at all, makes it derived.  In the 2026-10-29
Foundation Foods release, `A` (Analytical) and `AS` (Summed, such as total
sugars) give 20,222 analytic values; `NC` (Calculated, such as protein,
energy and carbohydrate by difference) gives 1,661 derived ones, and 409
more have no derivation.  Over a quarter of SR Legacy's values have no
derivation.  SR Legacy is large, so its tables keep only the foods of
`USDA_Single_Taxon_Food` that carry a FoodOn term (4042 foods, 149
nutrients); `sr_legacy_foods: all` keeps all 7793.  `USDA_NRF` reads the USDA Table of Nutrient Retention
Factors, Release 6 (`retn06.txt`: 270 retention codes, 26 nutrients, which
`-f` downloads into the zip), links each SR nutrient number to its FDC
nutrient through `nutrient.csv`'s `nutrient_nbr`, and turns its two-digit
food group into the FDC food category code (`01` is `0100`).  The Engineering ToolBox tables are data tables of the
Engineers_Toolbox source, in `sources/ETB.zip`.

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

The household density tables, `USDA_FF_Household_Density.tsv` and
`USDA_SR_Household_Density.tsv`, give one value per food for the FoodOn reference tables: the
median of the household densities of the food's cup measures, or, where it has
none, of its other volume measures (tablespoon, teaspoon, fl oz, cubic inch).
Each row also gives the min and max of those densities, how many measures they
are, the basis (`cup`, or the other measure names) and the modifiers they were
measured as (`cup, chopped; cup, sliced`), since a median over a chopped and a
whole measure, or a whipped and a fluid one, mixes states of the food.  Three
header rows (title, ontology id, unit `g/mL`).  2026-10-29 / SR Legacy:
40 Foundation Foods foods; 1646 of the 3889 FoodOn-mapped SR Legacy foods with
portions (3214 with `sr_legacy_foods: all`), 1483 of them from cups.  Meat,
poultry and fish portions are pieces (steak, chop, breast), so those
categories have few densities.

```yaml
  USDA_FDC_Reference_Terms:
    data_tables: [USDA_SR_Analytic_Nutrients, USDA_SR_Derived_Nutrients,
                  USDA_SR_Derivation, USDA_NRF]
    nutrient_value_zips:
      - sources/FoodData_Central_sr_legacy_food_csv_2018-04.zip
    retention_factors_file: downloads/retn06.txt   # if -f cannot download it
```

`USDA_FF_Analytic_Nutrients.tsv`, `USDA_FF_Derived_Nutrients.tsv` and
`USDA_FF_Derivation.tsv` (two columns shown; the lipid value is analytic and
the protein value calculated):

```
food	food	food	food	nutrient: lipid	nutrient: protein
NDB_number	fdc_id	description	food category	Total lipid (fat)	Protein
		rdfs:label		usda_fdc_nutrient:1004	usda_fdc_nutrient:1003
				g/(100.g)	g/(100.g)
1088	2259792	Buttermilk, low fat	0100	1.081	
```

```
food	food	food	food	nutrient: lipid	nutrient: protein
...
1088	2259792	Buttermilk, low fat	0100		3.464978
```

```
food	food	food	food	derivation: lipid	derivation: protein
...
1088	2259792	Buttermilk, low fat	0100	A	NC
```
---

## Enumeration and mapping reference

This section documents the contents of `sources/USDA_FDC_Reference_Terms.yaml` as
written by `sources/source_usda_fdc.py` (`-c`), and lists cross-mappings for review.
Figures and tables below are from the USDA FoodData Central (FDC) Foundation Foods
CSV release of 2026-10-29 and the Compositional Dietary Nutrition Ontology (CDNO)
release of 2026-11-17.  Regenerating with newer releases can change them.

### Contents of the YAML file

| Enumeration | Values | Keyed by | Built from |
|---|---|---|---|
| `USDA_FDC_Nutrient` | 484 (468 nutrients + 3 branches + 13 groups) | FDC nutrient id (`1222`) | `nutrient.csv` |
| `USDA_SR_Nutrient` | 456 | legacy SR nutrient number (`513`) | `nutrient.csv` (`nutrient_nbr`) |
| `CDNO_Nutrient` | 265 (254 chemicals + branches and groups) | ontology CURIE (`"CHEBI:16449"`) | `nutrient.csv` + CDNO `cdno.owl` |
| `USDA_Food_Category` | 28 | FDC food category code (`0100`) | `food_category.csv` |
| `USDA_FDC_Derivation` | 74 (64 derivations + 10 sources) | FDC derivation code (`NC`) | `food_nutrient_derivation.csv`, `food_nutrient_source.csv` (SR Legacy zip) |
| `USDA_Single_Taxon_Food` | 4330 (4307 foods + 23 food categories) | NDB number (`usda_ndb:1138`) | FoodOn / USDA mapping sheet, Complete Mappings tab |
| `USDA_Multi_Component_Food` | 21 (13 foods + 8 food categories) | NDB number (`usda_ndb:4025`) | the same sheet (single taxon 0) and the Engineering ToolBox tables |
| `Reference_Variable` | 10 (8 variables + 2 groups) | variable name (`ph`) | built by hand |

### `USDA_Single_Taxon_Food` by food category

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

`single_taxon` annotation levels, with food counts:

| `single_taxon` | Title | Foods |
|---|---|---|
| 1 | Single taxon / varietal / cultivar, raw | 1438 |
| 2 | Single taxon & dried / frozen / blanched + frozen | 117 |
| 3 | Single taxon & slight processing | 52 |
| 4 | Essentially single taxon & some processing | 2038 |
| 5 | Essentially single taxon & more processing | 557 |
| 6 | Fermented | 32 |
| 7 | Organism extract | 73 |

### Engineering ToolBox mapping tables

Foods in `USDA_Single_Taxon_Food` and `USDA_Multi_Component_Food` carry ETB table
entries as CURIEs.  Full mapping tables follow.

#### `ETB_BD`: bulk density

| ETB material | USDA food | Mapping |
|---|---|---|
| `etb_bd:butter` | 1001 Butter, salted | exact |
| `etb_bd:milk_whole_dried` | 1212 Milk, dry, whole, without added vitamin D | exact |
| `etb_bd:salt_sodium_chloride` | 2047 Salt, table | exact |
| `etb_bd:beets_whole` | 11080 Beets, raw | exact |
| `etb_bd:cashew_nuts` | 12087 Nuts, cashew nuts, raw | exact |
| `etb_bd:grain_flax` | 12220 Seeds, flaxseed | exact |
| `etb_bd:peanuts_shelled` | 16087 Peanuts, raw | exact |
| `etb_bd:peas_dried` | 16085 Peas, green, split, mature seeds, raw | exact |
| `etb_bd:soybeans_whole` | 16108 Soybeans, mature seeds, raw | exact |
| `etb_bd:honey` | 19296 Honey | exact |
| `etb_bd:sugar_granulated` | 19335 Sugars, granulated | exact |
| `etb_bd:barley` | 20004 Barley, hulled | exact |
| `etb_bd:grain_barley` | 20004 Barley, hulled | exact |
| `etb_bd:corn_shelled` | 20014 Corn grain, yellow | exact |
| `etb_bd:grain_corn_shelled` | 20014 Corn grain, yellow | exact |
| `etb_bd:corn_starch_loosely_packed` | 20027 Cornstarch | exact |
| `etb_bd:corn_starch_tightly_packed` | 20027 Cornstarch | exact |
| `etb_bd:grain_millet` | 20031 Millet, raw | exact |
| `etb_bd:oats` | 20038 Oats (Includes foods for USDA's Food Distribution Program) | exact |
| `etb_bd:grain_oats` | 20038 Oats (Includes foods for USDA's Food Distribution Program) | exact |
| `etb_bd:rye` | 20062 Rye grain | exact |
| `etb_bd:grain_rye` | 20062 Rye grain | exact |
| `etb_bd:flour_wheat` | 20081 Wheat flour, white, all-purpose, enriched, bleached | exact |
| `etb_bd:mayonnaise` | 4025 Salad dressing, mayonnaise, regular | exact |
| `etb_bd:mayonnaise_light` | 4641 Salad dressing, mayonnaise, light | exact |
| `etb_bd:coconut_shredded` | 12179 Nuts, coconut meat, dried (desiccated), sweetened, shredded | broad |

#### `ETB_SHC_Isobaric_Food`: specific heat

| ETB material | USDA food | Mapping |
|---|---|---|
| `etb_shc_isobaric_food:butter` | 1001 Butter, salted | exact |
| `etb_shc_isobaric_food:milk_dry_no_fat` | 1091 Milk, dry, nonfat, regular, without added vitamin A and vitamin D | exact |
| `etb_shc_isobaric_food:eggs` | 1123 Egg, whole, raw, fresh | exact |
| `etb_shc_isobaric_food:milk_skim` | 1151 Milk, nonfat, fluid, without added vitamin A and vitamin D (fat free or skim) | exact |
| `etb_shc_isobaric_food:skim_milk` | 1151 Milk, nonfat, fluid, without added vitamin A and vitamin D (fat free or skim) | exact |
| `etb_shc_isobaric_food:milk_cow_whole_pasteurized` | 1211 Milk, whole, 3.25% milkfat, without added vitamin A and vitamin D | exact |
| `etb_shc_isobaric_food:horseradish_prepared` | 2055 Horseradish, prepared | exact |
| `etb_shc_isobaric_food:lard` | 4002 Lard | exact |
| `etb_shc_isobaric_food:chicken_broilers` | 5006 Chicken, broilers or fryers, meat and skin, raw | exact |
| `etb_shc_isobaric_food:chicken_fryers` | 5006 Chicken, broilers or fryers, meat and skin, raw | exact |
| `etb_shc_isobaric_food:chicken_hens` | 5123 Chicken, stewing, meat and skin, raw | close |
| `etb_shc_isobaric_food:chicken_capons` | 5135 Chicken, capons, meat and skin, raw | exact |
| `etb_shc_isobaric_food:goose` | 5146 Goose, domesticated, meat and skin, raw | exact |
| `etb_shc_isobaric_food:guinea_hen` | 5151 Guinea hen, meat and skin, raw | exact |
| `etb_shc_isobaric_food:pheasant` | 5153 Pheasant, raw, meat and skin | exact |
| `etb_shc_isobaric_food:chicken_squab` | 5160 Squab, (pigeon), meat and skin, raw | close |
| `etb_shc_isobaric_food:turkey` | 5165 Turkey, whole, meat and skin, raw | exact |
| `etb_shc_isobaric_food:apples` | 9003 Apples, raw, with skin (Includes foods for USDA's Food Distribution Program) | exact |
| `etb_shc_isobaric_food:apricots_fresh` | 9021 Apricots, raw | exact |
| `etb_shc_isobaric_food:avocados` | 9037 Avocados, raw, all commercial varieties | exact |
| `etb_shc_isobaric_food:bananas` | 9040 Bananas, raw | exact |
| `etb_shc_isobaric_food:blackberry` | 9042 Blackberries, raw | exact |
| `etb_shc_isobaric_food:blueberries` | 9050 Blueberries, raw | exact |
| `etb_shc_isobaric_food:cherries_sour` | 9063 Cherries, sour, red, raw | exact |
| `etb_shc_isobaric_food:cherries_sweet` | 9070 Cherries, sweet, raw | exact |
| `etb_shc_isobaric_food:crab_apples` | 9077 Crabapples, raw | exact |
| `etb_shc_isobaric_food:cranberries` | 9078 Cranberries, raw | exact |
| `etb_shc_isobaric_food:figs_fresh` | 9089 Figs, raw | exact |
| `etb_shc_isobaric_food:figs_dried` | 9094 Figs, dried, uncooked | exact |
| `etb_shc_isobaric_food:gooseberry` | 9107 Gooseberries, raw | exact |
| `etb_shc_isobaric_food:grapefruit` | 9111 Grapefruit, raw, pink and red and white, all areas | exact |
| `etb_shc_isobaric_food:grapes` | 9132 Grapes, red or green (European type, such as Thompson seedless), raw | close |
| `etb_shc_isobaric_food:guavas` | 9139 Guavas, common, raw | exact |
| `etb_shc_isobaric_food:kumquats` | 9149 Kumquats, raw | exact |
| `etb_shc_isobaric_food:lemons` | 9150 Lemons, raw, without peel | close |
| `etb_shc_isobaric_food:lemon_juice` | 9152 Lemon juice, raw | exact |
| `etb_shc_isobaric_food:limes` | 9159 Limes, raw | exact |
| `etb_shc_isobaric_food:lime_juice` | 9160 Lime juice, raw | exact |
| `etb_shc_isobaric_food:litchi_fruits_dried` | 9165 Litchis, dried | exact |
| `etb_shc_isobaric_food:loganberries` | 9167 Loganberries, frozen | close |
| `etb_shc_isobaric_food:muskmelons` | 9181 Melons, cantaloupe, raw | exact |
| `etb_shc_isobaric_food:nectarines` | 9191 Nectarines, raw | exact |
| `etb_shc_isobaric_food:olives_green` | 9195 Olives, pickled, canned or bottled, green | exact |
| `etb_shc_isobaric_food:oranges_fresh` | 9200 Oranges, raw, all commercial varieties | exact |
| `etb_shc_isobaric_food:orange_juice` | 9206 Orange juice, raw (Includes foods for USDA's Food Distribution Program) | exact |
| `etb_shc_isobaric_food:granadilla` | 9231 Passion-fruit, (granadilla), purple, raw | close |
| `etb_shc_isobaric_food:peaches_georgina` | 9236 Peaches, yellow, raw | exact |
| `etb_shc_isobaric_food:peaches_north_carolina` | 9236 Peaches, yellow, raw | exact |
| `etb_shc_isobaric_food:peaches_maryland` | 9236 Peaches, yellow, raw | exact |
| `etb_shc_isobaric_food:peaches_new_jersey` | 9236 Peaches, yellow, raw | exact |
| `etb_shc_isobaric_food:pears_bartlet` | 9252 Pears, raw | narrow |
| `etb_shc_isobaric_food:pears_dried` | 9259 Pears, dried, sulfured, uncooked | exact |
| `etb_shc_isobaric_food:pineapple_fresh` | 9266 Pineapple, raw, all varieties | exact |
| `etb_shc_isobaric_food:pineapple_juice` | 9273 Pineapple juice, canned or bottled, unsweetened, without added ascorbic acid | close |
| `etb_shc_isobaric_food:plums` | 9279 Plums, raw | exact |
| `etb_shc_isobaric_food:pomegranate` | 9286 Pomegranates, raw | exact |
| `etb_shc_isobaric_food:prickly_pears` | 9287 Prickly pears, raw | exact |
| `etb_shc_isobaric_food:prunes` | 9291 Plums, dried (prunes), uncooked | exact |
| `etb_shc_isobaric_food:quinces` | 9296 Quinces, raw | exact |
| `etb_shc_isobaric_food:raisins` | 9298 Raisins, dark, seedless (Includes foods for USDA's Food Distribution Program) | close |
| `etb_shc_isobaric_food:raspberries_red` | 9302 Raspberries, raw | exact |
| `etb_shc_isobaric_food:rhubarb` | 9307 Rhubarb, raw | exact |
| `etb_shc_isobaric_food:rose_apple` | 9312 Rose-apples, raw | exact |
| `etb_shc_isobaric_food:sapodilla` | 9313 Sapodilla, raw | exact |
| `etb_shc_isobaric_food:sapote` | 9314 Sapote, mamey, raw | close |
| `etb_shc_isobaric_food:strawberries` | 9316 Strawberries, raw | exact |
| `etb_shc_isobaric_food:sugar_apple_fresh` | 9321 Sugar-apples, (sweetsop), raw | exact |
| `etb_shc_isobaric_food:watermelon` | 9326 Watermelon, raw | exact |
| `etb_shc_isobaric_food:pears_beurre_bosc` | 9414 Pears, raw, bosc (Includes foods for USDA's Food Distribution Program) | exact |
| `etb_shc_isobaric_food:pork_ham` | 10008 Pork, fresh, leg (ham), whole, separable lean and fat, raw | exact |
| `etb_shc_isobaric_food:pork_loin` | 10020 Pork, fresh, loin, whole, separable lean and fat, raw | exact |
| `etb_shc_isobaric_food:pork_shoulder` | 10070 Pork, fresh, shoulder, whole, separable lean and fat, raw | exact |
| `etb_shc_isobaric_food:pork_spareribs` | 10088 Pork, fresh, spareribs, separable lean and fat, raw | exact |
| `etb_shc_isobaric_food:tongue_pork` | 10121 Pork, fresh, variety meats and by-products, tongue, raw | exact |
| `etb_shc_isobaric_food:bacon` | 10123 Pork, cured, bacon, unprepared | exact |
| `etb_shc_isobaric_food:pork_bacon` | 10123 Pork, cured, bacon, unprepared | exact |
| `etb_shc_isobaric_food:pork_salted` | 10165 Pork, cured, salt pork, raw | exact |
| `etb_shc_isobaric_food:artichokes` | 11007 Artichokes, (globe or french), raw | exact |
| `etb_shc_isobaric_food:asparagus` | 11011 Asparagus, raw | exact |
| `etb_shc_isobaric_food:lima_beans` | 11031 Lima beans, immature seeds, raw | exact |
| `etb_shc_isobaric_food:string_beans` | 11052 Beans, snap, green, raw | exact |
| `etb_shc_isobaric_food:beets` | 11080 Beets, raw | exact |
| `etb_shc_isobaric_food:broccoli` | 11090 Broccoli, raw | exact |
| `etb_shc_isobaric_food:brussels_sprouts` | 11098 Brussels sprouts, raw | exact |
| `etb_shc_isobaric_food:cabbage` | 11109 Cabbage, raw | exact |
| `etb_shc_isobaric_food:carrots` | 11124 Carrots, raw | exact |
| `etb_shc_isobaric_food:cauliflower` | 11135 Cauliflower, raw | exact |
| `etb_shc_isobaric_food:celery` | 11143 Celery, raw | exact |
| `etb_shc_isobaric_food:chard` | 11147 Chard, swiss, raw | exact |
| `etb_shc_isobaric_food:cow_peas_fresh` | 11191 Cowpeas (blackeyes), immature seeds, raw | exact |
| `etb_shc_isobaric_food:asparagus_beans` | 11199 Yardlong bean, raw | exact |
| `etb_shc_isobaric_food:cucumber` | 11205 Cucumber, with peel, raw | exact |
| `etb_shc_isobaric_food:dandelion_greens` | 11207 Dandelion greens, raw | exact |
| `etb_shc_isobaric_food:eggplant` | 11209 Eggplant, raw | exact |
| `etb_shc_isobaric_food:endive` | 11213 Endive, raw | exact |
| `etb_shc_isobaric_food:garlic` | 11215 Garlic, raw | exact |
| `etb_shc_isobaric_food:kale` | 11233 Kale, raw | exact |
| `etb_shc_isobaric_food:kohlrabi` | 11241 Kohlrabi, raw | exact |
| `etb_shc_isobaric_food:leeks` | 11246 Leeks, (bulb and lower leaf-portion), raw | exact |
| `etb_shc_isobaric_food:mushrooms_fresh` | 11260 Mushrooms, white, raw | close |
| `etb_shc_isobaric_food:onions` | 11282 Onions, raw | exact |
| `etb_shc_isobaric_food:onion_welsh` | 11293 Onions, welsh, raw | exact |
| `etb_shc_isobaric_food:peas_young` | 11304 Peas, green, raw | narrow |
| `etb_shc_isobaric_food:peas_medium` | 11304 Peas, green, raw | narrow |
| `etb_shc_isobaric_food:peas_old` | 11304 Peas, green, raw | narrow |
| `etb_shc_isobaric_food:potato` | 11352 Potatoes, flesh and skin, raw | exact |
| `etb_shc_isobaric_food:pumpkin` | 11422 Pumpkin, raw | exact |
| `etb_shc_isobaric_food:radishes` | 11429 Radishes, raw | exact |
| `etb_shc_isobaric_food:rutabagas` | 11435 Rutabagas, raw | exact |
| `etb_shc_isobaric_food:sauerkraut` | 11439 Sauerkraut, canned, solids and liquids | exact |
| `etb_shc_isobaric_food:sweet_potatoes` | 11507 Sweet potato, raw, unprepared (Includes foods for USDA's Food Distribution Program) | exact |
| `etb_shc_isobaric_food:tomatoes_green` | 11527 Tomatoes, green, raw | exact |
| `etb_shc_isobaric_food:tomatoes_red` | 11529 Tomatoes, red, ripe, raw, year round average | exact |
| `etb_shc_isobaric_food:turnips` | 11564 Turnips, raw | exact |
| `etb_shc_isobaric_food:watercress` | 11591 Watercress, raw | exact |
| `etb_shc_isobaric_food:yams` | 11601 Yam, raw | exact |
| `etb_shc_isobaric_food:peppers_ripe` | 11821 Peppers, sweet, red, raw | close |
| `etb_shc_isobaric_food:tomato_juice` | 11886 Tomato juice, canned, without salt added | close |
| `etb_shc_isobaric_food:nuts_almonds` | 12061 Nuts, almonds | exact |
| `etb_shc_isobaric_food:nuts_pecans` | 12142 Nuts, pecans | exact |
| `etb_shc_isobaric_food:nuts_walnuts` | 12155 Nuts, walnuts, english | exact |
| `etb_shc_isobaric_food:nuts_peanuts_raw` | 16087 Peanuts, raw | exact |
| `etb_shc_isobaric_food:liver_raw_beef` | 13325 Beef, variety meats and by-products, liver, raw | exact |
| `etb_shc_isobaric_food:tongue_beef` | 13339 Beef, variety meats and by-products, tongue, raw | exact |
| `etb_shc_isobaric_food:tripe_beef` | 13341 Beef, variety meats and by-products, tripe, raw | exact |
| `etb_shc_isobaric_food:beef_corned` | 13346 Beef, cured, corned beef, brisket, raw | exact |
| `etb_shc_isobaric_food:bass` | 15003 Fish, bass, fresh water, mixed species, raw | broad |
| `etb_shc_isobaric_food:butter_fish` | 15007 Fish, butterfish, raw | exact |
| `etb_shc_isobaric_food:carp` | 15008 Fish, carp, raw | exact |
| `etb_shc_isobaric_food:codfish` | 15015 Fish, cod, Atlantic, raw | exact |
| `etb_shc_isobaric_food:flounders` | 15028 Fish, flatfish (flounder and sole species), raw | exact |
| `etb_shc_isobaric_food:haddock` | 15033 Fish, haddock, raw | exact |
| `etb_shc_isobaric_food:halibut` | 15036 Fish, halibut, Atlantic and Pacific, raw | exact |
| `etb_shc_isobaric_food:herring_smoked` | 15042 Fish, herring, Atlantic, kippered | close |
| `etb_shc_isobaric_food:spanish_mackerel` | 15051 Fish, mackerel, spanish, raw | exact |
| `etb_shc_isobaric_food:pike` | 15062 Fish, pike, northern, raw | broad |
| `etb_shc_isobaric_food:pompano` | 15068 Fish, pompano, florida, raw | exact |
| `etb_shc_isobaric_food:shad` | 15094 Fish, shad, american, raw | exact |
| `etb_shc_isobaric_food:sturgeon_raw` | 15104 Fish, sturgeon, mixed species, raw | exact |
| `etb_shc_isobaric_food:sturgeon_smoked` | 15106 Fish, sturgeon, mixed species, smoked | exact |
| `etb_shc_isobaric_food:swordfish` | 15110 Fish, swordfish, raw | exact |
| `etb_shc_isobaric_food:lobsters` | 15147 Crustaceans, lobster, northern, raw | exact |
| `etb_shc_isobaric_food:clams_meat_only` | 15157 Mollusks, clam, mixed species, raw | exact |
| `etb_shc_isobaric_food:oysters` | 15167 Mollusks, oyster, eastern, wild, raw | close |
| `etb_shc_isobaric_food:shrimp` | 15270 Crustaceans, shrimp, raw | exact |
| `etb_shc_isobaric_food:frogs_legs` | 80200 Frog legs, raw | exact |
| `etb_shc_isobaric_food:turtle` | 93600 Turtle, green, raw | broad |
| `etb_shc_isobaric_food:kidney_beans_dried` | 16027 Beans, kidney, all types, mature seeds, raw | exact |
| `etb_shc_isobaric_food:cow_peas_dry` | 16062 Cowpeas, common (blackeyes, crowder, southern), mature seeds, raw | exact |
| `etb_shc_isobaric_food:peas_split` | 16085 Peas, green, split, mature seeds, raw | exact |
| `etb_shc_isobaric_food:lamb_leg` | 17011 Lamb, leg, whole (shank and sirloin), separable lean and fat, trimmed to 1/4" fat, choice, raw | exact |
| `etb_shc_isobaric_food:lamb_rib_cut` | 17029 Lamb, rib, separable lean and fat, trimmed to 1/4" fat, choice, raw | exact |
| `etb_shc_isobaric_food:lamb_shoulder` | 17035 Lamb, shoulder, whole (arm and blade), separable lean and fat, trimmed to 1/4" fat, choice, raw | exact |
| `etb_shc_isobaric_food:veal_loin` | 17104 Veal, loin, separable lean and fat, raw | exact |
| `etb_shc_isobaric_food:veal_rib` | 17110 Veal, rib, separable lean and fat, raw | exact |
| `etb_shc_isobaric_food:venison` | 17164 Game meat, deer, raw | exact |
| `etb_shc_isobaric_food:rabbit` | 17177 Game meat, rabbit, domesticated, composite of cuts, raw | close |
| `etb_shc_isobaric_food:tongue_lamb` | 17220 Lamb, variety meats and by-products, tongue, raw | exact |
| `etb_shc_isobaric_food:tongue_sheep` | 17220 Lamb, variety meats and by-products, tongue, raw | close |
| `etb_shc_isobaric_food:tongue_calf` | 17222 Veal, variety meats and by-products, tongue, raw | exact |
| `etb_shc_isobaric_food:veal_shank` | 17435 Veal, shank, separable lean and fat, raw | exact |
| `etb_shc_isobaric_food:sausage_frankfurter` | 7950 Frankfurter, meat | exact |
| `etb_shc_isobaric_food:pickles_sweet` | 11940 Pickles, cucumber, sweet (includes bread and butter pickles) | exact |
| `etb_shc_isobaric_food:eels` | 15025 Fish, eel, mixed species, raw | exact |
| `etb_shc_isobaric_food:nuts_peanuts_roasted_salted` | 16090 Peanuts, all types, dry-roasted, with salt | close |

#### `ETB_PH`: pH

| ETB material | USDA food | Mapping |
|---|---|---|
| `etb_ph:butter` | 1001 Butter, salted | exact |
| `etb_ph:eggs_fresh` | 1123 Egg, whole, raw, fresh | exact |
| `etb_ph:milk_cows` | 1211 Milk, whole, 3.25% milkfat, without added vitamin A and vitamin D | close |
| `etb_ph:mustard` | 2046 Mustard, prepared, yellow | close |
| `etb_ph:vinegar_cider` | 2048 Vinegar, cider | exact |
| `etb_ph:capers` | 2054 Capers, canned | exact |
| `etb_ph:horseradish` | 2055 Horseradish, prepared | close |
| `etb_ph:apples` | 9003 Apples, raw, with skin (Includes foods for USDA's Food Distribution Program) | exact |
| `etb_ph:apricots` | 9021 Apricots, raw | exact |
| `etb_ph:apricots_nectar` | 9036 Apricot nectar, canned, with added ascorbic acid | close |
| `etb_ph:avocados` | 9037 Avocados, raw, all commercial varieties | exact |
| `etb_ph:bananas` | 9040 Bananas, raw | exact |
| `etb_ph:blackberries` | 9042 Blackberries, raw | exact |
| `etb_ph:blueberries` | 9050 Blueberries, raw | exact |
| `etb_ph:gooseberries` | 9107 Gooseberries, raw | exact |
| `etb_ph:grapefruit` | 9111 Grapefruit, raw, pink and red and white, all areas | exact |
| `etb_ph:grapes` | 9132 Grapes, red or green (European type, such as Thompson seedless), raw | close |
| `etb_ph:lemons` | 9150 Lemons, raw, without peel | close |
| `etb_ph:lemon_juice` | 9152 Lemon juice, raw | exact |
| `etb_ph:limes` | 9159 Limes, raw | exact |
| `etb_ph:lime_juice` | 9160 Lime juice, raw | exact |
| `etb_ph:mango` | 9176 Mangos, raw | exact |
| `etb_ph:nectarines` | 9191 Nectarines, raw | exact |
| `etb_ph:olives_black` | 9193 Olives, ripe, canned (small-extra large) | close |
| `etb_ph:olives_green_fermented` | 9195 Olives, pickled, canned or bottled, green | exact |
| `etb_ph:oranges` | 9200 Oranges, raw, all commercial varieties | exact |
| `etb_ph:peaches` | 9236 Peaches, yellow, raw | exact |
| `etb_ph:pears` | 9252 Pears, raw | exact |
| `etb_ph:plums` | 9279 Plums, raw | exact |
| `etb_ph:raspberries` | 9302 Raspberries, raw | exact |
| `etb_ph:rhubarb` | 9307 Rhubarb, raw | exact |
| `etb_ph:strawberries` | 9316 Strawberries, raw | exact |
| `etb_ph:watermelon` | 9326 Watermelon, raw | exact |
| `etb_ph:artichokes` | 11007 Artichokes, (globe or french), raw | exact |
| `etb_ph:asparagus` | 11011 Asparagus, raw | exact |
| `etb_ph:beets` | 11080 Beets, raw | exact |
| `etb_ph:beets_canned` | 11082 Beets, canned, regular pack, solids and liquids | close |
| `etb_ph:broccoli_cooked` | 11091 Broccoli, cooked, boiled, drained, without salt | exact |
| `etb_ph:cabbage` | 11109 Cabbage, raw | exact |
| `etb_ph:carrots` | 11124 Carrots, raw | exact |
| `etb_ph:celery` | 11143 Celery, raw | exact |
| `etb_ph:corn` | 11167 Corn, sweet, yellow, raw | close |
| `etb_ph:leeks` | 11246 Leeks, (bulb and lower leaf-portion), raw | exact |
| `etb_ph:peas` | 11304 Peas, green, raw | close |
| `etb_ph:potatoes` | 11352 Potatoes, flesh and skin, raw | exact |
| `etb_ph:pumpkin` | 11422 Pumpkin, raw | exact |
| `etb_ph:sauerkraut` | 11439 Sauerkraut, canned, solids and liquids | exact |
| `etb_ph:spinach` | 11457 Spinach, raw | exact |
| `etb_ph:sweet_potatoes` | 11507 Sweet potato, raw, unprepared (Includes foods for USDA's Food Distribution Program) | exact |
| `etb_ph:tomatoes` | 11529 Tomatoes, red, ripe, raw, year round average | exact |
| `etb_ph:tomatoes_puree` | 11547 Tomato products, canned, puree, without salt added | close |
| `etb_ph:turnips` | 11564 Turnips, raw | exact |
| `etb_ph:yams_cooked` | 11602 Yam, cooked, boiled, drained, or baked, without salt | exact |
| `etb_ph:tomatoes_juice` | 11886 Tomato juice, canned, without salt added | close |
| `etb_ph:pimento` | 11943 Pimento, canned | exact |
| `etb_ph:cactus` | 11963 Nopales, raw | close |
| `etb_ph:coconut` | 12104 Nuts, coconut meat, raw | exact |
| `etb_ph:coconut_milk` | 12117 Nuts, coconut milk, raw (liquid expressed from grated meat and water) | exact |
| `etb_ph:water_drinking` | 14411 Beverages, water, tap, drinking | exact |
| `etb_ph:carp` | 15008 Fish, carp, raw | exact |
| `etb_ph:herring` | 15039 Fish, herring, Atlantic, raw | broad |
| `etb_ph:abalone` | 15155 Mollusks, abalone, mixed species, raw | exact |
| `etb_ph:cuttlefish` | 15163 Mollusks, cuttlefish, mixed species, raw | exact |
| `etb_ph:oysters` | 15167 Mollusks, oyster, eastern, wild, raw | close |
| `etb_ph:calamari_squid` | 15175 Mollusks, squid, mixed species, raw | exact |
| `etb_ph:shrimp` | 15270 Crustaceans, shrimp, raw | exact |
| `etb_ph:peanut_butter` | 16398 Peanut butter, smooth style, without salt | close |
| `etb_ph:molasses` | 19304 Molasses | exact |
| `etb_ph:maple_syrup` | 19353 Syrups, maple | exact |
| `etb_ph:hominy_lye` | 20030 Hominy, canned, white | close |
| `etb_ph:flour_wheat` | 20081 Wheat flour, white, all-purpose, enriched, bleached | exact |
| `etb_ph:buttermilk` | 1230 Milk, buttermilk, fluid, whole | close |
| `etb_ph:ketchup` | 11935 Catsup | exact |
| `etb_ph:pickles_dill` | 11937 Pickles, cucumber, dill or kosher dill | exact |
| `etb_ph:pickles_sour` | 11941 Pickles, cucumber, sour | exact |
| `etb_ph:eel` | 15025 Fish, eel, mixed species, raw | exact |
| `etb_ph:soy_sauce` | 16123 Soy sauce made from soy and wheat (shoyu) | close |
| `etb_ph:bread_white` | 18069 Bread, white, commercially prepared | exact |

#### `ETB_WATER`: water content

| ETB material | USDA food | Mapping |
|---|---|---|
| `etb_water:apple` | 9003 Apples, raw, with skin (Includes foods for USDA's Food Distribution Program) | exact |
| `etb_water:apricot` | 9021 Apricots, raw | exact |
| `etb_water:banana` | 9040 Bananas, raw | exact |
| `etb_water:blueberries` | 9050 Blueberries, raw | exact |
| `etb_water:cranberries` | 9078 Cranberries, raw | exact |
| `etb_water:grapefruit` | 9111 Grapefruit, raw, pink and red and white, all areas | exact |
| `etb_water:grapes` | 9132 Grapes, red or green (European type, such as Thompson seedless), raw | close |
| `etb_water:cantaloupe` | 9181 Melons, cantaloupe, raw | exact |
| `etb_water:orange` | 9200 Oranges, raw, all commercial varieties | exact |
| `etb_water:peach` | 9236 Peaches, yellow, raw | exact |
| `etb_water:pear` | 9252 Pears, raw | exact |
| `etb_water:pineapple` | 9266 Pineapple, raw, all varieties | exact |
| `etb_water:plum` | 9279 Plums, raw | exact |
| `etb_water:raspberries` | 9302 Raspberries, raw | exact |
| `etb_water:strawberries` | 9316 Strawberries, raw | exact |
| `etb_water:watermelon` | 9326 Watermelon, raw | exact |
| `etb_water:broccoli` | 11090 Broccoli, raw | exact |
| `etb_water:cabbage_green` | 11109 Cabbage, raw | exact |
| `etb_water:cabbage_red` | 11112 Cabbage, red, raw | exact |
| `etb_water:carrots` | 11124 Carrots, raw | exact |
| `etb_water:cauliflower` | 11135 Cauliflower, raw | exact |
| `etb_water:celery` | 11143 Celery, raw | exact |
| `etb_water:cucumber` | 11205 Cucumber, with peel, raw | exact |
| `etb_water:eggplant` | 11209 Eggplant, raw | exact |
| `etb_water:lettuce_iceberg` | 11252 Lettuce, iceberg (includes crisphead types), raw | exact |
| `etb_water:peas_green` | 11304 Peas, green, raw | exact |
| `etb_water:peppers_sweet` | 11333 Peppers, sweet, green, raw | broad |
| `etb_water:potato_white` | 11354 Potatoes, white, flesh and skin, raw | exact |
| `etb_water:radish` | 11429 Radishes, raw | exact |
| `etb_water:spinach` | 11457 Spinach, raw | exact |
| `etb_water:zucchini` | 11477 Squash, summer, zucchini, includes skin, raw | exact |
| `etb_water:tomato_green` | 11527 Tomatoes, green, raw | exact |
| `etb_water:tomato_red` | 11529 Tomatoes, red, ripe, raw, year round average | exact |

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

### Prefixes

| Prefix | Expansion |
|---|---|
| `AGROVOC` | `http://aims.fao.org/aos/agrovoc/` |
| `CDNO` | `http://purl.obolibrary.org/obo/CDNO_` |
| `CHEBI` | `http://purl.obolibrary.org/obo/CHEBI_` |
| ETB prefixes (`etb_bd`, `etb_ph`, `etb_shc_isobaric_food`, `etb_water`, ...) | see [ETB source](etb.md#prefixes) |
| `FOODON` | `http://purl.obolibrary.org/obo/FOODON_` |
| `NCIT` | `http://purl.obolibrary.org/obo/NCIT_` |
| `usda_fdc_nutrient` | `https://fdc.nal.usda.gov/download-datasets/` |
| `usda_food_category` | `https://fdc.nal.usda.gov/download-datasets/` |
| `usda_ndb` | `https://fdc.nal.usda.gov/download-datasets/` |
| `usda_sr_nutrient` | `https://fdc.nal.usda.gov/download-datasets/` |
| `ENVO` | `http://purl.obolibrary.org/obo/ENVO_` |

`FOODON`, `usda_ndb`, `usda_food_category` and the four ETB prefixes (`etb_bd`, `etb_shc_isobaric_food`,
`etb_ph`, `etb_water`) are added when `USDA_Single_Taxon_Food` or `USDA_Multi_Component_Food`
is built, and `AGROVOC`, `NCIT` and `FOODON` when `Reference_Variable` is.  USDA publishes no IRIs for FDC nutrient
ids, SR numbers or food category codes, so `usda_fdc_nutrient`, `usda_sr_nutrient` and
`usda_food_category` expand under the FDC download page base URL by default; `prefix_dict`
in the config entry overrides them.

### Mappings

#### FDC nutrient and SR nutrient

456 of the 468 FDC nutrients have an SR number; each such pair maps exactly both ways.
The 12 FDC nutrients below are newer than SR, have no SR number, and so have no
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

#### CDNO nutrient and FDC nutrient

285 of the 468 FDC nutrients map to 254 chemicals; 183 have no CDNO match and are left
out of `CDNO_Nutrient`.  An FDC nutrient is linked by, in order: CDNO's own
`USDA_fdc_id` cross-reference; a built-in crosswalk for individual fatty acids; and a
match of the FDC name to a chemical's label.

| Slot | Mappings | Meaning |
|---|---|---|
| `exact_mappings` | 257 | the FDC nutrient is the chemical |
| `broad_mappings` | 16 | the FDC nutrient is broader than the chemical |
| `narrow_mappings` | 12 | the FDC nutrient is narrower than the chemical |

**Broad mappings** — each FDC fatty acid row names a carbon count and bond
configuration, not one compound, so it is broader than the chemical mapped:

| `CDNO_Nutrient` value | `broad_mappings` | FDC name |
|---|---|---|
| `"CHEBI:131693"` 7,10,13,16-docosatetraenoic acid | `usda_fdc_nutrient:1411` | PUFA 22:4 |
| `"CHEBI:32425"` (11Z)-icos-11-enoic acid | `usda_fdc_nutrient:2012` | MUFA 20:1 c |
| `"CHEBI:44247"` (15Z)-tetracosenoic acid | `usda_fdc_nutrient:1312` | MUFA 24:1 c |
| `"CHEBI:32389"` all-cis-octadeca-6,9,12,15-tetraenoic acid | `usda_fdc_nutrient:1276` | PUFA 18:4 |
| `"CHEBI:36005"` docosahexaenoic acid | `usda_fdc_nutrient:1272` | PUFA 22:6 n-3 (DHA) |
| `"CHEBI:61204"` docosapentaenoic acid | `usda_fdc_nutrient:1280` | PUFA 22:5 n-3 (DPA) |
| `"CHEBI:27997"` elaidic acid | `usda_fdc_nutrient:1304` | TFA 18:1 t |
| `"CHEBI:72850"` icosadienoic acid | `usda_fdc_nutrient:1313` | PUFA 20:2 n-6 c,c |
| `"CHEBI:36006"` icosapentaenoic acid | `usda_fdc_nutrient:1278` | PUFA 20:5 n-3 (EPA) |
| `"CHEBI:25048"` linolenic acid | `usda_fdc_nutrient:1270` | PUFA 18:3 |
| `"CHEBI:27781"` myristoleic acid | `usda_fdc_nutrient:2009` | MUFA 14:1 c |
| `"CHEBI:16196"` oleic acid | `usda_fdc_nutrient:1315` | MUFA 18:1 c |
| `"CHEBI:59265"` palmitelaidic acid | `usda_fdc_nutrient:1303` | TFA 16:1 t |
| `"CHEBI:28716"` palmitoleic acid | `usda_fdc_nutrient:1314` | MUFA 16:1 c |
| `"CHEBI:36023"` vaccenic acid | `usda_fdc_nutrient:1412` | MUFA 18:1-11 t (18:1t n-7) |
| `"CHEBI:36023"` vaccenic acid | `usda_fdc_nutrient:1413` | MUFA 18:1-11 c (18:1c n-7) |

Note: `MUFA 18:1-11 c` (1413) is cis-vaccenic acid, while `CHEBI:36023` vaccenic acid is
the trans isomer; a separate cis-vaccenic term may fit it better.

**Narrow mappings** — FDC rows that report one fraction, form or source of a nutrient:

| `CDNO_Nutrient` value | `narrow_mappings` | FDC name |
|---|---|---|
| `"CHEBI:15354"` choline | `usda_fdc_nutrient:1195` | Choline, from phosphocholine |
| `"CHEBI:15354"` choline | `usda_fdc_nutrient:1196` | Choline, from phosphotidyl choline |
| `"CHEBI:15354"` choline | `usda_fdc_nutrient:1197` | Choline, from glycerophosphocholine |
| `"CHEBI:15354"` choline | `usda_fdc_nutrient:1199` | Choline, from sphingomyelin |
| `"CHEBI:17015"` riboflavin | `usda_fdc_nutrient:1244` | Riboflavin, added |
| `"CHEBI:17015"` riboflavin | `usda_fdc_nutrient:1250` | Riboflavin, intrinsic |
| `"CHEBI:176783"` vitamin C | `usda_fdc_nutrient:1163` | Vitamin C, reduced ascorbic acid |
| `"CHEBI:176783"` vitamin C | `usda_fdc_nutrient:1164` | Vitamin C, dehydro ascorbic acid |
| `"CHEBI:176783"` vitamin C | `usda_fdc_nutrient:1241` | Vitamin C, added |
| `"CHEBI:176783"` vitamin C | `usda_fdc_nutrient:1247` | Vitamin C, intrinsic |
| `"CHEBI:33234"` vitamin E | `usda_fdc_nutrient:1242` | Vitamin E, added |
| `"CHEBI:33234"` vitamin E | `usda_fdc_nutrient:1248` | Vitamin E, intrinsic |

**Chemicals with more than one FDC nutrient in `exact_mappings`**, mostly because CDNO
cross-references several FDC rows that measure the same compound by another method or unit:

| `CDNO_Nutrient` value | FDC nutrients |
|---|---|
| `"CHEBI:16646"` carbohydrate | 1005 Carbohydrate, by difference; 1050 Carbohydrate, by summation; 1072 Carbohydrate, other |
| `"CDNO:0000005"` dietary fibre | 1079 Fiber, total dietary; 2033 Total dietary fiber (AOAC 2011.25) |
| `"CDNO:0000008"` insoluble dietary fibre | 1084 Fiber, insoluble; 2034 Insoluble dietary fiber (IDF) |
| `"CHEBI:50699"` oligosaccharide | 1069 Oligosaccharides; 2064 Oligosaccharides |
| `"CDNO:0000006"` soluble dietary fibre | 1082 Fiber, soluble; 2035 Soluble dietary fiber (SDFP+SDFS); 2036 Soluble dietary fiber (SDFP); 2037 Soluble dietary fiber (SDFS) |
| `"CHEBI:18059"` lipid | 1004 Total lipid (fat); 1085 Total fat (NLEA) |
| `"CHEBI:15354"` choline | 1180 Choline, total; 1194 Choline, free |
| `"CHEBI:12777"` vitamin A | 1104 Vitamin A, IU; 1106 Vitamin A, RAE; 1156 Vitamin A, RE; 2067 Vitamin A |
| `"CHEBI:176842"` vitamin B9 | 1177 Folate, total; 1187 Folate, food |
| `"CHEBI:27300"` vitamin D | 1110 Vitamin D (D2 + D3), International Units; 1114 Vitamin D (D2 + D3) |
| `"CHEBI:33234"` vitamin E | 1124 Vitamin E (label entry primarily); 1158 Vitamin E; 2068 Vitamin E |
| `"CHEBI:23053"` catechin | 1363 Catechins, total; 1364 Catechin |

**Repairs to CDNO cross-references** — two of CDNO's own `USDA_fdc_id` cross-references
are wrong; `_CDNO_XREF_REPAIRS` in `source_usda_fdc.py` blocks them before any matching:

| FDC nutrient | Blocked CDNO xref | Reason | Result |
|---|---|---|---|
| 1048 Ursolic acid | `CDNO:0200438` concentration of tartaric acid | a different compound | label match to `"CHEBI:9908"` ursolic acid |
| 1216 Cystine | `CDNO:0200051` concentration of cysteine | the disulfide dimer of cysteine, not cysteine | no CDNO match |

#### USDA food and FoodOn

FoodOn mapping counts (from the Complete Mappings tab of the FoodOn / USDA mapping sheet):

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

187 foods have no FoodOn mapping.  186 of them carry the sheet's proposed label in
`comments` because their `subject:id` is "New FoodOn ID"; the rest give an ENVO, UBERON
or ChEBI id or none.

---


← [Back to README](../../README.md)
