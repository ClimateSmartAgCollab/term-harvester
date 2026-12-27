# SNOMED CT (via OLS4)

```bash
# Heart disease — concept IRI detected pre-download; no file saved
python term_harvester.py -a http://snomed.info/id/56265001

# Then expand the hierarchy via OLS4 and build schema.yaml:
python term_harvester.py -l SNOMED56265001
python term_harvester.py -b
```

`SNOMED` must appear in the `ols` api's `ontologies` list in `config.yaml`
(see [API configuration](#api-configuration)).  If it is absent, `fetch_api_graph`
still falls back to OLS4 and auto-detects the `http://snomed.info/id/` IRI base
from OLS4 ontology metadata — no explicit `iri_base` key required.


← [Back to README](../../README.md)

