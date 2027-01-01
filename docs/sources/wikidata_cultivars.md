# Wikidata cultivars (WIKIDATA_CULTIVARS)

One enum, `WikiData_Cultivars`, of every plant cultivar Wikidata has an item
for, under the taxon each is a cultivar of, with FoodOn's curated cultivar
table ([`src/templates/sssom_taxonomy.tsv`](https://github.com/FoodOntology/foodon/blob/master/src/templates/sssom_taxonomy.tsv))
used as a check and as the model for a side-product: draft rows FoodOn can
review and import.

```bash
python term_harvester.py -a WikiData_Cultivars   # query Wikidata, then build
python term_harvester.py -f WikiData_Cultivars   # query again later
python term_harvester.py -b
```

`-a` also takes a `WikiData_Cultivars.zip` this source wrote, so one fetch
can be shared.

## Finding the cultivars

Wikidata does not link a cultivar to its species in one standard way.  An
item can be an instance of *cultivar* (Q4886) or of a class under it
(*tomato cultivar*, *grape variety*), a subclass of such a class, a subclass
of the species item, a taxon of rank *cultivar* with a parent taxon, or carry
nothing but a "Genus species 'Name'" label.  The species items seldom list
their cultivars.  So the source starts from the cultivar side:

1. **classes**: every subclass of each root (`roots:`, default cultivar
   Q4886);
2. **members**: items that are an instance or subclass of one of those
   classes or of a cultivar group in FoodOn's table, or have taxon rank
   cultivar;
3. **details**: for each item its statements below and its labels, aliases
   and descriptions in English and the project's `locales`;
4. **parents**: the same for the items those statements point to, up to 3
   steps, stopping at taxa;
5. Wikidata taxa with the NCBI taxonomy ids FoodOn's table names;
6. for items an earlier fetch had and this one does not, the item they were
   merged into.

| Property | Used for |
|---|---|
| P31 instance of, P279 subclass of | membership, parents, taxon |
| P171 parent taxon | taxon |
| P1531 parent of this hybrid, breed, or cultivar | taxon of hybrids |
| P1582 natural product of taxon | taxon through a food item (*apple* → *Malus domestica*) |
| P225 taxon name, P105 taxon rank | telling taxa apart, titles |
| P685 NCBI taxonomy ID | NCBITaxon `meaning` |
| P495 country of origin | annotation |

Queries go in batches of 200 items (`batch_size:`) with a pause between
them, so none runs into the query service's time limit.  The whole result,
with a copy of FoodOn's table, is stored in `sources/WikiData_Cultivars.zip`
(`classes.tsv`, `members.tsv`, `statements.tsv`, `labels.tsv`, `sameas.tsv`,
`history.tsv`, `manifest.json`), and `-c` works from the zip alone.

### Endpoints and API key

| Entry setting | Endpoint |
|---|---|
| (none) | `https://query.wikidata.org/sparql` |
| `endpoint: https://query-next.wikidata.org/sparql` | any SPARQL endpoint with Wikidata's data |
| `apis: {qlever: true}` | `https://qlever.dev/api/wikidata` |

Where an endpoint wants a Wikimedia API key, set it in the environment as
`WIKIDATA_API_KEY` (or name another variable with `api_key_env:`); it is sent
as `Authorization: Bearer <key>` and never written to the config or the zip.

## How the taxon is found

Each value's annotation `taxon_route` says which of these gave its taxon,
tried in this order:

| `taxon_route` | Route |
|---|---|
| `foodon_sssom` | FoodOn's table maps the item (a group) to an NCBITaxon taxon |
| `parent_taxon` | P171 parent taxon |
| `subclass_of` / `instance_of` | P279 / P31 to a taxon item |
| `natural_product_of_taxon` | P279 / P31 to a food whose P1582 names the taxon |
| `group` | the cultivar group (or cultivar) it is under |
| `hybrid_parents` | P1531 parents that share one taxon |
| `name` | the "Genus species" its label or P225 starts with, matched to a fetched taxon |

Cultivars with no route stay in the enum under **Cultivar without taxon**
(keyed by that name) for review.

## Values

| Field | Holds |
|---|---|
| key | `wd:Q…`, the Wikidata item (cultivar, group or taxon) |
| `title` | FoodOn's style: `Solanum lycopersicum 'Black Krim'`, `Solanum lycopersicum group 'Tomato'`, the taxon name for a taxon; a cultivar with no taxon keeps its Wikidata label (`titles: wikidata` uses Wikidata's English labels throughout) |
| `aliases` | Wikidata's English label, when not the title, and its aliases |
| `description` | Wikidata's English description |
| `meaning` | `NCBITaxon:<id>` on taxa only (OBO Foundry); cultivars and groups have none |
| `is_a` | taxon > cultivar group > cultivar (> sport): FoodOn's parent for a row FoodOn has imported, then Wikidata's subclass-of / instance-of parent in the enum, then the taxon |
| `mixins` | other parents in the enum |
| `annotations` | `wikidata_kind` (cultivar / cultivar group / taxon), `taxon_route`, `foodon_sssom` (imported / draft: the row's column in FoodOn's table), `taxon_rank`, `country_of_origin`, `wikidata_last_seen` |
| `status` | `obsolete` for an item an earlier fetch had that Wikidata no longer has under cultivar, `replaced_by` the item it was merged into |

An item is a cultivar group when FoodOn's table says so, when other items
are instances of it, or when it is a cultivar class labelled "… cultivar" or
"… variety".  A group's title takes the crop name from that label
(*tomato cultivar* → `group 'Tomato'`).

Names in other languages go in `extensions.locales.<lang>` for the entry's
`locales:` or the project's.  `include.concepts` / `minus.concepts` take
value keys (a taxon keeps all its cultivars) and apply at `-c`.

### Prefixes

- `wd: http://www.wikidata.org/entity/`
- `NCBITaxon: http://purl.obolibrary.org/obo/NCBITaxon_`

## FoodOn side-products

FoodOn keeps its Wikidata cultivars in `src/templates/sssom_taxonomy.tsv`, a
ROBOT template that becomes an OWL import file.  Its first column holds the
Wikidata terms FoodOn imports; the second, "DRAFT ID (not imported yet)",
holds ids that need human review before they move to the first.  `-c`
writes two files next to the source yaml:

**`sources/WikiData_Cultivars_sssom_taxonomy.tsv`** — FoodOn's columns and
its two ROBOT template rows, then one draft row for every cultivar group and
cultivar FoodOn's table does not have yet, its id in the DRAFT ID column:

| Row | `predicate_id` | `object_id` |
|---|---|---|
| cultivar group | `skos:broadMatch` | its taxon's `NCBITaxon:` id |
| cultivar in a group | `subclass of - Wikidata` or `instance of`, as Wikidata states it | the group's `wd:` id |
| cultivar with no group | `skos:broadMatch` | its taxon's `NCBITaxon:` id |

Labels follow FoodOn's style, `mapping_justification` is
`UnspecifiedMatching` and `mapping_date` the fetch date in FoodOn's format
(`December 31,2026`); `confidence` and `author_id` are left for the curator.
Notes for the reviewer (how the taxon was found, a taxon with no NCBI id, no
taxon at all, no English label) go in the last column, `review_note`, which
the ROBOT template does not read, so nothing machine-written lands in
`rdfs:comment`.  `sssom_taxa:` (taxon keys, `NCBITaxon:` or `wd:`) limits the
drafts to those taxa, for example the crops FoodOn already covers.

**`sources/WikiData_Cultivars_foodon_checks.tsv`** — one row per problem in
FoodOn's table: malformed ids (`wd.Q…`, `NCBITaxon_…`), ids listed twice or
in both columns, rows with no category or predicate, labels that are bare
Wikidata ids or differ from Wikidata's label in FoodOn's style, parents or
predicates Wikidata does not state, a group whose Wikidata taxon differs
from FoodOn's, and items Wikidata has merged or no longer has under
cultivar.

## Licence

Wikidata's data is CC0 1.0.  FoodOn's table is part of FoodOn (CC BY 4.0).

---

← [Back to README](../../README.md)
