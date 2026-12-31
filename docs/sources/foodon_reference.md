# FoodOn reference ingredients (FOODON_Reference_Ingredient) (FOODON_REF)

The `source_foodon_reference.py` module (content type `FOODON_REF`, key
`FOODON_Reference_Ingredient`) makes FoodOn the hub that ties the food
reference sources together: each FoodOn term lists the USDA FoodData Central
foods ([USDA_FDC](#usda-fdc-reference-terms-fooddata-central-usda_fdc)) and
the [Engineering ToolBox](#engineering-toolbox-food-tables-engineers_toolbox-etb)
table rows it covers, and sits under its FoodOn parents, so a later step can
join their values on FoodOn ids.

It reads FoodOn's own edit file and its imports on GitHub, which are newer
than the released `foodon.owl`.  `-f` downloads `foodon-edit.ofn`,
`catalog-v001.xml` beside it and every file the catalog maps an import to
(`components/*.ofn`, `imports/*.owl`, all OWL functional syntax) into
`sources/FOODON_Reference_Ingredient.zip`; `source_ontology` may also name a
fork, another branch or a local copy of the edit file (its catalog and
imports are then read from the same folder).  `-c` reads labels, synonyms,
`SubClassOf` parents (and the named classes of `EquivalentClasses`
intersections) and `owl:deprecated` from the zip; no ontology service is used.
Only food material (FOODON:00002403) and organism material (FOODON:03420116)
are searched, leaving out agency food product type (FOODON:03400361, the
EFSA FoodEx2 terms), deprecated classes and labels starting "obsolete".

```bash
python term_harvester.py -a https://raw.githubusercontent.com/FoodOntology/foodon/master/src/ontology/foodon-edit.ofn
python term_harvester.py -f FOODON_Reference_Ingredient   # FoodOn edit file and imports
python term_harvester.py -c FOODON_Reference_Ingredient   # match, enums, review tables
python term_harvester.py -c ETB                           # ETB values pick up their FoodOn terms
```

`-a` on a `foodon-edit.ofn` URL or path makes this entry (any other FoodOn
file, such as `foodon.owl`, still goes to the [OWL](#owl-ontologies) source).
`uses:` names the USDA_FDC source and the main ETB entry it reads; their zips
must be there first.

```yaml
  FOODON_Reference_Ingredient:
    title: FoodOn Reference Ingredients
    name: FOODON_Reference_Ingredient
    content_type: FOODON_REF
    reachable_from:
      source_ontology: https://raw.githubusercontent.com/FoodOntology/foodon/master/src/ontology/foodon-edit.ofn
      source_nodes: [FOODON:03420116, FOODON:00002403]
      exclude_nodes: [FOODON:03400361]
      relationship_types: [rdfs:subClassOf]
    uses: [USDA_FDC_Reference_Terms, ETB]
    enums: [FOODON_Reference_Food, FOODON_FDC_Map]
    slots: all
    # mapping_file: FOODON_Reference_Ingredient_mappings.tsv   (default)
    # etb_foodon_overrides:                                    (add or replace curated rows)
    #   - {subject_id: etb_ph:pimento, object_id: FOODON:03301715, comment: ...}
```

**ETB rows to FoodOn.**  Engineering ToolBox names are generic ("Apples",
"Figs, fresh"), so `-c` matches every row of every ETB table against FoodOn
labels and synonyms, following natural semantics:

- no state named, or raw / fresh named: the raw form (`apple (raw)`); FoodOn's
  plain `apple` assumes no state, so it is kept only where FoodOn has no raw form
- another state named (dried, cooked, roasted, canned, smoked, ground, ...):
  the matching FoodOn state term (`fig (dried)`), or else a broad match to the
  state category of the food's group (`fish (smoked)`); a state is never guessed
- processed products (milk, cream, juice, honey, flour, oil, sugar, ...): no
  raw form is assumed; milk, cream and juice take their usual liquid form
  (`cow milk (liquid)`) where FoodOn has it
- qualifiers are kept: "Tomatoes, mature green" maps to `green tomato (raw)`
- curated overrides win (`_ETB_FOODON_OVERRIDES` in the module plus the
  entry's `etb_foodon_overrides`), including draft FoodOn terms not yet in
  the edit file (ground coffee FOODON:00005828, spent brewers grain (wet)
  FOODON:00005829)

Every row's best match, predicate, confidence (high, medium, low), the state
words found, up to four other candidates and the term its USDA food maps to,
if any, are written to `sources/FOODON_Reference_Ingredient_etb_candidates.tsv`
on every `-c`, for review.

**The curated mapping file.**  `sources/FOODON_Reference_Ingredient_mappings.tsv`
holds the ETB to FoodOn mappings actually used, as SSSOM columns:
`subject_id` (ETB CURIE), `subject_label`, `predicate_id` (`skos:exactMatch`,
`skos:broadMatch` where FoodOn is broader, `skos:closeMatch`,
`skos:narrowMatch`), `object_id` (FoodOn CURIE), `object_label`,
`mapping_justification`, `confidence` and `comment`.  When it does not exist,
`-c` seeds it from the candidates: curated overrides
(`semapv:ManualMappingCuration`) and high and medium confidence matches
(`semapv:LexicalMatching`).  After that `-c` only reads it, so edit it by
hand: delete a row to drop a mapping, change `object_id` to repoint one, or
add one.  The ETB source reads the same file (`foodon_mapping_file:` on the
ETB entry to point elsewhere) and lists each value's FoodOn term in the
value's own mapping lists.

**USDA foods to FoodOn.**  The USDA side is the FoodOn / USDA SR Legacy mapping
sheet as the USDA_FDC source reads it (`USDA_Single_Taxon_Food` and
`USDA_Multi_Component_Food`, with the same re-judged match types and repairs).
Foods are named by NDB number, `usda_ndb:9003`, as the USDA_FDC source keys
them.  Foundation Foods reuses SR Legacy's numbers, nearly always for the same
food, which then shares the CURIE; where it reused one for a different food
(9501 is golden delicious apples in SR Legacy and honeycrisp apples in
Foundation Foods; `FF_NDB_CLASHES` in `source_usda_fdc.py`) its food is
`usda_ndb:9501FF`.  The Foundation Foods rows that `USDA_Single_Taxon_Food`
leaves out because SR Legacy uses the same number for another food are kept
here; they carry the sheet's match type, without that source's repair rules.

**USDA foods with no exact FoodOn term in the sheet.**  The sheet leaves out
many Foundation Foods rows and gives some foods only a close, broad or blank
match where FoodOn has the exact term (Foundation Foods "Blueberries, raw",
`usda_ndb:9050`, has none; FoodOn has `blueberry (raw)`).  So `-c` also
matches every food in the USDA source's nutrient tables that has no exact
sheet term: the description's words, singular and in any order, must equal a
FoodOn label (high) or synonym (medium), ignoring a leading category word
("Spices", "Nuts", "Fish", "Crustaceans", ...) and the "(Includes foods for
USDA's Food Distribution Program)" note; where the description names no state
and the term has a raw form, the raw form is taken (medium), except for
processed products.  Every such food, its candidate and the sheet's mappings
are written to `sources/FOODON_Reference_Ingredient_usda_candidates.tsv` on
every `-c`, for review.

`sources/FOODON_Reference_Ingredient_usda_mappings.tsv` (`usda_mapping_file:`
to point elsewhere) is the lookup table that remembers the accepted matches,
in the same SSSOM columns as the ETB file plus `reviewer_label`.  When it does
not exist, `-c` seeds it from the reviewed list in the module
(`_USDA_FOODON_REVIEWED`: foods one word away from a FoodOn label, such as
"Squash, winter, acorn, raw" or "Beans, pinto, mature seeds, raw", judged one
at a time by Claude, an LLM, on 2026-12-29, and marked so in `reviewer_label`)
and the unique high and medium matches; after that `-c` only reads it, and
says how many new candidates are not in it yet.  A food's rows in the file
replace the sheet's mapping of that food to the same FoodOn term and add the
rest, so a reviewed `skos:closeMatch` row records a near miss that is not
exact.  The file changes `FOODON_Reference_Food` only; `USDA_Single_Taxon_Food`
and `FOODON_FDC_Map` stay as the sheet gives them.

| Enum | Values | Key |
|---|---|---|
| `FOODON_Reference_Food` | 3,925 FoodOn terms (2,306 mapped to a USDA food or ETB row, the rest connecting parents up to food material and organism material) | FoodOn class name (`FOODON_03301727`) |
| `FOODON_FDC_Map` | 2,045 FoodOn terms | FoodOn class name |

**`FOODON_Reference_Food`** (title "FoodOn reference food") has every FoodOn
term a USDA food or ETB row maps to and the FoodOn classes that connect it to
food material or organism material.  `is_a` is its first parent (food
material branch first, then by title), any further parents are `mixins`.  The
USDA foods and ETB rows are listed from the FoodOn side: a food whose FoodOn
term is broader is in the term's `narrow_mappings`, and the other way round.
A deprecated term keeps `status: obsolete`; a draft term not in the edit
file, or a term outside the two branches, is a top value with a `comments`
note.

```yaml
      FOODON_00004607:
        title: Honeycrisp apple (raw)
        meaning: FOODON:00004607
        is_a: FOODON_00003519
        narrow_mappings:
          - usda_ndb:9501FF
```

**`FOODON_FDC_Map`** (title "FoodOn FDC Map") is `USDA_Single_Taxon_Food` and
`USDA_Multi_Component_Food` turned around, flat and sorted by title: one value
per FoodOn term the sheet maps a food to, `title` the sheet's FoodOn label
(the most frequent one where it gives several), each food listed by its
`usda_ndb` key in those enums in the reverse list.  Blocked and repaired mappings follow `USDA_Single_Taxon_Food`;
`foodon_fdc_map_uri` sets an `enum_uri`.

With `slots: all`, `-c` adds a menu slot per enum (`foodon_reference_food`,
`foodon_fdc_map`) and a `FOODONReferenceIngredient` class (title "FoodOn
Reference Ingredient"); `-b` gathers the slots into `SlotLibrary`.  `-c` adds
the `FOODON`, `usda_ndb`, ETB and other used prefixes to
the entry.

**Reference tables.**  With a `reference_table:` block in its entry
(`-a FOODON_TABLES` adds `Food_Table` and `Non_Food_Table`), `-c` then builds
tables of USDA FDC and Engineering ToolBox values joined on FoodOn into
`sources/FOODON_Reference_Ingredient_Tables.zip`; see
[FoodOn reference tables](foodon_tables.md).

---


← [Back to README](../../README.md)

