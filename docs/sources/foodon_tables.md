# FoodOn reference tables (`reference_table:`)

The [FoodOn reference ingredients](foodon_reference.md) source
(`FOODON_Reference_Ingredient`, content type `FOODON_REF`) can also build
reference tables: tables of values drawn from the USDA FDC and Engineering
ToolBox tables and joined on FoodOn.  The source tables stay as they are; a
`reference_table:` block on the FoodOn entry names one or more tables, each
with its rows, its variables (columns) and the source tables to draw from.
`-c FOODON_Reference_Ingredient` builds them, after its enums, into
`sources/FOODON_Reference_Ingredient_Tables.zip`, three files per table:

- `{name}.tsv`: the values
- `{name}_Glossary.tsv`: one row per column of `{name}.tsv`, with its id
  (`column_id`), title, definition, UCUM unit, group, the variable it belongs
  to (`ref_var:ph` for `ref_var:ph_min`), an ontology term where one is known
  (`NCIT:C45997` for pH), and the source table columns it is read from, in
  precedence order (`etb_ph: ph_min`, `usda_sr_analytic_nutrients:
  usda_fdc_nutrient:1051`); table names are written in lowercase, like the
  CURIE prefixes
- `{name}_Provenance.tsv` (with `provenance: true`, the default): the same
  rows and columns, each cell naming where its value came from

Without a `reference_table:` block the FoodOn source builds no tables.  The
code is in `sources/source_foodon_tables.py`.

It reads, and never changes, three sources that must be built first:

- the FoodOn source's own output: which USDA foods and Engineering ToolBox
  rows map to which FoodOn term (`FOODON_Reference_Food` in
  `sources/FOODON_Reference_Ingredient.yaml`, which takes the USDA foods'
  exact FoodOn terms from the mapping sheet and the curated USDA lookup file,
  `sources/FOODON_Reference_Ingredient_usda_mappings.tsv`), FoodOn parents, the
  curated ETB mapping file, and the hand-checked exact ETB-to-USDA links;
- the [USDA FDC](usda_fdc.md) source that the FoodOn source `uses:`: the
  `USDA_FF_` / `USDA_SR_` `Analytic_Nutrients`, `Derived_Nutrients` and
  `Household_Density` tables in its zip;
- the [Engineering ToolBox](etb.md) tables in `sources/ETB.zip`.

```bash
python term_harvester.py -a FOODON_TABLES     # adds Food_Table and Non_Food_Table
python term_harvester.py -c FOODON_Reference_Ingredient
```

`-a FOODON_TABLES` adds the default `reference_table:` block below (the two
tables it lacks) to the FoodOn entry and builds the tables if the FoodOn source
has been built.  The tables rebuild whenever the FoodOn source does (`-c` or
`-f`); remove the block to stop that.

## Rows

`rows.set` picks one of two row sets.

