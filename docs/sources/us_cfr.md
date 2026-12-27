# US Code of Federal Regulations (US_CFR)

One title of the US Code of Federal Regulations, from the
[eCFR API](https://www.ecfr.gov/developers/documentation/api/v1)'s structure
(table of contents) for a given date, as one enum: title > chapter >
subchapter > part > subpart > section by `is_a`.

```bash
# Title 21 (Food and Drugs) as of 2026-12-22, the default
python term_harvester.py -a US_CFR
# the same, or any title and any date eCFR has (see https://www.ecfr.gov/recent-changes)
python term_harvester.py -a "https://www.ecfr.gov/api/versioner/v1/structure/2026-12-22/title-21.json"
# or a saved copy of that JSON, where the eCFR API can't be reached; a date in
# the file name is the edition's date, else the newest date eCFR received a
# change anywhere in the title
python term_harvester.py -a title-21-2026-12-22.json
python term_harvester.py -b
```

The source key carries the title and the date, e.g. `US_CFR_21_2026_12_22`, so
editions sit side by side; the enum has the same name.  `-a` and `-f` keep the
structure JSON in `sources/{key}.zip`; `-f` downloads the same date again.

**Values.**  Keys are CURIEs whose local part is eCFR's own short path, so
each expands (prefix `CFR: https://www.ecfr.gov/current/title-`) to its eCFR
page; titles hold the headings, and `meaning` is left free for ontology terms
(e.g. FoodOn) later.

| Level | Key | Title |
|---|---|---|
| Title | `CFR:21` | Title 21: Food and Drugs |
| Chapter | `CFR:21/chapter-I` | Chapter I: Food and Drug Administration, ... |
| Subchapter | `CFR:21/chapter-I/subchapter-B` | Subchapter B: Food for Human Consumption |
| Part | `CFR:21/part-131` | Part 131: Milk and Cream |
| Subpart | `CFR:21/part-131/subpart-B` | Subpart B: Requirements for Specific Standardized Milk and Cream |
| Section | `CFR:21/section-131.110` | Milk |

Section and part numbers are unique within a title, so the short path never
needs the chapter or subchapter (eCFR serves both forms).  In Turtle or
SPARQL the `/` in these local names must be escaped (`\/`) or the full IRI
used.

**Which branches: `include` / `minus`.**  The title is large (Title 21: 8,422
sections), so `-c` keeps only the branches the entry's `include.concepts`
names, each with everything under it and the groups above it, and drops the
branches `minus.concepts` names.  As with OWL, these concept filters act at
`-c`, not at `-b`.  A branch is named by its value key, as above, or a range
of parts: `CFR:21/part-170-189`.

`-a` writes a title's default branches into `include.concepts` (the module's
`DEFAULT_INCLUDE`); with no `include` the whole title is kept.  For Title 21
the default is the foods that Subchapter B (Food for Human Consumption)
defines: the "Requirements for Specific ..." subpart of parts 102 and 131 to
169 (standards of identity and nonstandardized foods) plus 131.25, 262
sections.  Reserved parts, subparts and sections are left out.

To add the food additives and GRAS substances to the same enum, add their
parts and rebuild:

```yaml
  US_CFR_21_2026_12_22:
    include:
      concepts:
        # ... the default food subparts ...
        - CFR:21/part-170-189            # food additives, GRAS and prohibited substances
    minus:
      concepts:
        - CFR:21/part-170/subpart-A      # e.g. leave out general provisions
```

```bash
python term_harvester.py -c US_CFR_21_2026_12_22
python term_harvester.py -b
```

The whole of Subchapter B is `CFR:21/chapter-I/subchapter-B`; medical device
types are `CFR:21/part-862-892`.

**Definitions: the lookup table.**  Sections take their definitions from the
title's lookup table beside this module,
`sources/source_us_cfr_title<N>_lookup.tsv` (an entry's `lookup:` names
another file), keyed by section number, with columns `section`, `label`,
`note`, `examples_where`, `examples`, `simple_definition`, `definition`.
Writing these takes reading each section, so they are not scripted: the
Title 21 table covers the 262 food sections, and other branches carry their
headings only until rows are added for them.  A section with a lookup row gets:

- `description`: the plain-language `simple_definition`;
- annotation `cfr_definition`: the section's own defining words (`definition`,
  usually the start of paragraph (a));
- `examples`: the kinds of the food the section names, with `comments` giving
  the paragraph, plus any `note` (e.g. a catch-all covering a group of foods).

`-c` reports include or minus keys the title doesn't
have (naming the key a citation such as `21 CFR 131 Subpart B` stands for), and
writes nothing when no include key matches; it also reports headings that differ from the lookup's `label`, and lookup sections in
scope that eCFR no longer has (kept with `status: obsolete`).

---


← [Back to README](../../README.md)

