# NASIS (USDA NRCS National Soil Information System)

NASIS publishes all domain tables (controlled vocabularies for every categorical
field in the NASIS soil survey database) as a single PDF.  Each domain becomes
one LinkML enum.

```bash
python term_harvester.py -a "https://www.nrcs.usda.gov/sites/default/files/2025-07/NASIS%207.4.3%20Domains.pdf"
python term_harvester.py -b
```

The URL is auto-detected as NASIS: the PDF is saved to `sources/NASIS.pdf`, a
source entry (with `concise: true`) is added to `config.yaml`, and
`process_nasis_source` runs immediately.  To update to a newer release, remove
the `NASIS` key from `config.yaml` first and re-run `-a` with the new URL.

To process a manually placed PDF (already at `sources/NASIS.pdf`) without
re-downloading:

```bash
python term_harvester.py -c NASIS     # writes sources/NASIS.yaml
python term_harvester.py -b           # adds NASIS enums to schema.yaml
```

The parser extracts 453 enums from the 906-page PDF.  `concise: true` drops
the ~1,950 permissible values marked obsolete in the PDF at `-b` build time.

---


← [Back to README](../../README.md)

