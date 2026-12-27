# FreeText

For picklists described in free prose — inline text, a `.txt` file, or a `.pdf`
document.  See [FreeText source type](#freetext-source-type) for full details.

```bash
# Register the source. With a short topic string Claude draws on its training
# knowledge rather than the source document — useful as a quick placeholder.
# The source URL is stored in source_ontology and added as see_also in the
# generated enum YAML. A #page or section anchor is preserved if supplied.
python term_harvester.py \
  -a "https://static.ixambee.com/public/miscellaneous-pdf/physical_and_chemical_properties_of_soil1720241418.pdf" \
  --free_text "soil aeration status"

# Download the source PDF, then re-extract from its actual text so the enum
# reflects the document rather than Claude's general knowledge.
python term_harvester.py -f SoilAerationStatus
python term_harvester.py -c SoilAerationStatus

# Web page source with a section anchor — anchor stored in config and enum see_also
python3 ../term_harvester.py --input config.yaml \
  -a "https://www.undrr.org/understanding-disaster-risk/terminology/hips/en0303" \
  --free_text "Soil sodicity class (SAR/ESP)"
```

---

## FreeText source type

The `FreeText` content type lets you extract picklist enumerations from
unstructured text — method-section descriptions, field-book prose, PDF
appendices, or any passage that describes a scale or classification — using
Claude (`claude-opus-4-8`) as the extraction engine.

## When to use

Use FreeText when a controlled vocabulary exists only in human-readable form:
no machine-readable OWL ontology, no LOINC JSON, no STATCAN classification
page.  Examples: a crop lodging scale described in a journal article, a soil
pH interpretation table in a field guide PDF, a grain quality rating in a
grower's manual.

## How it works

1. You supply a citation URL and enough relevant text (inline or as a file) to scope what you want converted from the source document.
2. Claude reads the text and returns a JSON structure containing **one or more
   named enumerations** — one per distinct scale or classification found in the
   input.  Each enum has ordinal permissible values ordered from lowest/worst
   to highest/best.
3. All extracted enums are written together to a single `sources/{key}.yaml`
   and a `content_type: FreeText` entry is added to `config.yaml`.
4. The original text is stored in the `description` field of the config entry
   so extraction can be repeated without re-supplying the text.

> **Multiple enumerations from one extraction:** if the input passage describes
> several distinct scales or classifications, Claude extracts all of them in one
> call.  For example, a field-book page covering brittleness, fluidity, and
> smeariness will yield three separate enums — `BrittlenessScale`,
> `FluidityClass`, `SmearyClass` — all stored in a single `sources/{key}.yaml`
> under the one source key.  Use `include` / `minus` in `config.yaml`
> to select a subset when building `schema.yaml`.

## Input forms

There are two ways to invoke FreeText extraction:

| Trigger | How it works |
|---|---|
| **`-a URL`** pointing to HTML, PDF, or plain text | Document is fetched automatically and sent to Claude.  Add an anchor fragment (`#text=phrase`, `#page=N`, bare HTML id) to scope the extraction window to a specific passage.  No `--free_text` flag needed. |
| **`-a URL --free_text TEXT\|FILE`** | You supply the extraction text directly (inline string, `.txt`, or `.pdf`).  The URL is stored as a citation; its document is not used as Claude's extraction input. |

### URL-only (no `--free_text`)

When the `-a` URL points to an HTML page or a PDF, the file type is detected
from the HTTP `Content-Type` response header — no `.html` or `.pdf` extension
is required in the URL.  The document is fetched automatically and sent to Claude.  **For long documents, add an anchor fragment to scope the extraction
window to the relevant passage:**

```bash
# HTML article — Content-Type: text/html detected from server response
python term_harvester.py \
  -a "https://link.springer.com/article/10.1186/s12870-025-07322-y#text=A visual estimation of lodging before harvest"

# Same paper in PDF form — Content-Type: application/pdf
python term_harvester.py \
  -a "https://bmcplantbiol.biomedcentral.com/counter/pdf/10.1186/s12870-025-07322-y.pdf#text=A visual estimation of lodging before harvest"
```

The `#text=` anchor scopes the 10 000-character extraction window to the paragraph
that begins with that phrase (starting 200 characters before the first match).
The Springer article URL contains no file extension; content-type detection
makes both forms work identically.

### With `--free_text`

Supply extraction context directly as an inline string or local file:

| Form | Example |
|---|---|
| Inline description | `--free_text "Scale of 1–9 where 9 = no lodging"` |
| Plain-text file | `--free_text methods.txt` |
| PDF file | `--free_text /path/to/appendix.pdf` |

When `--free_text` is an inline string or local file path, **Claude's
extraction input is the `--free_text` content, not the URL document**.  The
URL is stored as the citation and, for HTTP/HTTPS URLs, the source document is
also downloaded and saved as `content.{ext}` inside `sources/{key}.zip` as
backing storage — but the initial extraction always uses the `--free_text`
text.  A short topic string produces a plausible enum from Claude's training
knowledge; a longer excerpt or file produces a grounded extraction.

The `description` field written to `config.yaml` is a short
Claude-generated summary derived from the extracted enum descriptions — it is
**not** a copy of the `--free_text` string.  The inline text itself is
preserved as `extracted_text.txt` inside the zip so `-c` reuses the same
extraction window on subsequent runs.

### Anchoring the extraction window

Text extracted from fetched documents is capped at 10 000 characters.  For long
documents the cap will silently discard the relevant section unless you anchor
the extraction window using a URL fragment:

| Fragment | Works for | Effect |
|---|---|---|
| `#page=116` or `#page=116-118` | PDF | Extract only the specified page(s) |
| `#element-id` (bare id, no `=`) | HTML | Start from the element with that `id=` attribute |
| `#text=phrase` | Any | Find the first occurrence of the phrase; start the window 200 chars before it |

When the document is truncated and no anchor is present, the tool prints a tip
suggesting the appropriate form.

For very long PDF field books or specification documents, `#page=N` is the most
reliable anchor.  Use `#text=` when the relevant content spans multiple pages
or the exact page number is not known.

## Code assignment

Claude chooses permissible-value codes according to these rules:

| Source condition | Code strategy |
|---|---|
| Source provides explicit codes (letters, numbers, abbreviations) | Codes are reproduced exactly as they appear |
| Source has no explicit codes | 2–3 letter uppercase abbreviation from each label's significant words (e.g. "Poorly aerated" → `PA`, "Moderately aerated" → `MA`, "Well aerated" → `WA`, "None" → `NO`) |
| Source uses an explicit numeric rating scale (e.g. 1–9) | Integers are used as codes; a label is supplied for each |

Abbreviations within one enum must be distinct — a third letter is added to
resolve clashes.  Sequential integers are only used when the source document
itself uses them; they are not invented for non-numeric vocabularies.

## Workflow

**Initial setup** — `-a` with `--free_text` is self-contained: Claude runs
immediately, `sources/{key}.yaml` is written, and the entry is registered in
`config.yaml`.  Go straight to `-b` from there.

After extraction Claude prints the enums it found and its suggested source key,
then prompts you to confirm or rename before anything is written:

```
  Claude extracted 3 enum(s): MannerOfFailure, BrittlenessScale, FluidityClass
  Suggested source key: 'MannerOfFailure'
  Source key [MannerOfFailure]: SoilConsistenceFailure
  Added source 'SoilConsistenceFailure' to config.yaml
```

Press Enter to accept the suggestion, or type a replacement.  The key must be a
valid identifier (letters, digits, underscores; start with a letter).  Entering
a key that already exists in the config is rejected and you are re-prompted.
This prevents `-a` from ever overwriting an existing source.

> **Note:** When `--free_text` is an inline string, Claude's extraction input
> is that string — the URL is stored as the citation and, for HTTP/HTTPS URLs,
> the source document is also downloaded as backing storage, but Claude does
> **not** see the URL content during the initial `-a` run.  A short topic
> string (e.g. `"soil aeration status"`) therefore produces a plausible enum
> from Claude's training knowledge rather than from the document.
> For extraction grounded in the actual document: either use URL-only mode
> (omit `--free_text` and let content-type detection fetch the page), or run
> `-f [key]` then `-c [key]` after the initial `-a`.

```bash
# URL-only: page fetched automatically, enum grounded in actual article text
python term_harvester.py \
  -a "https://link.springer.com/article/10.1186/s12870-025-07322-y#text=A visual estimation of lodging before harvest"

# --free_text topic string: enum drawn from Claude's general knowledge, URL is citation only
python term_harvester.py \
  -a "https://static.ixambee.com/public/miscellaneous-pdf/physical_and_chemical_properties_of_soil1720241418.pdf" \
  --free_text "soil aeration status"

python term_harvester.py -b
```

To ground a `--free_text`-initiated source in the actual document:

## What is stored locally

The table below summarises what is saved to `sources/` for each FreeText scenario.
Claude always receives at most 10 000 characters regardless of the original document size.

| Trigger | Local file | Contents |
|---|---|---|
| `-a URL` (no `--free_text`) — PDF or HTML | `sources/{key}.zip` | `content.{ext}` — **full original document**; `extracted_text.txt` — the ≤10 000-char window sent to Claude (cached so repeated `-c` runs use the same text) |
| `-a URL` (no `--free_text`) — other format | `sources/{key}.{ext}` | Full original document |
| `-a URL --free_text FILE` | `sources/{key}.{ext}` | Full original source file copied as-is; Claude receives ≤10 000 chars extracted from it |
| `-a URL --free_text TEXT` (inline string) | `sources/{key}.zip` | `extracted_text.txt` — the inline string (what Claude receives); `content.{ext}` — full URL document, if URL is HTTP/HTTPS and reachable |
| `-f key` | `sources/{key}.zip` or `sources/{key}.{ext}` | Full original document re-downloaded; no cached extraction window — the next `-c` re-extracts with a fresh ≤10 000-char cap |

Running `-f` discards any cached extraction window and forces a fresh re-extraction on the next `-c`.

**Later, to keep a FreeText source up-to-date**, use `-f` which re-downloads the full
document and immediately re-runs Claude extraction:

| Command | What it does |
|---|---|
| `python term_harvester.py -f SoilAerationStatus` | Re-downloads the full source document to `sources/SoilAerationStatus.zip` (stored as `content.{ext}`), then immediately runs Claude extraction and writes `sources/SoilAerationStatus.yaml`. |
| `python term_harvester.py -c SoilAerationStatus` | Runs Claude on the best available local text: `extracted_text.txt` from the zip if present (the cached window from `-a` time), otherwise re-extracted from `content.{ext}`, otherwise the `description` field from `config.yaml`. Prints a diff and writes `sources/SoilAerationStatus.yaml`. |

A typical refresh cycle:

```bash
python term_harvester.py -f SoilAerationStatus   # re-download full document + re-run Claude
python term_harvester.py -b                       # rebuild schema.yaml after reviewing output
```

To re-run Claude on an already-downloaded document without re-fetching:

```bash
python term_harvester.py -c SoilAerationStatus   # re-extract from cached local file
python term_harvester.py -b
```

**BECAUSE AI PARSING OF SOURCE IS NONDETERMINISTIC, regeneration of FreeText
content types has to be explicitly and manually performed and reviewed.**
`-f all` and `-c` with no arguments both silently skip FreeText sources.
FreeText sources must always be regenerated consciously via an explicit
`-c [key]`, and the printed diff must be reviewed before running `-b`.

When `-c [key]` runs, text is sourced in this priority order:

1. Locally downloaded file `sources/{key}.{ext}` (saved by a prior `-f [key]`)
2. URI fetched temporarily — not saved to disk
3. Stored `description` text from `config.yaml`

## Config entry

```yaml
SoilAerationStatus:
  title: Soil Aeration Status
  name: SoilAerationStatus
  version: null
  content_type: FreeText
  file_format: yaml
  reachable_from:
    source_ontology: https://static.ixambee.com/public/miscellaneous-pdf/physical_and_chemical_properties_of_soil1720241418.pdf
  download_date: '2026-06-08'
  description: soil aeration status
```

The `--free_text` string is stored verbatim as the `description` field in `config.yaml` so that future `-c [key]` runs send the same topic prompt to the LLM.  This is intended to encourage — but not guarantee — determinism and reproducibility: given the same source document and the same description string, LLM re-extraction should produce a structurally similar enum.  LLM output is inherently non-deterministic, so treat the stored description as a best-effort reproducibility seed rather than a strict specification.

See [Python code notes → API key setup](#api-key-setup) for instructions on setting `ANTHROPIC_API_KEY`.

---


← [Back to README](../../README.md)

