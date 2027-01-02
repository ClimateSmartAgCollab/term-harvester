# Python code notes

## Installation

Dependencies are declared in `pyproject.toml`.  Install the core requirement
(`pyyaml`) and whichever optional extras you need:

```bash
pip install -e .                  # core only (pyyaml)
pip install -e ".[pdf]"           # + pypdf   (NASIS, NRCS Field Book, CRediT, FreeText PDF input)
pip install -e ".[owl]"           # + owlready2 (OWL ontologies)
pip install -e ".[freetext]"      # + anthropic (FreeText extraction, --search --ai)
pip install -e ".[all]"           # all optional dependencies
```

| Extra | Package | Required for |
|---|---|---|
| `pdf` | `pypdf` | `content_type: NASIS`, `NRCSSoilFieldBook`, `CRediT`; FreeText PDF input |
| `owl` | `owlready2` | `content_type: OWL` |
| `freetext` | `anthropic` | `content_type: FreeText`; `--search --ai` synonym expansion and re-scoring |

## API key setup

FreeText extraction and AI-assisted search (`--search --ai`) require an Anthropic API
key from [console.anthropic.com](https://console.anthropic.com/) → **API Keys** → **Create Key**.

**Current session only** (forgotten when the terminal closes):

```bash
export ANTHROPIC_API_KEY=sk-ant-...
```

**Permanently** — add to your shell profile and reload it:

```bash
# macOS (zsh)
echo 'export ANTHROPIC_API_KEY=sk-ant-...' >> ~/.zshrc && source ~/.zshrc

# Linux (bash)
echo 'export ANTHROPIC_API_KEY=sk-ant-...' >> ~/.bashrc && source ~/.bashrc
```

**Verify the key is visible to the shell:**

```bash
echo $ANTHROPIC_API_KEY
```

> **Note:** keep your API key out of `config.yaml` and out of version
> control.  The environment variable approach above is the standard and safest
> method.

## Module structure

| Module | Responsibility | Source |
|---|---|---|
| `term_harvester.py` | CLI entry point; `build_schema`, `add_source`, `process_sources`, `expand_reachable_from` | |
| `source_utils.py` | Shared utilities: HTML parsing, YAML output, config management, prefix helpers | |
| `source_linkml.py` | `content_type: LinkML` — YAML schema processing and `match_linkml` detection | |
| `source_owl.py` | `content_type: OWL` — owlready2 class traversal and `match_owl` detection | |
| `source_ontologyapi.py` | `content_type: OntologyAPI` — OLS4 / BioPortal / AGROVOC graph fetching and processing | |
| `source_dwc_simple.py` | `content_type: TDWG_DWC_Simple` — parses `tdwg_dwc_simple.xsd` into 224 slots and 4 closed enumerations; fetches multilingual term metadata and vocabulary translations from TDWG/GBIF GitHub XMLs during `-f`; caches two sidecar YAML translation files alongside the module; generates a draw.io diagram | [XSD](https://dwc.tdwg.org/xml/tdwg_dwc_simple.xsd) |
| `source_agrovoc.py` | AGROVOC SPARQL fetchers and `match_agrovoc` detection | [SPARQL endpoint](https://agrovoc.fao.org/sparql/) |
| `source_loinc.py` | LOINC CodeSystem / ValueSet JSON conversion and HL7 table parsing | [HTML / JSON files](https://terminology.hl7.org/) |
| `source_nasis.py` | `content_type: NASIS` — USDA NRCS NASIS Domains PDF parsing | [PDF file](https://www.nrcs.usda.gov/sites/default/files/2025-07/NASIS%207.4.3%20Domains.pdf) |
| `source_nrcs.py` | `content_type: NRCSSoilFieldBook` — USDA NRCS Field Book PDF parsing | [PDF file](https://www.nrcs.usda.gov/sites/default/files/2025-05/Field-Book-for-Describing-and-Sampling-Soils-Ver4.pdf) |
| `source_nsdb.py` | National Soil DataBase HTML parsing | [index](https://sis.agr.gc.ca/cansis/nsdb/index.html) |
| `source_statcan.py` | Statistics Canada classification page scraping | |
| `source_statcan_sgc.py` | `content_type: STATCAN_SGC` — SGC 2021 (structure and element CSVs, or the SGC's IMDB pages as fallback) as `is_a`, with optional variant units as prefixed values that SGC units reach by `mixins`; ER and NS variants are **builtin** (hardcoded lookup tables, no IMDB crawl); SAC, SACP, CAR are **IMDB** variants (require `-f` to crawl IMDB pages); default `variants: []` produces base SGC only | [SGC 2021](https://www.statcan.gc.ca/en/subjects/standard/sgc/2021/index) |
| `source_statcan_table.py` | `content_type: STATCANTable` — Statistics Canada Census Dictionary table pages; auto-fetches French translations from the corresponding `index-fra.cfm` page | |
| `source_uscensus_geo.py` | `content_type: USCENSUS_GEO` — US Census Bureau geographic areas from the attribute tables (`.dbf`) of the cartographic boundary shapefile zips (geometry dropped), one enum keyed `LAYER_GEOID`: the Census hierarchy by `is_a`, other areas within their state or in a group value, `mixins` to CSAs, CBSAs / metropolitan divisions (OMB delineation `list1_2023.xlsx`) and congressional districts; layers and `states` chosen in config | [CB files 2025](https://www2.census.gov/geo/tiger/GENZ2025/) |
| `source_iso_country.py` | `content_type: ISO_COUNTRY` — ISO 3166-2 country subdivision codes via Wikidata SPARQL (P297 for country name/QID; P300 for subdivision codes and labels; P31 for subdivision types used to generate group headers and a type-count description sentence); each PV carries its Wikidata QID as `meaning`; ISO OBP is a Vaadin SPA, not directly fetchable; accepts shorthand `ISO_COUNTRY_XX` or `ISO_COUNTRY` for all countries | [ISO OBP](https://www.iso.org/obp/ui/) |
| `source_geonames.py` | `content_type: GeoNamesCountries / GeoNamesADM1 / GeoNamesADM2 / GeoNamesADM34 / GeoNamesSettlement` — GeoNames flat-file geopolitical vocabulary (countries, provinces, counties, municipalities, populated places); PV code = GeoNames numeric ID (`gnf:` URI); Wikidata P1566 crosswalk and GeoNames feature-type annotations written to `sources/GeoNames.sssom.tsv`; historical settlements (PPLH, PPLCH, PPLW feature codes) marked `status: historical`; shorthands `GeoNames_countries`, `GeoNames_ADM1_{CC}`, `GeoNames_ADM2_{CC}`, `GeoNames_ADM3_{CC}`, `GeoNames_PPL_{CC}`; oceans not included (use `GeoWikiOcean`) | [GeoNames downloads](https://download.geonames.org/export/dump/) |
| `source_geowiki.py` | `content_type: GeoWikiCountries / GeoWikiADM1 / GeoWikiADM2 / GeoWikiSettlement` — Wikidata geopolitical vocabulary; PV code = Wikidata QID (`wd:` URI); GeoNames P1566 crosswalk, ISO code crosswalk, and feature-type annotations written to `sources/GeoWiki.sssom.tsv`; `GeoWiki_countries` produces `GeoWikiCountry` (sovereign states), `GeoWikiCountryExtended` (territories with `is_a` parent), `GeoWikiContinent`, and `GeoWikiOcean` (preferred ocean source); all non-current settlements (archaic P31 types and P576-dissolved) marked `status: historical` — excluded by default via `minus: {status: [historical]}`; shorthands `GeoWiki_countries`, `GeoWiki_ADM1_{CC}`, `GeoWiki_ADM2_{CC}`, `GeoWiki_PPL_{CC}` | [Wikidata](https://www.wikidata.org/) |
| `source_napcscanada.py` | NAPCS Canada CSV parsing | [CSV file](https://www.statcan.gc.ca/en/media/5274) |
| `source_agrifoodca.py` | AgriFoodCA picklist CSV parsing and GitHub directory import | [CSV files](https://github.com/agrifooddatacanada/picklists_for_schemas/tree/main/picklists) |
| `source_zenodo.py` | Shared Zenodo REST API utilities: `is_zenodo_record_url`, `to_zenodo_api_url`, `fetch_zenodo_file` — used by `source_credit.py` | |
| `source_credit.py` | `content_type: CRediT` — CRediT contributor roles; fetches PDF via Zenodo API, parses with `pypdf` | |
| `source_loc_classification.py` | `content_type: LOC_CLASSIFICATION` — Library of Congress Classification; downloads HTML index + ~20 class PDFs; hierarchy via numeric range containment | [Index](https://www.loc.gov/catdir/cpso/lcco/) |
| `source_codex.py` | `content_type: CODEX` — FAO/WHO Codex General Standard for Food Additives (CXS 192-1995) PDF; produces three enums per revision year: food categories (dotted-decimal hierarchy), TABLE ONE additives (INS codes), and footnotes | [GSFA PDF](https://www.fao.org/gsfaonline/docs/CXS_192e.pdf) |
| `source_enumber.py` | `content_type: E_NUMBER` — EU/UK food additive E numbers via Wikidata SPARQL property P628; fetches labels, `schema:description`, and P366 functional-use values; produces a two-level enum with nine EU numeric range parent PVs; `meaning` compressed to `wd:Qxxx` | [Wikidata Q207810](https://www.wikidata.org/wiki/Q207810) |
| `source_usda_fdc.py` | `content_type: USDA_FDC` — USDA FoodData Central Foundation Foods CSV zip; builds enums from its tables (`USDA_FDC_Nutrient` and `USDA_SR_Nutrient` from `nutrient.csv`, `CDNO_Nutrient` mapped to ChEBI via CDNO, `USDA_Food_Category` from `food_category.csv`; `USDA_Single_Taxon_Food` and `USDA_Multi_Component_Food` from the FoodOn / USDA mapping sheet with Engineering ToolBox bulk density, specific heat, pH and water content mappings, and `Reference_Variable`; writes Foundation Foods and SR Legacy analytic and derived nutrient tables and derivation code tables (`USDA_FF_Analytic_Nutrients`, `USDA_FF_Derived_Nutrients`, `USDA_FF_Derivation`, and the same for `USDA_SR`) the USDA Nutrient Retention Factor table (`USDA_NRF`) and the FDC portion and household density tables (`USDA_FF_Portions`, `USDA_SR_Portions`, `USDA_FF_Household_Density`, `USDA_SR_Household_Density`) into its zip) | [FDC download page](https://fdc.nal.usda.gov/download-datasets) |
| `source_engineers_toolbox.py` | `content_type: ETB` — Engineering ToolBox tables (bulk density, specific heat of foods, liquids, solids and water, density, pH, storage conditions, water content), one parser per table; stores each table page's table, metric columns only, as `{key}.tsv` in `sources/ETB.zip`; one enum per table keyed by material; a main `ETB` entry or one entry per table (`ETB_BD`, `ETB_SHC_Isobaric_Food`, `ETB_SHC_Isobaric_Liquid`, `ETB_SHC_Isobaric_Solid`, `ETB_DENSITY`, `ETB_PH`, `ETB_STORAGE`, `ETB_WATER`); `-a` also takes a saved page (HTML or .mhtml) | [Engineering ToolBox](https://www.engineeringtoolbox.com/) |
| `source_foodon_reference.py` | `content_type: FOODON_REF` — FoodOn `foodon-edit.ofn` and its catalog imports in one zip; matches Engineering ToolBox rows to FoodOn (review table `{key}_etb_candidates.tsv`, curated SSSOM file `{key}_mappings.tsv`); builds `FOODON_Reference_Food` (FoodOn terms with their USDA SR Legacy / Foundation Foods foods and ETB rows, `is_a` FoodOn parents) and `FOODON_FDC_Map` (the USDA_FDC source's FoodOn mappings turned around) | [FoodOn on GitHub](https://github.com/FoodOntology/foodon) |
| `source_foodon_tables.py` | `reference_table:` block of a `FOODON_REF` entry — reference tables of values (`Food_Table`, `Non_Food_Table`, any named table) built with the FoodOn source from its `FOODON_Reference_Food`, the USDA_FDC data tables and the ETB tables, joined on exact FoodOn/ETB/USDA links; columns by variable (`ref_var:`, `usda_fdc_nutrient:`, `etb:`) with source precedence; writes each table, its provenance and its glossary into `sources/{key}_Tables.zip`; `-a FOODON_TABLES` adds the block | [FoodOn reference tables](../sources/foodon_tables.md) |
| `source_us_cfr.py` | `content_type: US_CFR` — one US CFR title from the eCFR API structure JSON of a given date (key `US_CFR_<title>_<date>`), values keyed by CURIEs of eCFR's short path (`CFR:21/section-131.110`); `include.concepts` / `minus.concepts` pick branches at `-c` (title defaults in `DEFAULT_INCLUDE`; Title 21: the 262 food sections of Subchapter B; Title 9: FSIS meat and poultry standards; Title 27: TTB wine, spirits and malt beverage standards; `-a US_CFR` adds Titles 21, 9 and 27); section definitions, quotes and examples from `source_us_cfr_title<N>_lookup.tsv` | [eCFR API](https://www.ecfr.gov/developers/documentation/api/v1) |
| `source_cansis_glossary.py` | `content_type: CANSIS_GLOSSARY` — CANSIS Glossary of Terms in Soil Science; downloads all A-Z letter pages (EN + FR) into a zip; parses `<dl>` term/definition pairs; FR locale extensions handled by `source_cansis_translate.py` (separate utility, requires `deep-translator`) | [Glossary index](https://sis.agr.gc.ca/cansis/glossary/) |
| `source_cansis_translate.py` | Standalone utility (not a source module); bridges the independent CANSIS French glossary to the EN enum via Google Translate + fuzzy label matching; run manually after `-c` to produce and apply `CANSIS_GLOSSARY_translated_fr.tsv` | |
| `source_cssc.py` | `content_type: CSSC` — Canadian System of Soil Classification (Third Edition); crawls index, chapters 4–13, and all Great Group pages (EN + FR); stores all 84 pages in `sources/CSSCv3_SoilOrder.zip`; produces a unified three-level `CSSC_SoilOrder` enum (10 orders → ~31 great groups → ~231 subgroups) with `is_a` hierarchy and bilingual EN/FR titles and descriptions | [CSSC index](https://sis.agr.gc.ca/cansis/taxa/cssc3/index.html) |
| `source_freetext.py` | `content_type: FreeText` — Claude API enum extraction from free text | |

← [Back to README](../../README.md)
