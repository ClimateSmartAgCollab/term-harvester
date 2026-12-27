# AgriFoodCA picklists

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
`general` row), it is stored as `see_also` in `config.yaml`.

---


← [Back to README](../../README.md)

