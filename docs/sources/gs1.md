# GS1 food, beverage and tobacco vocabularies (GS1)

GS1, the barcode standards body, keeps two vocabularies that describe food
products in trade:

- the **Global Product Classification (GPC)**, a hierarchy segment > family >
  class > brick with 8-digit codes.  A product's GPC code is its **brick**
  (10000025 "Milk (Perishable)").  Each brick lists **attribute types**
  (20002673 "Refrigeration State") with their **attribute values** (30002518
  "UNIDENTIFIED").  GS1 publishes GPC twice a year in the
  [GPC browser](https://gpc-browser.gs1.org/) as JSON, XML or XLSX, one file
  per language ([about GPC](https://www.gs1.org/standards/gpc)).  Food and
  beverages are segment 50000000 "Food/Beverage"; tobacco and cannabis are
  segment 12000000 "Tobacco/Cannabis" (GPC once had one "Food/Beverage/Tobacco"
  segment).
- the **GS1 Web Vocabulary** ([ref.gs1.org/voc](https://ref.gs1.org/voc/)), an
  extension of schema.org: classes (`gs1:FoodBeverageTobaccoProduct`,
  `gs1:Beverage`, `gs1:Seafood`, ...), properties (`gs1:proteinPerNutrientBasis`,
  `gs1:dailyValueIntakePercent`, `gs1:sharpnessOfCheese`, ...) and code lists
  (`gs1:AllergenTypeCode`, `gs1:PreservationTechniqueCode`, ...).  GS1 keeps
  every release in its GitHub repository
  [gs1/WebVoc](https://github.com/gs1/WebVoc) (`v1.16/gs1Voc.jsonld`).

```bash
python term_harvester.py -a GS1                    # the Web Vocabulary (GitHub v1.16), and GPC if GS1's API answers
python term_harvester.py -a "GPC as of November 2026 v20261130 GB.json"   # a GPC JSON (or its zip) saved from the GPC browser
python term_harvester.py -a gs1Voc.jsonld          # or a saved Web Vocabulary
python term_harvester.py -b
```

There is one source, key `GS1`, content type `GS1`.  Its files are kept in
`sources/GS1.zip`: `gs1Voc.jsonld` and one file per GPC publication, named
by its date (`gpc_2026-11-30.json`, `gpc_2024-06-03.json`).  A GPC file
given to `-a` (or fetched by `-f`) is added beside the earlier ones, or
replaces the one of the same date, and the entry's `gpc_url` remembers where
the last one came from.  GS1_FBT is built from the newest publication; codes
that only older ones have are kept as obsolete (see below).  To forget an
older publication, delete its file from the zip.  `-f GS1` downloads the Web
Vocabulary again from the entry's URL and the GPC from `gpc_url`, or, with
no `gpc_url`, tries GS1's GPC browser API (the calls the browser page makes;
GS1 does not document it, and it may refuse scripts).  When GPC cannot be
had, the Web Vocabulary enums are still built and `-c` says how to add GPC:
open the GPC browser, choose the newest publication in English, download it
as JSON and run `-a` with the file.  Older combined XML downloads work too.

`version` is `WebVoc <version>; GPC <newest publication date>`.

## Enums

| Enum | From | Values |
|---|---|---|
| `GS1_FBT` | GPC | the segments in `segments:` (default `50000000`, `12000000`) with their families, classes and bricks, keyed `gpc:<code>`, each `is_a` its parent |
| `GS1_FBT_Attribute` | GPC | the attribute types those bricks use, each followed by its attribute values (`is_a` the type) |
| `GS1_Nutrient` | Web Vocabulary | the 43 nutrients, as the properties whose value is a `gs1:NutritionMeasurementType` |
| `GS1_FBT_Relation` | Web Vocabulary | the food classes and, under each, the properties (relations) that apply to it |
| `GS1_<CodeList>` | Web Vocabulary | one enum per code list that a food property takes (`GS1_AllergenTypeCode`, `GS1_NonbinaryLogicCode`, `GS1_PreparationTypeCode`, ...) |

`-b` `minus: concepts:` can drop any of these enums by name, as for other
sources (a slot whose enum is dropped goes too).

### GS1_FBT

Title is GPC's title, description its definition followed by its
"excludes" text.  Annotations: `gpc_level` (segment, family, class, brick);
on bricks `gpc_state` (the storage or preparation state in brackets at the
end of the brick's name: Shelf Stable, Perishable, Frozen, Fresh Cut, Fresh,
In Shell, Out of Shell) and `gpc_attribute_types` (the brick's attribute
types as `gpc:` keys, space-separated).  Inactive GPC entries get `status:
obsolete`.

GPC does not mark retired codes inactive: a new publication simply leaves
them out (two cannabis bricks of June 2024 are gone from November 2026).
So every segment, family, class and brick that only an older publication in
the zip has is kept, under its former parent, with `status: obsolete` and
annotation `gpc_last_publication` (the date of the newest publication that
still has it).  The same holds for retired attribute types and values in
GS1_FBT_Attribute.

Notes on GPC kept with the enum (as `comments`):

- A brick is a trade category, not a food concept: it mixes what a food is
  with how it is stored, prepared and packed.
- Storage state is part of the brick, not an attribute of it: Milk (Frozen),
  Milk (Perishable) and Milk (Shelf Stable) are three bricks, so a product's
  code changes with its state.
- Detail is uneven: fresh fruit has a brick per kind (Apples, Apricots), but
  frozen or shelf-stable fruit is one brick for all kinds.
- Splits cross each other (Prepared/Processed against Unprepared/Unprocessed,
  Ready to Eat against Not Ready to Eat, Animal Based against Non Animal
  Based).
- Variety Packs bricks and a few others (kits, casings, smoking accessories,
  cannabis non-edibles) are not foods.
- No scientific names, ingredient links or ontology mappings.
- A new publication leaves out retired codes instead of marking them
  inactive; they are kept here from older publications in the zip.

### GS1_FBT_Attribute

Attribute types (annotation `gpc_level: attribute type`, `gpc_brick_count`)
are the top values; each attribute value is `is_a` the first type that lists
it, with the other types as `mixins`.  GPC gives one code to a value that
several types share; values used by more than 5 types (UNIDENTIFIED,
UNCLASSIFIED, YES, NO, COMBINATION, ...) are general answers and stay at the
top, with `gpc_attribute_type_count`.  Values are written in capitals, as GS1
publishes them.

### GS1_Nutrient

GS1 has no nutrient code list.  Each nutrient is a property
(`gs1:proteinPerNutrientBasis`) whose value is a
`gs1:NutritionMeasurementType`: an amount with a unit, a measurement
precision and a daily value intake percent, per `gs1:nutrientBasisQuantity`
(for example 100 g).  Values are keyed by the property, titled by the
nutrient ("Protein"); annotation `slot` names the slot for its amount.  The
list is fixed (43), with fatty acids only as saturated, mono- and
polyunsaturated and trans, no amino acids, no individual sugars, and both
salt and sodium; GS1 says nothing of how one nutrient relates to another or
how it is determined.  Units are UN/ECE Recommendation 20 codes (GRM, MGM,
E14 for kcal), not UCUM.

### GS1_FBT_Relation

The food classes (`gs1:FoodBeverageTobaccoProduct` and its subclasses, and
the classes their properties take) are the top values, `is_a` their
superclass; each property is `is_a` the class it applies to (its
`rdfs:domain`), with any other domain as `mixins`.  Annotations: `gs1_kind`
(nutrient amount, code list, yes / no / unspecified, text, number, quantity,
date, structure, GPC brick), `gs1_range` (GS1's range) and `slot`.

Which properties count as food properties: those whose domain is
`gs1:FoodBeverageTobaccoProduct` or one of its subclasses (beverage, fruits
and vegetables, meat and poultry, dairy and eggs, seafood), followed through
the classes they take (allergen, ingredient, preparation, diet type, nutrient
measurement, product yield, quantitative value, organic claim), plus the
entry's `extra_properties:` (default: `gpcCategoryCode`,
`regulatedProductName`, `growingMethod`, `organicClaim`, `bestBeforeDate`,
`expirationDate`, `firstFreezeDate`, `harvestDate`, `harvestDateStart`,
`harvestDateEnd`), which GS1 attaches to every `gs1:Product`.

### GS1_<CodeList>

Values are keyed by their GS1 IRI as a CURIE
(`gs1:SharpnessOfCheeseCode-EXTRA_SHARP`), titled by GS1's label, with GS1's
code (`EXTRA_SHARP`) in `aliases` and GS1's comment as description.
Deprecated values are kept with `status: obsolete` and annotation
`replaced_by` (174 of the 384 allergen codes, those named by substance,
replaced by GS1's short codes).  `gs1_code_value` holds GS1's
`originalCodeValue` where given.

## Slots and classes

Like ETB, the GS1 source writes its own LinkML slots and classes, and `-b`
copies them into `schema.yaml` (`slots: all` in the entry):

- one slot per food property, named `gs1_` + the property name in
  snake_case (`gs1:dailyValueIntakePercent` -> `gs1_daily_value_intake_percent`),
  `slot_uri` the property, title and description GS1's label and comment,
  and as range
  - the datatype for datatype properties (`xsd:float` -> `float`,
    `xsd:string` and `rdf:langString` -> `string`, `xsd:date` -> `date`, ...),
  - the code list's enum (`gs1_sharpness_of_cheese`: `GS1_SharpnessOfCheeseCode`),
  - the class it takes, `inlined` (`gs1_protein_per_nutrient_basis`:
    `GS1NutritionMeasurementType`),
  - `GS1_FBT` for `gs1_gpc_category_code` (GS1 says `xsd:string`: the bare
    brick code);

  annotation `gs1_range` keeps GS1's own range, `multivalued: false` only
  where GS1 marks the property functional, `exact_mappings` etc. from GS1's
  links to schema.org;
- `gs1_nutrient` (range `GS1_Nutrient`) and `gs1_gpc_attribute_value`
  (range `GS1_FBT_Attribute`), Term Harvester's own menu slots for the two
  enums that no GS1 property takes;
- one class per Web Vocabulary class involved, `GS1` + its name
  (`GS1FoodBeverageTobaccoProduct`, `GS1NutritionMeasurementType` `is_a`
  `GS1QuantitativeValue`, ...), `class_uri` the GS1 class, listing its slots.

## Prefixes

`gs1: https://ref.gs1.org/voc/` (GS1's own) and `gpc: https://gs1.org/gpc/`,
the prefix GS1's own linked-data GPC prototype used; GPC codes have no
resolving IRIs, so a project may set another in the entry's `prefixes:`.
`schema: http://schema.org/` is added when a mapping uses it.

## Command line

```bash
python sources/source_gs1.py gs1Voc.jsonld GPC.json   # counts of classes, properties, code lists, bricks by state
```
