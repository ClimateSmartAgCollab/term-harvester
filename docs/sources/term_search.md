# Term Search

## Index

  - [Basic usage](#basic-usage)
  - [Structured queries (term:description)](#structured-queries-termdescription)
  - [How matching works](#how-matching-works)
  - [`--ai` flag: synonym expansion and AI re-scoring](#--ai-flag-synonym-expansion-and-ai-re-scoring)
  - [Reading the Markdown output](#reading-the-markdown-output)


### Basic usage

The `--search` option lets you find terms and enumerations across all sources
that have been processed with `-c`, without needing the grand unified
`schema.yaml` to be built.  It is useful for exploring what controlled
vocabulary is available before building a data specification, or for quickly
verifying that a concept is covered.

```bash
# Plain-text report (default)
python term_harvester.py --input myconfig.yaml --search 'soil acidity'

# Markdown table, redirect to a file for viewing in a Markdown renderer
python term_harvester.py --input myconfig.yaml --format markdown --search 'soil acidity' > results.md

# Multiple space-separated queries in one run
python term_harvester.py --input myconfig.yaml --format markdown \
  --search 'soil drainage' 'soil texture' 'soil pH'
```

---

### Structured queries (term:description)

A query may include a description separated by a colon: `term:description`.

```bash
python term_harvester.py --input myconfig.yaml \
  --search 'excess drainage:a categorical drainage classification for soils'
```

The description is **not** used in local keyword scoring — only the term before
the colon drives FTS5 matching and token overlap.  The description is forwarded
to API search endpoints (OLS4, BioPortal) and, when `--ai` is given, to Claude
as semantic context for synonym generation.  This lets you narrow API results
without eliminating local matches that lack the description words.

---

### How matching works

`--search` uses a two-stage ranking approach.

**Stage 1 — FTS5 full-text index**

During `-c`, a SQLite FTS5 index is built at `sources/search_index.db` using a
Porter stemmer.  The stemmer maps morphological variants to a common root, so
querying `excess drainage` automatically finds *"Excessively Drained"* because
`excess` and `excessive/excessively` share the stem `excess`, and `drain`,
`drainage`, and `drained` share the stem `drain`.

Labels are weighted 5× over definitions during BM25 scoring.  FTS5 scores are
normalised to a 0–0.85 range; exact phrase substring matches in the label or
definition score 1.0.  Stemmed FTS5 matches cap at 0.85.  If the index file
is absent, the search falls back to token-overlap scoring directly against the
source YAML files.

**Stage 2 — API search**

When the `apis` block in `config.yaml` is configured, OLS4 and
BioPortal are queried in parallel for each search term.  API results are merged
with local results, deduplicated by term ID, and re-ranked.

---

### `--ai` flag: synonym expansion and AI re-scoring

Adding `--ai` activates two additional Claude-powered steps (requires
`ANTHROPIC_API_KEY` — see [Python code notes](python_notes.md#api-key-setup)).

**Step 1 — Synonym expansion (Claude Haiku)**

Before search, Claude is called once per query to generate 3–5 close synonyms
that might appear in controlled vocabularies.  All synonyms are searched
alongside the original query, and results are pooled back to the original term.

For example, `--search 'soil acidity'` might expand to:

> *soil pH · soil reaction · hydrogen ion concentration in soil ·
> soil acidification · active acidity in soil*

This catches terms like *"Reaction (pH)"* or *"Soil pH class"* that would not
match the string `soil acidity` literally.

**Step 2 — AI re-scoring (Claude Sonnet)**

After pooling, Claude re-evaluates the full candidate set and assigns a
relevance score (0–1) for each match against the original query intent.  This
re-ranking is especially useful when synonym expansion retrieves many candidates
that are only tangentially related to the original concept.

---

### Reading the Markdown output

Use `--format markdown` and redirect to a `.md` file to view results in any
Markdown renderer (GitHub, VS Code preview, Obsidian, etc.).

```bash
python term_harvester.py \
  --input examples/agrifoodca/config.yaml \
  --format markdown \
  --ai \
  --search 'soil acidity' > soil_acidity.md
```

Example output:

| Source | Type&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; | Score | Parent | ID | Label | Definition&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; |
|---|---|---|---|---|---|---|
| NRCSSoilFieldBook | enum<details><summary>8 children</summary>VE · EX · VS · S · SL · N · MH · H</details> | 1.00 | | NRCSSoilFieldBook_ReactionPH | Reaction (pH) | Soil **acidity** and alkalinity expressed as a **pH** value, ranging from very strongly **acid** (≤4.4) to very strongly alkaline (≥9.1). |
| NRCSSoilFieldBook | term | 0.92 | NRCSSoilFieldBook_ReactionPH | VS | Very Strongly Acid | **Soil** **pH** 4.5–5.0. Common in forested mineral soils and many organic soils in humid climates. |
| NRCSSoilFieldBook | term | 0.87 | NRCSSoilFieldBook_ReactionPH | EX | Extremely Acid | **Soil** **pH** < 3.5. Found in acid sulphate soils and highly organic soils with advanced decomposition. |
| NSDBSNTv2 | enum<details><summary>7 children</summary>1 · 2 · 3 · 4 · 5 · 6 · 7</details> | 0.72 | | NSDB_PMCHEM1 | Parent Material Chemical Property | Chemical characteristics of the parent material including **acidity**, base saturation, and mineral weathering potential. |

**Column guide:**

| Column | Contents |
|---|---|
| Source | The source key from `config.yaml` |
| Type | `enum` (a full enumeration) or `term` (an individual permissible value). For enums, a collapsible `N children` list shows all member terms. |
| Score | Relevance score 0–1.  Scores ≥ 0.85 indicate strong label matches; scores from FTS5 stemming cap at 0.85; API and AI scores fill the range. |
| Parent | For `term` rows, the enum key the term belongs to. |
| ID | The permissible-value key or enum key. |
| Label | The human-readable title. |
| Definition | Truncated definition with **matched query tokens bolded**. |

---

← [Back to README](../../README.md)
