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
  [`TDWG_DWC_Simple`](docs/sources/darwin_core.md) — TDWG flat, standard representation of biodiversity occurrence data with 224 field slots across 10 sections and four closed controlled-vocabulary enumerations. (URL matches `tdwg_dwc_simple.xsd` or `tdwg-dwc-simple.xsd`, pre-download)

[↑ Index](#table-of-contents)

### Soil and Agriculture

- **[AgriFoodData Canada](docs/sources/agrifoodca.md)** (~400 terms)  
  [`AgriFoodCA`](docs/sources/agrifoodca.md) — Bilingual (EN/FR) agricultural picklist CSVs; add an entire GitHub directory or a single CSV file. (GitHub directory URL for `agrifooddatacanada/picklists_for_schemas`, pre-download; or CSV with first row matching `,title,description,keywords,source`, content-based)

- **[AGROVOC](docs/sources/agrovoc.md)** (~40,000 terms, subtree on request)  
  [`AGROVOC`](docs/sources/agrovoc.md) → `OntologyAPI` — FAO multilingual agricultural thesaurus covering farming, food, fisheries, and natural resources. (URL matches `aims.fao.org/aos/agrovoc/{id}`, pre-download)

- **[CANSIS Glossary of Terms in Soil Science](docs/sources/cansis_glossary.md)** (~830 terms)  
  [`CANSIS_GLOSSARY`](docs/sources/cansis_glossary.md) — Agriculture and Agri-Food Canada soil science glossary with English definitions and French translations. (Exact URL `https://sis.agr.gc.ca/cansis/glossary/`, pre-download)

- **[Canadian System of Soil Classification](docs/sources/cssc.md)** (272 terms)  
  [`CSSC`](docs/sources/cssc.md) — Third Edition, all three taxonomic levels: 10 Soil Orders, ~31 Great Groups, ~231 Subgroups, with EN/FR bilingual labels and descriptions. (URL from `sis.agr.gc.ca/cansis/taxa/cssc3/` — index page or any chapter page)

- **[EPPO Codes and pest lists](docs/sources/eppo.md)** (~99,000 EPPO codes for plants, pests and pathogens; regulated pest lists on request)  
  [`EPPO`](docs/sources/eppo.md) — The European and Mediterranean Plant Protection Organization's EPPO Codes as `EPPO_Plant`, `EPPO_Animal`, `EPPO_Microorganism` and `EPPO_Non_Taxonomic`, keyed `eppo:<code>` (`eppo:SOLTU`, the code's EPPO Global Database page), preferred name as title, Latin synonyms and English common names as `aliases`, other languages as locale extensions, taxonomic parent by `is_a`, deactivated codes `status: obsolete`, NCBITaxon terms as `meaning` by name match; pest lists (EPPO A1/A2, EU, a country's) from the EPPO Global Database API as `EPPO_List_<list>`, pests under the list's sections with their hosts as annotations. EPPO Codes Open Data Licence. (`EPPO` shorthand or an `eppo.int` address for the entry; the EPPO Codes download from data.eppo.int (SQLite, Bayer flat files or XML Access), saved with your free EPPO account, added with `-a <file>`; an `EPPO_API_KEY` for the lists and hosts)

- **[North American Product Classification System Canada](docs/sources/napcs_canada.md)** (900+ terms)  
  [`NAPCSCanada`](docs/sources/napcs_canada.md) — Hierarchical product and service code taxonomy. (CSV content with NAPCS-specific column headers)

- **[USDA NASIS Domain Tables](docs/sources/nasis.md)** (10,000+ terms, ~450 enums)  
  [`NASIS`](docs/sources/nasis.md) — USDA NRCS National Soil Information System domain tables (~450 enumerations) for all categorical soil survey fields. (URL from `nrcs.usda.gov` containing `NASIS` with `.pdf` extension)

- **[Canadian National Soil DataBase](docs/sources/nsdb.md)** (~1,260 combined terms)  
  [`NSDB`](docs/sources/nsdb.md) (~400 terms), [`NSDBSLC`](docs/sources/nsdb.md) (~120 terms), [`NSDBSLT`](docs/sources/nsdb.md) (~370 terms), [`NSDBSNT`](docs/sources/nsdb.md) (~370 terms) — soil name and layer classification tables (NSDB), Soil Landscapes of Canada polygon classifications (SLC), Soil Layer Table with horizon-level property classifications (SLT), and Soil Name Table with soil series and profile data (SNT). (URLs under `sis.agr.gc.ca/cansis/nsdb/`)

- **[USDA NRCS Field Book for Describing and Sampling Soils](docs/sources/nrcs_field_book.md)** (~100 terms, ~15 enums)  
  [`NRCSSoilFieldBook`](docs/sources/nrcs_field_book.md) — Categorical vocabularies for soil observation records: texture, structure, consistency, reaction, drainage, and others (Ver. 4, November 2024). (Manual config entry required; auto-detection via `-a` not yet implemented)

[↑ Index](#table-of-contents)

### Food

- **[USDA FoodData Central](docs/sources/usda_fdc.md)** (~470 nutrients, ~4,330 foods, 8 enums)  
  [`USDA_FDC`](docs/sources/usda_fdc.md) — Foundation Foods CSV release; enumerations: `USDA_FDC_Nutrient` (all FDC nutrients grouped under macronutrient / micronutrient / other food component), `USDA_SR_Nutrient` (the same by legacy SR number), `CDNO_Nutrient` (ChEBI/CDNO view), `USDA_Food_Category` (FDC food categories), `USDA_FDC_Derivation` (derivation codes), `USDA_Single_Taxon_Food` (single-organism foods with FoodOn mappings and ETB table mappings), `USDA_Multi_Component_Food` (multi-component foods named in ETB tables), and `Reference_Variable` (physical variables with UCUM units); also writes Foundation Foods and SR Legacy nutrient, derivation, portion, and household density TSVs into its zip. (URL `fdc.nal.usda.gov/download-datasets`, an `fdc-datasets/FoodData_Central_foundation_food_csv_*.zip` URL, or a local copy; pre-download)

- **[USDA Food and Nutrient Database for Dietary Studies (FNDDS)](docs/sources/usda_fndds.md)** (5,432 foods, 65 nutrients; 2021-2023)  
  [`USDA_FNDDS`](docs/sources/usda_fndds.md) — FNDDS as FoodData Central's survey CSV release: `USDA_FNDDS_Food` (the WWEIA food category menu of the `USDA_WWEIA` source with each FNDDS food, `fndds_food:11111000`, under its category; a one-ingredient food's SR Legacy or Foundation Foods ingredient as an exact mapping; FoodOn terms as exact and broad mappings from a shipped SSSOM file (2,562 foods, 568 exact); codes only in older cycles `status: obsolete`) and `USDA_FNDDS_Portion`; also writes nutrient, portion (with household density) and recipe ingredient TSVs into its zip. Public domain. (`USDA_FNDDS` / `FNDDS` shorthand, an `fdc-datasets/FoodData_Central_survey_food_csv_*.zip` URL, or a saved copy, which also adds `USDA_WWEIA` when missing; pre-download)

- **[Codex Alimentarius General Standard for Food Additives](docs/sources/codex.md)** (~640 terms)  
  [`CODEX`](docs/sources/codex.md) — FAO/WHO listing of all internationally permitted additives by food category. (URL from `fao.org/gsfaonline/docs/` or `fao.org/input/download/standards/4/CXS_192`, pre-download)

- **[EU/UK Food Additive E Numbers](docs/sources/e_numbers.md)** (~580 terms)  
  [`E_NUMBER`](docs/sources/e_numbers.md) — EU/UK food additive E numbers with functional-use annotations, organised by numeric range category, sourced from Wikidata. (URL matches `wikidata.org/wiki/Q207810` or Wikidata SPARQL URL containing `P628`, pre-download)

- **[Engineering ToolBox food property tables](docs/sources/etb.md)** (3–398 materials per table)  
  [`ETB`](docs/sources/etb.md), [`ETB_BD`](docs/sources/etb.md), [`ETB_SHC_Isobaric_Food`](docs/sources/etb.md), [`ETB_SHC_Isobaric_Liquid`](docs/sources/etb.md), [`ETB_SHC_Isobaric_Solid`](docs/sources/etb.md), [`ETB_SHC_Isobaric_Water`](docs/sources/etb.md), [`ETB_DENSITY`](docs/sources/etb.md), [`ETB_PH`](docs/sources/etb.md), [`ETB_STORAGE`](docs/sources/etb.md), [`ETB_WATER`](docs/sources/etb.md) — bulk density, specific heat of foods/liquids/solids/water, density, pH, storage conditions, and water content; each an enum of its materials with table values (metric) stored as TSVs. (URL `www.engineeringtoolbox.com/` for any table page, or a saved copy of a table page)

- **[FAO ASFIS List of Species for Fishery Statistics Purposes](docs/sources/asfis.md)** (13,965 species items; 2026.1)  
  [`ASFIS`](docs/sources/asfis.md) — FAO's aquatic species items (fishes, crustaceans, molluscs, aquatic mammals and plants) keyed by their 3-alpha code as a CURIE (`asfis:COD`, prefix FAO's species pages), scientific name as title, English common name in `aliases` and the other languages (fr, es, ar, zh, ru) as locale extensions for the languages the config lists; ASFIS's own hierarchy (functional group > order > family > genus > species, from its taxonomic code) by `is_a`, ISSCAAP groups as `mixins`; NCBITaxon terms as `meaning` (86% of species), with a FoodOn comparison in SSSOM. (`ASFIS` shorthand, the `fao.org/fishery/static/ASFIS/` folder or one of its `ASFIS_sp*.zip` URLs, or a saved copy; pre-download)

