# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this project does

`term_harvester.py` is a CLI tool that fetches controlled vocabulary from heterogeneous sources (ontologies, SKOS vocabularies, HTML pages, PDFs, CSVs, REST APIs) and assembles them into a LinkML `schema.yaml` for use with DataHarmonizer. It must be run from within the target project folder (the folder where `schema.yaml` and `config.yaml` will live), and the script referenced by path if not on `$PATH`.

## Common commands

```bash
# Add a new source (auto-detects type, downloads, adds entry to config.yaml)
python term_harvester.py -a https://example.org/some-valueset.json

# Process source files into sources/*.yaml (also fills prefix dicts in config.yaml)
python term_harvester.py -c

# Build/update schema.yaml from all configured sources
python term_harvester.py -b

# Full refresh: re-download all sources, process, and rebuild schema.yaml
python term_harvester.py -f all -c -b

# Expand reachable_from.source_nodes hierarchies via API (run after -b)
python term_harvester.py -l

# Enum report (space-padded; add -t for TSV)
python term_harvester.py -r
```

Optional heavy dependencies (not installed by default):
- `owlready2` — required for OWL source type (`pip install owlready2`)
- `pypdf` — required for NASIS and NRCS PDF source types (`pip install pypdf`)

## Architecture

### Execution model

`term_harvester.py` is the sole entry point. It imports all `sources/source_*.py` modules at startup (path is inserted dynamically at line 172). There is no package `__init__.py`; modules are loaded via `sys.path` manipulation.

The pipeline has four distinct phases, each triggered by a CLI flag:
1. **`-a` (add)** — detect source type from URL or content, download, create `config.yaml` entry, run initial processing.
2. **`-f` (fetch)** — re-download source files for entries already in `config.yaml`.
3. **`-c` (config/process)** — parse each fetched source file and write `sources/{key}.yaml` (a per-source LinkML fragment), storing the resulting prefix dict back into `config.yaml`.
4. **`-b` (build)** — merge all `sources/{key}.yaml` fragments into `schema.yaml`, applying `minus`/`include`/`concise` filters from `config.yaml`. Flags orphaned enums rather than deleting them.

### Key data files (runtime, not in this repo)

- **`config.yaml`** — the central registry; one entry per source with `content_type`, `file_format`, `url`, `version`, `download_date`, `prefix_dict`, and optional `minus`/`include`/`concise`/`apis` blocks.
- **`sources/{key}.yaml`** — intermediate LinkML YAML per source, produced by `-c`.
- **`schema.yaml`** — the assembled output consumed by DataHarmonizer.

### Source module responsibilities

Each `sources/source_*.py` exposes a `match_*` detection function and a `process_*_source` function. `term_harvester.py` calls `match_*` functions in order to identify the source type during `-a`, then calls the corresponding `process_*` during `-c`.

