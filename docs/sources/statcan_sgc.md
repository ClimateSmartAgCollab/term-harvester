# Statistics Canada Standard Geographical Classification 2021 (STATCAN_SGC)

The `source_statcan_sgc.py` module (content type and key `STATCAN_SGC`)
builds one enum, `STATCAN_SGC`, from the
[SGC 2021](https://www.statcan.gc.ca/en/subjects/standard/sgc/2021/index) and
up to five variants that group the same census subdivisions (CSDs) in other
ways.

**Base SGC only (default) — just the four CSVs, completes in seconds:**

```bash
python term_harvester.py -a STATCAN_SGC   # shorthand alias
# equivalent to the full URL:
python term_harvester.py -a https://www.statcan.gc.ca/en/subjects/standard/sgc/2021/index
# or, with the CSVs already saved from that page:
python term_harvester.py -a sources/sgc-cgt-2021-structure-eng.csv
# -a downloads the CSVs and sets variants: [] in config.yaml
python term_harvester.py -f STATCAN_SGC   # re-download CSVs if needed
python term_harvester.py -c STATCAN_SGC   # build sources/STATCAN_SGC.yaml
```

**Add a variant with a single `-a` command — the recommended approach:**

```bash
# Builtin variants (NS, ER): no extra download; just adds to config and reprocesses.
python term_harvester.py -a STATCAN_SGC_NS
python term_harvester.py -a STATCAN_SGC_ER

# IMDB variants (SAC, SACP, CAR): fetches only that variant's IMDB pages into the
# existing zip (preserving anything previously crawled), then reprocesses.
python term_harvester.py -a STATCAN_SGC_SAC
python term_harvester.py -a STATCAN_SGC_SACP
python term_harvester.py -a STATCAN_SGC_CAR

# If STATCAN_SGC does not yet exist, the base SGC is created automatically first.
# Variants accumulate: running -a STATCAN_SGC_NS then -a STATCAN_SGC_ER adds both.
```

**Manual alternative — edit config directly, then fetch/process:**

```bash
# Edit config.yaml: change  variants: []  to e.g.  variants: [NS, ER]
python term_harvester.py -c STATCAN_SGC          # builtin variants: no re-fetch needed

# Edit config.yaml: add SAC, SACP, or CAR to variants
python term_harvester.py -f STATCAN_SGC          # crawls ~25–50 IMDB pages per new IMDB variant
python term_harvester.py -c STATCAN_SGC
```

**is_a** is the SGC itself, where every unit has one parent and the code holds
it: geographical region (`1`) > province or territory (`10`) > census
division (`1001`) > census subdivision (`1001101`).

**Variant units** are further values of the same enum, keyed with a prefix
because their codes repeat SGC codes.  Two variants are **builtin** (hardcoded
lookup tables, no IMDB crawl); three require **IMDB** pages in the zip:

| Variant (IMDB TVD) | Values | Their is_a | Source |
|---|---|---|---|
| North and South (1372103) | `NS_N`, `NS_S`, `NS_T`, `NS_PN`, `NS_10N`–`NS_59N` (11 total) | `NS_N` or `NS_PN` | builtin |
| Economic regions (1368923) | `ER_1010-ER`, `ER_1020-ER`, ... (78 total) | province | builtin |
| Statistical area classification (1348193) | `SAC_A`, `SAC_505`, ... | their SAC parent | IMDB |
| Statistical area classification by province and territory (1348372) | `SACP_...` | province, then their SACP parent | IMDB |
| Agricultural regions (1368814) | `CAR_...`, `CCS_4701001`, ... | CAR: province; CCS: census division | IMDB |

**mixins** place the SGC units in the variant units.  A mixin goes on the
highest unit that lies wholly inside the variant unit: a census division
whose every CSD is in one economic region gets `mixins: [ER_...]`; where a
variant splits a division (Saskatchewan's agricultural regions are built from
CCSs; Halton CD is split between two ERs at the CSD level), the mixin goes on
the CCSs or CSDs instead.  So each mixin means "part of", each CSD reaches
all its variant units through `is_a` and `mixins`, and mixins already implied
by another parent are left out.  LinkML mixins on a permissible value name
values of the same enum, which is why this is one enum.

`-f` writes `sources/STATCAN_SGC.zip`: `sgc-cgt-2021-structure-eng.csv` and
`sgc-cgt-2021-element-eng.csv` (downloaded, or local copies named by
`reachable_from.structure_file` / `element_file` or found in `sources/`), plus
French copies when `fr` is in `locales`.  IMDB pages (main page, each top
category, its structure and definitions pages) are only crawled for IMDB
variants listed in `variants`; builtin variants (NS, ER) and an absent `variants`
key never trigger an IMDB crawl.  The base SGC IMDB pages are crawled only as
a fallback when the structure CSV is absent.  `-c` reads only the zip.  CSDs
list the place names inside them (the element CSV) in `comments`;
`place_names: false` leaves them out.  The SGC CSVs are Windows-1252, not
UTF-8; both encodings are read.

**Duplicate titles** are automatically disambiguated during `-c` with a
parenthetical province abbreviation (e.g. `"Aberdeen (NB)"` vs
`"Aberdeen (SK)"`).  When a province qualifier alone is not enough (e.g. two
CSDs with the same name in the same CD) the qualifier is extended to include
the census-division name, the level type (`CSD`, `CCS`, `ER`, …), or as a last
resort the SGC code itself (`"Murray Harbour (1101002)"`).

```yaml
  STATCAN_SGC:
    title: Statistics Canada Standard Geographical Classification (SGC) 2021
    name: STATCAN_SGC
    content_type: STATCAN_SGC
    reachable_from:
      source_ontology: https://www.statcan.gc.ca/en/subjects/standard/sgc/2021/index
    variants: []           # default: base SGC only; add NS/ER (builtin) or SAC/SACP/CAR (IMDB)
    place_names: true
```

`variants` may be a mapping that corrects a variant's `tvd` or `levels` (from
the top: `region`, `province`, `division`, `subdivision` for SGC levels, any
other name as that level's value prefix), e.g.
`variants: {ER: {levels: [region, province, ER, division, subdivision]}}`.


← [Back to README](../../README.md)