- **[USDA What We Eat in America (WWEIA) food categories](docs/sources/usda_wweia.md)** (survey cycle 2021-2023; older cycles optional)  
  [`USDA_WWEIA`](docs/sources/usda_wweia.md) — `USDA_WWEIA_Food_Category`: the WWEIA food categories that every food reported in WWEIA, NHANES (and every FNDDS food code) is sorted into, keyed by their 4-digit number as a CURIE (`wweia:1002`, a term-harvester stub prefix), names from FoodData Central's `wweia_food_category.csv`; group > subgroup > category by `is_a` from ARS's category table PDF (groups and subgroups keyed by name); categories only in older cycles' PDFs kept `status: obsolete`. (`WWEIA` shorthand, ARS's WWEIA Food Categories page, FDC's survey zip URL, or saved copies of the survey zip and the PDF; pre-download)

- **[EFSA FoodEx2 food classification](docs/sources/efsa_foodex2.md)** (4,581 food list terms + 29 facets; MTX 17.2)  
  [`EFSA_FOODEX2`](docs/sources/efsa_foodex2.md) — EFSA's FoodEx2 (revision 2) MTX catalogue: `FOODEX2_FOOD`, the food list in the exposure hierarchy, and one enum per facet (`FOODEX2_F01_Source`, `FOODEX2_F28_Process`, ...); values keyed by term code as a CURIE (`foodex2:A01DJ`, prefix a placeholder for now) `is_a` their parent, a different master-hierarchy parent as `mixins`; scope notes as descriptions, implicit facets and catalogue codes as annotations, FAO 3-alpha codes as `asfis:` exact mappings, deprecated terms `status: obsolete`. (`EFSA_FOODEX2` shorthand, EFSA's data standardisation page, the `openefsa/efsa-catalogues` `MTX.ecf` URL, or a saved `MTX.ecf` / `MTX.xml`; pre-download)

