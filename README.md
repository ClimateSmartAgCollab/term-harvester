# Term Harvester

**Authors:** Damion Dooley and Claude (Anthropic claude-sonnet-4-6)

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

The term_harvester.py script fetches vocabulary sources, processes them into LinkML enum YAML files, and assembles them into a `schema.yaml` suitable for use with DataHarmonizer.

---

## Table of Contents

- [Overview](#overview)
- [Fields and Picklists (LinkML slots and enumerations)](#fields-and-picklists-linkml-slots-and-enumerations)
- [Quick-start workflow](#quick-start-workflow)
- [Command reference](#command-reference)
  - [Specify configuration folder: `-i`](#specify-configuration-folder--i)
  - Retrieve Sources:
    - [Add a source from a URL: `-a`](#add-a-source-from-a-url--a)
    - [Extract from free text: `--free_text`](#extract-from-free-text---free_text)
    - [Fetch (download) sources: `-f`](#fetch-download-sources--f)
  - Parsing:
    - [Process sources: `-c`](#process-sources--c)
  - Combining:
    - [Build schema.yaml: `-b`](#build-schemayaml--b)
    - [Expand reachable_from source nodes via API: `-l`](#expand-reachable_from-source-nodes-via-api--l)
    - [SSSOM ontology mappings](#sssom-ontology-mappings)
  - Miscellaneous:
    - [Enum report: `-r`](#enum-report--r)
    - [Search for terms: `--search`](#search-for-terms---search)
- [Supported source types and auto-detection](#supported-source-types-and-auto-detection)
- [Example `-a` invocations by source type](#example--a-invocations-by-source-type)
  - [SNOMED CT (via OLS4)](#snomed-ct-via-ols4)
  - [OBO ontology terms (ENVO, GO, UBERON, …)](#obo-ontology-terms-envo-go-uberon-)
  - [AGROVOC](#agrovoc)
  - [LinkML](#linkml)
  - [LOINC CodeSystems and ValueSets](#loinc-codesystems-and-valuesets)
  - [OWL ontologies](#owl-ontologies)
  - [NSDB (National Soil DataBase)](#nsdb-national-soil-database)
  - [Statistics Canada](#statistics-canada)
  - [US Census Bureau geographic areas](#us-census-bureau-geographic-areas-uscensus_geo)
  - [Statistics Canada Census Dictionary tables](#statistics-canada-census-dictionary-tables-statcan_table)
  - [ISO 3166-2 country subdivisions](#iso-3166-2-country-subdivisions-iso_country)
  - [GeoNames and GeoWiki geopolitical vocabularies](#geonames-and-geowiki-geopolitical-vocabularies)
  - [NASIS (USDA NRCS National Soil Information System)](#nasis-usda-nrcs-national-soil-information-system)
  - [NRCS Field Book (field description enumerations)](#nrcs-field-book-field-description-enumerations)
  - [NAPCS Canada](#napcs-canada)
  - [Library of Congress Classification](#library-of-congress-classification-loc_classification)
  - [CRediT (Contributor Roles Taxonomy)](#credit-contributor-roles-taxonomy)
  - [AgriFoodCA picklists](#agrifoodca-picklists)
  - [Darwin Core Simple Record (TDWG\_DWC\_Simple)](#darwin-core-simple-record-tdwg_dwc_simple)
  - [Codex Alimentarius (GSFA food additives)](#codex-alimentarius-gsfa-food-additives-codex)
  - [E Numbers (Wikidata P628)](#e-numbers-wikidata-p628-e_number)
  - [USDA FDC Reference Terms (FoodData Central)](#usda-fdc-reference-terms-fooddata-central-usda_fdc)
  - [Engineering ToolBox food tables](#engineering-toolbox-food-tables-engineers_toolbox-etb)
  - [CANSIS Glossary of Terms in Soil Science](#cansis-glossary-of-terms-in-soil-science-cansis_glossary)
  - [CSSC (Canadian System of Soil Classification)](#cssc-canadian-system-of-soil-classification)
- [FreeText](#freetext)
  - [FreeText source type](#freetext-source-type)
- [Term Search](#term-search)
  - [Basic usage](#basic-usage)
  - [Structured queries (term:description)](#structured-queries-termdescription)
  - [How matching works](#how-matching-works)
  - [`--ai` flag: synonym expansion and AI re-scoring](#--ai-flag-synonym-expansion-and-ai-re-scoring)
  - [Reading the Markdown output](#reading-the-markdown-output)
- [`harvester_config.yaml` — source entry structure](#harvester_configyaml--source-entry-structure)
  - [`minus` — exclude content during `-b` build](#minus--exclude-content-during--b-build)
  - [`include` — restore excluded content, or whitelist-only mode](#include--restore-excluded-content-or-whitelist-only-mode)
  - [`rank` — auto-detected permissible value ordering](#rank--auto-detected-permissible-value-ordering)
  - [`sorted` — alphabetical ordering of unranked permissible values](#sorted--alphabetical-ordering-of-unranked-permissible-values)
  - [`concise` — trim redundant hierarchy nodes during `-b`](#concise--trim-redundant-hierarchy-nodes-during--b)
- [`minus` / `include` processing](#minus--include-processing--which-attributes-apply-to-which-content-types)
- [API configuration](#api-configuration)
  - [OLS4 IRI base auto-detection](#ols4-iri-base-auto-detection)
- [OntologyAPI metadata population](#ontologyapi-metadata-population)
- [SSSOM ontology mappings](#sssom-ontology-mappings)
- [Python code notes](#python-code-notes)
  - [Installation](#installation)
  - [API key setup](#api-key-setup)
  - [Module structure](#module-structure)

---

## Overview

Term Harvester processes authoritative vocabulary sources into a single merged, normalized file in 3 stages:

1. **Source reference vocabulary download**: The objective at this stage is to download a version or snapshot of one or more raw vocabulary documents from a particular source, including API sources. These are usually stored in .zip files, one for each source. Subsequent stages of work are only done on the local source document materials.
    - The `--add` and `--fetch` options apply here. The `--add` action sets up an initial configuration file entry for the added source, which can subsequently be manually adjusted. `--fetch` just re-downloads documents according to an existing configuration.
    - Typically raw PDF, HTML, OWL or other textual documents are retrieved; API results are also included.
    - In the case where free-text live (AI account) LLM parsing of an online document section is required, a relevant 10,000 character document segment is extracted and stored (as `extracted_text.txt`).

2. **Source local document parsing**: The objective here is to parse a source's local documents into a normalized [LinkML](https://linkml.io) YAML source format according to the particular configuration and document requirements of the source. Work on refining and validating exactly what terms are parsed occurs here. As well, this enables bringing new parsing algorithms to stage 1 captured documents.

3. **Merging of sources**: The `--build` parameter causes all sources or a given source to be merged into a single output LinkML `schema.yaml` file where extra include/exclude term filtering occurs, and where mappings via SSSOM tables can be included.

Stage 3 yields a normalized format of reference vocabularies which can then be transformed into the format (and locale) required by an agency or project's network and database infrastructure. A demonstration of this post-processing is given in the Term Harvester [examples/agrifoodca/postharvest.py](https://github.com/ClimateSmartAgCollab/term-harvester/blob/main/examples/agrifoodca/postharvest.py) script (see [readme](https://github.com/ClimateSmartAgCollab/term-harvester/blob/main/examples/README_agrifoodca.md)).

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

---

## Quick-start workflow

**Note that some terminals access python as "python3". ALSO, term_harvester.py needs to be run within the context of the folder you want to generate schema.yaml in. If term_harvester.py location is not set in the shell environment then you will need to reference it using a relative path to the DataHarmonizer script/ folder, e.g. `python ../../../script/menu_manager/term_harvester.py`.**

Install dependencies before first use — see [Python code notes](#python-code-notes).

**term_harvester.py looks for `config.yaml` in the current directory by default.  Use `-i`/`--input` to specify a different configuration folder.**

```bash
# 1. Add sources (auto-detects type, downloads, adds to harvester_config.yaml)
python term_harvester.py -a https://example.org/some-valueset.json

# 2. Process sources into sources/*.yaml (fills prefix dicts into harvester_config.yaml)
python term_harvester.py -c

# 3. Build schema.yaml (syncs enums and prefixes from all sources)
python term_harvester.py -b

# Full refresh in one line:
python term_harvester.py -f all -c -b
```

One strategy with a new menu management installation is to pick a few libraries that you know contain enumerations / picklists useful in a project.  So for example, the MIxS specification which includes soil and other sample data fields:
python term_harvester.py -a https://raw.githubusercontent.com/GenomicsStandardsConsortium/mixs/refs/heads/main/src/mixs/schema/mixs.yaml


---

## Command reference

### Specify configuration folder: `-i`

```bash
python term_harvester.py -i path/to/myproject/ -f all -c -b
python term_harvester.py --input examples/agrifoodca/ -r
```

Points term_harvester.py at a different configuration folder instead of the
current directory.  The folder must contain (or will have created on first
`-a`) a `config.yaml` file.  All commands (`-a`, `-f`, `-c`, `-b`, `-d`,
`-l`, `-r`, `-s`) read from and write to that folder.  Useful when working on
multiple independent schemas, or when running term_harvester.py from outside
the project folder.

---

### Retrieve Sources:

#### Add a source from a URL: `-a`

Auto-detects the source type, downloads the file, adds an entry to
`harvester_config.yaml`, and runs initial processing.

```bash
python term_harvester.py -a https://example.org/some-valueset.json
```

**Any `-a` URL that resolves to an HTML page, PDF, or plain-text document
automatically invokes the FreeText (Claude) extraction engine** — the document
is fetched and sent to Claude with no extra flags needed:

```bash
python term_harvester.py -a 'https://example.org/article'
```

Add an anchor fragment to scope the extraction window to a specific passage or
page (strongly recommended for long documents — see [Anchoring the extraction
window](#anchoring-the-extraction-window)):

```bash
python term_harvester.py -a 'https://example.org/article#text=lodging scale'
```

To supply the extraction text yourself instead of having it fetched from the
URL, use `--free_text` (see below).  The URL then becomes a citation only.

---

#### Extract from free text: `--free_text`

Used with `-a` as the explicit alternative to URL-based fetching: provide the
text (inline string, `.txt`, or `.pdf`) that Claude should extract
enumerations from.  The URL is stored as the citation; its document is **not**
used as Claude's extraction input.  See the dedicated [FreeText source
type](#freetext-source-type) section for full usage, file-input support, and
API key setup.

---

#### Fetch (download) sources: `-f`

Re-download source files for sources already in `harvester_config.yaml`.

```bash
python term_harvester.py -f all          # fetch every source in harvester_config.yaml
python term_harvester.py -f KEY1 KEY2    # fetch only the named source(s)
python term_harvester.py -c KEY -f       # fetch only the source(s) listed with -c
python term_harvester.py -f              # no-op; prints reminder to use -f all or -c
```

---

### Parsing:

#### Process sources: `-c`

```bash
python term_harvester.py -c                   # process all sources
python term_harvester.py -c linkml_valuesets  # process one source by key
```

Reads each fetched source file, generates or updates `sources/{key}.yaml`, and
stores the resulting prefix dict in `harvester_config.yaml`.

---

### Combining:

#### Build schema.yaml: `-b`

Create or update `schema.yaml` with the LinkML top-level structure, enums, and
prefixes drawn from all sources in `harvester_config.yaml`.

```bash
python term_harvester.py -b
```

On creation, populates default values.  On update, only adds missing keys —
existing values are preserved.  Syncs enums from each source's YAML file and
syncs prefixes from all sources stored in `harvester_config.yaml`.

When `-b` detects that an enum present in `schema.yaml` is no longer in its
source file, it reports the enum key rather than deleting it automatically.
This gives the operator the opportunity to manually review whether the menu
item should be removed or retained.

---

#### Expand reachable_from source nodes via API: `-l`

Always operates on `schema.yaml`; run after `-b`.

```bash
python term_harvester.py -l                              # expand all enums with reachable_from.source_nodes
python term_harvester.py -l linkml_valuesets             # expand enums imported_from a named source
python term_harvester.py -l MyBiomeEnum                  # expand one enum by name
python term_harvester.py -l linkml_valuesets MyBiomeEnum # mix source key and enum name
```

The API used for each ontology prefix is determined by the `apis` block in
`harvester_config.yaml` (see [API configuration](#api-configuration) below).
OLS4 is the default fallback.  BioPortal requires an `apikey` under
`apis > bioportal > type > rest > apikey`.

> **Known limitation:** `-l` currently assumes `subClassOf` object property
> traversal when expanding `reachable_from.source_nodes`.  Dynamic enumeration
> of other relationship types (e.g. `partOf`, `hasPart`) has not yet been
> implemented.

---

### Miscellaneous:

#### Enum report: `-r`

```bash
python term_harvester.py -r     # space-padded output
python term_harvester.py -r -t  # tab-delimited output
```

Generates a report of enum keys, titles, `source_domain`, and `source_schema`
for all sources in `harvester_config.yaml`.  Can be run at any stage to inspect what
is configured.

---

#### Search for terms: `--search`

Search for terms and enumerations across all sources that have been processed
with `-c`.

```bash
# Plain-text report (default)
python term_harvester.py --input myconfig.yaml --search 'soil acidity'

# Markdown table, redirected to a file
python term_harvester.py --input myconfig.yaml --format markdown --search 'soil acidity' > results.md

# Structured query — text after ':' is a description for API/AI context only
python term_harvester.py --input myconfig.yaml --search 'excess drainage:a soil drainage classification'

# AI-assisted: synonym expansion + AI re-scoring
python term_harvester.py --input myconfig.yaml --format markdown --ai --search 'soil acidity' > results.md
```

Results are ranked by relevance using a local FTS5 full-text index (built
during `-c`) combined with optional API and AI scoring.  See
[Term Search](#term-search) for full details.

---

Check source section for details on command line configuration.

## Supported source types and auto-detection

| Detected as | Description |
|---|---|
| **Biodiversity** | |
| [`TDWG_DWC_Simple`](#darwin-core-simple-record-tdwg_dwc_simple)<br>224 slots, 4 enums | TDWG Darwin Core Simple Record — a flat, standard representation of biodiversity occurrence data with 224 field slots across 10 sections and four closed controlled-vocabulary enumerations.<br>(URL matches `tdwg_dwc_simple.xsd` or `tdwg-dwc-simple.xsd`, pre-download) |
| **Agricultural** | |
| [`AgriFoodCA`](#agrifoodca-picklists)<br>~400 terms | AgriFoodData Canada bilingual (EN/FR) agricultural picklist CSVs; add an entire GitHub directory or a single CSV file.<br>(GitHub directory URL for `agrifooddatacanada/picklists_for_schemas`, pre-download; or CSV with first row matching `,title,description,keywords,source`, content-based) |
| [`AGROVOC`](#agrovoc) → `OntologyAPI`<br>~40,000 terms (subtree on request) | FAO multilingual agricultural thesaurus covering farming, food, fisheries, and natural resources (~40 000 concepts).<br>(URL matches `aims.fao.org/aos/agrovoc/{id}`, pre-download) |
| [`CANSIS_GLOSSARY`](#cansis-glossary-of-terms-in-soil-science-cansis_glossary)<br>~830 terms | Agriculture and Agri-Food Canada glossary of soil science terms with English definitions and French translations.<br>(Exact URL `https://sis.agr.gc.ca/cansis/glossary/`, pre-download) |
| [`CSSC`](#cssc-canadian-system-of-soil-classification)<br>272 terms | Canadian System of Soil Classification (Third Edition), all three taxonomic levels in a single hierarchical enumeration: 10 Soil Orders, ~31 Great Groups, ~231 Subgroups, with EN/FR bilingual labels and descriptions.<br>(URL from `sis.agr.gc.ca/cansis/taxa/cssc3/` — index page or any chapter page) |
| [`NAPCSCanada`](#napcs-canada)<br>900+ terms | North American Product Classification System Canada with a hierarchical product and service code taxonomy.<br>(CSV content with NAPCS-specific column headers) |
| [`NASIS`](#nasis-usda-nrcs-national-soil-information-system)<br>10,000+ terms (~450 enums) | USDA NRCS National Soil Information System domain tables (~450 enumerations) for all categorical soil survey fields.<br>(URL from `nrcs.usda.gov` containing `NASIS` with `.pdf` extension) |
| [`NSDB`](#nsdb-national-soil-database)<br>~400 terms | Combined Canadian National Soil DataBase soil name and layer classification tables.<br>(URL matches `sis.agr.gc.ca/cansis/nsdb/soil` prefix) |
| [`NSDBSLC`](#nsdb-national-soil-database)<br>~120 terms | Canadian National Soil DataBase Soil Landscapes of Canada polygon-level classification data.<br>(URL matches `sis.agr.gc.ca` + `/nsdb/slc/`) |
| [`NSDBSLT`](#nsdb-national-soil-database)<br>~370 terms | Canadian National Soil DataBase Soil Layer Table with horizon-level soil property classifications.<br>(URL contains `/slt/` under the NSDB soil domain) |
| [`NSDBSNT`](#nsdb-national-soil-database)<br>~370 terms | Canadian National Soil DataBase Soil Name Table with soil series classification and profile data.<br>(URL contains `/snt/` under the NSDB soil domain) |
| **Human and animal health** | |
| [`CODEX`](#codex-alimentarius-gsfa-food-additives-codex)<br>~640 terms | FAO/WHO Codex General Standard for Food Additives listing all internationally permitted additives by food category.<br>(URL from `fao.org/gsfaonline/docs/` or `fao.org/input/download/standards/4/CXS_192`, pre-download) |
| [`E_NUMBER`](#e-numbers-wikidata-p628-e_number)<br>~580 terms | EU/UK food additive E numbers with functional-use annotations, organised by numeric range category, sourced from Wikidata.<br>(URL matches `wikidata.org/wiki/Q207810` or Wikidata SPARQL URL containing `P628`, pre-download) |
| [`USDA_FDC`](#usda-fdc-reference-terms-fooddata-central-usda_fdc)<br>~470 nutrients | USDA FoodData Central Foundation Foods CSV release; enumerations built from its tables, `USDA_FDC_Nutrient` (all FDC nutrients grouped under macronutrient / micronutrient / other food component), `USDA_SR_Nutrient` (the same nutrients by legacy SR nutrient number), `CDNO_Nutrient` (ChEBI/CDNO view), `USDA_Food_Category` (FDC food categories), `USDA_FDC_Derivation` (FDC's nutrient value derivation codes under their sources), `USDA_Single_Taxon_Food` (single-organism SR Legacy and Foundation foods with FoodOn mappings, from the FoodOn / USDA mapping sheet, and Engineering ToolBox bulk density, specific heat, pH and water content mappings), `USDA_Multi_Component_Food` (multi-component foods such as mayonnaise that a reference table names) and `Reference_Enumeration` (the physical variables of the reference data tables, with UCUM units); also writes Foundation Foods and SR Legacy nutrient tables, analytic and derived values apart, each with a derivation code table (`USDA_FF_Analytic_Nutrients`, `USDA_FF_Derived_Nutrients`, `USDA_FF_Derivation`, and the same for `USDA_SR`), the USDA Nutrient Retention Factor table (`USDA_NRF`), and FDC portion tables (`USDA_FF_Portions`, `USDA_SR_Portions`: household measures with gram weights, and the volume and household density of volume measures) into its zip.<br>(URL `fdc.nal.usda.gov/download-datasets`, an `fdc-datasets/FoodData_Central_foundation_food_csv_*.zip` URL, or a local copy of that zip; pre-download) |
| [`ETB`, `ETB_BD`, `ETB_SHC_Isobaric_Food`, `ETB_SHC_Isobaric_Liquid`, `ETB_SHC_Isobaric_Solid`, `ETB_SHC_Isobaric_Water`, `ETB_DENSITY`, `ETB_PH`, `ETB_STORAGE`, `ETB_WATER`](#engineering-toolbox-food-tables-engineers_toolbox-etb)<br>3 to 398 materials per table | Engineering ToolBox tables: bulk density, specific heat of foods, liquids, solids and water, density of common products, pH, fruit and vegetable storage conditions and water content, each an enum of its materials, with the table values (metric) stored as TSVs in `sources/ETB.zip`.<br>(URL `www.engineeringtoolbox.com/` for all nine, one of the table page URLs, or a saved copy of a table page) |
| [`FOODON_REF`](#foodon-reference-ingredients-foodon_reference_ingredient-foodon_ref)<br>~3,900 FoodOn terms | FoodOn's edit file and imports as the hub for the food reference sources: `FOODON_Reference_Food` (the FoodOn terms that USDA FDC foods and Engineering ToolBox rows map to, under their FoodOn parents) and `FOODON_FDC_Map` (the FoodOn / USDA mapping sheet keyed by FoodOn term); matches every ETB row to FoodOn and keeps the curated result in an SSSOM file.<br>(URL or path ending `foodon-edit.ofn`; needs the USDA_FDC and ETB sources) |
| [`LOINC`](#loinc-codesystems-and-valuesets)<br>varies by ValueSet | HL7 LOINC listing page covering all available clinical observation, lab test, and measurement code systems and value sets.<br>(URL from `terminology.hl7.org` with `.html` extension — listing page, not a single ValueSet/CodeSystem detail) |
| [`LOINCCodeSystem`](#loinc-codesystems-and-valuesets)<br>varies by CodeSystem | A single HL7 LOINC clinical terminology code system in FHIR JSON format.<br>(`.json` file with `resourceType: CodeSystem`) |
| [`LOINCValueSet`](#loinc-codesystems-and-valuesets)<br>varies by ValueSet (~1,400 typical) | A curated HL7 LOINC subset of clinical codes for a specific use case, in FHIR JSON format.<br>(`.json` file with `resourceType: ValueSet`) |
| [`SNOMED CT`](#snomed-ct-via-ols4) → `OntologyAPI`<br>350,000+ terms (subtree on request) | Comprehensive clinical health terminology covering diseases, procedures, findings, and anatomy.<br>(URL matches `snomed.info/id/{conceptId}`, pre-download) |
| **General** | |
| [`CRediT`](#credit-contributor-roles-taxonomy)<br>14 roles | 14-role contributor roles taxonomy for scholarly output attribution, published on Zenodo as a PDF.<br>(URL from `zenodo.org/records/{id}` — bare record URL containing "credit", or a `/files/` path containing "credit" and ".pdf") |
| [`FreeText`](#freetext-source-type)<br>varies | Claude API extraction of picklist enumerations from any human-readable source: URL, inline text, plain-text file, or PDF; useful when no structured vocabulary file exists.<br>(Any HTTP/HTTPS URL passed with `--free_text`, or a local file path / inline string supplied as `--free_text` without a URL) |
| [`ISO_COUNTRY`](#iso-3166-2-country-subdivisions-iso_country)<br>~14 terms per country (5,400+ all countries) | ISO 3166-2 first-level country subdivisions (provinces, states, territories) fetched via Wikidata SPARQL; subdivisions are grouped by type (provinces, territories, etc.) when two or more distinct types exist.<br>(Shorthand `ISO_COUNTRY_XX` or full OBP URL `iso.org/obp/ui/#iso:code:3166:XX`; pre-download) |
| [`LinkML`](#linkml)<br>varies by source | LinkML YAML schema containing one or more named enumerations with permissible values.<br>(`.yaml`/`.yml` file that is a dict containing `enums` or `id`) |
| [`LOC_CLASSIFICATION`](#library-of-congress-classification-loc_classification)<br>~6,600 terms | Library of Congress subject heading hierarchy spanning all academic disciplines, useful for general topic or domain picklists.<br>(Exact URL `https://www.loc.gov/catdir/cpso/lcco/`) |
| [OBO terms](#obo-ontology-terms-envo-go-uberon-) → `OntologyAPI`<br>varies by ontology (1,000–40,000+) | Open Biological and Biomedical Ontologies covering environments, gene functions, anatomical structures, and more.<br>(Bare CURIE `ENVO:00010483`, OBO shorthand `ENVO_00010483`, or OBO IRI `http://purl.obolibrary.org/obo/ENVO_00010483`; pre-download, routed to configured API or OLS4) |
| [`OWL`](#owl-ontologies)<br>varies by ontology | Web Ontology Language file defining a class hierarchy with properties and formal logical relationships.<br>(URL extension `.owl`, `.ofn`, `.rdf`, `.ttl`, `.n3`; or file contains RDF/OWL content markers) |
| [`STATCAN`](#statistics-canada)<br>varies (~20–7,000+ per classification) | Statistics Canada classification variable with hierarchical codes from the IMDB concepts portal.<br>(URL from `statcan.gc.ca` containing `p3VD.pl` and `Function=getVD`) |
| [`STATCAN_SGC`](#statistics-canada-standard-geographical-classification-2021-statcan_sgc)<br>~5,500 SGC units; +11 NS / +78 ER units (builtin); +more for IMDB variants | Statistics Canada Standard Geographical Classification 2021 in one enum: regions, provinces and territories, census divisions and census subdivisions by `is_a`, with optional variant units (economic regions, North/South, statistical area classification, census agricultural regions) as further values that the SGC units point to with `mixins`.  ER and NS variants require no IMDB crawl; SAC, SACP, CAR do.<br>(The SGC 2021 page `statcan.gc.ca/en/subjects/standard/sgc/2021/...`, or a path to `sgc-cgt-2021-structure-eng.csv`) |
| [`STATCAN_TABLE`](#statistics-canada-census-dictionary-tables-statcan_table)<br>typically <100 terms | Statistics Canada Census Dictionary reference table such as province/territory abbreviations.<br>(URL from `www12.statcan.gc.ca/.../ref/dict/tab/index-eng.cfm?ID=`) |
| [`USCENSUS_GEO`](#us-census-bureau-geographic-areas-uscensus_geo)<br>~3,300 by default (nation to county); ~36,000 county subdivisions, ~32,000 places, ~85,000 tracts, ~240,000 block groups when added | US Census Bureau geographic area codes (GEOID) and names from the attribute tables of the cartographic boundary files, in one enum: nation > region > division > state > county > county subdivision, tract > block group by `is_a`; places, districts and other areas within their state; CBSAs, CSAs and AIANNH areas in their own groups; `mixins` to the metropolitan areas and congressional districts a county lies wholly in. No polygons.<br>(`USCENSUS_GEO`, the `census.gov/geo/tiger/GENZyyyy/` folder or its `yyyy_file_name_def.pdf`, a `cb_yyyy_*.zip`, or a folder of them) |

---

## Example `-a` invocations by source type

### SNOMED CT (via OLS4)

```bash
# Heart disease — concept IRI detected pre-download; no file saved
python term_harvester.py -a http://snomed.info/id/56265001

# Then expand the hierarchy via OLS4 and build schema.yaml:
python term_harvester.py -l SNOMED56265001
python term_harvester.py -b
```

`SNOMED` must appear in the `ols` api's `ontologies` list in `harvester_config.yaml`
(see [API configuration](#api-configuration)).  If it is absent, `fetch_api_graph`
still falls back to OLS4 and auto-detects the `http://snomed.info/id/` IRI base
from OLS4 ontology metadata — no explicit `iri_base` key required.

### OBO ontology terms (ENVO, GO, UBERON, …)

Pass either a bare CURIE or a full OBO IRI.  The prefix is looked up in the
`apis` block of `harvester_config.yaml` to choose the API (defaults to OLS4).  The
term label and description are fetched immediately; hierarchy expansion runs
separately with `-l`.

```bash
# OBO shorthand (underscore + numeric ID)
python term_harvester.py -a ENVO_00010483
python term_harvester.py -l ENVO_00010483

# CURIE form (colon separator)
python term_harvester.py -a ENVO:00010483
python term_harvester.py -l ENVO_00010483

# OBO IRI form
python term_harvester.py -a http://purl.obolibrary.org/obo/ENVO_00010483
python term_harvester.py -l ENVO_00010483

# Ontology whose prefix is listed under bioportal in harvester_config.yaml
# will be routed to BioPortal automatically
python term_harvester.py -a MESH:D001234
python term_harvester.py -l MESH_D001234
```

The generated source key is always `{PREFIX}_{localID}` (e.g. `ENVO_00010483`).

### AGROVOC

```bash
python term_harvester.py -a https://aims.fao.org/aos/agrovoc/c_26950
python term_harvester.py -l AGROVOC_c_26950
```

### LinkML

LinkML "ValueSets" are a rich source of various kinds of research dataset fields and metadata.

```bash
python term_harvester.py -a https://raw.githubusercontent.com/linkml/valuesets/refs/heads/main/src/valuesets/merged/merged_hierarchy.yaml
```

### LOINC CodeSystems and ValueSets

```bash
# LOINCDataAbsentReason (LOINCCodeSystem)
python term_harvester.py -a https://terminology.hl7.org/7.1.0/en/CodeSystem-data-absent-reason.json

# LOINCPersonalPronouns (LOINCValueSet)
python term_harvester.py -a https://terminology.hl7.org/7.1.0/en/ValueSet-pronouns.json

# LOINCGenderIdentity (LOINCValueSet)
python term_harvester.py -a https://terminology.hl7.org/en/ValueSet-gender-identity.json

# LOINC valueset listing page (run -c after to fetch all enums)
python term_harvester.py -a https://terminology.hl7.org/en/valuesets.html
```

### OWL ontologies

```bash
python term_harvester.py -a https://purl.obolibrary.org/obo/envo.owl
```

### NSDB (National Soil DataBase)

```bash
# NSDBSoilNameAndLayerV2 (NSDB) — combined Soil Name Table + Soil Layer Table
python term_harvester.py -a https://sis.agr.gc.ca/cansis/nsdb/soil/v2/index.html

# NSDBSNTv2 (NSDBSNT) — Soil Name Table
python term_harvester.py -a https://sis.agr.gc.ca/cansis/nsdb/soil/v2/snt/index.html

# NSDBSLTv2 (NSDBSLT) — Soil Layer Table
python term_harvester.py -a https://sis.agr.gc.ca/cansis/nsdb/soil/v2/slt/index.html

# NSDBSLCv3_2 (NSDBSLC) — Soil Landscapes of Canada
python term_harvester.py -a https://sis.agr.gc.ca/cansis/nsdb/slc/v3.2/index.html
```

### Statistics Canada

Get the variable page URI from https://www.statcan.gc.ca/en/concepts/search by
clicking on a variable name.

```bash
python term_harvester.py -a "https://www23.statcan.gc.ca/imdb/p3VD.pl?Function=getVD&TVD=1368814"
python term_harvester.py -c STATCAN_1441857
```

### Statistics Canada Standard Geographical Classification 2021 (STATCAN_SGC)

The `source_statcan_sgc.py` module (content type and key `STATCAN_SGC`)
builds one enum, `STATCAN_SGC`, from the
[SGC 2021](https://www.statcan.gc.ca/en/subjects/standard/sgc/2021/index) and
up to five variants that group the same census subdivisions (CSDs) in other
ways.

**Base SGC only (default) — just the four CSVs, completes in seconds:**

```bash
python term_harvester.py -a STATCAN_SGC   # shorthand alias
# equivalent to the full URL:
python term_harvester.py -a https://www.statcan.gc.ca/en/subjects/standard/sgc/2021/index
# or, with the CSVs already saved from that page:
python term_harvester.py -a sources/sgc-cgt-2021-structure-eng.csv
# -a downloads the CSVs and sets variants: [] in harvester_config.yaml
python term_harvester.py -f STATCAN_SGC   # re-download CSVs if needed
python term_harvester.py -c STATCAN_SGC   # build sources/STATCAN_SGC.yaml
```

**Add a variant with a single `-a` command — the recommended approach:**

```bash
# Builtin variants (NS, ER): no extra download; just adds to config and reprocesses.
python term_harvester.py -a STATCAN_SGC_NS
python term_harvester.py -a STATCAN_SGC_ER

# IMDB variants (SAC, SACP, CAR): fetches only that variant's IMDB pages into the
# existing zip (preserving anything previously crawled), then reprocesses.
python term_harvester.py -a STATCAN_SGC_SAC
python term_harvester.py -a STATCAN_SGC_SACP
python term_harvester.py -a STATCAN_SGC_CAR

# If STATCAN_SGC does not yet exist, the base SGC is created automatically first.
# Variants accumulate: running -a STATCAN_SGC_NS then -a STATCAN_SGC_ER adds both.
```

**Manual alternative — edit config directly, then fetch/process:**

```bash
# Edit harvester_config.yaml: change  variants: []  to e.g.  variants: [NS, ER]
python term_harvester.py -c STATCAN_SGC          # builtin variants: no re-fetch needed

# Edit harvester_config.yaml: add SAC, SACP, or CAR to variants
python term_harvester.py -f STATCAN_SGC          # crawls ~25–50 IMDB pages per new IMDB variant
python term_harvester.py -c STATCAN_SGC
```

**is_a** is the SGC itself, where every unit has one parent and the code holds
it: geographical region (`1`) > province or territory (`10`) > census
division (`1001`) > census subdivision (`1001101`).

**Variant units** are further values of the same enum, keyed with a prefix
because their codes repeat SGC codes.  Two variants are **builtin** (hardcoded
lookup tables, no IMDB crawl); three require **IMDB** pages in the zip:

| Variant (IMDB TVD) | Values | Their is_a | Source |
|---|---|---|---|
| North and South (1372103) | `NS_N`, `NS_S`, `NS_T`, `NS_PN`, `NS_10N`–`NS_59N` (11 total) | `NS_N` or `NS_PN` | builtin |
| Economic regions (1368923) | `ER_1010-ER`, `ER_1020-ER`, ... (78 total) | province | builtin |
| Statistical area classification (1348193) | `SAC_A`, `SAC_505`, ... | their SAC parent | IMDB |
| Statistical area classification by province and territory (1348372) | `SACP_...` | province, then their SACP parent | IMDB |
| Agricultural regions (1368814) | `CAR_...`, `CCS_4701001`, ... | CAR: province; CCS: census division | IMDB |

**mixins** place the SGC units in the variant units.  A mixin goes on the
highest unit that lies wholly inside the variant unit: a census division
whose every CSD is in one economic region gets `mixins: [ER_...]`; where a
variant splits a division (Saskatchewan's agricultural regions are built from
CCSs; Halton CD is split between two ERs at the CSD level), the mixin goes on
the CCSs or CSDs instead.  So each mixin means "part of", each CSD reaches
all its variant units through `is_a` and `mixins`, and mixins already implied
by another parent are left out.  LinkML mixins on a permissible value name
values of the same enum, which is why this is one enum.

`-f` writes `sources/STATCAN_SGC.zip`: `sgc-cgt-2021-structure-eng.csv` and
`sgc-cgt-2021-element-eng.csv` (downloaded, or local copies named by
`reachable_from.structure_file` / `element_file` or found in `sources/`), plus
French copies when `fr` is in `locales`.  IMDB pages (main page, each top
category, its structure and definitions pages) are only crawled for IMDB
variants listed in `variants`; builtin variants (NS, ER) and an absent `variants`
key never trigger an IMDB crawl.  The base SGC IMDB pages are crawled only as
a fallback when the structure CSV is absent.  `-c` reads only the zip.  CSDs
list the place names inside them (the element CSV) in `comments`;
`place_names: false` leaves them out.  The SGC CSVs are Windows-1252, not
UTF-8; both encodings are read.

**Duplicate titles** are automatically disambiguated during `-c` with a
parenthetical province abbreviation (e.g. `"Aberdeen (NB)"` vs
`"Aberdeen (SK)"`).  When a province qualifier alone is not enough (e.g. two
CSDs with the same name in the same CD) the qualifier is extended to include
the census-division name, the level type (`CSD`, `CCS`, `ER`, …), or as a last
resort the SGC code itself (`"Murray Harbour (1101002)"`).

```yaml
  STATCAN_SGC:
    title: Statistics Canada Standard Geographical Classification (SGC) 2021
    name: STATCAN_SGC
    content_type: STATCAN_SGC
    reachable_from:
      source_ontology: https://www.statcan.gc.ca/en/subjects/standard/sgc/2021/index
    variants: []           # default: base SGC only; add NS/ER (builtin) or SAC/SACP/CAR (IMDB)
    place_names: true
```

`variants` may be a mapping that corrects a variant's `tvd` or `levels` (from
the top: `region`, `province`, `division`, `subdivision` for SGC levels, any
other name as that level's value prefix), e.g.
`variants: {ER: {levels: [region, province, ER, division, subdivision]}}`.

### US Census Bureau geographic areas (USCENSUS_GEO)

The `source_uscensus_geo.py` module (content type and key `USCENSUS_GEO`)
builds one enum, `USCENSUS_GEO`, of the geographic areas in the Census
Bureau's [cartographic boundary (CB) files](https://www2.census.gov/geo/tiger/GENZ2025/2025_file_name_def.pdf):
each area's GEOID code and name, placed in the Census hierarchy.  Only the
attribute table (`.dbf`) of each CB shapefile zip is kept; the polygons are
dropped, and a later version can take them from the same downloads.

```bash
python term_harvester.py -a USCENSUS_GEO     # shorthand alias (2025 files)
# equivalent:
python term_harvester.py -a https://www2.census.gov/geo/tiger/GENZ2025/2025_file_name_def.pdf
# or a folder of CB zips (or .dbf files) already downloaded:
python term_harvester.py -a ~/Downloads/cb_2025
# add one area type ("layer"): fetches only its files, then rebuilds
python term_harvester.py -a USCENSUS_GEO_TRACT
python term_harvester.py -a USCENSUS_GEO_CBSA
```

The default layers are `nation`, `region`, `division`, `state` and `county`
(about 3,300 values).  Other layers, named as in the CB file names:
`cousub`, `subbarrio`, `estate`, `place`, `concity`, `tract`, `bg`, `cbsa`,
`csa`, `metdiv`, `cd119` (or `cd` for the newest congress), `county_within_cd119`,
`sldu`, `sldl`, `elsd`, `scsd`, `unsd`, `sdadm`, `aiannh`, `aitsn`, `anrc`,
`ttract`, `tbg`.  Tracts and block groups are large; `states` limits every
state-based layer (and the CBSAs, CSAs and metropolitan divisions to those
with a county in those states).

**Keys** are the layer in capitals plus the GEOID (`STATE_06`,
`COUNTY_06001`, `TRACT_06001400100`, `PLACE_0606000`, `CBSA_41860`,
`CD119_0612`), because GEOIDs repeat across layers.  **Titles** follow the
Census display style (`Alameda County, California`; `Census Tract 4001;
Alameda County; California`).  Each value's `meaning` is its fully
qualified GEOID (`census_geo:0500000US06001`, which opens the area on
data.census.gov).

**is_a** is the Census hierarchy: nation > region > division > state >
county > county subdivision > subbarrio or estate; county > tract > block
group.  Puerto Rico and the Island Areas are in no region and sit under the
nation.  Places, consolidated cities, congressional and state legislative
districts, school districts and Alaska Native Regional Corporations are
`is_a` their state; CBSAs, CSAs and AIANNH areas are `is_a` a group value
(`CBSA`, `CSA`, `AIANNH`); metropolitan divisions are `is_a` their CBSA;
tribal subdivisions and tribal tracts their AIANNH area; tribal block groups
their tribal tract.  Region and division membership of each state is built
in (fixed since 1984).

**mixins**, as in `STATCAN_SGC`, mean "lies wholly in": a CBSA gets its CSA;
a county gets its metropolitan division, CBSA or CSA (the lowest present)
from the OMB delineation workbook `list1_2023.xlsx`; a county with a single
part in `county_within_cd119` gets that congressional district, and each part
is `is_a` its district with a mixin to its county.  Mixins already implied
by another parent are dropped.

`-f` writes `sources/USCENSUS_GEO.zip` with `dbf/cb_{year}_{us|ss}_{layer}_{res}.dbf`
for each layer (the national file where the Census Bureau offers one, else
one file per state), plus `list1_2023.xlsx` when a CBSA, CSA or metropolitan
division layer is asked for.  Zips or `.dbf` files already in
`reachable_from.local_folder`, `sources/` or the working folder are used
instead of downloading.  `-c` reads only the zip.

```yaml
  USCENSUS_GEO:
    title: US Census Bureau geographic areas (2025)
    name: USCENSUS_GEO
    content_type: USCENSUS_GEO
    reachable_from:
      source_ontology: https://www2.census.gov/geo/tiger/GENZ2025/
      # local_folder: ~/Downloads/cb_2025     # optional: CB zips already downloaded
      # delineation_file: sources/list1_2023.xlsx
    year: 2025
    resolution: 500k     # 500k, 5m or 20m; the attributes are the same
    layers: [nation, region, division, state, county]
    states: []           # e.g. [CA, '41']; empty = all
```

### Statistics Canada Census Dictionary tables (STATCAN_TABLE)

Census Dictionary reference tables from Statistics Canada's 2021 Census (and
other years), e.g. province/territory abbreviation tables.

```bash
# Table 1.8 — Abbreviations and codes for provinces and territories
python term_harvester.py -a "https://www12.statcan.gc.ca/census-recensement/2021/ref/dict/tab/index-eng.cfm?ID=T1_8"
python term_harvester.py -c STATCAN_TABLE_T1_8
python term_harvester.py -b
```

The source key is `STATCAN_TABLE_{ID}` (e.g. `STATCAN_TABLE_T1_8`).  The
enum key and title are derived from the first column header of the table (the
row-stub label, e.g. `ProvinceTerritory` / `Province/Territory`).  The alpha
code column (header containing "alpha") is used as the permissible value key;
if absent, the row-stub text is slugified.  Both English and French pages are
fetched automatically; French names appear in the locale extension.

---

### ISO 3166-2 country subdivisions (ISO_COUNTRY)

Provinces, states, territories, and other first-level subdivisions for any
country listed in ISO 3166-2.  Use the source-key shorthand as the `-a`
identifier — no URL lookup needed:

```bash
# Canada — provinces and territories (English + French)
python term_harvester.py -a ISO_COUNTRY_ADM1_CA
python term_harvester.py -c ISO_COUNTRY_ADM1_CA
python term_harvester.py -b

# United States
python term_harvester.py -a ISO_COUNTRY_ADM1_US

# All countries in one enum-per-country source
python term_harvester.py -a ISO_COUNTRY
```

The full ISO OBP URL is also accepted:

```bash
python term_harvester.py -a "https://www.iso.org/obp/ui/#iso:code:3166:CA"
```

Because the ISO OBP page is a JavaScript application, data is sourced from the
[Wikidata Query Service](https://query.wikidata.org/) via SPARQL.  The alpha-2
code drives three queries at `-a`/`-f` time:

1. **P297** (ISO 3166-1 alpha-2) — resolves the country's English name and
   Wikidata QID, used as the enum key (e.g. `Canada`) and `enum_uri`.
2. **P300** (ISO 3166-2 code) filtered by the alpha-2 prefix — fetches all
   subdivisions with `rdfs:label` for every project locale listed in
   `harvester_config.yaml`.
3. **P31** (instance of) — fetches the Wikidata type of each subdivision
   (e.g. "province of Canada", "territory of Canada") to enable grouping.

The enum description combines Wikidata's `schema:description` with a
type-count sentence, e.g. *"country in North America. Includes 10 provinces
of Canada and 3 territories of Canada."*

When two or more distinct subdivision types are found a synthetic group-header
permissible value is inserted for each type (most-common type first), and each
subdivision PV receives an `is_a:` pointing to its header.  Countries with only
one subdivision type (Japan — 47 prefectures; Germany — 16 federal states) produce
a flat list with only the type-count sentence added to the description.

Each subdivision permissible value carries `meaning: wd:Q…` — the Wikidata QID
(e.g. `wd:Q1951` for Alberta), a stable semantic anchor.  The `wd:` prefix is
written to the source YAML and to the config entry's `prefixes:` block so that
`-b` can sync it into `schema.yaml`.  Results are cached in
`sources/{key}.zip`; the canonical ISO OBP URL is retained in
`source_ontology` for reference.

**Config entry produced:**

```yaml
ISO_COUNTRY_ADM1_CA:
  title: Canada (ISO 3166-2)
  name: ISO_COUNTRY_ADM1_CA
  content_type: ISO_COUNTRY
  file_format: zip
  reachable_from:
    source_ontology: https://www.iso.org/obp/ui/#iso:code:3166:CA
  download_date: '2026-11-19'
  prefixes:
    iso: https://www.iso.org/iso-3166-country-codes.html
    wd: http://www.wikidata.org/entity/
```

**Enum in `sources/ISO_COUNTRY_ADM1_CA.yaml`:**

```yaml
prefixes:
  iso: https://www.iso.org/iso-3166-country-codes.html
  wd: http://www.wikidata.org/entity/
enums:
  ISO_Canada_ADM1:
    name: ISO_Canada_ADM1
    title: Canada (ISO 3166-2)
    description: country in North America. Includes 10 provinces of Canada and 3 territories of Canada.
    permissible_values:
      Province of Canada:          # group header
        title: Provinces of Canada
        meaning: wd:Q11828004
      Territory of Canada:         # group header
        title: Territories of Canada
        meaning: wd:Q9357527
      AB:
        title: Alberta
        meaning: wd:Q1951
        is_a: Province of Canada
      BC:
        title: British Columbia
        meaning: wd:Q1973
        is_a: Province of Canada
      # … 8 more provinces …
      NT:
        title: Northwest Territories
        meaning: wd:Q2007
        is_a: Territory of Canada
      NU:
        title: Nunavut
        meaning: wd:Q2023
        is_a: Territory of Canada
      YT:
        title: Yukon
        meaning: wd:Q2009
        is_a: Territory of Canada
extensions:
  locales:
    value:
      fr:
        enums:
          ISO_Canada_ADM1:
            permissible_values:
              AB: {title: Alberta}
              BC: {title: Colombie-Britannique}
              # … remaining French labels …
```

To refresh the data when Wikidata updates:

```bash
python term_harvester.py -f ISO_COUNTRY_ADM1_CA   # re-queries Wikidata SPARQL, updates sources/ISO_COUNTRY_ADM1_CA.zip
python term_harvester.py -c ISO_COUNTRY_ADM1_CA   # regenerates sources/ISO_COUNTRY_ADM1_CA.yaml
python term_harvester.py -b                        # rebuilds schema.yaml
```

---

### GeoNames and GeoWiki geopolitical vocabularies

Two alternative source modules produce geopolitical controlled vocabularies from
[GeoNames](https://www.geonames.org/) (CC-BY 4.0) and
[Wikidata](https://www.wikidata.org/) (CC0), and users choose whichever identifier
system fits their data linkage needs:

| Module | Content types | PV code |
|---|---|---|
| `source_geonames.py` | `GeoNamesCountries`, `GeoNamesADM1`, `GeoNamesADM2`, `GeoNamesADM34`, `GeoNamesSettlement` | GeoNames numeric ID (`gnf:` URI) |
| `source_geowiki.py` | `GeoWikiCountries`, `GeoWikiADM1`, `GeoWikiADM2`, `GeoWikiSettlement` | Wikidata QID (`wd:` URI) |

**Wikidata (GeoWiki)** is the more semantically rich choice: each QID is directly
linked to RDF properties including instance types (P31), administrative hierarchy
(P131), ISO codes (P297/P300), multilingual labels, and GeoNames crosslinks (P1566),
making it the preferred option when downstream uses require semantic interoperability
or linkage to other Linked Data vocabularies.  The trade-off is that Wikidata's public
SPARQL endpoint (WDQS) times out on large-scope queries.  Global ADM1 (~4,000 entries)
requires per-country batching; global ADM2 and deeper levels are not feasible via WDQS
and require the [QLever endpoint](https://qlever.cs.uni-freiburg.de/api/wikidata).
In practice this means GeoWiki ADM2/ADM3 is limited to per-country downloads.

**GeoNames (GeoNames)** provides flat-file downloads that scale without API
restrictions.  Global ADM1 (~4,000 entries) and ADM2 (~40,000 entries) download as
small text files (`admin1CodesASCII.txt`, `admin2Codes.txt`).  ADM3/ADM4 coverage is
per-country only, extracted from the large `allCountries.zip` (~400 MB) filtered to
feature class A.  The numeric GeoNames IDs are less natively integrated with the
semantic web, though the Wikidata P1566 crosswalk stored in the companion SSSOM file
bridges this gap.

Both modules cross-link via Wikidata P1566 (GeoNames ID).  Cross-references and
feature-type annotations are stored in companion SSSOM files (`sources/GeoNames.sssom.tsv`
and `sources/GeoWiki.sssom.tsv`) rather than inside the YAML permissible values,
keeping the schema lean while preserving full interoperability metadata.

**Available shorthands:**

```bash
# Countries, continents, oceans
python term_harvester.py -a GeoWiki_countries    # Wikidata sovereign states + territories + continents + oceans
python term_harvester.py -a GeoNames_countries   # GeoNames countries + continents (no oceans — see note below)

# First-order divisions (provinces, states)
python term_harvester.py -a GeoWiki_ADM1_CA
python term_harvester.py -a GeoNames_ADM1_CA

# Second-order divisions (counties, districts)
python term_harvester.py -a GeoWiki_ADM2_CA
python term_harvester.py -a GeoNames_ADM2_CA

# Third-order divisions (municipalities — from per-country zip)
python term_harvester.py -a GeoNames_ADM3_CA

# Populated places
python term_harvester.py -a GeoWiki_PPL_CA
python term_harvester.py -a GeoNames_PPL_CA
```

Replace `CA` with any ISO 3166-1 alpha-2 code.

**Administrative hierarchy and the `inherits` function:**
Each administrative level is stored as a separate source (e.g. `GeoNames_ADM1_CA`,
`GeoNames_ADM2_CA`).  Lower-level lists reference parent codes via `is_a` links,
yielding a smooth hierarchy within each enum.  When a data template needs a
combined multi-level picklist — for example, provinces + counties together — run
`-f GeoNames_ADM1_CA` before `-f GeoNames_ADM2_CA`.  The processed
`sources/GeoNames_ADM2_CA.yaml` automatically contains:

```yaml
# sources/GeoNames_ADM2_CA.yaml — generated by -c GeoNames_ADM2_CA
enums:
  GeoNamesAdm2CA:
    inherits: GeoNamesAdm1CA
```

This chains ADM1 (provinces/territories) into ADM2 (counties/districts) without any
manual configuration.  The same pattern applies to GeoWiki and extends to deeper
levels: GeoWiki ADM2 inherits ADM1, GeoNames ADM3 inherits ADM2.

**GeoWikiCountry vs GeoWikiCountryExtended:**
`GeoWiki_countries` produces two country enums.  `GeoWikiCountry` contains only
sovereign states (P31 = Q3624078 or Q15634554).  `GeoWikiCountryExtended`
contains dependent territories and overseas regions that have their own ISO
alpha-2 code (e.g. HK, BL, GF) but are not sovereign; each territory carries
`is_a` pointing to its parent sovereign state QID.  `GeoWikiCountryExtended`
automatically inherits `GeoWikiCountry`:

```yaml
# sources/GeoWiki_countries.yaml — generated by -c GeoWiki_countries
enums:
  GeoWikiCountryExtended:
    inherits: GeoWikiCountry
```

Use `GeoWikiCountryExtended` alone to get a combined sovereign states + territories
picklist.

**Oceans — use GeoWikiOcean, not GeoNames:**
GeoNames does not publish a dedicated ocean flat file.  Ocean entries exist in
the GeoNames full `allCountries.zip` dump (feature class H, code `OCN`), but
that file is ~400 MB uncompressed and is not fetched by `source_geonames.py`.
`GeoWiki_countries` already includes a `GeoWikiOcean` enum (five major oceans
queried from Wikidata via P31 = Q9430):

```bash
python term_harvester.py -a GeoWiki_countries
# Produces GeoWikiCountry, GeoWikiCountryExtended, GeoWikiContinent, GeoWikiOcean,
# GeoWikiWaterbody
```

**International waterbodies — use GeoWikiWaterbody:**
`GeoWiki_countries` also produces a `GeoWikiWaterbody` enum that inherits `GeoWikiOcean`
and adds lakes, rivers, seas, gulfs, straits, and bays that cross national borders.
This is useful when a sample location is better described by its nearest international
waterbody than by a single country (e.g. a sample taken from Lake Erie or the
Mediterranean Sea).  Items with 30+ Wikipedia sitelinks are included; lakes and rivers
additionally require Wikidata P17 (country) to reference at least two distinct countries.

**ADM2-shared waterbodies are sparsely available in Wikidata:**
Waterbodies that straddle administrative level 2 boundaries (counties, districts,
municipalities) cannot be reliably enumerated from Wikidata because the P131
(located in administrative territorial entity) property is sparsely populated — most
lakes and rivers do not have P131 set, and even those that do often record only the
top-level country rather than the county or district.  `GeoWikiWaterbody` therefore
operates at the national level (P17), not at ADM2.

**ADM levels vs. PPL — choosing the right picklist:**

Administrative divisions (ADM1–ADM4) are governing bodies; populated places (PPL) are named human settlements. The distinction matters for form design:

| Source type | What it represents | Example (Canada) | Example (USA) |
|---|---|---|---|
| ADM1 | Province, state, territory | Alberta, Ontario | California, Texas |
| ADM2 | County, district, regional municipality | Peel Region, York Region | Los Angeles County |
| ADM3 | Municipality, township, incorporated city | City of Brampton | Sacramento Township |
| PPL | Named settlement — city, town, village, hamlet, neighbourhood | Calgary, Canmore | San Francisco, Palo Alto |

For most data collection forms, **two picklists cover the majority of use cases**:

1. **Region** (ADM1) — province or state: a short, stable list of 13 (CA) or 50+ (US) entries, suitable as a plain dropdown.
2. **Settlement** (PPL) — the city or town name: the named place users actually know.

This pattern works identically for Canada and the USA:

```bash
# Canada
python term_harvester.py -a GeoNames_ADM1_CA   # 13 provinces/territories
python term_harvester.py -a GeoNames_PPL_CA    # cities, towns, villages, hamlets

# USA
python term_harvester.py -a GeoNames_ADM1_US   # 50 states + D.C.
python term_harvester.py -a GeoNames_PPL_US    # cities, towns, CDPs, unincorporated communities
```

A city like Toronto or Los Angeles appears in **both** layers — as an ADM entity (the governing municipality) and as a PPL entry (the named place).  For a settlement name picklist, PPL is the right choice: it captures the full range of named places including unincorporated communities and hamlets that have no ADM entry of their own.  GeoWiki PPL entries also carry `is_a` links to their parent province/state, enabling downstream filtering by region.

**When to add ADM2/ADM3:** Use county or municipality picklists when the form explicitly needs administrative jurisdiction (which county, which township), when downstream processing routes records by governing unit, or when your regulatory context requires it.  For Canada, ADM2 adds ~300 census divisions (regional municipalities, counties, districts); for the USA it adds ~3,200 counties.  These are substantially larger lists and work better as searchable fields.

**Scale:** GeoNames PPL lists are large — Canada has tens of thousands of named places; the USA has several hundred thousand.  GeoWiki PPL lists are smaller because they only include settlements with Wikidata entries.  Both work well with the full-text search index (`--search`) built automatically during `-c`.

**Linking settlements to regions via SSSOM:**
When a PPL source is processed (`-c`), the SSSOM file gains `skos:broader` rows linking each settlement to its containing ADM division(s):

- **GeoNames PPL** → ADM1 broader link for every settlement that has an `adm1_code`; also ADM2 broader link if a cached `GeoNames_ADM2_{CC}` payload is present (run `-a GeoNames_ADM2_{CC}` first).
- **GeoWiki PPL** → one row per Wikidata P131 ("located in administrative territorial entity") value, which may cover ADM1 (province), ADM2 (county/district), or both.

Running `-s` after `-b` applies these SSSOM rows to `schema.yaml`, adding a `broad_mappings` list to each settlement permissible value pointing to its parent ADM GeoNames ID(s) or Wikidata QID(s):

```yaml
# In schema.yaml after -b -s
enums:
  GeoNamesSettlementCA:
    permissible_values:
      6173331:                           # Vancouver
        title: Vancouver
        meaning: gnf:6173331
        broad_mappings:
          - gnf:5909050                  # → British Columbia (ADM1)
          - gnf:5909006                  # → Greater Vancouver (ADM2, if cached)
```

These `broad_mappings` entries enable UI patterns without any extra file parsing:
- **Filter settlements by region:** when the user selects a province/state, show only settlements whose `broad_mappings` list contains that ADM entry's meaning URI.
- **Auto-select region from settlement:** when the user picks a city or town, look up its `broad_mappings` to pre-populate the region field.

The SSSOM files are cumulative — each `-c` run merges new rows in; running `GeoNames_ADM2_{CC}` before `GeoNames_PPL_{CC}` ensures the finer-grained ADM2 broader links are also included.

**Historical settlements:**
`GeoWikiSettlement` and `GeoNamesSettlement` distinguish two settlement states:

| Status | Trigger | Meaning |
|---|---|---|
| *(none)* | Active settlement type, no dissolution date | Current populated place |
| `historical` | Archaic Wikidata P31 type (ghost town, former settlement, destroyed city, abandoned village, deserted medieval village, former town, archaeological site) **or** Wikidata P576 (dissolved/abolished date) set **or** GeoNames historical feature code (PPLH, PPLCH, PPLW) | Place that no longer exists as an active settlement |

`deprecated` is intentionally not used here because it means "this vocabulary term
is being withdrawn", not "this real-world place is no longer active".  Both archaic
types and formally dissolved places are historical facts — the vocabulary term is
still valid and accurate.

The default config entry created by `-a GeoWiki_PPL_{CC}` and `-a GeoNames_PPL_{CC}`
includes `minus: {status: [historical]}`, so historical settlements are excluded from
picklists by default.  To include them, remove that line:

```yaml
GeoWiki_PPL_CA:
  content_type: GeoWikiSettlement
  # minus removed — historical settlements included
```

**SSSOM mappings written by each module:**

`sources/GeoNames.sssom.tsv` accumulates rows from every GeoNames source processed:

| Predicate | Subject | Object | When emitted |
|---|---|---|---|
| `skos:exactMatch` | `gnf:{gnid}` | `wd:{qid}` | GeoNames entity has a Wikidata P1566 crosswalk |
| `skos:broadMatch` | `gnf:{gnid}` | `gno:A.ADM1` / `gno:A.ADM2` / `gno:A.{feat_code}` / `gno:P.{feat_code}` | Every entry — records the GeoNames feature-type class (cross-scheme) |

`sources/GeoWiki.sssom.tsv` accumulates rows from every GeoWiki source processed:

| Predicate | Subject | Object | When emitted |
|---|---|---|---|
| `skos:exactMatch` | `wd:{qid}` | `gnf:{gnid}` | GeoWiki entity has a GeoNames P1566 crosswalk |
| `skos:exactMatch` | `wd:{qid}` | `iso:{alpha2}` | Country or ADM1 has an ISO 3166 code |
| `skos:broadMatch` | `wd:{qid}` | `gno:A.PCLI` / `gno:A.ADM1` / `gno:A.ADM2` / `gno:A.CONT` / `gno:H.OCN` | Every entry — records the GeoNames feature-type class (cross-vocabulary) |
| `skos:broadMatch` | `gnf:{gnid}` | same `gno:` codes | When a GeoNames crosswalk ID is also available (cross-scheme within GeoNames) |
| `skos:broader` | `wd:{qid}` | `wd:Q532` (village) / `wd:Q5084` (hamlet) / `wd:Q129676371` (rural settlement) | Settlement entries whose Wikidata type is one of these three (within Wikidata) |
| `skos:broader` | `wd:{settlement qid}` | `wd:{adm qid}` | GeoWiki PPL → containing ADM entity (Wikidata P131); one row per P131 value |
| `skos:broader` | `gnf:{settlement gnid}` | `gnf:{adm1 gnid}` | GeoNames PPL → containing ADM1 (province/state GeoNames ID) |
| `skos:broader` | `gnf:{settlement gnid}` | `gnf:{adm2 gnid}` | GeoNames PPL → containing ADM2 (county/district GeoNames ID, when ADM2 cache present) |

Both SSSOM files use a YAML metadata header declaring the `curie_map`, `mapping_set_id`,
and `license`, and are deduplicated on `(subject_id, predicate_id, object_id)` across
incremental runs.

#### GeoWiki enumeration types

`source_geowiki.py` produces two families of geospatial enumerations: **Geopolitical** (countries, subdivisions, settlements, and Indigenous nations) and **Waters** (oceans, international waterbodies, and per-country water features).

##### Geopolitical enumerations

| Enum type | Scope | Description |
|-----------|-------|-------------|
| `GeoWikiContinent` | Global | The seven canonical continents plus the Americas supercontinent (Q828), validated against GeoNames. |
| `GeoWikiCountry` | Global | Sovereign states only, grouped under continent headers. Territories and dependencies are excluded. |
| `GeoWikiCountryExtended` | Global | Territories, dependencies, and other non-sovereign entities that have an ISO 3166-1 alpha-2 code. Used alongside `GeoWikiCountry` when broader coverage is needed. |
| `GeoWikiAdm1{CC}` | Per-country | First-order administrative divisions (provinces, states, territories). |
| `GeoWikiAdm2{CC}` | Per-country | Second-order divisions (counties, districts, regional municipalities). Inherits `GeoWikiAdm1{CC}`, so provincial header nodes are included. |
| `GeoWikiAdm3{CC}` | Per-country | Third-order divisions (local municipalities, townships). Inherits `GeoWikiAdm2{CC}`. |
| `GeoWikiSettlement{CC}` | Per-country | Populated places (cities, towns, villages, hamlets) from Wikidata P31 settlement types. ADM ancestor nodes (provinces through municipalities) are inlined for hierarchical grouping; settlement type classification uses `HumanSettlementClassification` mixins. Non-current settlements are emitted as `status: historical` and excluded by default via `minus: {status: [historical]}`. |
| `GeoWikiFirstNations{CC}` | Per-country | Indigenous nations, bands, tribes, and Iwi, grouped under provincial/regional nodes. Derived from the same Wikidata query as ADM2. Developed and tested for Canada (`CA`); other countries are supported in principle but have not been validated — review results before use. |

The `{CC}` suffix is the ISO 3166-1 alpha-2 country code (e.g. `CA`, `US`, `NZ`).

##### Waters enumerations

| Enum type | Scope | Description |
|-----------|-------|-------------|
| `GeoWikiOcean` | Global | Major oceans and seas. |
| `GeoWikiWaterbody` | Global | International lakes, rivers, straits, bays, and other named waterbodies with Wikidata QIDs. |
| `GeoWikiCountryWaters{CC}` | Per-country | Rivers, lakes, and water features within a country, grouped under ADM1 and ADM2 header nodes. Only regions containing at least one water body are included as group headers; unpopulated branches are pruned. |

##### Inheritance and term counts

LinkML `inherits:` causes the parent enum's terms to be included in the child at schema-build time. The reported term count for an inheriting enum includes its own entries **plus** all header and grouping nodes pulled in from the parent.

Example counts for Canada (agrifoodca picklist, 2026-11-27):

| Enum | Terms | Notes |
|------|------:|-------|
| GeoWikiContinent | 8 | |
| GeoWikiCountry | 209 | Grouped under continent headers |
| GeoWikiCountryExtended | 54 | Territories/dependencies |
| GeoWikiAdm1CA | 27 | Provinces and territories |
| GeoWikiAdm2CA | 2,234 | Inherits GeoWikiAdm1CA (+27 provincial headers) |
| GeoWikiAdm3CA | 1,326 | Inherits GeoWikiAdm2CA (+ADM2 and ADM1 headers) |
| GeoWikiFirstNationsCA | 626 | Bands and nations grouped by province/region |
| GeoWikiSettlementCA | 12,374 | ADM nodes inlined; inherits HumanSettlementClassification for stype mixins |
| GeoWikiOcean | 10 | |
| GeoWikiWaterbody | 452 | International waterbodies |
| GeoWikiCountryWatersCA | 1,951 | ADM1/ADM2 grouping nodes inlined; pruned to regions containing water bodies |

Counts vary with Wikidata snapshot date and any `minus`/`include` filters in `config.yaml`.

For detailed technical notes on Wikidata and GeoNames data-structure behaviours — settlement-type P31 filtering, continent assignment, WDQS query limits, historical entity handling, duplicate continent items, and more — see [docs/GeoWiki_readme.md](docs/GeoWiki_readme.md).

---

### NASIS (USDA NRCS National Soil Information System)

NASIS publishes all domain tables (controlled vocabularies for every categorical
field in the NASIS soil survey database) as a single PDF.  Each domain becomes
one LinkML enum.

```bash
python term_harvester.py -a "https://www.nrcs.usda.gov/sites/default/files/2025-07/NASIS%207.4.3%20Domains.pdf"
python term_harvester.py -b
```

The URL is auto-detected as NASIS: the PDF is saved to `sources/NASIS.pdf`, a
source entry (with `concise: true`) is added to `harvester_config.yaml`, and
`process_nasis_source` runs immediately.  To update to a newer release, remove
the `NASIS` key from `harvester_config.yaml` first and re-run `-a` with the new URL.

To process a manually placed PDF (already at `sources/NASIS.pdf`) without
re-downloading:

```bash
python term_harvester.py -c NASIS     # writes sources/NASIS.yaml
python term_harvester.py -b           # adds NASIS enums to schema.yaml
```

The parser extracts 453 enums from the 906-page PDF.  `concise: true` drops
the ~1,950 permissible values marked obsolete in the PDF at `-b` build time.

---

### NRCS Field Book (field description enumerations)

The USDA NRCS *Field Book for Describing and Sampling Soils* (Ver. 4, November 2024)
defines the categorical vocabularies used when recording soil observations.
`source_nrcs.py` parses selected tables from the PDF into LinkML enums.

Auto-detection via `-a` is not yet implemented for this source.  Add it to
`harvester_config.yaml` manually, then run `-c` and `-b`:

```yaml
# harvester_config.yaml — add this entry under sources:
NRCSSoilFieldBook:
  title: NRCS Field Book for Describing and Sampling Soils Ver. 4
  content_type: NRCSSoilFieldBook
  file_format: pdf
  version: "Ver. 4 November 2024"
  reachable_from:
    source_ontology: https://www.nrcs.usda.gov/sites/default/files/2025-05/Field-Book-for-Describing-and-Sampling-Soils-Ver4.pdf
```

```bash
# Download the PDF and generate sources/NRCSSoilFieldBook.yaml
python term_harvester.py -c NRCSSoilFieldBook

# Add enums to schema.yaml
python term_harvester.py -b
```

Each enum's `see_also` field is set to a deep PDF link (`{url}#page=N`) that
opens directly to the source table.

#### Available enumerations (35)

| Enum key | Title | PDF page(s) |
|---|---|---|
| `NRCSSoilFieldBook_WeatherConditions` | Weather Conditions | 19 |
| `NRCSSoilFieldBook_DrainagePattern` | Drainage Pattern | 27–28 |
| `NRCSSoilFieldBook_DrainageClass` | Drainage Class | 28 |
| `NRCSSoilFieldBook_FloodingFrequency` | Flooding Frequency | 30 |
| `NRCSSoilFieldBook_PondingFrequency` | Ponding Frequency | 31 |
| `NRCSSoilFieldBook_BedrockWeatheringClass` | Bedrock Weathering Class | 42 |
| `NRCSSoilFieldBook_HorizonBoundaryDistinctness` | Horizon Boundary Distinctness | 56 |
| `NRCSSoilFieldBook_HorizonBoundaryTopography` | Horizon Boundary Topography | 57 |
| `NRCSSoilFieldBook_ColorMoistureState` | Color Moisture State | 59 |
| `NRCSSoilFieldBook_ColorLocationCondition` | Color Location or Condition | 59 |
| `NRCSSoilFieldBook_ConcentrationShape` | Concentration Shape | 74 |
| `NRCSSoilFieldBook_ConcentrationLocation` | Concentration Location | 75–76 |
| `NRCSSoilFieldBook_ConcentrationBoundary` | Concentration Boundary | 76 |
| `NRCSSoilFieldBook_FragmentRoundness` | Fragment Roundness | 99 |
| `NRCSSoilFieldBook_ArtifactShape` | Artifact Shape | 101 |
| `NRCSSoilFieldBook_ArtifactRoundness` | Artifact Roundness | 101 |
| `NRCSSoilFieldBook_ArtifactCohesion` | Artifact Cohesion | 102 |
| `NRCSSoilFieldBook_ArtifactPenetrability` | Artifact Penetrability | 102 |
| `NRCSSoilFieldBook_ArtifactPersistence` | Artifact Persistence | 102 |
| `NRCSSoilFieldBook_ArtifactSafety` | Artifact Safety | 102 |
| `NRCSSoilFieldBook_StructureGrade` | Structure Grade | 105 |
| `NRCSSoilFieldBook_SurfaceCrustRuptureResistance` | Surface Crust Rupture Resistance | 115 |
| `NRCSSoilFieldBook_CementingAgentKind` | Cementing Agent Kind | 115 |
| `NRCSSoilFieldBook_PenetrationResistanceClass` | Penetration Resistance Class | 119 |
| `NRCSSoilFieldBook_PenetrationOrientation` | Penetration Orientation | 119 |
| `NRCSSoilFieldBook_ExcavationDifficulty` | Excavation Difficulty | 119–120 |
| `NRCSSoilFieldBook_PoreShape` | Pore Shape | 125 |
| `NRCSSoilFieldBook_SoilCrustsKind` | Soil Crusts Kind | 131 |
| `NRCSSoilFieldBook_PermeabilityClass` | Permeability Class | 137 |
| `NRCSSoilFieldBook_ReactionPH` | Reaction (pH) | 137–138 |
| `NRCSSoilFieldBook_EffervescenceClass` | Effervescence Class | 139 |
| `NRCSSoilFieldBook_SalinityClass` | Salinity Class | 141 |
| `NRCSSoilFieldBook_OdorKind` | Odor Kind | 142 |
| `NRCSSoilFieldBook_OdorIntensity` | Odor Intensity | 142 |
| `NRCSSoilFieldBook_ObservationMethod` | Observation Method | 154 |

#### To-do — enumerations requiring specialized parsers (18)

The generic `_parse_generic` table parser covers standard two- and three-column
layouts.  The following enumerations need hand-written parsers in
`sources/source_nrcs.py` due to unusual PDF layout.

**Alternative: extract via FreeText.**  Because these tables exist in a PDF that
is already downloaded locally, the `FreeText` source type with a PDF file input
is a practical workaround while the dedicated parsers are pending.  Point
`--free_text` at the relevant page range excerpt or supply the table text
inline.  Example for the three Manner of Failure tables on page 116:

```bash
# Step 1 — add a FreeText source citing the Field Book PDF
python term_harvester.py \
  -a "https://www.nrcs.usda.gov/sites/default/files/2025-05/Field-Book-for-Describing-and-Sampling-Soils-Ver4.pdf#page=116" \
  --free_text "Manner of Failure classifications for soil consistence: brittleness, fluidity, and smeariness scales from the NRCS Field Book Ver. 4 page 116"

# Step 2 — if the initial extraction used Claude's knowledge rather than the PDF,
# download the PDF and re-extract from it:
python term_harvester.py -f MannerOfFailure   # downloads PDF to sources/MannerOfFailure.pdf
python term_harvester.py -c MannerOfFailure   # re-extracts from actual PDF text

# Step 3 — build schema.yaml
python term_harvester.py -b
```

The source key is derived from the `--free_text` topic string (e.g.
`"Manner Of Failure Brittleness"` → `MannerOfFailureBrittleness`).  Review the extracted YAML in
`sources/{key}.yaml` — Claude may need the text pasted inline for tables whose
pypdf extraction is fragmented.  To supply text inline, paste the relevant table
rows directly as the `--free_text` argument instead of a topic string:

```bash
python term_harvester.py \
  -a "https://www.nrcs.usda.gov/sites/default/files/2025-05/Field-Book-for-Describing-and-Sampling-Soils-Ver4.pdf#page=116" \
  --free_text "Manner of Failure – Brittleness: Non-brittle NB, Slightly brittle SB, Brittle B"
```

| Enum key | Title | Pages | Parsing challenge |
|---|---|---|---|
| `NRCSSoilFieldBook_FloodingDuration` | Flooding Duration | 30 | Dual code columns (Conv. + NASIS); codes differ for "brief" |
| `NRCSSoilFieldBook_PondingDuration` | Ponding Duration | 31 | Dual code columns (Conv. + NASIS) |
| `NRCSSoilFieldBook_ErosionKind` | Erosion Kind | 42 | Hierarchical: `water: —` parent with `sheet/rill/gully/tunnel` sub-entries |
| `NRCSSoilFieldBook_ErosionDegreeClass` | Erosion Degree Class | 42–43 | Numeric codes in `None 0 / 1 1 / 2 2 …` format; table spans page break |
| `NRCSSoilFieldBook_RedoxContrastClass` | Redox Contrast Class | 64 | Criteria expressed as Munsell delta expressions (Δh, Δv, Δc) |
| `NRCSSoilFieldBook_StructureType` | Structure Type | 103–104 | Dual code columns (Conv. + NASIS); spans two pages |
| `NRCSSoilFieldBook_MannerOfFailureBrittleness` | Manner of Failure – Brittleness | 116 | Three sub-tables share one page; sub-section anchoring required |
| `NRCSSoilFieldBook_MannerOfFailureFluidity` | Manner of Failure – Fluidity | 116 | Compound table; title wraps across lines (`moderately \nfluid MF`) |
| `NRCSSoilFieldBook_MannerOfFailureSmeariness` | Manner of Failure – Smeariness | 116 | Compound table; footnote superscripts inside title text |
| `NRCSSoilFieldBook_RootPoreQuantity` | Root and Pore Quantity | 120 | `#` NASIS codes (record actual count); Conv. codes are `1/2/3` but with optional subclasses |
| `NRCSSoilFieldBook_PoreVerticalContinuity` | Pore Vertical Continuity | 125 | Conv. code column is `—` (no formal codes); only NASIS codes present |
| `NRCSSoilFieldBook_CrackKind` | Crack Kind | 128 | Title fragments across 4 lines in PDF column layout |
| `NRCSSoilFieldBook_SpecialFeaturesKind` | Special Features Kind | 132 | Title severely fragmented across multiple lines |
| `NRCSSoilFieldBook_KsatClass` | Ksat Class | 136 | Multi-column table; each cell on its own line in pypdf output |
| `NRCSSoilFieldBook_pHMethod` | pH Method | 138 | Grouped sub-tables; titles include pH ranges; mixed-case method names |
| `NRCSSoilFieldBook_EffervescenceAgent` | Effervescence Agent | 139–140 | Chemical notation (`HCl (1N)`) starts uppercase; grouped sub-headers |
| `NRCSSoilFieldBook_ReducedConditions` | Reduced Conditions | 140 | Row title starts with Greek letter α |
| `NRCSSoilFieldBook_FluidityClass` | Fluidity Class | 160 | Title wraps mid-word across two lines (`moderately \nfluid MF`) |

---

### NAPCS Canada

See https://www.statcan.gc.ca/en/subjects/standard/napcs/2022/index and
https://www.statcan.gc.ca/en/media/5274 for the CSV download.

```bash
# Content auto-detected from CSV headers; year extracted from URL to form the source key
python term_harvester.py -a "https://www.statcan.gc.ca/en/media/5274"
python term_harvester.py -c NAPCSCanada2022
```

### Library of Congress Classification (LOC_CLASSIFICATION)

The [Library of Congress Classification](https://www.loc.gov/catdir/cpso/lcco/) is
a hierarchical system of subject headings used to organise library collections across
all areas of knowledge.  As a broad, well-maintained subject taxonomy it is useful for
picklists that require general topic or discipline selection — for example, a metadata
field for the subject area of a dataset or publication.

The classification is structured in two levels: top-level lettered classes (e.g. `S` —
Agriculture, `Q` — Science, `R` — Medicine) with subclasses beneath them (e.g. `S1-972`
— Agriculture general, `SF1-1100` — Animal culture).  Hierarchy within each subclass
is determined by numeric range containment.  The single enum produced is
`LOCClassification`.

```bash
python term_harvester.py -a "https://www.loc.gov/catdir/cpso/lcco/"
python term_harvester.py -b
```

The source downloads the HTML index page plus approximately 20 class PDFs, extracts
their text immediately via `pypdf`, and stores all text files in
`sources/LOC_CLASSIFICATION.zip`.  The PDFs are not retained after extraction.
The source key is always `LOC_CLASSIFICATION`.

To refresh:

```bash
python term_harvester.py -f LOC_CLASSIFICATION
python term_harvester.py -c LOC_CLASSIFICATION
python term_harvester.py -b
```

---

### CRediT (Contributor Roles Taxonomy)

The [CRediT taxonomy](https://credit.niso.org/) defines 14 standardised roles for
contributors to scholarly output (Conceptualization, Data Curation, Formal
Analysis, …).  The source PDF is published on Zenodo.

```bash
python term_harvester.py -a "https://zenodo.org/records/18421449"
```

Either the bare Zenodo record URL or the full file URL is accepted.  Detection
happens before any download: the URL is matched against `zenodo.org/records/{id}`
and must contain "credit" (bare record URL) or point to a `/files/` path
containing "credit" and ".pdf".

The PDF is fetched via the **Zenodo REST API** (`/api/records/{id}`) rather than
a direct download URL — Zenodo's CDN returns HTTP 403 for scripted clients on
direct file links, but the API endpoint works without authentication.  The
resolved API record URL (`https://zenodo.org/api/records/18421449`) is stored
in `harvester_config.yaml` so subsequent `-f` fetches use the same method.

The PDF is saved to `sources/CRediT.pdf`, processed immediately via `pypdf`, and
`sources/CRediT.yaml` is written in one step — no separate `-c` or `-b` call is
required for the initial add.  Each permissible value carries a `meaning` URI
pointing to the role's canonical page on `credit.niso.org`.

To re-fetch and rebuild from Zenodo:

```bash
python term_harvester.py -f CRediT
python term_harvester.py -b
```

To rebuild from an already-downloaded PDF without re-fetching:

```bash
python term_harvester.py -c CRediT
python term_harvester.py -b
```

---

### AgriFoodCA picklists

Picklist CSV files from https://github.com/agrifooddatacanada/picklists_for_schemas.
Each CSV encodes an enum with bilingual (English/French) labels and optional descriptions.

```bash
# Import all picklists from the GitHub directory in one step (uses GitHub API):
python term_harvester.py -a https://github.com/agrifooddatacanada/picklists_for_schemas/tree/main/picklists

# Or add a single picklist CSV by its raw download URL:
python term_harvester.py -a https://raw.githubusercontent.com/agrifooddatacanada/picklists_for_schemas/main/picklists/soil_drainage.csv

# Re-generate YAML from already-downloaded CSVs:
python term_harvester.py -c AFCSoilDrainage
```

Source keys are derived from filenames: `AFC` + PascalCase(stem), e.g.
`soil_drainage.csv` → `AFCSoilDrainage`, `education_level_stats_can.csv` → `AFCEducationLevelStatsCan`.

When a source document URL is found in the CSV metadata (the `source` column of the
`general` row), it is stored as `see_also` in `harvester_config.yaml`.

---

### Darwin Core Simple Record (`TDWG_DWC_Simple`)

[Darwin Core](https://dwc.tdwg.org/) is the TDWG standard for sharing biodiversity occurrence
data.  The *Simple Darwin Core* profile is a flat, single-table representation of an occurrence
record — no extension tables, no nesting — defined by a W3C XML Schema (XSD) at
`https://dwc.tdwg.org/xml/tdwg_dwc_simple.xsd`.

```bash
python term_harvester.py -a TDWG_DWC_Simple   # shorthand, or use the full XSD URL
python term_harvester.py -b
```

The URL is auto-detected as `TDWG_DWC_Simple`.  On first run `-a` registers the source, calls
`-f` and `-c` automatically, and writes `sources/TDWG_DWC_Simple.yaml`.  To refresh term comments
and vocabulary translations from the TDWG/GBIF GitHub repository:

```bash
python term_harvester.py -f TDWG_DWC_Simple   # re-fetches GBIF XML metadata and vocabulary translations
python term_harvester.py -c TDWG_DWC_Simple   # re-generates sources/TDWG_DWC_Simple.yaml
python term_harvester.py -b                    # updates schema.yaml
```

#### Configuration

To include all 224 slots (not just the four enum-backed ones) in `schema.yaml`, set
`slots: all` in `harvester_config.yaml`.  Optionally, use `key_slot` to promote a
specific field to the first position in the slot list and its section to the first
section — useful for DataHarmonizer presentation:

```yaml
sources:
  TDWG_DWC_Simple:
    content_type: TDWG_DWC_Simple
    slots: all                      # include all 224 fields, not only enum-backed ones
    key_slot: digital_specimen_id   # promote this slot and its section to first position
    # … other fields …
```

If `slots: all` is set at the top level of `harvester_config.yaml` it applies to all
sources including `TDWG_DWC_Simple`.

#### What is generated

| Item | Count | Notes |
|---|---|---|
| Slots | 224 | One per DWC Simple field, snake_case key, with `slot_uri`, `slot_group`, `range`, `description`, `comments` |
| Enums | 4 | Closed controlled vocabularies with `permissible_values`, `meaning`, and `title` |
| Class | 1 | `DarwinCoreSimpleRecord` — tree-root class listing all 224 slots |

The 224 slots are grouped into 10 sections (`slot_group`):

| Section | Example fields |
|---|---|
| Record-Level Terms | `basis_of_record`, `type`, `institution_code`, `license` |
| Occurrence | `occurrence_id`, `sex`, `life_stage`, `occurrence_status`, `recorded_by` |
| Organism | `organism_id`, `organism_name`, `associated_organisms` |
| Material Entity | `material_entity_id`, `preparations`, `disposition` |
| Material Sample | `material_sample_id` |
| Event | `event_id`, `event_date`, `habitat`, `sampling_protocol` |
| Location | `decimal_latitude`, `decimal_longitude`, `country`, `locality` |
| Geological Context | `formation`, `member`, `bed`, `earliest_epoch_or_lowest_series` |
| Identification | `identified_by`, `identification_qualifier`, `type_status` |
| Taxon | `scientific_name`, `taxon_rank`, `kingdom` through `family` |

#### Closed enumerations

| Enum | Entries | Source |
|---|---|---|
| `DCMIType` | 12 | [DCMI Type Vocabulary](https://www.dublincore.org/specifications/dublin-core/dcmi-type-vocabulary/) — `dcterms:` meanings |
| `DwCDegreeOfEstablishment` | 11 | [TDWG dwcdoe vocabulary](https://dwc.tdwg.org/doe/) — Blackburn et al. 2011 category letters (A, B1–B3, C0–C3, D1, D2, E) as keys; `dwcdoe:eXXX` meanings |
| `DwCEstablishmentMeans` | 7 | [TDWG dwcem vocabulary](https://dwc.tdwg.org/em/) — camelCase controlled values as keys; `dwcem:eXXX` meanings |
| `DwCPathway` | 53 | [TDWG dwcpw vocabulary](https://dwc.tdwg.org/pw/) — camelCase controlled values as keys; `dwcpw:pXXX` meanings |

Fields whose values are open recommendations rather than closed sets (e.g. `basis_of_record`,
`sex`, `life_stage`, `occurrence_status`, `establishment_means`) carry an `examples` list on
their slot definition instead of a range enum.

#### Locale support

When a locale such as `fr` is listed in `harvester_config.yaml`, term_harvester injects
translated titles, descriptions, and enum labels for that language into `schema.yaml` during
`-c`/`-b`.  Translations are sourced automatically during `-f` from two sets of TDWG/GBIF
GitHub XML files and cached as sidecar files in the `sources/` folder alongside the module:

| Sidecar | Contents |
|---|---|
| `source_dwc_simple_v{version}_translations.yaml` | 213 slot-level translations (title, description, comments) for `fr`, `cs`, `es`, `ru`, `zh` from `dwc-a/schemas/core/*.xml` |
| `source_dwc_simple_v{version}_vocab_translations.yaml` | 71 enum-label translations keyed by concept IRI for `DwCPathway` (53 × 6 languages), `DwCEstablishmentMeans` (7 × 6 languages), `DwCDegreeOfEstablishment` (11 × 7 languages) |

The available locale codes are `en`, `fr`, `cs`, `es`, `ru`, `zh` (slots) plus `ar`, `de`,
`nl`, `pt`, `vi`, `zh-Hant` (some enum vocabularies).  Add any desired locales to
`harvester_config.yaml`, then run `-c` and `-b`:

```yaml
# harvester_config.yaml
locales:
  - en
  - fr
```

The resulting `schema.yaml` gains an `extensions.locales.value.fr` block containing
189 translated slots and 71 translated permissible value titles.

> **Note:** Enum value descriptions are English-only in all non-English locales. The TDWG/GBIF
> vocabulary XML files provide multilingual `dc:title` labels but only a single English
> `dc:description` per concept, with no per-language variants. Slot-level translations
> (titles, descriptions, and comments) are fully multilingual.

#### Diagram

`-f` produces `sources/TDWG_DWC_Simple.drawio` — a draw.io diagram of the basic DwC elements.

---

### Codex Alimentarius (GSFA food additives) (CODEX)

The [Codex General Standard for Food Additives](https://www.fao.org/gsfaonline/)
(CXS 192-1995) is the FAO/WHO international standard governing permitted food
additives.  The source PDF is parsed into three enums per revision year:

| Enum key | Contents |
|---|---|
| `CODEX_{year}_FoodCategories` | Hierarchical food category tree (dotted-decimal codes, e.g. `01.0`, `01.1.1`) |
| `CODEX_{year}_Additives` | Permitted additives from TABLE ONE (INS codes as keys, sorted numerically by INS code) |
| `CODEX_{year}_FOOTNOTES` | Footnote definitions referenced by the permission tables |

```bash
# Add the current revision (URL always points to the latest PDF)
python term_harvester.py -a "https://www.fao.org/gsfaonline/docs/CXS_192e.pdf"

# Or add a specific dated edition:
python term_harvester.py -a "https://www.fao.org/input/download/standards/4/CXS_192_2015e.pdf"

# Rebuild schema.yaml
python term_harvester.py -b
```

The source key is `CODEX_{year}` (e.g. `CODEX_2025`), where the year is extracted
from the "CODEX STAN" or "CXS" revision line in the PDF.  The PDF is extracted
with `pdfplumber` (visual reading order, correct for multi-column tables) and
cached in `sources/{key}.zip` for fast reprocessing.  Requires the `pdfplumber`
package (`pip install pdfplumber`).

To refresh after a new Codex revision is published:

```bash
python term_harvester.py -f CODEX_2025   # re-downloads PDF, re-extracts text
python term_harvester.py -c CODEX_2025   # regenerates sources/CODEX_2025.yaml
python term_harvester.py -b              # rebuilds schema.yaml
```

---

### E Numbers (Wikidata P628) (E_NUMBER)

EU/UK food additive E numbers fetched from Wikidata via SPARQL property P628.
The resulting enum is organised into nine parent permissible values (one per EU
numeric range category) with individual E numbers as children carrying `is_a`
pointing to their range category.

Each permissible value carries:
- `title` — English Wikidata label (e.g. `curcumin`)
- `description` — Wikidata short description and/or P366 "has use" functional-role values collected during fetch
- `is_a` — parent range category key (e.g. `colours`, `preservatives`)
- `meaning: wd:Qxxx` — Wikidata entity CURIE for semantic linking

```bash
# Add the E number source (fetches SPARQL results immediately)
python term_harvester.py -a "https://www.wikidata.org/wiki/Q207810"

# Rebuild schema.yaml
python term_harvester.py -b

# Refresh from Wikidata (re-queries SPARQL, updates sources/E_NUMBER.json)
python term_harvester.py -f E_NUMBER
python term_harvester.py -c E_NUMBER
python term_harvester.py -b
```

The source key is always `E_NUMBER`.  Results are cached in
`sources/E_NUMBER.json`.  The `wd:` prefix is written to the config's
`prefix_dict` and synced into `schema.yaml` by `-b`.

**Parent range categories added to the enum:**

| Key | Title |
|---|---|
| `colours` | Colours (E100-E199) |
| `preservatives` | Preservatives (E200-E299) |
| `antioxidants` | Antioxidants and acidity regulators (E300-E399) |
| `thickeners` | Thickeners, stabilisers and emulsifiers (E400-E499) |
| `acidity_regulators` | Acidity regulators and anti-caking agents (E500-E599) |
| `flavour_enhancers` | Flavour enhancers (E600-E699) |
| `antibiotics` | Antibiotics (E700-E799) |
| `glazing_agents` | Glazing agents, gases and sweeteners (E900-E999) |
| `additional_additives` | Additional additives (E1000-E1599) |

---

### USDA FDC Reference Terms (FoodData Central) (USDA_FDC)

Builds enumerations from the tables of the USDA FoodData Central (FDC)
Foundation Foods CSV release, rather than extracting text from a PDF.  The
release zip is kept unmodified as `sources/USDA_FDC_Reference_Terms.zip`, and
`-c` reads the FDC tables straight out of it.  The config entry's `enums` list
names which enumerations to build; `USDA_FDC_Nutrient` is the first.
[`sources/README_USDA_FDC_Reference_Terms.md`](sources/README_USDA_FDC_Reference_Terms.md)
documents the generated YAML and lists its cross-mappings for review.

```bash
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
          - USDA_SR_Nutrient:513
        unit:
          ucum_code: g
```

USDA publishes no IRIs for SR nutrient numbers either, so the `USDA_SR_Nutrient`
prefix expands to
`https://github.com/ClimateSmartAgCollab/term-harvester/USDA_SR_Nutrient/` by
default, and the `USDA_FDC_Nutrient` prefix used by the reverse mapping (below) to
`https://github.com/ClimateSmartAgCollab/term-harvester/USDA_FDC_Nutrient/`; set
`prefix_dict: {USDA_SR_Nutrient: ..., USDA_FDC_Nutrient: ...}` in the config entry to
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
            Reference_Enumeration]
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
name, its `exact_mappings` give the FDC nutrient id as a `USDA_FDC_Nutrient` CURIE
(`USDA_FDC_Nutrient:1003` on SR number `203`), and its `unit` the UCUM code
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
      CHEBI_15756:
        title: hexadecanoic acid
        description: A straight-chain, sixteen-carbon, saturated long-chain fatty acid.
        is_a: CHEBI_18059
        meaning: CHEBI:15756
        related_mappings:
          - CDNO:0200076
        exact_mappings:
          - USDA_FDC_Nutrient:1265
```

`related_mappings` holds the CDNO "concentration of ... in material entity"
term, and `exact_mappings` the FDC nutrient(s) mapped to the chemical, as
`USDA_FDC_Nutrient` CURIEs.  Branches and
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

Each food's key is its `ndb_id` (the NDB number, e.g. `1138`) and its
`title` the curated `object_label` (which corrects some USDA names).  Foods are
grouped with `is_a` under their USDA food category, the sheet's
`object_category`.  Those names are the FDC food category names, matched
without regard to case, so each category value is keyed by its FDC category
code and title as in `USDA_Food_Category`, with `exact_mappings` to that value
(`USDA_Food_Category:1300`).  A name that is not an FDC category is kept as its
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
          - USDA_Food_Category:0100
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
`FOODON` and `USDA_Food_Category` prefixes to the source and schema. 

**Engineering ToolBox (ETB) tables.**  Foods that match a material in one
of the four Engineering ToolBox food tables of the
[Engineers_Toolbox source](#engineering-toolbox-food-tables-engineers_toolbox-etb)
carry it as a CURIE under that table's prefix: `ETB_BD:grain_barley` for "Grain,
Barley" in the bulk density table (the tables have no ids, so the local id is
the material name in lower case with other characters turned into `_`; the
prefix expands to the page URL plus `#`).  Each table has its own prefix
because the same material name is a different row in each table.  The matches
were checked by hand and are listed in `_ETB_MAPPINGS` (bulk density) and
`_ETB_SHC_MAPPINGS`, `_ETB_PH_MAPPINGS` and `_ETB_WATER_MAPPINGS`:

| Prefix | Table | Materials | Mapped | Exact (foods) |
|---|---|---|---|---|
| `ETB_BD` | [bulk density](https://www.engineeringtoolbox.com/foods-materials-bulk-density-d_1819.html) (kg/m3) | 48 | 26 | 25 (20) |
| `ETB_SHC_Isobaric_Food` | [specific heat](https://www.engineeringtoolbox.com/specific-heat-capacity-food-d_295.html) above and below freezing (kJ/(kg K)) | 232 | 165 | 141 (135) |
| `ETB_PH` | [pH](https://www.engineeringtoolbox.com/food-ph-d_403.html) (approximate) | 109 | 78 | 59 (59) |
| `ETB_WATER` | [water content](https://www.engineeringtoolbox.com/water-content-d_131.html) before and after drying (%) | 54 | 33 | 31 (31) |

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
rows, with a fourth field, the prefix, for a table other than `ETB_BD`) adds
to the lists.

```yaml
      '20004':
        title: Barley, hulled
        is_a: '2000'
        exact_mappings:
          - FOODON:00004263
          - ETB_BD:barley
          - ETB_BD:grain_barley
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
          - ETB_BD:mayonnaise
        annotations:
          single_taxon: 0
```

The same foods keyed by FoodOn term, `FOODON_FDC_Map`, are built by the
[FoodOn reference ingredients source](#foodon-reference-ingredients-foodon_reference_ingredient-foodon_ref)
(`FOODON_Reference_Ingredient`), which reads this source's foods.

**`Reference_Enumeration`** (title "Reference Enumeration") lists the physical
variables that the reference data tables give values in, each with its unit as
a UCUM code and, where OLS gave one, an ontology term in `meaning`.  Variables
of one kind sit under a group value (`is_a`).

| Group | Variable | Unit | Ontology id | Filled from |
|---|---|---|---|---|
| specific heat capacity (AGROVOC:c_7282) | at ambient room temperature | `kJ/(kg.K)` | | ETB value above freezing |
| | just below freezing | `kJ/(kg.K)` | | ETB value below freezing |
| | at boiling point | `kJ/(kg.K)` | | no source yet |
| | bulk density | `kg/m3` | NCIT:C134260 (Powder Bulk Density) | ETB bulk density |
| | household measure density | `g/mL` | | FDC portion tables (`USDA_FF_Portions`, `USDA_SR_Portions`) |
| | pH | `[pH]` | NCIT:C45997 | ETB pH |
| water content (AGROVOC:c_4886) | before drying | `%` | | ETB water content |
| | after drying | `%` | | ETB water content |
| | true nutrient retention factor | `%` | FOODON:00003843 | USDA Nutrient Retention Factor table (`USDA_NRF`) |

No OBO ontology on OLS has a specific heat capacity class (NCIT has only its
unit), so the group takes AGROVOC's "specific heat".  `-c` adds the `AGROVOC`
and `NCIT` prefixes.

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
(default: all nine).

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

All nine sit in `sources/USDA_FDC_Reference_Terms.zip`, beside the FDC
files and `food_category.csv` they are built from.  The food category column
holds the FDC food category code (`0100`), the key of its `USDA_Food_Category`
value.  The nutrient and derivation tables have four header rows: the
column's group (`food`, or the nutrient's group in `USDA_FDC_Nutrient`), its
title (`rdfs:label` over the description), its ontology id (the nutrient's
ChEBI `meaning` where it has one, else its `USDA_FDC_Nutrient` CURIE), and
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
		rdfs:label		USDA_FDC_Nutrient:1004	USDA_FDC_Nutrient:1003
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

### Engineering ToolBox food tables (Engineers_Toolbox) (ETB)

[The Engineering ToolBox](https://www.engineeringtoolbox.com/) "provides a
wide range of free tools, calculators, and information resources aimed at
engineers and designers. [...] The content in The Engineering ToolBox is
copyrighted but can be used with NO WARRANTY or LIABILITY."  The
`source_engineers_toolbox.py` module (content type `ETB`) reads nine of its
tables, each with its own parser (`parse_etb_bd`, `parse_etb_shc_isobaric_food` and so on).
Each table is an enum of its materials and a data table of its values, in
metric units only:

| Key | Title (from the page's citation) | Columns | Unit |
|---|---|---|---|
| `ETB_BD` | The Engineering ToolBox (2012). Food Products - Bulk Densities | `bulk_density_min/max_kg_per_m3` | `kg/m3` |
| `ETB_SHC_Isobaric_Food` | The Engineering ToolBox (2003). Food and Foodstuff - Specific Heat | `specific_heat_above_freezing_min/max_kJ_per_kg_K`, `specific_heat_below_freezing_min/max_kJ_per_kg_K` | `kJ/(kg.K)` |
| `ETB_SHC_Isobaric_Liquid` | The Engineering ToolBox (2003). Specific Heat of Common Liquids and Fluids | `temperature_min/max_C` (from a temperature in the name, "Ammonia, 238 oF"), `specific_heat_min/max_kJ_per_kg_K` | `Cel`, `kJ/(kg.K)` |
| `ETB_SHC_Isobaric_Solid` | The Engineering ToolBox (2003). Solids - Specific Heats | `temperature_min/max_C` (from a temperature in the name, "Ice -40 oF", "Iron, 20 oC"), `specific_heat_min/max_kJ_per_kg_K` | `Cel`, `kJ/(kg.K)` |
| `ETB_SHC_Isobaric_Water` | The Engineering ToolBox (2004). Specific Heat Capacity of Water: Temperature-Dependent Data and Calculator | `temperature_min/max_C`, `specific_heat_min/max_kJ_per_kg_K` (cp of liquid water as the page gives it, at 0.01, 20 and 100 °C only; below 0 °C water is ice, in `ETB_SHC_Isobaric_Solid`) | `Cel`, `kJ/(kg.K)` |
| `ETB_DENSITY` | The Engineering ToolBox (2010). Densities of common Products | `density_min/max_kg_per_m3` (converted from lb/ft3) | `kg/m3` |
| `ETB_PH` | The Engineering ToolBox (2003). Food and Foodstuff - pH Values | `ph_min/max` | `[pH]` |
| `ETB_STORAGE` | The Engineering ToolBox (2004). Fruits and Vegetables - Optimal Storage Conditions | `storage_temperature_min/max_C`, `chill_point_C`, `freezing_point_C` (converted from °F), `relative_humidity_min/max_percent`, `top_ice_accepted`, `water_sprinkle_accepted`, `ethylene_production`, `ethylene_sensitive`, `storage_life` (as given), `storage_life_min/max_days` (a month as 30 days), `comments` | `Cel`, `%`, `d` |
| `ETB_WATER` | The Engineering ToolBox (2003). Water Content in Food and other Products | `water_before_drying_min/max_percent`, `water_after_drying_min/max_percent` | `%` |

Values the page gives in US customary units are read as such and converted
here: °F to °C (one decimal) on the storage page and in liquid and solid names
(a °C value in a name is kept as given), lb/ft3 to
kg/m3 (four significant figures) on the density pages.  Their "(deg C)" and
"(kg/m3)" header buttons show or hide metric values across several columns
at once, so those values are not used.  The specific heat tables give the
isobaric specific heat capacity, cp (the liquids and solids pages label it
so), and are read from their kJ/(kg K) columns.  A storage comment's "35-40 F (2-4 C)" becomes
"2-4 C".

```bash
# All nine tables under one ETB entry (the description is the site's own)
python term_harvester.py -a https://www.engineeringtoolbox.com/
# One table as its own entry, with the page URL as source_ontology
python term_harvester.py -a https://www.engineeringtoolbox.com/food-ph-d_403.html
# A table page saved from a browser (HTML or a .mhtml web archive), if the
# site refuses the download
python term_harvester.py -a downloads/Food_and_Foodstuff_-_pH_Values.mhtml
python term_harvester.py -f ETB_PH
```

`-a` and `-f` download each table page as HTML and store its table as
`{key}.tsv` in `sources/ETB.zip` (one row per material: `id`, `material`, then
the table's columns; a single value fills both its min and max, and rows with
no values are kept).  A material the table lists twice is kept once when its
values are the same, and otherwise again as `_2` (`ETB_STORAGE:cauliflower_2`),
with a warning.  The entry's `title` is the page's citation line ("The
Engineering ToolBox (2003). Food and Foodstuff - pH Values"), read again on
each download.  The main `ETB` entry lists its tables in `tables:` (default
all nine) and skips any table that has its own entry.  `-c` writes
`sources/{key}.yaml` with one enum per table (`ETB_PH` and so on): the key is
the local id, `title` the material name and `meaning` the CURIE
(`ETB_PH:apples`).  It also writes the tables' schema there, in place of the
one-slot-per-enum menus other sources get:

- **A slot per TSV column**, named for its header (`id`, `material`, `ph_min`,
  `specific_heat_above_freezing_min_kJ_per_kg_K`, `storage_life`, ...), with a
  title, description, `range` (`float`, or `string` for a text column; `id` is
  the `uriorcurie` identifier) and `unit: {ucum_code: ...}`.  A column two
  tables share (`temperature_min_C`) is one slot.
- **A slot per variable** the tables measure (`ph`, `bulk_density`,
  `specific_heat`, `storage_temperature`, `water_content`, ...): each min and
  max column is `is_a` its variable, and a narrower variable `is_a` a broader
  one (`specific_heat_above_freezing` is_a `specific_heat`).  A variable
  carries its unit and, where known, its mappings (`ph` exact NCIT:C45997,
  `bulk_density` exact NCIT:C134260, `water_content` exact AGROVOC:c_4886,
  `specific_heat` broad AGROVOC:c_7282).
- **A class per table**, named in `TABLES[key]["class"]` (`ETBpH`,
  `ETBBulkDensity`, `ETBStorageConditions`, ...), whose slots are the table's
  columns in TSV order.

With `slots:` set on the entry (or globally), `-b` copies these slots and
classes into `schema.yaml` as the source gives them, and drops the source's
slots it no longer has (such as the old `etb_ph` menu slots).  Auto-slots
leaves ETB yaml files alone.

```yaml
  ETB_PH:
    title: The Engineering ToolBox (2003). Food and Foodstuff - pH Values
    name: ETB_PH
    content_type: ETB
    file_format: zip
    reachable_from:
      source_ontology: https://www.engineeringtoolbox.com/food-ph-d_403.html
    see_also: https://www.engineeringtoolbox.com/
    slots: all
```

---

### FoodOn reference ingredients (FOODON_Reference_Ingredient) (FOODON_REF)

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

### CANSIS Glossary of Terms in Soil Science (CANSIS_GLOSSARY)

The Canadian National Soil DataBase [CANSIS Glossary](https://sis.agr.gc.ca/cansis/glossary/)
contains English and French term/definition pairs for soil science terminology
published by Agriculture and Agri-Food Canada.

```bash
# Add the glossary (downloads all A-Z letter pages, EN and FR)
python term_harvester.py -a "https://sis.agr.gc.ca/cansis/glossary/"

# Rebuild schema.yaml
python term_harvester.py -b
```

The source key is `CANSIS_GLOSSARY`.  All letter pages (A–Z plus numeric
entries) plus four supplementary table pages are downloaded and stored in
`sources/CANSIS_GLOSSARY.zip`.  The `-c` step parses `<dl><dt><dd>` term/
definition pairs from the English pages and writes a flat enum.

**French locale extensions** are handled by a separate utility script
(`sources/source_cansis_translate.py`) that bridges the independent French
glossary via machine translation and fuzzy term matching.  It requires
`pip install deep-translator` and produces output for human review before
applying:

```bash
# Translate FR glossary entries to EN for matching (requires deep-translator)
python sources/source_cansis_translate.py --translate
# Review CANSIS_GLOSSARY_translated_fr.tsv, then apply
python sources/source_cansis_translate.py --apply [--threshold 0.65]
# Re-run -c or -b to incorporate the FR extensions
python term_harvester.py -c CANSIS_GLOSSARY
python term_harvester.py -b
```

To refresh the glossary:

```bash
python term_harvester.py -f CANSIS_GLOSSARY   # re-downloads all pages into zip
python term_harvester.py -c CANSIS_GLOSSARY   # regenerates sources/CANSIS_GLOSSARY.yaml
python term_harvester.py -b
```

---

### CSSC (Canadian System of Soil Classification)

The [Canadian System of Soil Classification](https://sis.agr.gc.ca/cansis/taxa/cssc3/)
(Third Edition, 1998) defines a hierarchical taxonomy of Canadian soils across three
categorical levels — Order, Great Group, and Subgroup — all produced as a single enum
(`CSSC_SoilOrder`) with `is_a` links connecting each level to its parent.

```bash
python term_harvester.py -a "https://sis.agr.gc.ca/cansis/taxa/cssc3/index.html"
python term_harvester.py -b
```

The source key is always `CSSCv3_SoilOrder`.  All 84 HTML pages (index, chapters 4–13,
and all Great Group pages, in English and French) are downloaded and stored in
`sources/CSSCv3_SoilOrder.zip`.

**Enum structure:**

| Level | Count | Code format | Example | `is_a` |
|---|---|---|---|---|
| Soil Order | 10 | 2-letter | `BR` (Brunisolic Order) | — |
| Great Group | ~31 | `{ORDER}.{GG}` | `BR.MB` (Melanic Brunisol) | order code |
| Subgroup | ~231 | `{PREFIX}.{GG}` | `O.MB` (Orthic Melanic Brunisol) | great group code |

The `is_a` hierarchy enables `reachable_from` with `source_nodes` to retrieve any
branch of the taxonomy.  For example, to include only the Brunisolic order and all
its great groups and subgroups:

```yaml
# harvester_config.yaml
CSSCv3_SoilOrder:
  content_type: CSSC
  reachable_from:
    source_ontology: https://sis.agr.gc.ca/cansis/taxa/cssc3/index.html
    source_nodes: [BR]
    include_self: true
```

English and French titles and descriptions are included for all 272 terms.  French
translations are stored in the `extensions.locales.value.fr` block of
`sources/CSSCv3_SoilOrder.yaml`.

To refresh:

```bash
python term_harvester.py -f CSSCv3_SoilOrder   # re-downloads all 84 HTML pages into zip
python term_harvester.py -c CSSCv3_SoilOrder   # regenerates sources/CSSCv3_SoilOrder.yaml
python term_harvester.py -b                    # rebuilds schema.yaml
```

---

## FreeText

For picklists described in free prose — inline text, a `.txt` file, or a `.pdf`
document.  See [FreeText source type](#freetext-source-type) for full details.

```bash
# Register the source. With a short topic string Claude draws on its training
# knowledge rather than the source document — useful as a quick placeholder.
# The source URL is stored in source_ontology and added as see_also in the
# generated enum YAML. A #page or section anchor is preserved if supplied.
python term_harvester.py \
  -a "https://static.ixambee.com/public/miscellaneous-pdf/physical_and_chemical_properties_of_soil1720241418.pdf" \
  --free_text "soil aeration status"

# Download the source PDF, then re-extract from its actual text so the enum
# reflects the document rather than Claude's general knowledge.
python term_harvester.py -f SoilAerationStatus
python term_harvester.py -c SoilAerationStatus

# Web page source with a section anchor — anchor stored in config and enum see_also
python3 ../term_harvester.py --input config.yaml \
  -a "https://www.undrr.org/understanding-disaster-risk/terminology/hips/en0303" \
  --free_text "Soil sodicity class (SAR/ESP)"
```

---

### FreeText source type

The `FreeText` content type lets you extract picklist enumerations from
unstructured text — method-section descriptions, field-book prose, PDF
appendices, or any passage that describes a scale or classification — using
Claude (`claude-opus-4-8`) as the extraction engine.

### When to use

Use FreeText when a controlled vocabulary exists only in human-readable form:
no machine-readable OWL ontology, no LOINC JSON, no STATCAN classification
page.  Examples: a crop lodging scale described in a journal article, a soil
pH interpretation table in a field guide PDF, a grain quality rating in a
grower's manual.

### How it works

1. You supply a citation URL and enough relevant text (inline or as a file) to scope what you want converted from the source document.
2. Claude reads the text and returns a JSON structure containing **one or more
   named enumerations** — one per distinct scale or classification found in the
   input.  Each enum has ordinal permissible values ordered from lowest/worst
   to highest/best.
3. All extracted enums are written together to a single `sources/{key}.yaml`
   and a `content_type: FreeText` entry is added to `harvester_config.yaml`.
4. The original text is stored in the `description` field of the config entry
   so extraction can be repeated without re-supplying the text.

> **Multiple enumerations from one extraction:** if the input passage describes
> several distinct scales or classifications, Claude extracts all of them in one
> call.  For example, a field-book page covering brittleness, fluidity, and
> smeariness will yield three separate enums — `BrittlenessScale`,
> `FluidityClass`, `SmearyClass` — all stored in a single `sources/{key}.yaml`
> under the one source key.  Use `include` / `minus` in `harvester_config.yaml`
> to select a subset when building `schema.yaml`.

### Input forms

There are two ways to invoke FreeText extraction:

| Trigger | How it works |
|---|---|
| **`-a URL`** pointing to HTML, PDF, or plain text | Document is fetched automatically and sent to Claude.  Add an anchor fragment (`#text=phrase`, `#page=N`, bare HTML id) to scope the extraction window to a specific passage.  No `--free_text` flag needed. |
| **`-a URL --free_text TEXT\|FILE`** | You supply the extraction text directly (inline string, `.txt`, or `.pdf`).  The URL is stored as a citation; its document is not used as Claude's extraction input. |

#### URL-only (no `--free_text`)

When the `-a` URL points to an HTML page or a PDF, the file type is detected
from the HTTP `Content-Type` response header — no `.html` or `.pdf` extension
is required in the URL.  The document is fetched automatically and sent to Claude.  **For long documents, add an anchor fragment to scope the extraction
window to the relevant passage:**

```bash
# HTML article — Content-Type: text/html detected from server response
python term_harvester.py \
  -a "https://link.springer.com/article/10.1186/s12870-025-07322-y#text=A visual estimation of lodging before harvest"

# Same paper in PDF form — Content-Type: application/pdf
python term_harvester.py \
  -a "https://bmcplantbiol.biomedcentral.com/counter/pdf/10.1186/s12870-025-07322-y.pdf#text=A visual estimation of lodging before harvest"
```

The `#text=` anchor scopes the 10 000-character extraction window to the paragraph
that begins with that phrase (starting 200 characters before the first match).
The Springer article URL contains no file extension; content-type detection
makes both forms work identically.

#### With `--free_text`

Supply extraction context directly as an inline string or local file:

| Form | Example |
|---|---|
| Inline description | `--free_text "Scale of 1–9 where 9 = no lodging"` |
| Plain-text file | `--free_text methods.txt` |
| PDF file | `--free_text /path/to/appendix.pdf` |

When `--free_text` is an inline string or local file path, **Claude's
extraction input is the `--free_text` content, not the URL document**.  The
URL is stored as the citation and, for HTTP/HTTPS URLs, the source document is
also downloaded and saved as `content.{ext}` inside `sources/{key}.zip` as
backing storage — but the initial extraction always uses the `--free_text`
text.  A short topic string produces a plausible enum from Claude's training
knowledge; a longer excerpt or file produces a grounded extraction.

The `description` field written to `harvester_config.yaml` is a short
Claude-generated summary derived from the extracted enum descriptions — it is
**not** a copy of the `--free_text` string.  The inline text itself is
preserved as `extracted_text.txt` inside the zip so `-c` reuses the same
extraction window on subsequent runs.

#### Anchoring the extraction window

Text extracted from fetched documents is capped at 10 000 characters.  For long
documents the cap will silently discard the relevant section unless you anchor
the extraction window using a URL fragment:

| Fragment | Works for | Effect |
|---|---|---|
| `#page=116` or `#page=116-118` | PDF | Extract only the specified page(s) |
| `#element-id` (bare id, no `=`) | HTML | Start from the element with that `id=` attribute |
| `#text=phrase` | Any | Find the first occurrence of the phrase; start the window 200 chars before it |

When the document is truncated and no anchor is present, the tool prints a tip
suggesting the appropriate form.

For very long PDF field books or specification documents, `#page=N` is the most
reliable anchor.  Use `#text=` when the relevant content spans multiple pages
or the exact page number is not known.

### Code assignment

Claude chooses permissible-value codes according to these rules:

| Source condition | Code strategy |
|---|---|
| Source provides explicit codes (letters, numbers, abbreviations) | Codes are reproduced exactly as they appear |
| Source has no explicit codes | 2–3 letter uppercase abbreviation from each label's significant words (e.g. "Poorly aerated" → `PA`, "Moderately aerated" → `MA`, "Well aerated" → `WA`, "None" → `NO`) |
| Source uses an explicit numeric rating scale (e.g. 1–9) | Integers are used as codes; a label is supplied for each |

Abbreviations within one enum must be distinct — a third letter is added to
resolve clashes.  Sequential integers are only used when the source document
itself uses them; they are not invented for non-numeric vocabularies.

### Workflow

**Initial setup** — `-a` with `--free_text` is self-contained: Claude runs
immediately, `sources/{key}.yaml` is written, and the entry is registered in
`harvester_config.yaml`.  Go straight to `-b` from there.

After extraction Claude prints the enums it found and its suggested source key,
then prompts you to confirm or rename before anything is written:

```
  Claude extracted 3 enum(s): MannerOfFailure, BrittlenessScale, FluidityClass
  Suggested source key: 'MannerOfFailure'
  Source key [MannerOfFailure]: SoilConsistenceFailure
  Added source 'SoilConsistenceFailure' to harvester_config.yaml
```

Press Enter to accept the suggestion, or type a replacement.  The key must be a
valid identifier (letters, digits, underscores; start with a letter).  Entering
a key that already exists in the config is rejected and you are re-prompted.
This prevents `-a` from ever overwriting an existing source.

> **Note:** When `--free_text` is an inline string, Claude's extraction input
> is that string — the URL is stored as the citation and, for HTTP/HTTPS URLs,
> the source document is also downloaded as backing storage, but Claude does
> **not** see the URL content during the initial `-a` run.  A short topic
> string (e.g. `"soil aeration status"`) therefore produces a plausible enum
> from Claude's training knowledge rather than from the document.
> For extraction grounded in the actual document: either use URL-only mode
> (omit `--free_text` and let content-type detection fetch the page), or run
> `-f [key]` then `-c [key]` after the initial `-a`.

```bash
# URL-only: page fetched automatically, enum grounded in actual article text
python term_harvester.py \
  -a "https://link.springer.com/article/10.1186/s12870-025-07322-y#text=A visual estimation of lodging before harvest"

# --free_text topic string: enum drawn from Claude's general knowledge, URL is citation only
python term_harvester.py \
  -a "https://static.ixambee.com/public/miscellaneous-pdf/physical_and_chemical_properties_of_soil1720241418.pdf" \
  --free_text "soil aeration status"

python term_harvester.py -b
```

To ground a `--free_text`-initiated source in the actual document:

### What is stored locally

The table below summarises what is saved to `sources/` for each FreeText scenario.
Claude always receives at most 10 000 characters regardless of the original document size.

| Trigger | Local file | Contents |
|---|---|---|
| `-a URL` (no `--free_text`) — PDF or HTML | `sources/{key}.zip` | `content.{ext}` — **full original document**; `extracted_text.txt` — the ≤10 000-char window sent to Claude (cached so repeated `-c` runs use the same text) |
| `-a URL` (no `--free_text`) — other format | `sources/{key}.{ext}` | Full original document |
| `-a URL --free_text FILE` | `sources/{key}.{ext}` | Full original source file copied as-is; Claude receives ≤10 000 chars extracted from it |
| `-a URL --free_text TEXT` (inline string) | `sources/{key}.zip` | `extracted_text.txt` — the inline string (what Claude receives); `content.{ext}` — full URL document, if URL is HTTP/HTTPS and reachable |
| `-f key` | `sources/{key}.zip` or `sources/{key}.{ext}` | Full original document re-downloaded; no cached extraction window — the next `-c` re-extracts with a fresh ≤10 000-char cap |

Running `-f` discards any cached extraction window and forces a fresh re-extraction on the next `-c`.

**Later, to keep a FreeText source up-to-date**, use `-f` which re-downloads the full
document and immediately re-runs Claude extraction:

| Command | What it does |
|---|---|
| `python term_harvester.py -f SoilAerationStatus` | Re-downloads the full source document to `sources/SoilAerationStatus.zip` (stored as `content.{ext}`), then immediately runs Claude extraction and writes `sources/SoilAerationStatus.yaml`. |
| `python term_harvester.py -c SoilAerationStatus` | Runs Claude on the best available local text: `extracted_text.txt` from the zip if present (the cached window from `-a` time), otherwise re-extracted from `content.{ext}`, otherwise the `description` field from `harvester_config.yaml`. Prints a diff and writes `sources/SoilAerationStatus.yaml`. |

A typical refresh cycle:

```bash
python term_harvester.py -f SoilAerationStatus   # re-download full document + re-run Claude
python term_harvester.py -b                       # rebuild schema.yaml after reviewing output
```

To re-run Claude on an already-downloaded document without re-fetching:

```bash
python term_harvester.py -c SoilAerationStatus   # re-extract from cached local file
python term_harvester.py -b
```

**BECAUSE AI PARSING OF SOURCE IS NONDETERMINISTIC, regeneration of FreeText
content types has to be explicitly and manually performed and reviewed.**
`-f all` and `-c` with no arguments both silently skip FreeText sources.
FreeText sources must always be regenerated consciously via an explicit
`-c [key]`, and the printed diff must be reviewed before running `-b`.

When `-c [key]` runs, text is sourced in this priority order:

1. Locally downloaded file `sources/{key}.{ext}` (saved by a prior `-f [key]`)
2. URI fetched temporarily — not saved to disk
3. Stored `description` text from `harvester_config.yaml`

### Config entry

```yaml
SoilAerationStatus:
  title: Soil Aeration Status
  name: SoilAerationStatus
  version: null
  content_type: FreeText
  file_format: yaml
  reachable_from:
    source_ontology: https://static.ixambee.com/public/miscellaneous-pdf/physical_and_chemical_properties_of_soil1720241418.pdf
  download_date: '2026-06-08'
  description: soil aeration status
```

The `--free_text` string is stored verbatim as the `description` field in `harvester_config.yaml` so that future `-c [key]` runs send the same topic prompt to the LLM.  This is intended to encourage — but not guarantee — determinism and reproducibility: given the same source document and the same description string, LLM re-extraction should produce a structurally similar enum.  LLM output is inherently non-deterministic, so treat the stored description as a best-effort reproducibility seed rather than a strict specification.

See [Python code notes → API key setup](#api-key-setup) for instructions on setting `ANTHROPIC_API_KEY`.

---

## Term Search

The `--search` option lets you find terms and enumerations across all sources
that have been processed with `-c`, without needing the grand unified schema.yaml to be built.
It is useful for exploring what controlled vocabulary is available before building
a data specification, or for quickly verifying that a concept is covered.

### Basic usage

```bash
# Plain-text report (default)
python term_harvester.py --input myconfig.yaml --search 'soil acidity'

# Markdown table, redirect to a file for viewing in a Markdown renderer
python term_harvester.py --input myconfig.yaml --format markdown --search 'soil acidity' > results.md

# Multiple space-separated queries in one run
python term_harvester.py --input myconfig.yaml --format markdown \
  --search 'soil drainage' 'soil texture' 'soil pH'
```

### Structured queries (term:description)

A query may include a description separated by a colon: `term:description`.

```bash
python term_harvester.py --input myconfig.yaml \
  --search 'excess drainage:a categorical drainage classification for soils'
```

The description is **not** used in local keyword scoring — only the term before
the colon drives FTS5 matching and token overlap.  The description is forwarded
to API search endpoints (OLS4, BioPortal) and, when `--ai` is given, to Claude
as semantic context for synonym generation.  This lets you narrow API results
without eliminating local matches that lack the description words.

### How matching works

`--search` uses a two-stage ranking approach.

**Stage 1 — FTS5 full-text index**

During `-c`, a SQLite FTS5 index is built at `sources/search_index.db` using a
Porter stemmer.  The stemmer maps morphological variants to a common root, so
querying `excess drainage` automatically finds *"Excessively Drained"* because
`excess` and `excessive/excessively` share the stem `excess`, and `drain`,
`drainage`, and `drained` share the stem `drain`.

Labels are weighted 5× over definitions during BM25 scoring.  FTS5 scores are
normalised to a 0–0.85 range; exact phrase substring matches in the label or
definition score 1.0.  If the index file is absent, the search falls back to
token-overlap scoring directly against the source YAML files.

**Stage 2 — API search**

When the `apis` block in `harvester_config.yaml` is configured, OLS4 and
BioPortal are queried in parallel for each search term.  API results are merged
with local results, deduplicated by term ID, and re-ranked.

### `--ai` flag: synonym expansion and AI re-scoring

Adding `--ai` activates two additional Claude-powered steps (requires `ANTHROPIC_API_KEY` — see [Python code notes](#python-code-notes)).

**Step 1 — Synonym expansion (Claude Haiku)**

Before search, Claude is called once per query to generate 3–5 close synonyms
that might appear in controlled vocabularies.  All synonyms are searched
alongside the original query, and results are pooled back to the original term.

For example, `--search 'soil acidity'` might expand to:

> *soil pH · soil reaction · hydrogen ion concentration in soil ·
> soil acidification · active acidity in soil*

This catches terms like *"Reaction (pH)"* or *"Soil pH class"* that would not
match the string `soil acidity` literally.

**Step 2 — AI re-scoring (Claude Sonnet)**

After pooling, Claude re-evaluates the full candidate set and assigns a
relevance score (0–1) for each match against the original query intent.  This
re-ranking is especially useful when synonym expansion retrieves many candidates
that are only tangentially related to the original concept.

### Reading the Markdown output

Use `--format markdown` and redirect to a `.md` file to view results in any
Markdown renderer (GitHub, VS Code preview, Obsidian, etc.).

```bash
python term_harvester.py \
  --input examples/agrifoodca/config.yaml \
  --format markdown \
  --ai \
  --search 'soil acidity' > soil_acidity.md
```

Example output:

| Source | Type&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; | Score | Parent | ID | Label | Definition&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; |
|---|---|---|---|---|---|---|
| NRCSSoilFieldBook | enum<details><summary>8 children</summary>VE · EX · VS · S · SL · N · MH · H</details> | 1.00 | | NRCSSoilFieldBook_ReactionPH | Reaction (pH) | Soil **acidity** and alkalinity expressed as a **pH** value, ranging from very strongly **acid** (≤4.4) to very strongly alkaline (≥9.1). |
| NRCSSoilFieldBook | term | 0.92 | NRCSSoilFieldBook_ReactionPH | VS | Very Strongly Acid | **Soil** **pH** 4.5–5.0. Common in forested mineral soils and many organic soils in humid climates. |
| NRCSSoilFieldBook | term | 0.87 | NRCSSoilFieldBook_ReactionPH | EX | Extremely Acid | **Soil** **pH** < 3.5. Found in acid sulphate soils and highly organic soils with advanced decomposition. |
| NSDBSNTv2 | enum<details><summary>7 children</summary>1 · 2 · 3 · 4 · 5 · 6 · 7</details> | 0.72 | | NSDB_PMCHEM1 | Parent Material Chemical Property | Chemical characteristics of the parent material including **acidity**, base saturation, and mineral weathering potential. |

**Column guide:**

| Column | Contents |
|---|---|
| Source | The source key from `harvester_config.yaml` |
| Type | `enum` (a full enumeration) or `term` (an individual permissible value). For enums, a collapsible `N children` list shows all member terms. |
| Score | Relevance score 0–1.  Scores ≥ 0.85 indicate strong label matches; scores from FTS5 stemming cap at 0.85; API and AI scores fill the range. |
| Parent | For `term` rows, the enum key the term belongs to. |
| ID | The permissible-value key or enum key. |
| Label | The human-readable title. |
| Definition | Truncated definition with **matched query tokens bolded**. |

---

## `harvester_config.yaml` — source entry structure

Each entry under `sources:` may carry the following optional filtering and
configuration attributes in addition to the required `content_type`,
`file_format`, and `reachable_from` fields.

### `minus` — exclude content during `-b` build

```yaml
MySource:
  content_type: OWL
  minus:
    concepts: [environmental feature, quality]   # exclude whole enums by key or label
    permissible_values: [ENVO:00000001]           # exclude specific PV keys
    status: [DEPRECATED]                          # exclude PVs by status field (OWL only)
```

### `include` — restore excluded content, or whitelist-only mode

When used **with** `minus`, `include` is applied after `minus`, restoring
specific items even when an ancestor was excluded.

When used **without** `minus`, `include` acts as a whitelist: all enums (or
permissible values) from the source are excluded by default, and only the items
listed in `include` are imported.

```yaml
# With minus: restore water body despite its ancestor being excluded
MySource:
  content_type: OWL
  minus:
    concepts: [environmental feature]
  include:
    concepts: [water body]                        # restore this subtree despite minus
    permissible_values: [ENVO:00000123]           # restore specific PV keys

# Without minus: import only the listed enums (all others are excluded)
MySource:
  content_type: LinkML
  include:
    concepts: [BiomeEnum, HabitatEnum]            # only these two enums are imported
```

#### OWL sources — `include` always implies whitelist at the class level

For `OWL` sources processed by `-c`, `include.concepts` triggers whitelist
mode regardless of whether `minus` is also present.  All top-level OWL classes
start excluded; only the subtrees named in `include` are restored.  `minus`
then fine-tunes by blocking specific classes *within* those restored subtrees.

This differs from non-OWL sources because OWL class-hierarchy traversal cannot
distinguish "unrelated top-level imports" (e.g. `time:TemporalEntity` imported
into FoodOn) from intentional content without the whitelist default.

```yaml
# OWL whitelist: keep only the material entity subtree;
# minus trims specific nodes within it
foodon:
  content_type: OWL
  include:
    concepts: [material entity]                   # only this OWL subtree is traversed
  minus:
    concepts:
      - agency food product type                  # exclude within material entity
      - organism piece                            # exclude within material entity
```

### `rank` — auto-detected permissible value ordering

When permissible values are written by `-c` (for `OntologyAPI` / AGROVOC SKOS
sources) or by `-l` (expansion into `schema.yaml`), the tool scans each sibling
group — values sharing the same `is_a` parent, or values with no `is_a` — for a
leading alphanumeric rank code in the title.

**Detection rule:** if at least two siblings share the same prefix before a
number (e.g. `LP.` in `LP.07 seven leaves visible stage`, or an empty prefix for
bare integers like `3 establishment of tissue systems stage`), and those numbers
form a consecutive integer sequence starting at `0` or `1`, every matched value
receives a `rank:` attribute equal to the parsed integer and the group is sorted
by rank.  Unmatched siblings within the same group are placed after the ranked
values.

```yaml
# Example: children of PO:0007520 after auto-ranking
PO:0007505:
  title: 1 root primordium formation stage
  is_a: PO:0007520
  rank: 1
PO:0007527:
  title: 2 root meristem formation stage
  is_a: PO:0007520
  rank: 2
# … ranks 3-5 …
PO:0025475:
  title: coleorhiza emergence stage   # no code → no rank → follows ranked items
  is_a: PO:0007520
PO:0007015:
  title: radicle emergence stage
  is_a: PO:0007520
```

**Preserving user-set ranks:** if a `rank:` value is already present on a
permissible value in `schema.yaml` (set by the user or from a previous run),
it is never overwritten by auto-detection.  This lets you manually override the
order of any individual term without losing the change on the next `-c` or `-l`
refresh.

---

### `sorted` — alphabetical ordering of unranked permissible values

Set `sorted: true` on a source entry to have unranked permissible values within
each sibling group sorted case-insensitively by title.  This applies wherever
that source's enums are processed: `-c` writes the sorted order to
`sources/{key}.yaml`, and `-l` applies the same ordering when updating
`schema.yaml`.

```yaml
# harvester_config.yaml
MyOntologySource:
  content_type: OntologyAPI
  sorted: true
  reachable_from:
    source_nodes: [ENVO:00000428]
    include_self: true
```

Ranked items (those with an auto-detected or user-set `rank:`) are always placed
first within each group; `sorted: true` controls only the trailing unranked
items.  To add a case-sensitive sort option, a `sorted: case-sensitive` value
may be supported in a future release.

---

### `concise` — trim redundant hierarchy nodes during `-b`

When `concise: true`, nodes whose title exactly matches their parent's title are
dropped during `-b` build and any grandchildren are re-wired to the nearest
surviving ancestor.

```yaml
NAPCSCanada2022:
  content_type: NAPCSCanada
  concise: true
```

**Example:** a NAPCS hierarchy where class `"011"` (title "Crop products") has a
child `"0110"` also titled "Crop products" — the child is redundant and is
dropped.  Any codes that had `is_a: "0110"` are re-wired to `is_a: "011"`.

To keep all nodes, omit `concise` or set `concise: false`.

Behaviour varies by content type:

| Content type | `concise: true` effect |
|---|---|
| Any | Drops permissible values with `status: obsolete` at `-b` build time |
| `NAPCSCanada` | Also drops hierarchy nodes whose title exactly matches their parent's title, re-wiring grandchildren to the nearest surviving ancestor |
| `OWL` | Also applied at `-c` time inside `process_owl_source`, clipping class definitions to two sentences |
| `NASIS` | ~1,950 obsolete-marked domain values dropped; surviving count is written to `sources/NASIS.yaml` |

---

## `minus` / `include` processing — which attributes apply to which content types

All content types pass through the same enum processing loop in `-b`.
The `minus` and `include` attributes are applied uniformly with two exceptions:

| Attribute | All content types | Notes |
|---|---|---|
| `minus.concepts` | Yes | Excludes whole enums by key, `source_schema`, or `source_domain` annotation |
| `minus.permissible_values` | Yes | Removes specific PV keys from every surviving enum |
| `minus.status` | **OWL only** | Removes PVs whose `status` field matches (e.g. `DEPRECATED`). Silently ignored for other types even if present. OntologyAPI sources also emit `status: DEPRECATED` on nodes, so this could logically apply there too |
| `include.concepts` | Yes | Restores excluded enums after `minus` |
| `include.permissible_values` | Yes | Restores specific PV keys in surviving enums |
| `concise` obsolete drop | Yes | Drops PVs with `status: obsolete` at `-b` time |
| `concise` deduplication | **NAPCSCanada only** | Also drops PVs whose title equals their parent's title; grandchildren re-wired |

The processing order is:
1. `minus.concepts` / `minus.permissible_values` / `minus.status` — first pass, excluding items
2. `include.concepts` / `include.permissible_values` — second pass, restoring specific items

---

## API configuration

The `apis` block in `harvester_config.yaml` configures API endpoints for the `-l`
lookup function.  Each key is a service name with a `type` sub-object.  The
`-l` lookup routes each CURIE prefix to the first API whose `ontologies` list
contains it, falling back to OLS4.

```yaml
apis:
  ols:
    type:
      rest:
        uri: http://www.ebi.ac.uk/ols4/api/ontologies/{ontology}/terms/{double_encoded}/graph
    ontologies: [ENVO, GO, UBERON, SNOMED]
  bioportal:
    type:
      rest:
        uri: https://data.bioontology.org
        apikey: YOUR_BIOPORTAL_KEY
    ontologies: [MESH, NCIT, SNOMEDCT]
  agrovoc:
    type:
      sparql:
        uri: https://agrovoc.fao.org/sparql/
    ontologies: [agrovoc]
```

AGROVOC can be added directly as a file but is 60 MB+; using the SPARQL
endpoint is recommended.  A SKOSIMOS API option exists but is not yet
implemented.

### OLS4 IRI base auto-detection

OLS4 serves ontologies with different IRI conventions.  OBO ontologies use the
`http://purl.obolibrary.org/obo/{ONTOLOGY}_{id}` pattern; SNOMED CT uses
`http://snomed.info/id/{id}`.  The `-l` lookup detects the correct base
automatically by querying the OLS4 ontology metadata endpoint
(`/api/ontologies/{ontology}`) and reading `config.baseUris[0]`.  Results are
cached per session so the metadata call is made at most once per ontology.

To override auto-detection (e.g. for a private OLS4 mirror with a different
IRI scheme), add an explicit `iri_base` key under `type.rest`:

```yaml
apis:
  ols:
    type:
      rest:
        uri: https://my-ols.example.org/api/ontologies/{ontology}/terms/{double_encoded}/graph
        iri_base: "http://snomed.info/id/"   # explicit override — skips metadata call
    ontologies: [SNOMED]
```

---

## OntologyAPI metadata population

### Local storage behaviour

API-based sources (`OntologyAPI`, `AGROVOC`) follow the same download-then-parse
pipeline as all other source types.  All network activity is confined to the `-a`
and `-f` stages; `-c` reads only from local files.

| Phase | What is written locally |
|---|---|
| `-a` | `harvester_config.yaml` entry (title/version/description from a lightweight OLS4/SPARQL lookup) **plus** a full graph download stored in `sources/OLS4.zip` or `sources/AGROVOC.zip` |
| `-f` | Refreshes the key's entry inside `sources/OLS4.zip` (OLS4/BioPortal) or `sources/AGROVOC.zip` (AGROVOC) — multiple source keys share one combined zip per API |
| `-c` | `sources/{key}.yaml` only — reads the cached graph from the combined zip; no network access |
| `-l` | Updates `schema.yaml` in place; no new local files |

The combined zip stores one graph entry per source key.  Adding, refreshing, or
deleting a key updates only that entry; other keys in the same zip are unaffected.
To pick up upstream changes, re-run `-f {key}` followed by `-c {key}` and `-b`.

### Source-level metadata (written to `harvester_config.yaml` by `-a`)

| Source type | `title` | `version` | `description` |
|---|---|---|---|
| AGROVOC | ✓ SPARQL `skos:prefLabel` | — | ✓ SPARQL `skos:scopeNote` |
| SNOMED (via OLS4) | ✓ OLS4 term `label` | ✓ OLS4 `config.versionIri` | ✓ OLS4 term `description`\* |

\* SNOMED CT definitions are present in OLS4 for many concepts but are not
guaranteed for all terms (depends on whether SNOMED has a formal definition for
that concept).

Other OntologyAPI sources (ENVO, GO, UBERON, etc.) do not have a `-a` detection
handler and must be added to `harvester_config.yaml` manually.

### Per-permissible-value metadata (written to `sources/{key}.yaml` by `-l`)

| API back-end | `title` | `description` | `status: DEPRECATED` |
|---|---|---|---|
| OLS4 (`/graph` endpoint) | ✓ term label | — graph endpoint returns only IRI + label | — |
| BioPortal (`/descendants`) | ✓ `prefLabel` | ✓ IAO:0000115 `definition` annotation | — |
| AGROVOC SPARQL | ✓ `skos:prefLabel` | ✓ `skos:definition` / `skos:scopeNote` | ✓ `owl:deprecated` |

OLS4 does not return definitions from its `/graph` endpoint.  Filling them
would require one additional per-term API call per descendant, which is
impractical for large hierarchies.  If per-term definitions are essential,
BioPortal is the better back-end for OBO ontologies (ENVO, GO, etc.).

### OLS4 vs BioPortal for SNOMED CT

OLS4 is the recommended back-end for SNOMED CT for two reasons:

1. **Standard IRIs** — OLS4 exposes SNOMED terms under the international IRI
   base `http://snomed.info/id/{conceptId}`.  BioPortal uses its own IRI scheme
   `http://purl.bioontology.org/ontology/SNOMEDCT/{conceptId}`, which would
   produce non-standard CURIEs in the output YAML.

2. **No API key required** — OLS4 is freely accessible.  BioPortal requires a
   registered API key configured under `apis > bioportal > type > rest > apikey`.

The trade-off is that OLS4's `/graph` endpoint does not return per-term
definitions (see table above), whereas BioPortal does.  If definition text per
permissible value is a hard requirement, BioPortal can be used with the SNOMED
prefix set to `http://purl.bioontology.org/ontology/SNOMEDCT/` in the source
entry — but the resulting CURIEs will not resolve to the international SNOMED
namespace.

### Multi-locale support

Only AGROVOC supports multi-locale fetching.  OLS4 and BioPortal are
single-locale; a `locales` list in `harvester_config.yaml` has no effect on
their fetches.

AGROVOC collects all locales listed under `locales` in a single SPARQL query
(`VALUES ?locale { 'en' 'fr' … }`).  English labels are written to the main
`title` field; non-English labels are stored in
`schema.extensions.locales.value[lang].enums[key].permissible_values[code].title`.

Because `-c` processes only already-downloaded data, locales are baked in at
fetch time (`-f` or `-a`).  If you add a locale to `harvester_config.yaml`
after the initial fetch, re-run `-f {key}` followed by `-c {key}` and `-b` to
pick up the new language.

---

## SSSOM ontology mappings

SSSOM (Simple Standard for Sharing Ontology Mappings) files can be applied to
`schema.yaml` permissible values using `-s` / `--sssom`.  SSSOM maps `subject_id` values
matching a permissible value's `meaning` field to LinkML mapping attributes:

| SSSOM predicate | LinkML attribute |
|---|---|
| `skos:exactMatch` | `exact_mappings` |
| `skos:closeMatch` | `close_mappings` |
| `skos:broadMatch` | `broad_mappings` |
| `skos:broader` | `broad_mappings` |
| `skos:narrowMatch` | `narrow_mappings` |
| `skos:relatedMatch` | `related_mappings` |

`GeoNames.sssom.tsv` and `GeoWiki.sssom.tsv` are generated automatically during
`-c` processing and accumulate rows incrementally across all GeoNames/GeoWiki sources
in the project.  They record `skos:exactMatch` cross-references between GeoNames IDs
and Wikidata QIDs, and `skos:broadMatch` type annotations linking each geographic entity
to its GeoNames feature-type concept (e.g. `gno:A.ADM1`, `gno:P.PPL`) — `skos:broadMatch`
is used (rather than `skos:broader`) because the subject and object belong to different
concept schemes (GeoNames entity URIs vs GeoNames ontology, or Wikidata vs GeoNames).
`skos:broader` (same concept scheme) is used in two contexts: the `wd: → wd:Q532/Q5084/Q129676371`
settlement-type rows (within Wikidata), and the settlement → ADM containment rows emitted
when a PPL source is processed — `gnf:{settlement} skos:broader gnf:{adm1/adm2}` for
GeoNames, and `wd:{settlement} skos:broader wd:{parent}` for GeoWiki (via Wikidata P131).
These containment rows support UI region-filtering patterns; see the **Linking settlements
to regions via SSSOM** note in the GeoNames/GeoWiki source type section above.

See https://github.com/mapping-commons/sssom/ and
https://www.w3.org/TR/skos-reference/#mapping for the SSSOM and SKOS mapping
specifications.

---

---

## Python code notes

### Installation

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

### API key setup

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

> **Note:** keep your API key out of `harvester_config.yaml` and out of version
> control.  The environment variable approach above is the standard and safest
> method.

### Module structure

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
| `source_usda_fdc.py` | `content_type: USDA_FDC` — USDA FoodData Central Foundation Foods CSV zip; builds enums from its tables (`USDA_FDC_Nutrient` and `USDA_SR_Nutrient` from `nutrient.csv`, `CDNO_Nutrient` mapped to ChEBI via CDNO, `USDA_Food_Category` from `food_category.csv`; `USDA_Single_Taxon_Food` and `USDA_Multi_Component_Food` from the FoodOn / USDA mapping sheet with Engineering ToolBox bulk density, specific heat, pH and water content mappings, and `Reference_Enumeration`; writes Foundation Foods and SR Legacy analytic and derived nutrient tables and derivation code tables (`USDA_FF_Analytic_Nutrients`, `USDA_FF_Derived_Nutrients`, `USDA_FF_Derivation`, and the same for `USDA_SR`) the USDA Nutrient Retention Factor table (`USDA_NRF`) and the FDC portion tables (`USDA_FF_Portions`, `USDA_SR_Portions`) into its zip) | [FDC download page](https://fdc.nal.usda.gov/download-datasets) |
| `source_engineers_toolbox.py` | `content_type: ETB` — Engineering ToolBox tables (bulk density, specific heat of foods, liquids, solids and water, density, pH, storage conditions, water content), one parser per table; stores each table page's table, metric columns only, as `{key}.tsv` in `sources/ETB.zip`; one enum per table keyed by material; a main `ETB` entry or one entry per table (`ETB_BD`, `ETB_SHC_Isobaric_Food`, `ETB_SHC_Isobaric_Liquid`, `ETB_SHC_Isobaric_Solid`, `ETB_DENSITY`, `ETB_PH`, `ETB_STORAGE`, `ETB_WATER`); `-a` also takes a saved page (HTML or .mhtml) | [Engineering ToolBox](https://www.engineeringtoolbox.com/) |
| `source_foodon_reference.py` | `content_type: FOODON_REF` — FoodOn `foodon-edit.ofn` and its catalog imports in one zip; matches Engineering ToolBox rows to FoodOn (review table `{key}_etb_candidates.tsv`, curated SSSOM file `{key}_mappings.tsv`); builds `FOODON_Reference_Food` (FoodOn terms with their USDA SR Legacy / Foundation Foods foods and ETB rows, `is_a` FoodOn parents) and `FOODON_FDC_Map` (the USDA_FDC source's FoodOn mappings turned around) | [FoodOn on GitHub](https://github.com/FoodOntology/foodon) |
| `source_cansis_glossary.py` | `content_type: CANSIS_GLOSSARY` — CANSIS Glossary of Terms in Soil Science; downloads all A-Z letter pages (EN + FR) into a zip; parses `<dl>` term/definition pairs; FR locale extensions handled by `source_cansis_translate.py` (separate utility, requires `deep-translator`) | [Glossary index](https://sis.agr.gc.ca/cansis/glossary/) |
| `source_cansis_translate.py` | Standalone utility (not a source module); bridges the independent CANSIS French glossary to the EN enum via Google Translate + fuzzy label matching; run manually after `-c` to produce and apply `CANSIS_GLOSSARY_translated_fr.tsv` | |
| `source_cssc.py` | `content_type: CSSC` — Canadian System of Soil Classification (Third Edition); crawls index, chapters 4–13, and all Great Group pages (EN + FR); stores all 84 pages in `sources/CSSCv3_SoilOrder.zip`; produces a unified three-level `CSSC_SoilOrder` enum (10 orders → ~31 great groups → ~231 subgroups) with `is_a` hierarchy and bilingual EN/FR titles and descriptions | [CSSC index](https://sis.agr.gc.ca/cansis/taxa/cssc3/index.html) |
| `source_freetext.py` | `content_type: FreeText` — Claude API enum extraction from free text | |
