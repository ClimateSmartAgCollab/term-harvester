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
    #   - {subject_id: ETB_PH:pimento, object_id: FOODON:03301715, comment: ...}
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
NDB numbers are reused across SR Legacy and Foundation Foods for different
foods (9501 is golden delicious apples in SR Legacy and honeycrisp apples in
Foundation Foods), so foods are named here by dataset: `USDA_SR_Food:9003`,
`USDA_FF_Food:9501`.  The Foundation Foods rows that `USDA_Single_Taxon_Food`
leaves out because SR Legacy uses the same number for another food are kept
here; they carry the sheet's match type, without that source's repair rules.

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
          - USDA_FF_Food:9501
```

**`FOODON_FDC_Map`** (title "FoodOn FDC Map") is `USDA_Single_Taxon_Food` and
`USDA_Multi_Component_Food` turned around, flat and sorted by title: one value
per FoodOn term the sheet maps a food to, `title` the sheet's FoodOn label
(the most frequent one where it gives several), each food listed as a
`USDA_Single_Taxon_Food` or `USDA_Multi_Component_Food` CURIE in the reverse
list.  Blocked and repaired mappings follow `USDA_Single_Taxon_Food`;
`foodon_fdc_map_uri` sets an `enum_uri`.

With `slots: all`, `-c` adds a menu slot per enum (`foodon_reference_food`,
`foodon_fdc_map`) and a `FOODONReferenceIngredient` class (title "FoodOn
Reference Ingredient"); `-b` gathers the slots into `SlotLibrary`.  `-c` adds
the `FOODON`, `USDA_SR_Food`, `USDA_FF_Food`, ETB and other used prefixes to
the entry.

---


← [Back to README](../../README.md)