| Module | Source types handled |
|---|---|
| `source_utils.py` | Shared utilities: `fetch_html`, `write_config`, `add_permissible_value`, `make_source_entry`, YAML output via `IndentedDumper` (mapping keys holding a colon, i.e. CURIE keys, are single-quoted) |
| `source_linkml.py` | `LinkML` — YAML schemas with `enums` or `id` key |
| `source_owl.py` | `OWL` — `.owl`/`.rdf`/`.ttl`/`.n3`/`.ofn` files via owlready2 |
| `source_ontologyapi.py` | `OntologyAPI` — OLS4, BioPortal, AGROVOC graph fetching; also handles SNOMED and bare CURIEs |
| `source_agrovoc.py` | AGROVOC SPARQL endpoint |
| `source_loinc.py` | `LOINCCodeSystem`, `LOINCValueSet`, `LOINC` (HL7 listing page) |
| `source_nasis.py` | `NASIS` — USDA NRCS PDF (requires pypdf) |
| `source_nrcs.py` | `NRCSSoilFieldBook` — USDA NRCS Field Book PDF (requires pypdf) |
| `source_nsdb.py` | `NSDB`, `NSDBSNT`, `NSDBSLT`, `NSDBSLC` — Canadian National Soil DataBase HTML |
| `source_statcan.py` | `STATCAN` — Statistics Canada classification pages |
| `source_statcan_sgc.py` | `STATCAN_SGC` — one enum: SGC 2021 region > province > CD > CSD by `is_a` (from `sgc-cgt-2021-structure-eng.csv`, cp1252, parent from the code), CSD place names from the element CSV in `comments`; variant units (`SAC_`, `SACP_`, `ER_`, `CAR_`, `CCS_`, `NS_` + code) from the variants' IMDB `getVDStruct` pages (`VARIANTS` TVDs and level lists, overridable in config `variants:`), `is_a` their variant parent; `Woven.weave` adds a mixin on the highest SGC (or CCS) unit whose CSDs all lie in the variant unit, `reduce` drops implied mixins; `-f` zips CSVs + pages (`source_statcan.crawl_statcan_pages`) |
| `source_uscensus_geo.py` | `USCENSUS_GEO` — one enum of US Census Bureau areas from the `.dbf` attribute tables of the cartographic boundary (CB) shapefile zips (`-f` keeps only `.dbf`/`.cpg`; stdlib `read_dbf`); keys `LAYER_GEOID` (`COUNTY_06001`), `meaning` the GEOIDFQ (`census_geo:`); `LAYERS` = CB entity names, config `layers` (default nation..county), `states`, `year`, `resolution`; `is_a` nation > region > division (built-in `STATE_DIVISION`) > state > county > cousub > subbarrio/estate, county > tract > bg, state-level layers under their state, CBSA/CSA/AIANNH under group values; `mixins`: CBSA > CSA, county > METDIV/CBSA/CSA from OMB `list1_2023.xlsx` (stdlib `read_xlsx_rows`), county > CD when it has one `county_within_cd` part; `-a USCENSUS_GEO_<LAYER>` adds a layer |
| `source_postal_code.py` | `POSTAL_CODE` — one enum per country `POSTAL_CODE_<CC>` (`-a POSTAL_CODE` = CA; `_FULL` = `level: full`) from GeoNames postal code tables (12 tab columns; `CA.zip` = FSAs, `CA_full.csv.zip` = full codes, opt-in for licensing) plus, for CA, StatCan 2021 census FSA list (`statcan_fsa:`: map service JSON, or the boundary zip's `.dbf` via `source_uscensus_geo.read_dbf`), all in `sources/{key}.zip`; keys are the codes (`K1A`, `K1A 0B1`); CA `is_a` postal district letter (`CA_DISTRICTS`) > FSA > code, provinces `CA-XX` (`CA_PROVINCES`, exact mappings wd + `STATCAN_SGC:`) as mixins on districts (on FSAs for `X`); place names matched (`name_candidates`) within the province against the sources in `uses:` in order (`SgcIndex`: STATCAN_SGC zip CSD titles then element place names; `PlaceIndex`: GeoWiki yaml titles/aliases/locales, settlement-typed values first; `default_uses`: those in config, else `STATCAN_SGC` for CA, `GeoWiki_Settlement_<CC>` elsewhere), first unique match -> value keyed by its CURIE (`STATCAN_SGC:3506008`, `wd:Q…`) `is_a` province, later sources' matches as `close_mappings`, mixin on the FSA/code (rural FSAs none; shared by all an FSA's codes -> on the FSA); `place_overrides`, review file `sources/{key}_places.tsv`; `include`/`minus.concepts` branch keys at `-c` |
| `source_statcan_table.py` | `STATCANTable` — Statistics Canada Census Dictionary table pages; auto-fetches FR from `index-fra.cfm` |
| `source_iso_country.py` | `ISO_COUNTRY` — ISO 3166-2 country subdivision codes via Wikidata SPARQL (P300 prefix filter); stores `wd:Q…` as PV meaning; ISO OBP is a Vaadin SPA not directly fetchable |
| `source_napcscanada.py` | `NAPCSCanada` — NAPCS Canada CSV |
| `source_agrifoodca.py` | `AgriFoodCA` — GitHub directory or individual CSV picklists |
| `source_usda_fdc.py` | `USDA_FDC` — USDA FoodData Central Foundation Foods CSV zip; enums built from FDC tables (`USDA_FDC_Nutrient` and `USDA_SR_Nutrient` from `nutrient.csv`; `CDNO_Nutrient` maps them to ChEBI via CDNO's cdno.owl; `USDA_Food_Category` from `food_category.csv`; `USDA_FDC_Derivation` from `food_nutrient_derivation.csv` / `food_nutrient_source.csv` (the SR Legacy zip); `USDA_Single_Taxon_Food` from the FoodOn / USDA SR Legacy mapping sheet, FoodOn ids in exact/broad/narrow/close/related mappings, plus Engineering ToolBox ids (`ETB_BD` bulk density, `ETB_SHC_Isobaric_Food` specific heat, `ETB_PH`, `ETB_WATER`) from `_ETB_MAPPINGS` and its siblings; `USDA_Multi_Component_Food` for single-taxon-0 foods an ETB list names (`source_foodon_reference.py` builds the FoodOn-keyed `FOODON_FDC_Map` from both); `Reference_Enumeration` lists physical variables with UCUM units; also writes data tables into `sources/{key}.zip`: `USDA_FF_Analytic_Nutrients.tsv` / `USDA_FF_Derived_Nutrients.tsv` and the `USDA_SR_` pair (one row per NDB number, one column per nutrient, the amount per 100 g, each value in one of the two by its derivation's source, `_ANALYTIC_SOURCES`), `USDA_FF_Derivation.tsv` and `USDA_SR_Derivation.tsv` (the same shape, each value's `USDA_FDC_Derivation` code; SR Legacy rows only for single-taxon foods with a FoodOn term unless `sr_legacy_foods: all`) `USDA_NRF.tsv` (USDA Nutrient Retention Factors) from USDA retn06.txt, and `USDA_FF_Portions.tsv` / `USDA_SR_Portions.tsv` (FDC `food_portion.csv` household measures, one row per portion with gram weight; volume measures, read from the SR modifier's first words, also get UCUM code, mL and household density g/mL, `_VOLUME_MEASURES`; none where the modifier says makes/yields/refuse, `_NOT_DENSITY_RE`), and `USDA_FF_Household_Density.tsv` / `USDA_SR_Household_Density.tsv` (one row per food: median density of its cup measures, else other volume measures, with min, max, count, basis, modifiers)) |
| `source_engineers_toolbox.py` | `ETB` — Engineering ToolBox tables (`ETB_BD`, `ETB_SHC_Isobaric_Food`, `ETB_SHC_Isobaric_Liquid`, `ETB_SHC_Isobaric_Solid`, `ETB_SHC_Isobaric_Water`, `ETB_DENSITY`, `ETB_PH`, `ETB_STORAGE`, `ETB_WATER`), one `parse_etb_*` parser per table named in `TABLES[key]["parser"]`, metric columns only (°F and lb/ft3 cell text converted; the pages' toggled metric `*Value` spans are not used); a main `ETB` entry or one entry per table with the page URL and its citation title; each table stored as `{key}.tsv` in `sources/ETB.zip`; one enum per table keyed by material name; its own slots (one per TSV column, `is_a` a variable slot per measured variable, with UCUM units) and one class per table, which `-b` copies into schema.yaml (`_OWN_SCHEMA_TYPES` in term_harvester.py; auto-slots skips them); `-a` also takes a saved page (.html or .mhtml) |
| `source_foodon_reference.py` | `FOODON_REF` — key `FOODON_Reference_Ingredient`; `-f` zips FoodOn `foodon-edit.ofn` plus every import its `catalog-v001.xml` maps (all OFN); `-c` parses them line by line (`FoodOn` class: labels, synonyms, SubClassOf / EquivalentClasses genus parents, deprecated), searches food material FOODON:00002403 and organism material FOODON:03420116 minus FOODON:03400361; `_Matcher` maps every ETB table row (raw form by default, state terms or state-category broadMatch, processed products no raw, qualifiers kept, `_ETB_FOODON_OVERRIDES` + config `etb_foodon_overrides` win) and writes `sources/{key}_etb_candidates.tsv`; seeds the curated SSSOM file `sources/{key}_mappings.tsv` once, then only reads it (`source_engineers_toolbox.py` reads it too, `FOODON_MAPPING_FILE`); reads the USDA_FDC source named in `uses:` through `source_usda_fdc._build_usda_single_taxon` / `_build_usda_multi_component` (`_ST_FOODS`, `_ST_OTHER_FOODS` for Foundation Foods rows whose NDB number SR Legacy reuses, `_MC_FOODS`); enums `FOODON_Reference_Food` (foods as `USDA_SR_Food:` / `USDA_FF_Food:` CURIEs and ETB rows in reversed mapping lists, connecting FoodOn parents, `is_a` + `mixins`) and `FOODON_FDC_Map` (moved from the USDA module) |
| `source_us_cfr.py` | `US_CFR` — one US CFR title from the eCFR API structure JSON (`/api/versioner/v1/structure/<date>/title-<N>.json`; `-a US_CFR` = Title 21 as of 2026-12-22; a saved JSON works too) in `sources/{key}.zip`, key and enum `US_CFR_<title>_<YYYY_MM_DD>`; one enum title > chapter > subchapter > part > subpart > section by `is_a` (keys are CURIEs of eCFR's short path, prefix `CFR: https://www.ecfr.gov/current/title-`: `CFR:21/chapter-I/subchapter-B`, `CFR:21/part-131`, `CFR:21/part-131/subpart-B`, `CFR:21/section-131.110`; headings in `title`, no `meaning`/`see_also`; `-b` adds a prefix used by CURIE keys as well as meanings); `include.concepts` / `minus.concepts` are branch keys (or part ranges `CFR:21/part-170-189`) applied at `-c` (and skipped at `-b`, like OWL); `-a` writes `DEFAULT_INCLUDE[title]` (Title 21: food subparts + 131.25); sections in `sources/source_us_cfr_title<N>_lookup.tsv` get `description` = plain `simple_definition`, annotation `cfr_definition` = exact quote, `examples`, `comments` (hand-written, not scripted) |
| `source_asfis.py` | `ASFIS` — FAO ASFIS List of Species (`ASFIS_sp.zip`, CSV inside; `-a ASFIS`, the FAO folder `https://www.fao.org/fishery/static/ASFIS/` or a zip URL in it, or a saved zip/CSV) in `sources/{key}.zip`, key and enum `ASFIS` for the current `ASFIS_sp.zip`, `ASFIS_<release>` for a release zip (`ASFIS_sp_2025.zip` -> `ASFIS_2025`), `see_also` the folder, 12-digit code layout (2024+; `-c` warns otherwise), version from the CSV name (`2026.1`); values keyed `asfis:<3-alpha code>` (`asfis:COD`; prefix `asfis: https://www.fao.org/fishery/species/`, whose pages want the code lower-cased), `title` scientific name, English common name in `aliases`, other languages (fr, es, ar, zh, ru) in `extensions.locales.<lang>` as `aliases` for the entry's `locales:` or the config's top-level `locales:` (`locale_extensions`), annotations `taxonomic_code`/`asfis_level`/`fishstat_data` (boolean) and `author` only without an NCBITaxon `meaning`; hierarchy from the taxonomic code (digit 1 group, 1-4 order, 1-7 family, 1-10 genus; X-padded items are ASFIS's own group items, missing levels added keyed by name (genus/family name, order's most specific taxon or `name_key` of its ASFIS name, group's Latin name; annotations `asfis_level: <level> (no ASFIS item)` and the X-padded `taxonomic_code`), 15-digit items under their 12-digit position) by `is_a`, ISSCAAP groups (`ISSCAAP_32` under `ISSCAAP_3`) as `mixins`; `meaning` NCBITaxon / `broad_mappings` from `sources/source_asfis_ncbitaxon.sssom.tsv` (subjects = keys, added levels as `asfis_group:<name>`) (project `sources/ASFIS_ncbitaxon.sssom.tsv` or `ncbitaxon_mapping:` wins; `ncbitaxon:` OBO path/URL makes `-f` rebuild it; `build_ncbitaxon_mappings` matches names then NCBITaxon scientific synonyms within the group's clade and rank); `include.concepts` / `minus.concepts` are branch keys (also ISSCAAP_ keys, through mixins) applied at `-c` (skipped at `-b`); `python sources/source_asfis.py --foodon ...` writes the review file `sources/source_asfis_foodon.sssom.tsv` |
| `source_efsa_foodex2.py` | `EFSA_FOODEX2` — EFSA FoodEx2 MTX catalogue (`MTX.ecf`, a zip holding `MTX.xml`, from EFSA's GitHub repo `openefsa/efsa-catalogues` `ecf_catalogues/`; `-a EFSA_FOODEX2`/`FOODEX2`, EFSA's data standardisation page, the `MTX.ecf` URL, or a saved `.ecf`/zip/`.xml`) in `sources/{key}.zip`, key `EFSA_FOODEX2_FOOD`, version the catalogue's (`17.2`); `read_catalogue` (iterparse) reads hierarchies, attributes (facets = attributes with `attributeCatalogueCode MTX.<hierarchy>`) and terms; enums `EFSA_FOODEX2_FOOD` (base hierarchy `hierarchy:`, default `expo`) and one per facet `EFSA_FOODEX2_<Fnn>_<name>`, the entry's `enums:` (names or facet codes) picks them; values keyed `foodex2:<term code>` (prefix `FOODEX2_PREFIX`, a placeholder until the term URL is settled; entry `prefixes: foodex2:` overrides), `is_a` the hierarchy parent, `mixins` the master (MTX) parent where different and in the same enum; title extended name, aliases short name + A02 common names, description scope note text, see_also its £-separated links (Google searches dropped, URI-quoted), `status: obsolete` for DEPRECATED, `exact_mappings` `asfis:<alpha3Code>`, annotations `term_type`/`detail_level`/`reportable` (false only)/`implicit_facets` (allFacets)/`scientific_name`/`efsa_status` + `CODE_ANNOTATIONS`; `include.concepts` / `minus.concepts` are branch keys applied at `-c` per enum (skipped at `-b`) |
| `source_gs1.py` | `GS1` — key `GS1`, `sources/GS1.zip` holds `gs1Voc.jsonld` (GS1 Web Vocabulary, default GitHub `gs1/WebVoc` v1.16) and one `gpc_<date>.json`/`.xml` per GPC publication (`-a` takes a saved GPC JSON/XML/zip and adds it to the existing entry, replacing one of the same date, `gpc_url`; GS1_FBT from the newest, codes only in older ones kept `status: obsolete` + `gpc_last_publication` by `add_retired`; `-f` tries GS1's undocumented GPC browser API `gpc-api.gs1.org` when no `gpc_url`); enums `GS1_FBT` (GPC `segments:`, default 50000000 + 12000000, segment > family > class > brick by `is_a`, keys `gpc:<code>`, annotations `gpc_level`, `gpc_state` from the brick name's bracket, `gpc_attribute_types`), `GS1_FBT_Attribute` (attribute types, values `is_a` first type + `mixins`, values shared by > `SHARED_VALUE_LIMIT` types at top), `GS1_Nutrient` (properties with range `gs1:NutritionMeasurementType`), `GS1_FBT_Relation` (food classes, properties `is_a` their domain) and `GS1_<CodeList>` per code list (keys `gs1:<IRI local>`, GS1 code in `aliases`, deprecated -> `status: obsolete` + `replaced_by`); food properties = domain `gs1:FoodBeverageTobaccoProduct` or subclass, followed through range classes (`_STOP_CLASSES` not followed), plus `extra_properties:` (`EXTRA_PROPERTIES`); own slots (`gs1_` + snake_case, `slot_uri`, range datatype / code-list enum / `GS1<Class>` inlined / `GS1_FBT` for gpcCategoryCode) and classes (`GS1<Class>`), copied by `-b` (`_OWN_SCHEMA_TYPES`); limits of GS1 noted in enum/slot `comments` (`FBT_COMMENTS`, `NUTRIENT_COMMENTS`, `CODE_LIST_NOTES`, `PROPERTY_NOTES`, ...) |
| `source_credit.py` | Attribution/credit metadata utilities |
| `source_freetext.py` | `FreeText` — Claude API enum extraction from free text (`freetext` extra) |

### `-b` build filtering (minus/include/concise)

Filters are applied per-source during `-b` in this order:
1. `minus.concepts` / `minus.permissible_values` / `minus.status` — exclusion pass
2. `include.concepts` / `include.permissible_values` — restoration pass (or whitelist mode when no `minus` is present)
3. `concise: true` — drops `status: obsolete` PVs; for `NAPCSCanada` also deduplicates hierarchy nodes whose title matches their parent's.

`minus.status` (e.g. `status: [DEPRECATED]`) only applies to OWL and OntologyAPI content types.

### API routing for `-l` (reachable_from expansion)

The `apis` block in `config.yaml` maps CURIE prefixes to REST or SPARQL endpoints. OLS4 is the default fallback. BioPortal requires an `apikey`. OLS4 IRI bases are auto-detected per ontology via a metadata call to `/api/ontologies/{ontology}` and cached per session; override with an explicit `iri_base` key if needed.
