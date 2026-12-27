# CRediT (Contributor Roles Taxonomy)

The [CRediT taxonomy](https://credit.niso.org/) defines 14 standardised roles for
contributors to scholarly output (Conceptualization, Data Curation, Formal
Analysis, …).  The source PDF is published on Zenodo.

```bash
python term_harvester.py -a "https://zenodo.org/records/18421449"
```

Either the bare Zenodo record URL or the full file URL is accepted.  Detection
happens before any download: the URL is matched against `zenodo.org/records/{id}`
and must contain "credit" (bare record URL) or point to a `/files/` path
containing "credit" and ".pdf".

The PDF is fetched via the **Zenodo REST API** (`/api/records/{id}`) rather than
a direct download URL — Zenodo's CDN returns HTTP 403 for scripted clients on
direct file links, but the API endpoint works without authentication.  The
resolved API record URL (`https://zenodo.org/api/records/18421449`) is stored
in `config.yaml` so subsequent `-f` fetches use the same method.

The PDF is saved to `sources/CRediT.pdf`, processed immediately via `pypdf`, and
`sources/CRediT.yaml` is written in one step — no separate `-c` or `-b` call is
required for the initial add.  Each permissible value carries a `meaning` URI
pointing to the role's canonical page on `credit.niso.org`.

To re-fetch and rebuild from Zenodo:

```bash
python term_harvester.py -f CRediT
python term_harvester.py -b
```

To rebuild from an already-downloaded PDF without re-fetching:

```bash
python term_harvester.py -c CRediT
python term_harvester.py -b
```

---


← [Back to README](../../README.md)

