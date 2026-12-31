# `config.yaml` — source entry structure

Each entry under `sources:` may carry the following optional filtering and
configuration attributes in addition to the required `content_type`,
`file_format`, and `reachable_from` fields.

## `minus` — exclude content during `-b` build

```yaml
MySource:
  content_type: OWL
  minus:
    concepts: [environmental feature, quality]   # exclude whole enums by key or label
    permissible_values: [ENVO:00000001]           # exclude specific PV keys
    status: [DEPRECATED]                          # exclude PVs by status field (OWL only)
```

## `include` — restore excluded content, or whitelist-only mode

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

### OWL sources — `include` always implies whitelist at the class level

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

## `rank` — auto-detected permissible value ordering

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

## `sorted` — alphabetical ordering of unranked permissible values

Set `sorted: true` on a source entry to have unranked permissible values within
each sibling group sorted case-insensitively by title.  This applies wherever
that source's enums are processed: `-c` writes the sorted order to
`sources/{key}.yaml`, and `-l` applies the same ordering when updating
`schema.yaml`.

```yaml
# config.yaml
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

## `concise` — trim redundant hierarchy nodes during `-b`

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

# `minus` / `include` processing — which attributes apply to which content types

All content types pass through the same enum processing loop in `-b`.
The `minus` and `include` attributes are applied uniformly with two exceptions:

| Attribute | All content types | Notes |
|---|---|---|
| `minus.concepts` | Yes | Excludes whole enums by key, `source_schema`, or `source_domain` annotation |
| `minus.permissible_values` | Yes | Removes specific PV keys from every surviving enum |
| `minus.status` | **OWL only** | Removes PVs whose `status` field matches (e.g. `DEPRECATED`). Silently ignored for other types even if present. OntologyAPI sources also emit `status: DEPRECATED` on nodes, so this could logically apply there too |
| `include.concepts` | Yes | Restores excluded enums after `minus`. For OWL, US_CFR, ASFIS, EFSA_FOODEX2, POSTAL_CODE, SNOMED_CT and OFF, `minus.concepts` / `include.concepts` are applied at `-c` instead (OWL class labels; US_CFR branch keys such as `CFR:21/part-170-189`; ASFIS value keys such as `asfis:GAD` or `ISSCAAP_3`; EFSA_FOODEX2 value keys such as `foodex2:A01BS`; POSTAL_CODE keys such as `CA-NU`, `X` or `'STATCAN_SGC:3506008'`; SNOMED_CT value keys such as `'SNOMED:386373004'`; OFF value keys such as `'off_categories:dairies'`) and ignored at `-b` |
| `include.permissible_values` | Yes | Restores specific PV keys in surviving enums |
| `concise` obsolete drop | Yes | Drops PVs with `status: obsolete` at `-b` time |
| `concise` deduplication | **NAPCSCanada only** | Also drops PVs whose title equals their parent's title; grandchildren re-wired |

The processing order is:
1. `minus.concepts` / `minus.permissible_values` / `minus.status` — first pass, excluding items
2. `include.concepts` / `include.permissible_values` — second pass, restoring specific items

---

# API configuration

The `apis` block in `config.yaml` configures API endpoints for the `-l`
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

## OLS4 IRI base auto-detection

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

# OntologyAPI metadata population

## Local storage behaviour

API-based sources (`OntologyAPI`, `AGROVOC`) follow the same download-then-parse
pipeline as all other source types.  All network activity is confined to the `-a`
and `-f` stages; `-c` reads only from local files.

| Phase | What is written locally |
|---|---|
| `-a` | `config.yaml` entry (title/version/description from a lightweight OLS4/SPARQL lookup) **plus** a full graph download stored in `sources/OLS4.zip` or `sources/AGROVOC.zip` |
| `-f` | Refreshes the key's entry inside `sources/OLS4.zip` (OLS4/BioPortal) or `sources/AGROVOC.zip` (AGROVOC) — multiple source keys share one combined zip per API |
| `-c` | `sources/{key}.yaml` only — reads the cached graph from the combined zip; no network access |
| `-l` | Updates `schema.yaml` in place; no new local files |

The combined zip stores one graph entry per source key.  Adding, refreshing, or
deleting a key updates only that entry; other keys in the same zip are unaffected.
To pick up upstream changes, re-run `-f {key}` followed by `-c {key}` and `-b`.

## Source-level metadata (written to `config.yaml` by `-a`)

| Source type | `title` | `version` | `description` |
|---|---|---|---|
| AGROVOC | ✓ SPARQL `skos:prefLabel` | — | ✓ SPARQL `skos:scopeNote` |
| SNOMED (via OLS4) | ✓ OLS4 term `label` | ✓ OLS4 `config.versionIri` | ✓ OLS4 term `description`\* |

\* SNOMED CT definitions are present in OLS4 for many concepts but are not
guaranteed for all terms (depends on whether SNOMED has a formal definition for
that concept).

Other OntologyAPI sources (ENVO, GO, UBERON, etc.) do not have a `-a` detection
handler and must be added to `config.yaml` manually.

## Per-permissible-value metadata (written to `sources/{key}.yaml` by `-l`)

| API back-end | `title` | `description` | `status: DEPRECATED` |
|---|---|---|---|
| OLS4 (`/graph` endpoint) | ✓ term label | — graph endpoint returns only IRI + label | — |
| BioPortal (`/descendants`) | ✓ `prefLabel` | ✓ IAO:0000115 `definition` annotation | — |
| AGROVOC SPARQL | ✓ `skos:prefLabel` | ✓ `skos:definition` / `skos:scopeNote` | ✓ `owl:deprecated` |

OLS4 does not return definitions from its `/graph` endpoint.  Filling them
would require one additional per-term API call per descendant, which is
impractical for large hierarchies.  If per-term definitions are essential,
BioPortal is the better back-end for OBO ontologies (ENVO, GO, etc.).

## OLS4 vs BioPortal for SNOMED CT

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

## Multi-locale support

Only AGROVOC supports multi-locale fetching.  OLS4 and BioPortal are
single-locale; a `locales` list in `config.yaml` has no effect on
their fetches.

AGROVOC collects all locales listed under `locales` in a single SPARQL query
(`VALUES ?locale { 'en' 'fr' … }`).  English labels are written to the main
`title` field; non-English labels are stored in
`schema.extensions.locales.value[lang].enums[key].permissible_values[code].title`.

Because `-c` processes only already-downloaded data, locales are baked in at
fetch time (`-f` or `-a`).  If you add a locale to `config.yaml`
after the initial fetch, re-run `-f {key}` followed by `-c {key}` and `-b` to
pick up the new language.

---

← [Back to README](../../README.md)
