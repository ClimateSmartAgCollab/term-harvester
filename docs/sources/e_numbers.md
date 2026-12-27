# E Numbers (Wikidata P628) (E_NUMBER)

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


← [Back to README](../../README.md)

