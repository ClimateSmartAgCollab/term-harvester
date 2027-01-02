# US Code of Federal Regulations (US_CFR)

One title of the US Code of Federal Regulations, from the
[eCFR API](https://www.ecfr.gov/developers/documentation/api/v1)'s structure
(table of contents) for a given date, as one enum: title > chapter >
subchapter > part > subpart > section by `is_a`.

```bash
# Food standards bundle — Titles 21 (Food and Drugs), 9 (Animals and Animal
# Products) and 27 (Alcohol, Tobacco Products and Firearms) as of 2026-12-22:
# one entry, and one enum, per title (US_CFR_FOOD is an alias for US_CFR)
python term_harvester.py -a US_CFR
python term_harvester.py -a US_CFR_FOOD
# the same for any title and any date eCFR has (see https://www.ecfr.gov/recent-changes)
python term_harvester.py -a "https://www.ecfr.gov/api/versioner/v1/structure/2026-12-22/title-21.json"
# or a saved copy of that JSON, where the eCFR API can't be reached; a date in
# the file name is the edition's date, else the newest date eCFR received a
# change anywhere in the title
python term_harvester.py -a title-21-2026-12-22.json
python term_harvester.py -a title-9-2026-12-22.json
python term_harvester.py -a title-27-2026-12-22.json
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
`DEFAULT_INCLUDE`); with no `include` the whole title is kept.  The `US_CFR`
/ `US_CFR_FOOD` bundle adds three titles whose food-standard sections are the
default, each in its own entry and enum:

- **Title 21** — the foods that Subchapter B (Food for Human Consumption)
  defines: the "Requirements for Specific ..." subpart of parts 102 and 131 to
  169 (standards of identity and nonstandardized foods) plus 131.25, 262
  sections.  Reserved parts, subparts and sections are left out.

The other two default titles keep the food standards of their agencies, which
mixed-dish mappings often pair with the FDA's:

- **Title 9, Chapter III (USDA FSIS): meat and poultry products.**  Part 319
  (Definitions and Standards of Identity or Composition), every subpart that
  has sections except Subpart A (General), so B to G, K to R and U
  (`CFR:9/part-319/subpart-B` ...), plus `CFR:9/section-319.5` Mechanically
  Separated (Species); and the product sections of Part 381 Subpart P
  (poultry standards): 381.156 to 381.167, 381.170, 381.171 and 381.173,
  leaving out the general rules 381.155, 381.168, 381.172 and 381.174.  67
  sections.  Egg products have no standards of identity in Title 9 (the
  FDA's are 21 CFR 160, in Title 21's default); the terms 9 CFR 590.5 defines
  are one section.
- **Title 27, Chapter I (TTB): wine, distilled spirits and malt beverages.**
  The sections that define kinds of drink: 4.21 The standards of identity
  (wine classes 1 to 9 and their types); Part 5 Subpart I's class sections,
  5.142 Neutral spirits or alcohol to 5.152 Imitations and 5.156 Distilled
  spirits specialty products; and 7.142 to 7.145 (malt beverage classes,
  special types, traditional ingredients, under 0.5 percent alcohol).  The
  labeling rules beside them (4.20, 4.22 to 4.28, 5.141, 5.154, 5.155, 5.166,
  7.141, 7.146, 7.147) are left out.  16 sections; the classes and types of
  4.21 and 5.143 (whisky) are paragraphs within their sections, not values.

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