- **[FAO/INFOODS food component identifiers (tagnames)](docs/sources/infoods.md)** (932 tags + 166 derived; 1989 list with 2006, 2010 and BioFoodComp4.0 2017 additions)  
  [`INFOODS`](docs/sources/infoods.md) — FAO/INFOODS tagnames (`PROCNT`, `FAT`, `VITC`) as `INFOODS_Component` (under BioFoodComp4.0's component headings) and `INFOODS_Derived_Component`, keyed `infoods:<TAG>` (stub prefix), description as title, synonyms as `aliases`, recommended unit as UCUM; USDA SR and FDC nutrients as exact mappings from USDA's own Tagname column, ChEBI `meaning` through CDNO when a USDA FDC source is configured; FAO copyright, non-commercial reuse. (`INFOODS` shorthand, FAO's tagnames page or file URLs, or saved `PART1-5.TXT`; the 2006 and 2010 `.xls` lists, no longer at fao.org, from copies of FAO's files in GitHub `nodef/infoods` or saved copies; pre-download)

- **[GS1 food, beverage and tobacco vocabularies](docs/sources/gs1.md)** (GPC Food/Beverage and Tobacco/Cannabis bricks with their attributes; Web Vocabulary 1.16 food properties, nutrients and code lists)  
  [`GS1`](docs/sources/gs1.md) — GS1's Global Product Classification as `GS1_FBT` (segment > family > class > brick, keyed `gpc:<code>`, storage state from the brick name as an annotation) and `GS1_FBT_Attribute` (attribute types with their values); from the GS1 Web Vocabulary, `GS1_Nutrient`, `GS1_FBT_Relation` (the food properties under the class they apply to) and one enum per code list they take (`GS1_AllergenTypeCode`, ...), plus a LinkML slot per food property with its datatype, code-list enum or class as range, and a class per GS1 class; notes on GS1's limits as `comments`. (`GS1` shorthand or a saved `gs1Voc.jsonld`, and a GPC JSON downloaded from the GPC browser; pre-download)

- **[NOVA food classification](docs/sources/nova.md)** (4 groups; Monteiro et al. 2019)  
  [`NOVA`](docs/sources/nova.md) — The four NOVA groups of foods by the extent and purpose of their industrial processing (unprocessed or minimally processed foods, processed culinary ingredients, processed foods, ultra-processed foods), keyed `nova:1` … `nova:4` (stub prefix), with descriptions and examples written from the authors' papers, Open Food Facts' `nova_groups` tags as exact mappings and its names in 33 languages as locale extensions. (`NOVA` shorthand, Open Food Facts' `taxonomies/nova_groups.txt` URL, or a saved copy)

- **[EU food quality schemes](docs/sources/eu_quality_schemes.md)** (PDO, PGI, GI, TSG, optional quality terms, outermost regions, organic labelling; eAmbrosia register, about 3,900 names)  
  [`EU_FOOD_QUALITY_SCHEMES`](docs/sources/eu_quality_schemes.md) — `EU_Food_Quality_Scheme` (the EU schemes and labelling terms, keyed `eu_quality_scheme:PDO` ..., stub prefix, with Open Food Facts label and Wikidata mappings and each language's names as locale extensions), `EU_National_Quality_Term` (a cluster per member state: its names for PDO/PGI/TSG and its own designations such as AOC, Label Rouge, DOCG, DOCa, Prädikatswein, mapped to the EU scheme), and `EU_PDO`, `EU_PGI`, `EU_TSG` (the names registered in eAmbrosia, keyed `eambrosia:<EUGI id>`, under country then product type, cancelled names `status: obsolete`). CC BY 4.0 register data. (`EU_FOOD_QUALITY_SCHEMES` shorthand, an eAmbrosia API URL, or saved API answers)

- **[Open Food Facts taxonomies](docs/sources/open_food_facts.md)** (34 taxonomies, 32,155 entries; openfoodfacts-server 2026-12-29)  
  [`OFF`](docs/sources/open_food_facts.md) — the taxonomy files of the Open Food Facts server repository, one enum per file (`OFF_Categories`, `OFF_Ingredients`, `OFF_Additives`, `OFF_Allergens`, `OFF_Labels`, `OFF_NOVA_Groups`, `OFF_Food_Groups`, `OFF_Packaging_Materials`, ...); values keyed by OFF's canonical tag id as a CURIE (`off_categories:yogurts`, prefix the taxonomy's OFF facet page or a taxonomy API stub), English name as title, synonyms as `aliases`, other languages as locale extensions; `is_a` the first parent, other parents `mixins`, parents in other files `broad_mappings`; Wikidata, FoodEx2, GPC and USDA SR Legacy codes as mappings, references to other taxonomies as annotations of keys, other properties as annotations; a slot per OFF product field (combined fields with `any_of`) and an `OFFProduct` class. ODbL. (`OFF` shorthand, `OFF_BEAUTY` / `OFF_PETFOOD` / `OFF_PRODUCT`, the GitHub `taxonomies` folder URL, or a saved folder or zip)

- **[Wikidata cultivars](docs/sources/wikidata_cultivars.md)** (every plant cultivar Wikidata has an item for; FoodOn's cultivar table as check)  
  [`WIKIDATA_CULTIVARS`](docs/sources/wikidata_cultivars.md) — `WikiData_Cultivars`: Wikidata's cultivars and cultivar groups (instances or subclasses of cultivar Q4886, taxa of rank cultivar, FoodOn's groups) keyed `wd:Q…`, under the taxon each is a cultivar of (taxon > cultivar group > cultivar by `is_a`, NCBITaxon `meaning` on taxa), titles in FoodOn's style (`Solanum lycopersicum 'Black Krim'`); the taxon is found by several routes (parent taxon, subclass of a taxon, a food's taxon, its group, hybrid parents, the label's taxon name) and the route kept as an annotation, cultivars with none under "Cultivar without taxon"; items gone from Wikidata kept `status: obsolete`. Side-products: draft rows for FoodOn's `sssom_taxonomy.tsv` (same columns, ids in its "DRAFT ID" column) and checks of FoodOn's table. CC0. (`WikiData_Cultivars` shorthand, or a zip this source wrote; Wikidata query service, `endpoint:` and a `WIKIDATA_API_KEY` for query-next)

- **[FoodOn Reference Ingredients](docs/sources/foodon_reference.md)** (~3,900 FoodOn terms)  
  [`FOODON_REF`](docs/sources/foodon_reference.md) — FoodOn's edit file and imports as the hub for food reference sources: `FOODON_Reference_Food` (FoodOn terms that USDA FDC foods and ETB rows map to, under their FoodOn parents) and `FOODON_FDC_Map` (the FoodOn/USDA mapping sheet keyed by FoodOn term); matches every ETB row, and every USDA food with no exact FoodOn term in the mapping sheet, to FoodOn and keeps the curated results in SSSOM lookup files. (URL or path ending `foodon-edit.ofn`; needs the USDA_FDC and ETB sources)

- **[FoodOn reference tables](docs/sources/foodon_tables.md)** (food: ~4,800 rows, ~900 with a FoodOn id; non-food: ~570 rows)  
  [`reference_table:`](docs/sources/foodon_tables.md) — An option of the FoodOn reference ingredients source: tables of reference values joined on FoodOn, built with it from the USDA FDC and Engineering ToolBox tables (`Food_Table`, `Non_Food_Table` or any named table): rows keyed by FoodOn id, ETB id and NDB id (exact links only; one row per USDA food), columns chosen by variable (`ref_var:ph`, `usda_fdc_nutrient:1003`, `etb:storage_temperature`, a nutrient group) with source precedence, min/max or midpoint, optional narrow links and inheritance from FoodOn parents; a provenance table names each cell's source, and a glossary gives each column's title, definition, unit and source columns.  The non-food table holds the ETB rows that are not food, with their FoodOn and ChEBI terms.  Written to `sources/FOODON_Reference_Ingredient_Tables.zip`. (`-a FOODON_TABLES` adds the block)

- **[US Code of Federal Regulations food standards](docs/sources/us_cfr.md)** (by default 262 FDA food sections in Title 21, 67 FSIS meat and poultry sections in Title 9, 16 TTB wine, spirits and malt beverage sections in Title 27)
  [`US_CFR`](docs/sources/us_cfr.md) Titles 21, 9 and 27 — food standards of identity and definitions as CFR sections, one enum per title; also listed under [Regulatory](#regulatory). (`US_CFR` and `US_CFR_FOOD` both invoke this bundle)

[↑ Index](#table-of-contents)

### Health

- **[LOINC (HL7 clinical terminology)](docs/sources/loinc.md)** (varies by entry)  
  [`LOINC`](docs/sources/loinc.md) (listing page), [`LOINCCodeSystem`](docs/sources/loinc.md) (single code system), [`LOINCValueSet`](docs/sources/loinc.md) (~1,400 typical) — HL7 LOINC clinical observation, lab test, and measurement code systems and value sets. (URL from `terminology.hl7.org` with `.html` extension, or `.json` file with `resourceType: CodeSystem` or `resourceType: ValueSet`)

- **[SNOMED CT (via OLS4)](docs/sources/snomed.md)** (350,000+ terms, subtree on request)  
  [`SNOMED CT`](docs/sources/snomed.md) → `OntologyAPI` — Comprehensive clinical health terminology covering diseases, procedures, findings, and anatomy. (URL matches `snomed.info/id/{conceptId}`, pre-download)

- **[SNOMED CT (RF2 release files)](docs/sources/snomed_ct.md)** (NCPT: ~1,700 refset members; branches on request)  
  [`SNOMED_CT`](docs/sources/snomed_ct.md) — Stand-alone SNOMED CT source read from RF2 release files you download through MLDS under a SNOMED CT Affiliate Licence (free in Canada through Canada Health Infoway), apart from the OLS4 one.  Components: the Nutrition Care Process Terminology (NCPT) reference set (1303957004) as `SNOMED_CT_NCPT_Intervention`, `_Diagnosis`, `_Assessment`, `_Environment` (split by SNOMED hierarchy), `_Substance` (nutrients, foods and supplements of Direct substance) and `_Focus` (Has focus, Interprets); any branch as `SNOMED_CT_<conceptId>` with each value's Causative agent and an enum of those agents (e.g. infectious diseases `SNOMED_CT:40733004` with their organisms in `SNOMED_CT_40733004_Causative_Agent`); and any other simple refset (e.g. pan-Canadian value sets) as `SNOMED_CT_REFSET_<refsetId>`; keyed `SNOMED:<conceptId>`, Canadian French as a locale. (`SNOMED_CT`, `SNOMED_CT_NCPT`, `SNOMED_CT:<conceptId>` or `SNOMED_CT_REFSET:<refsetId>` shorthand; RF2 zips in `sources/SNOMED_CT/`)

[↑ Index](#table-of-contents)

### Regulatory

- **[US Code of Federal Regulations](docs/sources/us_cfr.md)** (Title 21: 8,422 sections; by default the food sections of Titles 21, 9 and 27)
  [`US_CFR`](docs/sources/us_cfr.md) — One CFR title for a given date, from the eCFR API: title > chapter > subchapter > part > subpart > section hierarchy; branches selectable by config; sections with a lookup-table row get a plain-language definition and exact wording. The `US_CFR` / `US_CFR_FOOD` shorthand adds the food standards bundle (Titles 21, 9 and 27). The food standards are also listed under [Food](#food).

[↑ Index](#table-of-contents)

### Census

- **[Statistics Canada Classifications](docs/sources/statcan.md)** (varies, ~20–7,000+ per classification)  
  [`STATCAN`](docs/sources/statcan.md) — Classification variable with hierarchical codes from the IMDB concepts portal. (URL from `statcan.gc.ca` containing `p3VD.pl` and `Function=getVD`)

- **[Statistics Canada Standard Geographical Classification 2021](docs/sources/statcan_sgc.md)** (~5,500 SGC units; +variants)  
  [`STATCAN_SGC`](docs/sources/statcan_sgc.md) — Regions, provinces and territories, census divisions and census subdivisions by `is_a`, with optional variant units (economic regions, North/South, statistical area classification, census agricultural regions) as further values reached by `mixins`. (The SGC 2021 page `statcan.gc.ca/en/subjects/standard/sgc/2021/...`, or a path to `sgc-cgt-2021-structure-eng.csv`)

- **[Statistics Canada Census Dictionary Tables](docs/sources/statcan_table.md)** (typically <100 terms)  
  [`STATCAN_TABLE`](docs/sources/statcan_table.md) — Reference tables such as province/territory abbreviations. (URL from `www12.statcan.gc.ca/.../ref/dict/tab/index-eng.cfm?ID=`)

- **[US Census Bureau Geographic Areas](docs/sources/uscensus_geo.md)** (~3,300 by default; ~240,000 block groups when fully added)  
  [`USCENSUS_GEO`](docs/sources/uscensus_geo.md) — GEOID codes and names from the cartographic boundary file attribute tables: nation > region > division > state > county > county subdivision, tract > block group by `is_a`; places, districts, CBSAs, CSAs and AIANNH in their own groups; `mixins` to metro areas and congressional districts. No polygons. (`USCENSUS_GEO`, the `census.gov/geo/tiger/GENZyyyy/` folder, a `cb_yyyy_*.zip`, or a folder of them)

[↑ Index](#table-of-contents)

### Geographic

- **[ISO 3166-2 Country Subdivisions](docs/sources/iso_country.md)** (~14 per country, 5,400+ all countries)  
  [`ISO_COUNTRY`](docs/sources/iso_country.md) — First-level country subdivisions (provinces, states, territories) fetched via Wikidata SPARQL; grouped by type when two or more distinct types exist. (Shorthand `ISO_COUNTRY_XX` or full OBP URL `iso.org/obp/ui/#iso:code:3166:XX`; pre-download)

- **[GeoNames (geopolitical vocabulary)](docs/sources/geonames_geowiki.md)** (varies: ~250 countries, ~4,000 ADM1, ~40,000 ADM2)  
  [`GeoNamesCountries`, `GeoNamesADM1`, `GeoNamesADM2`, `GeoNamesADM34`, `GeoNamesSettlement`](docs/sources/geonames_geowiki.md) — Flat-file downloads (CC-BY 4.0) keyed by GeoNames numeric ID (`gnf:` URIs); scales to global ADM1/ADM2 without API rate limits.

- **[GeoWiki / Wikidata (geopolitical vocabulary)](docs/sources/geonames_geowiki.md)** (varies: ~250 countries, ~4,000 ADM1)
  [`GeoWikiCountries`, `GeoWikiADM1`, `GeoWikiADM2`, `GeoWikiSettlement`, `GeoWikiFirstNations`, `GeoWikiOcean`, `GeoWikiWaterbody`, `GeoWikiCountryWaters`](docs/sources/geonames_geowiki.md) — Wikidata SPARQL (CC0) keyed by Wikidata QID (`wd:` URIs); richer semantic interoperability (multilingual labels, ISO codes, GeoNames crosslinks). Includes per-country Indigenous nations and bands (`GeoWikiFirstNations`) and water bodies — oceans, international waterbodies, and per-country rivers and lakes (`GeoWikiOcean`, `GeoWikiWaterbody`, `GeoWikiCountryWaters`).

- **[Postal codes](docs/sources/postal_code.md)** (Canada: ~1,650 forward sortation areas by default)  
  [`POSTAL_CODE`](docs/sources/postal_code.md) — A country's postal codes keyed by the code, from GeoNames' postal code files (CC BY) and, for Canada, Statistics Canada's 2021 census FSA list (Open Licence): `POSTAL_CODE_CA` has forward sortation areas (`K1A`) under Canada Post's postal districts (`K` Eastern Ontario) by `is_a`, provinces (`CA-ON`) and places as `mixins`; places are census subdivisions of `STATCAN_SGC` (`STATCAN_SGC:3506008`, matched by CSD title or SGC place name) or Wikidata settlements of a GeoWiki source (`wd:Q1930`), as the entry `uses:`. Full six-character codes (`POSTAL_CODE_CA_FULL`) are opt-in, since Canada Post licenses the full list. (`POSTAL_CODE`, `POSTAL_CODE_<CC>`, `POSTAL_CODE_<CC>_FULL`, a `download.geonames.org/export/zip/` URL, or a saved GeoNames file; pre-download)

- **[Statistics Canada Standard Geographical Classification 2021](docs/sources/statcan_sgc.md)** (~5,500 SGC units; +variants)  
  [`STATCAN_SGC`](docs/sources/statcan_sgc.md) — Canadian census geography hierarchy: regions, provinces and territories, census divisions and census subdivisions, with optional variant units (economic regions, North/South, SAC, CAR). Also listed under [Census](#census).

- **[US Census Bureau Geographic Areas](docs/sources/uscensus_geo.md)** (~3,300 by default; ~240,000 block groups when fully added)  
  [`USCENSUS_GEO`](docs/sources/uscensus_geo.md) — GEOID codes and names from US cartographic boundary files: nation > region > division > state > county hierarchy by `is_a`; places, districts, CBSAs, CSAs, and AIANNH in their own groups; `mixins` to metro areas and congressional districts. No polygons. Also listed under [Census](#census).

[↑ Index](#table-of-contents)

### General

- **[CRediT (Contributor Roles Taxonomy)](docs/sources/credit.md)** (14 roles)  
  [`CRediT`](docs/sources/credit.md) — 14-role contributor roles taxonomy for scholarly output attribution, published on Zenodo as a PDF. (URL from `zenodo.org/records/{id}` — bare record URL containing "credit", or a `/files/` path containing "credit" and ".pdf")

- **[FreeText (Claude AI extraction)](docs/sources/freetext.md)** (varies)  
  [`FreeText`](docs/sources/freetext.md) — Claude API extraction of picklist enumerations from any human-readable source: URL, inline text, plain-text file, or PDF; useful when no structured vocabulary file exists. (Any HTTP/HTTPS URL passed with `--free_text`, or a local file path / inline string supplied as `--free_text` without a URL)

- **[LinkML schema](docs/sources/linkml.md)** (varies by source)  
  [`LinkML`](docs/sources/linkml.md) — YAML schema containing one or more named enumerations with permissible values. (`.yaml`/`.yml` file that is a dict containing `enums` or `id`)

- **[Library of Congress Classification](docs/sources/loc_classification.md)** (~6,600 terms)  
  [`LOC_CLASSIFICATION`](docs/sources/loc_classification.md) — Subject heading hierarchy spanning all academic disciplines, useful for general topic or domain picklists. (Exact URL `https://www.loc.gov/catdir/cpso/lcco/`)

- **[OBO Ontologies (ENVO, GO, UBERON, ...)](docs/sources/obo_ontologies.md)** (varies, 1,000–40,000+)  
  [`OntologyAPI`](docs/sources/obo_ontologies.md) — Open Biological and Biomedical Ontologies covering environments, gene functions, anatomical structures, and more. (Bare CURIE `ENVO:00010483`, OBO shorthand `ENVO_00010483`, or OBO IRI `http://purl.obolibrary.org/obo/ENVO_00010483`; pre-download, routed to configured API or OLS4)

- **[OWL ontology](docs/sources/owl.md)** (varies by ontology)  
  [`OWL`](docs/sources/owl.md) — Web Ontology Language file defining a class hierarchy with properties and formal logical relationships. (URL extension `.owl`, `.ofn`, `.rdf`, `.ttl`, `.n3`; or file contains RDF/OWL content markers)

[↑ Index](#table-of-contents)

---

## Quick-start workflow

**Note that some terminals access python as "python3". ALSO, term_harvester.py needs to be run within the context of the folder you want to generate schema.yaml in. If term_harvester.py location is not set in the shell environment then you will need to reference it using a relative path to the DataHarmonizer script/ folder, e.g. `python ../../../script/menu_manager/term_harvester.py`.**

Install dependencies before first use — see [Python code notes](#python-code-notes).

**term_harvester.py looks for `config.yaml` in the current directory by default.  Use `-i`/`--input` to specify a different configuration folder.**

```bash
# 1. Add sources — -a accepts shorthands, full URLs, or local files:

# Shorthand: US Code of Federal Regulations Titles 21, 9 and 27 (food sections by default)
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

# Shorthand: EU food quality schemes, national terms and the eAmbrosia register
python term_harvester.py -a EU_FOOD_QUALITY_SCHEMES

# Shorthand: Open Food Facts taxonomies (categories, ingredients, additives, labels, ...)
python term_harvester.py -a OFF

# Shorthand: Wikidata cultivars under their taxa, with draft rows for FoodOn's
# cultivar table (sources/WikiData_Cultivars_sssom_taxonomy.tsv)
python term_harvester.py -a WikiData_Cultivars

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
