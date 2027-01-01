# Term Harvester

## Table of Contents

- [Overview](#overview)
- [Fields and Picklists (LinkML slots and enumerations)](#fields-and-picklists-linkml-slots-and-enumerations)
- [Vocabulary sources (31 sources)](#vocabulary-sources-31-sources)
  - [Biodiversity](#biodiversity)
  - [Soil and Agriculture](#soil-and-agriculture)
  - [Food](#food)
  - [Health](#health)
  - [Regulatory](#regulatory)
  - [Census](#census)
  - [Geographic](#geographic)
  - [General](#general)
- [Quick-start workflow](#quick-start-workflow)
  - [Command reference](docs/sources/command_reference.md)
- [FreeText](docs/sources/freetext.md)
- [Term Search](docs/sources/term_search.md)
- [Harvester Configuration](#harvester-configuration)
  - [Full reference](docs/sources/harvester_config.md)
- [SSSOM ontology mappings](#sssom-ontology-mappings)
  - [Full reference](docs/sources/sssom.md)
- [Python code notes](#python-code-notes)
  - [Full reference](docs/sources/python_notes.md)
---

**Authors:** Damion Dooley and Claude (Anthropic claude-sonnet-4-6)

## Overview

Data specifications need to draw upon established or defacto-standards for measurement and metadata variable content, including picklist choices.  There are many online sources of controlled vocabulary that can go into data specifications, ranging from ontologies to SKOS vocabularies like AGROVOC, terminology portals like BioPortal or EMBL-EBI Ontology Lookup Service, and even web pages like STATCAN or pdf documents from USDA.

Organizing and keeping up-to-date controlled vocabulary from all these sources is quite a challenge.  The term_harvester.py script and its library of /sources/ fetch-and-parse scripts enable retrieval of known-good vocabulary according to a configuration file for use by a particular project or more broadly, by an agency.

Briefly, we recognize that:
 - Each source can contain one or more variables and their picklist (categorical) choice specifications.
   - Some picklists are hierarchical.
   - Some are so large that a more dynamic API driven system for retrieving branches is required.
 - We need the ability to download the resource as a whole, or just by selected variables.
   - A configuration file holds the source URL of the resource, the format the resource is in, its version and download date.
   - A resource can be downloaded again (as for example happens when different agencies run the script to keep their own infrastructures up to date over time.)
 - We need a first pass to convert the relevant parts of these resources into a common format for detailing variables and picklists (enumerations).
 - We use LinkML as the format for storing the variables.
 - From this locally stored shared format, we can then use the configuration file to retrieve or omit certain branches of vocabulary, also taking into account term status (e.g. skip deprecated terms).

The term_harvester.py script fetches vocabulary sources, processes them into LinkML enum YAML files, and assembles them into a `schema.yaml` suitable for use with local software or 3rd party tools such as [DataHarmonizer](https://github.com/cidgoh/DataHarmonizer/).

Term Harvester processes authoritative vocabulary sources into a single merged, normalized file in 3 stages:

1. **Source reference vocabulary download**: The objective at this stage is to download a version or snapshot of one or more raw vocabulary documents from a particular source, including API sources. These are usually stored in .zip files, one for each source. Subsequent stages of work are only done on the local source document materials.
    - The `--add` and `--fetch` options apply here. The `--add` action sets up an initial configuration file entry for the added source, which can subsequently be manually adjusted. `--fetch` just re-downloads documents according to an existing configuration.
    - Typically raw PDF, HTML, OWL or other textual documents are retrieved; API results are also included.
    - In the case where free-text live (AI account) LLM parsing of an online document section is required, a relevant 10,000 character document segment is extracted and stored (as `extracted_text.txt`).

2. **Source local document parsing**: The objective here is to parse a source's local documents into a normalized [LinkML](https://linkml.io) YAML source format according to the particular configuration and document requirements of the source. Work on refining and validating exactly what terms are parsed occurs here. As well, this enables bringing new parsing algorithms to stage 1 captured documents.

3. **Merging of sources**: The `--build` parameter causes all sources or a given source to be merged into a single output LinkML `schema.yaml` file where extra include/exclude term filtering occurs, and where mappings via SSSOM tables can be included.

Stage 3 yields a normalized format of reference vocabularies which can then be transformed into the format (and locale) required by an agency or project's network and database infrastructure. A demonstration of this post-processing is given in the Term Harvester [examples/agrifoodca/postharvest.py](https://github.com/ClimateSmartAgCollab/term-harvester/blob/main/examples/agrifoodca/postharvest.py) script (see [readme](https://github.com/ClimateSmartAgCollab/term-harvester/blob/main/examples/README_agrifoodca.md)).

[↑ Index](#table-of-contents)

---

## Fields and Picklists (LinkML slots and enumerations)

Most vocabulary sources handled by Term Harvester represent **categorical variables** — a variable whose permissible values are drawn from a fixed list. This includes individual enumerations from ontologies or taxonomies (e.g. a branch of ENVO or AGROVOC), picklist CSVs, ISO code tables, controlled vocabulary tables from PDFs, and classification hierarchies from national databases. All of these are mapped to the LinkML `enums` section of the output schema: each source contributes one or more named enumerations, each with a list of `permissible_values`. A schema assembled entirely from such sources consists entirely of enumerations with no field (slot) definitions — the enumerations are available for downstream tools to assign to data columns as needed.

The **Darwin Core Simple Record** source (`content_type: TDWG_DWC_Simple`) illustrates a different pattern: an imported vocabulary that is primarily a set of **field definitions** rather than a set of categorical values. Darwin Core defines 224 terms, each with a URI, label, definition, and usage notes — these are formalized as LinkML `slots`. Only a small number of Darwin Core terms have formally defined controlled vocabularies; these become enumerations whose URIs supply the slot `range`. The DWC project publishes many examples of field content (how to populate a field, example values) but none of this example content is itself formalized as controlled vocabulary, so only the field structure and the handful of explicit enumerations are captured.

In LinkML terms the distinction is:

| Concept | LinkML construct | Term Harvester source examples |
|---|---|---|
| Categorical variable / picklist | `enums` → `permissible_values` | AGROVOC, ENVO, ISO 3166, NSDB, STATCAN, GeoWiki, AgriFoodCA picklists, … |
| Field / attribute definition | `slots` (with `name`, `title`, `description`, `range`) | Darwin Core Simple Record (224 slots) |
| Closed vocabulary for a field | `enums` referenced as a slot's `range` | DWC `basisOfRecord`, `sex`, `typeStatus`, `occurrenceStatus` |

When a schema includes Darwin Core alongside enumeration sources, the `slots: all` option in `config.yaml` is required to include the slot definitions in the assembled `schema.yaml`; omitting it produces only the enumerations from the DWC source.

[↑ Index](#table-of-contents)

---

## Vocabulary sources (31 sources)

### Biodiversity

- **[Darwin Core Simple Record](docs/sources/darwin_core.md)** (224 slots, 4 enums)
  [`TDWG_DWC_Simple`](docs/sources/darwin_core.md) — TDWG flat, standard representation of biodiversity occurrence data with 224 field slots across 10 sections and four closed controlled-vocabulary enumerations.

[↑ Index](#table-of-contents)

### Soil and Agriculture

- **[AgriFoodData Canada](docs/sources/agrifoodca.md)** (~400 terms)
  [`AgriFoodCA`](docs/sources/agrifoodca.md) — Bilingual (EN/FR) agricultural picklist CSVs; add an entire GitHub directory or a single CSV file.

- **[AGROVOC](docs/sources/agrovoc.md)** (~40,000 terms, subtree on request)
  [`AGROVOC`](docs/sources/agrovoc.md) → `OntologyAPI` — FAO multilingual agricultural thesaurus covering farming, food, fisheries, and natural resources.

- **[CANSIS Glossary of Terms in Soil Science](docs/sources/cansis_glossary.md)** (~830 terms)
  [`CANSIS_GLOSSARY`](docs/sources/cansis_glossary.md) — Agriculture and Agri-Food Canada soil science glossary with English definitions and French translations.

- **[Canadian System of Soil Classification](docs/sources/cssc.md)** (272 terms)
  [`CSSC`](docs/sources/cssc.md) — Third Edition, all three taxonomic levels: 10 Soil Orders, ~31 Great Groups, ~231 Subgroups, with EN/FR bilingual labels and descriptions.

- **[North American Product Classification System Canada](docs/sources/napcs_canada.md)** (900+ terms)
  [`NAPCSCanada`](docs/sources/napcs_canada.md) — Hierarchical product and service code taxonomy.

- **[USDA NASIS Domain Tables](docs/sources/nasis.md)** (10,000+ terms, ~450 enums)
  [`NASIS`](docs/sources/nasis.md) — USDA NRCS National Soil Information System domain tables (~450 enumerations) for all categorical soil survey fields.

- **[Canadian National Soil DataBase](docs/sources/nsdb.md)** (~1,260 combined terms)
  [`NSDB`](docs/sources/nsdb.md) (~400 terms), [`NSDBSLC`](docs/sources/nsdb.md) (~120 terms), [`NSDBSLT`](docs/sources/nsdb.md) (~370 terms), [`NSDBSNT`](docs/sources/nsdb.md) (~370 terms) — soil name and layer classification tables (NSDB), Soil Landscapes of Canada polygon classifications (SLC), Soil Layer Table with horizon-level property classifications (SLT), and Soil Name Table with soil series and profile data (SNT).

- **[USDA NRCS Field Book for Describing and Sampling Soils](docs/sources/nrcs_field_book.md)** (~100 terms, ~15 enums)
  [`NRCSSoilFieldBook`](docs/sources/nrcs_field_book.md) — Categorical vocabularies for soil observation records: texture, structure, consistency, reaction, drainage, and others (Ver. 4, November 2024).

[↑ Index](#table-of-contents)

### Food

- **[USDA FoodData Central](docs/sources/usda_fdc.md)** (~470 nutrients, ~4,330 foods, 8 enums)
  [`USDA_FDC`](docs/sources/usda_fdc.md) — Foundation Foods CSV release; enumerations: `USDA_FDC_Nutrient` (all FDC nutrients grouped under macronutrient / micronutrient / other food component), `USDA_SR_Nutrient` (the same by legacy SR number), `CDNO_Nutrient` (ChEBI/CDNO view), `USDA_Food_Category` (FDC food categories), `USDA_FDC_Derivation` (derivation codes), `USDA_Single_Taxon_Food` (single-organism foods with FoodOn mappings and ETB table mappings), `USDA_Multi_Component_Food` (multi-component foods named in ETB tables), and `Reference_Variable` (physical variables with UCUM units); also writes Foundation Foods and SR Legacy nutrient, derivation, portion, and household density TSVs into its zip.

- **[USDA Food and Nutrient Database for Dietary Studies (FNDDS)](docs/sources/usda_fndds.md)** (5,432 foods, 65 nutrients; 2021-2023)
  [`USDA_FNDDS`](docs/sources/usda_fndds.md) — FNDDS as FoodData Central's survey CSV release: `USDA_FNDDS_Food` (every FNDDS food under its WWEIA category; single-ingredient foods linked to their SR Legacy or Foundation Foods ingredient; FoodOn mappings from a shipped SSSOM file, 2,562 foods, 568 exact) and `USDA_FNDDS_Portion`; also writes nutrient, portion (with household density) and recipe ingredient TSVs into its zip. Public domain.

- **[Codex Alimentarius General Standard for Food Additives](docs/sources/codex.md)** (~640 terms)
  [`CODEX`](docs/sources/codex.md) — FAO/WHO listing of all internationally permitted additives by food category.

- **[EU/UK Food Additive E Numbers](docs/sources/e_numbers.md)** (~580 terms)
  [`E_NUMBER`](docs/sources/e_numbers.md) — EU/UK food additive E numbers with functional-use annotations, organised by numeric range category, sourced from Wikidata.

- **[Engineering ToolBox food property tables](docs/sources/etb.md)** (3–398 materials per table)
  [`ETB`](docs/sources/etb.md), [`ETB_BD`](docs/sources/etb.md), [`ETB_SHC_Isobaric_Food`](docs/sources/etb.md), [`ETB_SHC_Isobaric_Liquid`](docs/sources/etb.md), [`ETB_SHC_Isobaric_Solid`](docs/sources/etb.md), [`ETB_SHC_Isobaric_Water`](docs/sources/etb.md), [`ETB_DENSITY`](docs/sources/etb.md), [`ETB_PH`](docs/sources/etb.md), [`ETB_STORAGE`](docs/sources/etb.md), [`ETB_WATER`](docs/sources/etb.md) — bulk density, specific heat of foods/liquids/solids/water, density, pH, storage conditions, and water content; each an enum of its materials with table values (metric) stored as TSVs.

- **[FAO ASFIS List of Species for Fishery Statistics Purposes](docs/sources/asfis.md)** (13,965 species items; 2026.1)
  [`ASFIS`](docs/sources/asfis.md) — FAO's aquatic species items (fishes, crustaceans, molluscs, aquatic mammals and plants) with scientific and multilingual common names (EN, FR, ES, AR, ZH, RU), taxonomic hierarchy, ISSCAAP group classification, and NCBITaxon cross-references (86% of species); FoodOn comparison in SSSOM.

- **[USDA What We Eat in America (WWEIA) food categories](docs/sources/usda_wweia.md)** (survey cycle 2021-2023; older cycles optional)
  [`USDA_WWEIA`](docs/sources/usda_wweia.md) — `USDA_WWEIA_Food_Category`: the food categories that every NHANES food code is sorted into, hierarchical from group through subgroup to category, with optional older survey cycles.

- **[EFSA FoodEx2 food classification](docs/sources/efsa_foodex2.md)** (4,581 food list terms + 29 facets; MTX 17.2)
  [`EFSA_FOODEX2`](docs/sources/efsa_foodex2.md) — EFSA's FoodEx2 (revision 2) MTX catalogue: `FOODEX2_FOOD`, the food list in the exposure hierarchy, and one enum per facet (`FOODEX2_F01_Source`, `FOODEX2_F28_Process`, ...); scope notes as descriptions, implicit facets and catalogue codes as annotations, FAO 3-alpha codes as exact mappings to ASFIS.

- **[FAO/INFOODS food component identifiers (tagnames)](docs/sources/infoods.md)** (932 tags + 166 derived; 1989 list with 2006, 2010 and BioFoodComp4.0 2017 additions)
  [`INFOODS`](docs/sources/infoods.md) — FAO/INFOODS tagnames (`PROCNT`, `FAT`, `VITC`) as `INFOODS_Component` (under BioFoodComp4.0's component headings) and `INFOODS_Derived_Component`, with recommended UCUM units; USDA SR and FDC nutrients as exact mappings, ChEBI cross-references when a USDA FDC source is configured. FAO copyright, non-commercial reuse.

- **[GS1 food, beverage and tobacco vocabularies](docs/sources/gs1.md)** (GPC Food/Beverage and Tobacco/Cannabis bricks with their attributes; Web Vocabulary 1.16 food properties, nutrients and code lists)
  [`GS1`](docs/sources/gs1.md) — GS1's Global Product Classification as `GS1_FBT` (segment > family > class > brick, storage state from the brick name) and `GS1_FBT_Attribute` (attribute types with their values); from the GS1 Web Vocabulary, `GS1_Nutrient`, `GS1_FBT_Relation` (food properties under the class they apply to) and one enum per code list, plus a LinkML slot per food property and a class per GS1 class.

- **[NOVA food classification](docs/sources/nova.md)** (4 groups; Monteiro et al. 2019)
  [`NOVA`](docs/sources/nova.md) — The four NOVA groups of foods by the extent and purpose of their industrial processing, with descriptions and examples written from the authors' papers, Open Food Facts tags as exact mappings and names in 33 languages as locale extensions.

- **[Open Food Facts taxonomies](docs/sources/open_food_facts.md)** (34 taxonomies, 32,155 entries; openfoodfacts-server 2026-12-29)
  [`OFF`](docs/sources/open_food_facts.md) — the taxonomy files of the Open Food Facts server repository, one enum per file (`OFF_Categories`, `OFF_Ingredients`, `OFF_Additives`, `OFF_Allergens`, `OFF_Labels`, `OFF_NOVA_Groups`, `OFF_Food_Groups`, `OFF_Packaging_Materials`, ...); multilingual names and synonyms; Wikidata, FoodEx2, GPC and USDA SR Legacy codes as mappings; a slot per OFF product field and an `OFFProduct` class. ODbL.

- **[FoodOn Reference Ingredients](docs/sources/foodon_reference.md)** (~3,900 FoodOn terms)
  [`FOODON_REF`](docs/sources/foodon_reference.md) — FoodOn's edit file and imports as the hub for food reference sources: `FOODON_Reference_Food` (FoodOn terms that USDA FDC foods and ETB rows map to, under their FoodOn parents) and `FOODON_FDC_Map` (the FoodOn/USDA mapping sheet keyed by FoodOn term); matches every ETB row and every USDA food to FoodOn, keeping curated results in SSSOM lookup files. Needs the USDA_FDC and ETB sources.

- **[FoodOn reference tables](docs/sources/foodon_tables.md)** (food: ~4,800 rows, ~900 with a FoodOn id; non-food: ~570 rows)
  [`reference_table:`](docs/sources/foodon_tables.md) — An option of the FoodOn reference ingredients source: tables of reference values joined on FoodOn, built from USDA FDC and ETB data; rows keyed by FoodOn, ETB, and NDB identifiers; columns chosen by variable with source precedence, min/max or midpoint, and inheritance from FoodOn parents; a provenance table and a glossary are included. The non-food table covers ETB rows that are not food.

- **[US Code of Federal Regulations Title 21](docs/sources/us_cfr.md)** (262 food sections by default)
  [`US_CFR`](docs/sources/us_cfr.md) Title 21 — Food and Drugs CFR sections; also listed under [Regulatory](#regulatory).

[↑ Index](#table-of-contents)

### Health

- **[LOINC (HL7 clinical terminology)](docs/sources/loinc.md)** (varies by entry)
  [`LOINC`](docs/sources/loinc.md) (listing page), [`LOINCCodeSystem`](docs/sources/loinc.md) (single code system), [`LOINCValueSet`](docs/sources/loinc.md) (~1,400 typical) — HL7 LOINC clinical observation, lab test, and measurement code systems and value sets.

- **[SNOMED CT (via OLS4)](docs/sources/snomed.md)** (350,000+ terms, subtree on request)
  [`SNOMED CT`](docs/sources/snomed.md) → `OntologyAPI` — Comprehensive clinical health terminology covering diseases, procedures, findings, and anatomy.

- **[SNOMED CT (RF2 release files)](docs/sources/snomed_ct.md)** (NCPT: ~1,700 refset members; branches on request)
  [`SNOMED_CT`](docs/sources/snomed_ct.md) — Stand-alone SNOMED CT source read from RF2 release files downloaded through MLDS under a SNOMED CT Affiliate Licence (free in Canada through Canada Health Infoway). Components: the Nutrition Care Process Terminology (NCPT) reference set as `SNOMED_CT_NCPT_Intervention`, `_Diagnosis`, `_Assessment`, `_Environment` (split by SNOMED hierarchy), `_Substance` (nutrients, foods and supplements), and `_Focus`; any SNOMED branch as an enum with Causative agent values; and other simple refsets (e.g. pan-Canadian value sets); Canadian French as a locale.

[↑ Index](#table-of-contents)

### Regulatory

- **[US Code of Federal Regulations](docs/sources/us_cfr.md)** (Title 21: 8,422 sections; 262 food sections by default)
  [`US_CFR`](docs/sources/us_cfr.md) — One CFR title for a given date, from the eCFR API: title > chapter > subchapter > part > subpart > section hierarchy; branches selectable by config; sections with a lookup-table row get a plain-language definition and exact wording. Title 21 (Food and Drugs) is also listed under [Food](#food).

[↑ Index](#table-of-contents)

### Census

- **[Statistics Canada Classifications](docs/sources/statcan.md)** (varies, ~20–7,000+ per classification)
  [`STATCAN`](docs/sources/statcan.md) — Classification variable with hierarchical codes from the IMDB concepts portal.

- **[Statistics Canada Standard Geographical Classification 2021](docs/sources/statcan_sgc.md)** (~5,500 SGC units; +variants)
  [`STATCAN_SGC`](docs/sources/statcan_sgc.md) — Regions, provinces and territories, census divisions and census subdivisions, with optional variant units (economic regions, North/South, statistical area classification, census agricultural regions).

- **[Statistics Canada Census Dictionary Tables](docs/sources/statcan_table.md)** (typically <100 terms)
  [`STATCAN_TABLE`](docs/sources/statcan_table.md) — Reference tables such as province/territory abbreviations.

- **[US Census Bureau Geographic Areas](docs/sources/uscensus_geo.md)** (~3,300 by default; ~240,000 block groups when fully added)
  [`USCENSUS_GEO`](docs/sources/uscensus_geo.md) — GEOID codes and names from the cartographic boundary file attribute tables: nation > region > division > state > county > county subdivision, tract > block group; places, districts, CBSAs, CSAs and AIANNH in their own groups, with linkage to metro areas and congressional districts. No polygons.

[↑ Index](#table-of-contents)

### Geographic

- **[ISO 3166-2 Country Subdivisions](docs/sources/iso_country.md)** (~14 per country, 5,400+ all countries)
  [`ISO_COUNTRY`](docs/sources/iso_country.md) — First-level country subdivisions (provinces, states, territories) fetched via Wikidata SPARQL; grouped by type when two or more distinct types exist.

- **[GeoNames (geopolitical vocabulary)](docs/sources/geonames_geowiki.md)** (varies: ~250 countries, ~4,000 ADM1, ~40,000 ADM2)
  [`GeoNamesCountries`, `GeoNamesADM1`, `GeoNamesADM2`, `GeoNamesADM34`, `GeoNamesSettlement`](docs/sources/geonames_geowiki.md) — Flat-file downloads (CC-BY 4.0); scales to global ADM1/ADM2 without API rate limits.

- **[GeoWiki / Wikidata (geopolitical vocabulary)](docs/sources/geonames_geowiki.md)** (varies: ~250 countries, ~4,000 ADM1)
  [`GeoWikiCountries`, `GeoWikiADM1`, `GeoWikiADM2`, `GeoWikiSettlement`, `GeoWikiFirstNations`, `GeoWikiOcean`, `GeoWikiWaterbody`, `GeoWikiCountryWaters`](docs/sources/geonames_geowiki.md) — Wikidata SPARQL (CC0); richer semantic interoperability (multilingual labels, ISO codes, GeoNames crosslinks). Includes per-country Indigenous nations and bands (`GeoWikiFirstNations`) and water bodies — oceans, international waterbodies, and per-country rivers and lakes.

- **[Postal codes](docs/sources/postal_code.md)** (Canada: ~1,650 forward sortation areas by default)
  [`POSTAL_CODE`](docs/sources/postal_code.md) — A country's postal codes from GeoNames' postal code files (CC BY) and, for Canada, Statistics Canada's 2021 census FSA list (Open Licence): `POSTAL_CODE_CA` has forward sortation areas under postal districts, with provinces and places as cross-references to `STATCAN_SGC` or a GeoWiki source. Full six-character codes (`POSTAL_CODE_CA_FULL`) are opt-in.

- **[Statistics Canada Standard Geographical Classification 2021](docs/sources/statcan_sgc.md)** (~5,500 SGC units; +variants)
  [`STATCAN_SGC`](docs/sources/statcan_sgc.md) — Canadian census geography hierarchy: regions, provinces and territories, census divisions and census subdivisions, with optional variant units (economic regions, North/South, SAC, CAR). Also listed under [Census](#census).

- **[US Census Bureau Geographic Areas](docs/sources/uscensus_geo.md)** (~3,300 by default; ~240,000 block groups when fully added)
  [`USCENSUS_GEO`](docs/sources/uscensus_geo.md) — GEOID codes and names from US cartographic boundary files: nation > region > division > state > county hierarchy; places, districts, CBSAs, CSAs, and AIANNH in their own groups, with linkage to metro areas and congressional districts. No polygons. Also listed under [Census](#census).

[↑ Index](#table-of-contents)

### General

- **[CRediT (Contributor Roles Taxonomy)](docs/sources/credit.md)** (14 roles)
  [`CRediT`](docs/sources/credit.md) — 14-role contributor roles taxonomy for scholarly output attribution, published on Zenodo as a PDF.

- **[FreeText (Claude AI extraction)](docs/sources/freetext.md)** (varies)
  [`FreeText`](docs/sources/freetext.md) — Claude API extraction of picklist enumerations from any human-readable source: URL, inline text, plain-text file, or PDF; useful when no structured vocabulary file exists.

- **[LinkML schema](docs/sources/linkml.md)** (varies by source)
  [`LinkML`](docs/sources/linkml.md) — YAML schema containing one or more named enumerations with permissible values.

- **[Library of Congress Classification](docs/sources/loc_classification.md)** (~6,600 terms)
  [`LOC_CLASSIFICATION`](docs/sources/loc_classification.md) — Subject heading hierarchy spanning all academic disciplines, useful for general topic or domain picklists.

- **[OBO Ontologies (ENVO, GO, UBERON, ...)](docs/sources/obo_ontologies.md)** (varies, 1,000–40,000+)
  [`OntologyAPI`](docs/sources/obo_ontologies.md) — Open Biological and Biomedical Ontologies covering environments, gene functions, anatomical structures, and more.

- **[OWL ontology](docs/sources/owl.md)** (varies by ontology)
  [`OWL`](docs/sources/owl.md) — Web Ontology Language file defining a class hierarchy with properties and formal logical relationships.

[↑ Index](#table-of-contents)

---

## Quick-start workflow

**Note that some terminals access python as "python3". ALSO, term_harvester.py needs to be run within the context of the folder you want to generate schema.yaml in. If term_harvester.py location is not set in the shell environment then you will need to reference it using a relative path to the DataHarmonizer script/ folder, e.g. `python ../../../script/menu_manager/term_harvester.py`.**

Install dependencies before first use — see [Python code notes](#python-code-notes).

**term_harvester.py looks for `config.yaml` in the current directory by default.  Use `-i`/`--input` to specify a different configuration folder.**

```bash
# 1. Add sources — -a accepts shorthands, full URLs, or local files:

# Shorthand: US Code of Federal Regulations Title 21 (food sections by default)
python term_harvester.py -a US_CFR

# Shorthand: FAO ASFIS aquatic species list (fishes, crustaceans, molluscs, ...)
python term_harvester.py -a ASFIS

# Shorthand: USDA WWEIA food categories (FDC survey zip + ARS category table)
python term_harvester.py -a WWEIA

# Shorthand: EFSA FoodEx2 food classification (exposure hierarchy + facets)
python term_harvester.py -a EFSA_FOODEX2

# Shorthand: FAO/INFOODS food component identifiers (tagnames)
python term_harvester.py -a INFOODS

# Shorthand: USDA FNDDS survey foods (newest FDC survey release; or a saved zip)
python term_harvester.py -a USDA_FNDDS

# Shorthand: GS1 Web Vocabulary food properties; then a GPC JSON saved from the GPC browser
python term_harvester.py -a GS1
python term_harvester.py -a "GPC as of November 2026 v20261130 GB.json"

# Shorthand: NOVA food processing groups (names in other languages from Open Food Facts)
python term_harvester.py -a NOVA

# Shorthand: Open Food Facts taxonomies (categories, ingredients, additives, labels, ...)
python term_harvester.py -a OFF

# Shorthand: Canadian postal codes (forward sortation areas), places linked
# to census subdivisions through STATCAN_SGC (and Wikidata through
# GeoWiki_Settlement_CA) when those sources are in the config
python term_harvester.py -a POSTAL_CODE

# Shorthand: Canadian provinces and territories from Wikidata
python term_harvester.py -a GeoWiki_ADM1_CA

# Shorthand: Canadian populated places (settlements) from Wikidata
python term_harvester.py -a GeoWiki_Settlement_CA

# Full URL: MIxS soil and environmental sample schema (LinkML)
python term_harvester.py -a https://raw.githubusercontent.com/GenomicsStandardsConsortium/mixs/refs/heads/main/src/mixs/schema/mixs.yaml

# 2. Process sources into sources/*.yaml (fills prefix dicts into config.yaml)
python term_harvester.py -c

# 3. Build schema.yaml (syncs enums and prefixes from all sources)
python term_harvester.py -b

# Full refresh in one line:
python term_harvester.py -f all -c -b
```

### Command reference

Full documentation for all CLI flags: `-i`, `-a`, `--free_text`, `-f`, `-c`, `-b`, `-l`, `-r`, `--search`.

See [docs/sources/command_reference.md](docs/sources/command_reference.md) for the complete reference.

[↑ Index](#table-of-contents)

---

## FreeText

`FreeText` uses Claude AI to extract picklist enumerations from any human-readable
source — a URL to an HTML page or PDF, a local `.txt` or `.pdf` file, or even a
short inline topic string.  Pass a URL with `-a` and Term Harvester auto-detects
the content type, fetches the document, and sends up to 10,000 characters to
Claude for extraction; anchor fragments (`#text=phrase`, `#page=N`) scope the
extraction window to the relevant passage in long documents.  Add `--free_text`
to supply the extraction text directly (useful when the URL is a citation only),
or supply just a short topic phrase to generate a plausible placeholder enum from
Claude's training knowledge.  Claude can return multiple distinct enumerations
from a single passage in one call — a field-book page describing brittleness,
fluidity, and smeariness yields three separate enums stored under one source key.
Because LLM output is non-deterministic, FreeText sources are excluded from bulk
`-f all` and `-c` runs and must be regenerated explicitly with `-c [key]`,
followed by manual diff review before rebuilding.

See [docs/sources/freetext.md](docs/sources/freetext.md) for full documentation,
input forms, anchoring, and config details.

[↑ Index](#table-of-contents)

## Term Search

`--search` gives direct access to the cumulative vocabulary of a Term Harvester
configuration through a smart text search engine — no need to build
`schema.yaml` first.  It handles morphological variants automatically, so
searching `drainage` also finds *"Drained"* and *"Excessively Drained"*.
Adding `--ai` extends this with synonymy search: Claude generates
vocabulary-aware synonyms for the query before it runs, catching terms that
share the concept but not the exact keywords.

See [docs/sources/term_search.md](docs/sources/term_search.md) for full usage, structured queries, and output format details.

[↑ Index](#table-of-contents)

---

## Harvester Configuration

Term Harvester is designed to work across multiple independent project folders,
each with its own `config.yaml` that assembles a tailored vocabulary
for that project's needs.  A configuration names which vocabulary sources to
include, what branches of a hierarchy to keep or exclude (e.g. only the food
subchapters of the US CFR, or a specific subtree of AGROVOC), and where
available, which language(s) to surface — sources such as AGROVOC, CSSC,
CANSIS, STATCAN, and GeoNames carry bilingual EN/FR labels that flow through
to the assembled schema.  Source-specific options extend this further: for
example, GeoWiki settlements can include historical place names (cities that no
longer exist or were renamed) alongside current ones, controlled by a `minus`
status filter in the config.

See [docs/sources/harvester_config.md](docs/sources/harvester_config.md) for the full reference.

[↑ Index](#table-of-contents)

---

## SSSOM ontology mappings

Term Harvester writes and reads SSSOM (Simple Standard for Sharing Ontology Mappings) files
for cross-vocabulary mappings.  GeoNames and GeoWiki sources generate companion SSSOM files
automatically during `-c`; the `-s` / `--sssom` flag applies a SSSOM file to `schema.yaml`.

See [docs/sources/sssom.md](docs/sources/sssom.md) for predicate mappings and details.

[↑ Index](#table-of-contents)

---

## Python code notes

Installation, optional dependencies, API key setup, and module structure.

See [docs/sources/python_notes.md](docs/sources/python_notes.md) for the full reference.

[↑ Index](#table-of-contents)
