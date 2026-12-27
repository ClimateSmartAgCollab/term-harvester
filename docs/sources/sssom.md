# SSSOM ontology mappings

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

← [Back to README](../../README.md)
