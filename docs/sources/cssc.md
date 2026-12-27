# CSSC (Canadian System of Soil Classification)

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
# config.yaml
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


← [Back to README](../../README.md)