**`food`** (default).  Key columns `FoodOn_id`, `ETB_id` and `NDB_id`, at least
one present, then `label` (the FoodOn label, else the USDA description, else
the ETB material), `USDA_description` and `parent` (the FoodOn term's `is_a`).
USDA foods are written by NDB number (`usda_ndb:9501`); a Foundation Foods food
whose number SR Legacy uses for another food has FF added (`usda_ndb:9501FF`).
A food in both datasets is one row, drawing on both datasets' tables.

Rows are the union of FoodOn terms with exactly mapped members, every ETB food
row and every USDA food with nutrient data, joined on exact links only:

- an ETB row joins the row of a FoodOn term it maps to exactly (so pH, water
  content, specific heat and storage rows for one food meet there; several ETB
  ids are joined with `|`);
- a USDA food joins the row of a FoodOn term it maps to exactly, or else the
  row of a FoodOn term that an ETB row it maps to exactly sits on (SR 9003
  "Apples, raw, with skin" is narrower than `apple (raw)` in the mapping sheet,
  but ETB's apples rows map exactly to both, so it joins that row);
- a FoodOn term with several USDA foods gets one row per food: the FoodOn id
  repeats and its ETB rows join each;
- an ETB row with no exact FoodOn term joins a USDA food it maps to exactly,
  or stands alone; a USDA food with neither stands alone.

Rows come in FoodOn tree order, then USDA foods by dataset and NDB number, then
ETB rows by table.

Which ETB rows are food: every row of the bulk density, food specific heat,
water specific heat, pH and storage tables; ice (the solids table's four ice
rows, for water below 0 °C); the 29 liquids kept as ingredients, additives or
processing aids (`FOOD_LIQUIDS`: milk, ethanol, acetic acid, salt solution,
sea water, glycerine, propylene glycol, the edible and castor oils, calcium
chloride, sodium and potassium hydrate, hydrochloric acid, hexane, acetone,
mineral oil, paraffin, silicone oil); and density, solids and water-content
rows that map to a FoodOn term (any predicate) or exactly to a USDA food.  The
undated liquids row "Water, fresh" is left out, since water's specific heat
comes from `ETB_SHC_Isobaric_Water`.  `food_items` and `non_food_items` (lists
of ETB CURIEs) move rows either way.

**`non_food`**.  One row per ETB row that is not food, with key columns
`ETB_id`, `label`, `FoodOn_id` and `ChEBI_id`, the last two from the curated
ETB mapping file (any predicate; FoodOn imports the ChEBI terms it uses).

`rows.reachable_from.source_nodes` (FoodOn CURIEs, `include_self` default
true) keeps only the food rows whose FoodOn term is under them; with
`inherit: true` every FoodOn term in that branch gets a row.  Rows with no
value in any column are left out unless `rows.keep_empty_rows: true`.

## Columns

Each column is one variable, written as:

| Form | Example | Values from |
|---|---|---|
| `ref_var:<name>` | `ref_var:ph` | the ETB table and min/max columns the USDA source's `_REFERENCE_VARIABLES` names; the USDA nutrients in its `exact_mappings` (water content before drying = `usda_fdc_nutrient:1051`); `household_density` from the `Household_Density` tables |
| `usda_fdc_nutrient:<id>` | `usda_fdc_nutrient:1003` | the USDA nutrient tables; plus the ETB columns of a Reference variable mapped to it |
| `etb:<variable>` | `etb:storage_temperature` | every ETB table with a min/max column pair for that variable (`VARIABLES` in `source_engineers_toolbox.py`) |
| `group: "<nutrient group>"` | `group: "nutrient: mineral"` | every USDA nutrient column of that group (`group: all` for every one) |

Prefixes are lower case in the tables (`usda_fdc_nutrient:`, `usda_ndb:`,
`ref_var:` for a `Reference_Variable` value, declared by the USDA source), as
ETB's are; a config may write them in any case.

`from:` on a column lists the tables it may draw on, in precedence order
(`usda_ff_analytic_nutrients`, `usda_sr_analytic_nutrients`,
`usda_ff_derived_nutrients`, `usda_sr_derived_nutrients`,
`usda_ff_household_density`, `usda_sr_household_density`, or an ETB table
name such as `etb_water`; any case is read, and the USDA source's zip may name
its tables in either case).  Without it the order is that one, then the ETB tables: Foundation
Foods before SR Legacy, analytic before derived, USDA before ETB.

Header rows follow the USDA nutrient tables: group, title, id, UCUM unit.
Every column id names where its variable comes from by its prefix:
`ref_var:` (the USDA source's Reference_Variable enum), `etb:` (an Engineering
ToolBox variable, `etb:storage_temperature`; the ETB source declares the
prefix) or `usda_fdc_nutrient:`.  A column that has a min/max source (ETB,
household density) is two columns, `<title> min` and `<title> max` with ids
`<variable>_min` and `<variable>_max` (`etb:storage_temperature_min`), with
`ranges: min_max` (default); one column with the variable's own id, the
midpoint (household density: its median), with `ranges: midpoint`.  USDA
values give the same min and max.

Without `columns:`, a food table takes every variable with a source: the
water content, specific heat, bulk and household density, density, pH and
storage Reference and ETB variables, then every USDA nutrient (water once).  A
non-food table takes density, specific heat, temperature and water content.

## Choosing a cell

For each row and column the first table in precedence order that has a value
for one of the row's members gives the cell.  Several values from that table
(four peach ETB rows on one food) are combined by `combine:`: `median`
(default), `mean`, `first` or `min_max` (lowest minimum, highest maximum).

- `match:` (default `[exact]`) names the links from a FoodOn row's term that
  may also lend values when the row's own members give none: `narrow`,
  `broad`, `close` or `related`, as the term's mapping lists read
  (`narrow` = USDA foods and ETB rows narrower than the term).
- `inherit: true` fills a FoodOn row's empty cells from the nearest `is_a`
  ancestor row that has a value (combined over that term's rows), marked
  `inherited FOODON:…` in the provenance table.
- Retention factors (`USDA_NRF`) are not in the tables yet.

Provenance cells read `<item> <how>`: `exact` for a member on the FoodOn term,
`via <item>` for one that joined through another (a USDA food through an ETB
row, or an ETB row through a USDA food), nothing for a row's only member, a
match word for a `match:` link, several joined with ` | `.

## Config

```yaml
  FOODON_Reference_Ingredient:
    content_type: FOODON_REF
    # ... the FoodOn source's own settings ...
    reference_table:
      Food_Table:
        rows:
          set: food
        match: [exact]
        combine: median
        ranges: min_max
        inherit: false
        provenance: true
      Non_Food_Table:
        rows:
          set: non_food
        match: [exact]
        combine: median
        ranges: min_max
        inherit: false
        provenance: true
      Raw_Apple_Properties:             # any name; one more table in the zip
        rows:
          set: food
          reachable_from:
            source_nodes: [FOODON:00002473]     # apple
        columns:
          - variable: ref_var:water_content_before_drying
            from: [usda_ff_analytic_nutrients, usda_sr_analytic_nutrients, etb_water]
          - variable: usda_fdc_nutrient:1003   # protein
          - variable: ref_var:ph
          - variable: etb:storage_temperature
          - group: "nutrient: mineral"
        match: [exact, narrow]
        combine: median
        ranges: midpoint
        inherit: true
        # food_items: [etb_density:citric_acid]   # move ETB rows to the food table
        # non_food_items: [etb_density:cat_food]  # or to the non-food table
```

---


← [Back to README](../../README.md)
