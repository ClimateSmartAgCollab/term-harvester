# Command reference

## Index

  - [Specify configuration folder: `-i`](#specify-configuration-folder--i)
  - [Retrieve Sources:](#retrieve-sources)
    - [Add a source from a URL: `-a`](#add-a-source-from-a-url--a)
    - [Extract from free text: `--free_text`](#extract-from-free-text---free_text)
    - [Fetch (download) sources: `-f`](#fetch-download-sources--f)
  - [Parsing:](#parsing)
    - [Process sources: `-c`](#process-sources--c)
  - [Combining:](#combining)
    - [Build schema.yaml: `-b`](#build-schemayaml--b)
    - [Expand reachable_from source nodes via API: `-l`](#expand-reachable_from-source-nodes-via-api--l)
  - [Miscellaneous:](#miscellaneous)
    - [Enum report: `-r`](#enum-report--r)
    - [Search for terms: `--search`](#search-for-terms---search)


### Specify configuration folder: `-i`

```bash
python term_harvester.py -i path/to/myproject/ -f all -c -b
python term_harvester.py --input examples/agrifoodca/ -r
```

Points term_harvester.py at a different configuration folder instead of the
current directory.  The folder must contain (or will have created on first
`-a`) a `config.yaml` file.  All commands (`-a`, `-f`, `-c`, `-b`, `-d`,
`-l`, `-r`, `-s`) read from and write to that folder.  Useful when working on
multiple independent schemas, or when running term_harvester.py from outside
the project folder.

---

### Retrieve Sources:

#### Add a source from a URL: `-a`

Auto-detects the source type, downloads the file, adds an entry to
`config.yaml`, and runs initial processing.

```bash
python term_harvester.py -a https://example.org/some-valueset.json
```

**Any `-a` URL that resolves to an HTML page, PDF, or plain-text document
automatically invokes the FreeText (Claude) extraction engine** — the document
is fetched and sent to Claude with no extra flags needed:

```bash
python term_harvester.py -a 'https://example.org/article'
```

Add an anchor fragment to scope the extraction window to a specific passage or
page (strongly recommended for long documents — see [Anchoring the extraction
window](#anchoring-the-extraction-window)):

```bash
python term_harvester.py -a 'https://example.org/article#text=lodging scale'
```

To supply the extraction text yourself instead of having it fetched from the
URL, use `--free_text` (see below).  The URL then becomes a citation only.

---

#### Extract from free text: `--free_text`

Used with `-a` as the explicit alternative to URL-based fetching: provide the
text (inline string, `.txt`, or `.pdf`) that Claude should extract
enumerations from.  The URL is stored as the citation; its document is **not**
used as Claude's extraction input.  See the dedicated [FreeText source
type](docs/sources/freetext.md) section for full usage, file-input support, and
API key setup.

---

#### Fetch (download) sources: `-f`

Re-download source files for sources already in `config.yaml`.

```bash
python term_harvester.py -f all          # fetch every source in config.yaml
python term_harvester.py -f KEY1 KEY2    # fetch only the named source(s)
python term_harvester.py -c KEY -f       # fetch only the source(s) listed with -c
python term_harvester.py -f              # no-op; prints reminder to use -f all or -c
```

---

### Parsing:

#### Process sources: `-c`

```bash
python term_harvester.py -c                   # process all sources
python term_harvester.py -c linkml_valuesets  # process one source by key
```

Reads each fetched source file, generates or updates `sources/{key}.yaml`, and
stores the resulting prefix dict in `config.yaml`.

---

### Combining:

#### Build schema.yaml: `-b`

Create or update `schema.yaml` with the LinkML top-level structure, enums, and
prefixes drawn from all sources in `config.yaml`.

```bash
python term_harvester.py -b
```

On creation, populates default values.  On update, only adds missing keys —
existing values are preserved.  Syncs enums from each source's YAML file and
syncs prefixes from all sources stored in `config.yaml`.

When `-b` detects that an enum present in `schema.yaml` is no longer in its
source file, it reports the enum key rather than deleting it automatically.
This gives the operator the opportunity to manually review whether the menu
item should be removed or retained.

---

#### Expand reachable_from source nodes via API: `-l`

Always operates on `schema.yaml`; run after `-b`.

```bash
python term_harvester.py -l                              # expand all enums with reachable_from.source_nodes
python term_harvester.py -l linkml_valuesets             # expand enums imported_from a named source
python term_harvester.py -l MyBiomeEnum                  # expand one enum by name
python term_harvester.py -l linkml_valuesets MyBiomeEnum # mix source key and enum name
```

The API used for each ontology prefix is determined by the `apis` block in
`config.yaml` (see [API configuration](harvester_config.md#api-configuration)).
OLS4 is the default fallback.  BioPortal requires an `apikey` under
`apis > bioportal > type > rest > apikey`.

> **Known limitation:** `-l` currently assumes `subClassOf` object property
> traversal when expanding `reachable_from.source_nodes`.  Dynamic enumeration
> of other relationship types (e.g. `partOf`, `hasPart`) has not yet been
> implemented.

---

### Miscellaneous:

#### Enum report: `-r`

```bash
python term_harvester.py -r     # space-padded output
python term_harvester.py -r -t  # tab-delimited output
```

Generates a report of enum keys, titles, `source_domain`, and `source_schema`
for all sources in `config.yaml`.  Can be run at any stage to inspect what
is configured.

---

#### Search for terms: `--search`

Search for terms and enumerations across all sources that have been processed
with `-c`.

```bash
# Plain-text report (default)
python term_harvester.py --input myconfig.yaml --search 'soil acidity'

# Markdown table, redirected to a file
python term_harvester.py --input myconfig.yaml --format markdown --search 'soil acidity' > results.md

# Structured query — text after ':' is a description for API/AI context only
python term_harvester.py --input myconfig.yaml --search 'excess drainage:a soil drainage classification'

# AI-assisted: synonym expansion + AI re-scoring
python term_harvester.py --input myconfig.yaml --format markdown --ai --search 'soil acidity' > results.md
```

Results are ranked by relevance using a local FTS5 full-text index (built
during `-c`) combined with optional API and AI scoring.  See
[Term Search](../../README.md#term-search) for full details.

---

← [Back to README](../../README.md)