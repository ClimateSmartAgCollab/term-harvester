# USDA What We Eat in America (WWEIA) food categories

[What We Eat in America](https://www.ars.usda.gov/Services/docs.htm?docid=18354)
(WWEIA) is the dietary interview part of NHANES.  The USDA Agricultural
Research Service (ARS), Food Surveys Research Group, sorts every food and
beverage reported in it into the **WWEIA food categories**, each with a
4-digit number (`1002` Milk, whole; `3602` Pizza; `9999` Not included in a
food category), under groups (MILK AND DAIRY) and subgroups (Flavored Milk).
ARS publishes the categories per survey cycle on its
[WWEIA Food Categories page](https://www.ars.usda.gov/Services/docs.htm?docid=23429),
and FoodData Central (FDC) ships the current list as `wweia_food_category.csv`
in its [Survey (FNDDS) download](https://fdc.nal.usda.gov/download-datasets).

```bash
python term_harvester.py -a WWEIA          # FDC's survey zip + ARS's 2021-2023 table
python term_harvester.py -a FoodData_Central_survey_food_csv_2024-10-31.zip   # saved copies
python term_harvester.py -a "Food_categories_August 2021-August 2023.pdf"
python term_harvester.py -b
```

Source key `USDA_WWEIA`, content type `USDA_WWEIA`, one enum
`USDA_WWEIA_Food_Category`.

## Files

Two files make the source, both kept in `sources/USDA_WWEIA.zip`:

| Member | From | Gives |
|---|---|---|
| `wweia_food_category.csv` | FDC's `FoodData_Central_survey_food_csv_2024-10-31.zip` (`fdc_url:`; only this member is kept, with the release date in `fdc_release.txt`) | the category numbers and FDC's names (columns `wweia_food_category`, `wweia_food_category_description`) |
| `wweia_<cycle>.pdf` | ARS's "WWEIA Food Categories `<cycle>`" table, one per cycle in `cycles:` | the hierarchy: group headings in capitals, subgroup headings, then `<code> <name> <FNDDS codes> <day 1> <day 2>` rows |

The PDF to use is the full table (for 2021-2023,
`Food_categories_August 2021-August 2023.pdf`), not the shorter "List of WWEIA
Food Categories", which has no numbers.  Reading it needs `pypdf`.  The PDF
URLs of each cycle are in `CYCLES` in the module (2007-2008 to 2021-2023).

`-a` takes the word `WWEIA` (or `USDA_WWEIA`), the ARS page URL, FDC's survey
zip URL, or a saved copy of the survey zip, of `wweia_food_category.csv` or of
a category PDF.  A saved file is added to the zip beside the files already
there (a PDF replaces the one of the same cycle, read from its title), and a
PDF of another cycle is added to `cycles:`.  `-f` fetches them all again; a
file it cannot fetch keeps the copy in the zip.

```yaml
USDA_WWEIA:
  content_type: USDA_WWEIA
  cycles: [2021-2023, 2017-2018]   # the first is the current list
  fdc_url: https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_survey_food_csv_2024-10-31.zip
  hierarchy_file: sources/USDA_WWEIA_hierarchy_edited.tsv   # optional
  minus:
    concepts: [wweia:Baby_Foods_and_Formulas]
```

## Values

- **Categories** are keyed by their number as a CURIE,
  `wweia:1002`.  Title = FDC's name; where the current PDF
  names it otherwise, that name is an alias.
- **Groups and subgroups** — when the ARS PDF is parsed, groups and
  subgroups have no numbers so they are keyed by name slug: `wweia:Milk_and_Dairy`
  (title "Milk and Dairy", from the PDF's MILK AND DAIRY), `wweia:Flavored_Milk`.
  When the built-in fallback hierarchy is used instead (no PDF available),
  groups are keyed by their leading digit (`wweia:1` for Milk and Dairy) and
  subgroups by their first two digits (`wweia:10` for Milk, `wweia:12` for
  Flavored Milk, …).  A subgroup with its group's own name adds no level; its
  categories sit under the group.
- Hierarchy: group > subgroup > category by `is_a`, in the PDF's order.
- Annotation `wweia_level`: `group` or `subgroup` (categories have no annotation).
- No value has a `meaning`; the prefix is a term-harvester stub,
  `wweia: https://github.com/ClimateSmartAgCollab/term-harvester/USDA_WWEIA_Food_Category/`,
  since USDA has no page per category.

Older cycles: a category (or group or subgroup) that only an older cycle's
PDF has is kept with `status: obsolete` and annotation `wweia_last_cycle`
(the newest cycle that had it), under its old parent.  A current category
that the current PDF does not place but an older one does is placed as the
older one does (with a warning); one that no PDF places sits at the top.

`-c` writes `sources/USDA_WWEIA_hierarchy.tsv` (code, name, subgroup, group,
cycle) from the PDFs for review.  If the PDF text comes out in a way the
parser gets wrong, edit a copy and name it in `hierarchy_file:`; `-c` then
reads it instead of the PDFs.  When no PDF is available and no
`hierarchy_file:` is set, `-c` falls back to a built-in hierarchy
(`_FALLBACK_HIERARCHY` in the module) that places every code from the CSV into
one of 12 groups derived from the ARS 2021–2023 report; a warning is printed
and the `-a` command is suggested to fetch the exact PDF structure.

`include.concepts` / `minus.concepts` name value keys; a group or subgroup
keeps or drops its whole branch.  Like ASFIS's, they are applied at `-c`.

## Links to other sources

- **FNDDS**: every FNDDS food code belongs to one WWEIA category (FDC's
  `survey_fndds_food.csv`, column `wweia_category_number`, from the same survey
  zip; ARS's "FNDDS codes linked to WWEIA Food Categories" workbooks).  An
  FNDDS enum can point at `wweia:<code>`.
- **USDA_Food_Category** (`usda_food_category:0100`, the SR Legacy food
  groups of Foundation Foods) is a different scheme; no mappings are made.

## Licence

WWEIA and FoodData Central are works of the USDA Agricultural Research
Service, in the public domain in the United States.  data.gov lists the
[WWEIA database](https://catalog.data.gov/dataset/what-we-eat-in-america-wweia-database)
under CC0 1.0 (doi:10.15482/USDA.ADC/1178144) and
[FoodData Central](https://catalog.data.gov/dataset/fooddata-central) under the
US Public Domain Mark.  The schema's `license` is CC0 1.0.  The ARS page
gives a suggested citation for each cycle.
