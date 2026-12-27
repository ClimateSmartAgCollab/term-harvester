# Darwin Core Simple Record (`TDWG_DWC_Simple`)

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

## Configuration

To include all 224 slots (not just the four enum-backed ones) in `schema.yaml`, set
`slots: all` in `config.yaml`.  Optionally, use `key_slot` to promote a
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

If `slots: all` is set at the top level of `config.yaml` it applies to all
sources including `TDWG_DWC_Simple`.

## What is generated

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

## Closed enumerations

| Enum | Entries | Source |
|---|---|---|
| `DCMIType` | 12 | [DCMI Type Vocabulary](https://www.dublincore.org/specifications/dublin-core/dcmi-type-vocabulary/) — `dcterms:` meanings |
| `DwCDegreeOfEstablishment` | 11 | [TDWG dwcdoe vocabulary](https://dwc.tdwg.org/doe/) — Blackburn et al. 2011 category letters (A, B1–B3, C0–C3, D1, D2, E) as keys; `dwcdoe:eXXX` meanings |
| `DwCEstablishmentMeans` | 7 | [TDWG dwcem vocabulary](https://dwc.tdwg.org/em/) — camelCase controlled values as keys; `dwcem:eXXX` meanings |
| `DwCPathway` | 53 | [TDWG dwcpw vocabulary](https://dwc.tdwg.org/pw/) — camelCase controlled values as keys; `dwcpw:pXXX` meanings |

Fields whose values are open recommendations rather than closed sets (e.g. `basis_of_record`,
`sex`, `life_stage`, `occurrence_status`, `establishment_means`) carry an `examples` list on
their slot definition instead of a range enum.

## Locale support

When a locale such as `fr` is listed in `config.yaml`, term_harvester injects
translated titles, descriptions, and enum labels for that language into `schema.yaml` during
`-c`/`-b`.  Translations are sourced automatically during `-f` from two sets of TDWG/GBIF
GitHub XML files and cached as sidecar files in the `sources/` folder alongside the module:

| Sidecar | Contents |
|---|---|
| `source_dwc_simple_v{version}_translations.yaml` | 213 slot-level translations (title, description, comments) for `fr`, `cs`, `es`, `ru`, `zh` from `dwc-a/schemas/core/*.xml` |
| `source_dwc_simple_v{version}_vocab_translations.yaml` | 71 enum-label translations keyed by concept IRI for `DwCPathway` (53 × 6 languages), `DwCEstablishmentMeans` (7 × 6 languages), `DwCDegreeOfEstablishment` (11 × 7 languages) |

The available locale codes are `en`, `fr`, `cs`, `es`, `ru`, `zh` (slots) plus `ar`, `de`,
`nl`, `pt`, `vi`, `zh-Hant` (some enum vocabularies).  Add any desired locales to
`config.yaml`, then run `-c` and `-b`:

```yaml
# config.yaml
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

## Diagram

`-f` produces `sources/TDWG_DWC_Simple.drawio` — a draw.io diagram of the basic DwC elements.

---


← [Back to README](../../README.md)

