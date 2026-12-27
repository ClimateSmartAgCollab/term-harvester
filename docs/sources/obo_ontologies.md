# OBO ontology terms (ENVO, GO, UBERON, …)

Pass either a bare CURIE or a full OBO IRI.  The prefix is looked up in the
`apis` block of `config.yaml` to choose the API (defaults to OLS4).  The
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

# Ontology whose prefix is listed under bioportal in config.yaml
# will be routed to BioPortal automatically
python term_harvester.py -a MESH:D001234
python term_harvester.py -l MESH_D001234
```

The generated source key is always `{PREFIX}_{localID}` (e.g. `ENVO_00010483`).


← [Back to README](../../README.md)

