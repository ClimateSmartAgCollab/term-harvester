# EFSA FoodEx2 food classification (EFSA_FOODEX2)

[FoodEx2](https://www.efsa.europa.eu/en/data/data-standardisation) (revision
2) is the European Food Safety Authority's food classification and
description system.  EFSA keeps it as the **MTX** catalogue ("FoodEx2
Matrix") of its Data Collection Framework and publishes the current release
each quarter as `MTX.ecf`, a zip holding `MTX.xml`, in its GitHub repository
[openefsa/efsa-catalogues](https://github.com/openefsa/efsa-catalogues)
(`ecf_catalogues/MTX.ecf`; release notes per version in
`release_notes/MTX/`).  Release 17.2 (valid from 2026-07-14) has 31,705
terms.

```bash
python term_harvester.py -a EFSA_FOODEX2     # EFSA's current MTX.ecf (also: FOODEX2)
python term_harvester.py -a https://www.efsa.europa.eu/en/data/data-standardisation   # the same
python term_harvester.py -a https://github.com/openefsa/efsa-catalogues/blob/master/ecf_catalogues/MTX.ecf
python term_harvester.py -a MTX.ecf           # or a saved copy (MTX.ecf, a zip, or MTX.xml)
python term_harvester.py -b
```

The source key is `EFSA_FOODEX2_FOOD` (content type `EFSA_FOODEX2`),
`version` the catalogue's version (`17.2`), `see_also` EFSA's data
standardisation page.  `-a` and `-f` keep the catalogue as
`sources/EFSA_FOODEX2_FOOD.zip`; `-f` downloads EFSA's current `MTX.ecf`
again.

## The catalogue

Every FoodEx2 term has a 5-character code (`A01DJ` Apples) and sits in one or
more of the catalogue's hierarchies:

- the **master hierarchy** (MTX), which holds every term: All Lists > Food,
  Feed, Natural sources, Non-food matrices, Groups for hierarchies, Facets;
- **base hierarchies**, each a view of the food list for one domain: `report`
  (Reporting), `expo` (Exposure), `pest`, `biomo` (Zoonoses), `feed`,
  `vetdrug`, `botanic`, `PRIMo`, `feedAddExpo`;
- one hierarchy per **facet**: the values a FoodEx2 code may add to a base
  term, written `A01DJ#F28.A07GX` (apples, Process: baking).  The
  catalogue's attribute list names each facet's hierarchy: F01 Source
  (`source`), F02 Part-nature (`part`), F03 Physical-state (`state`), F04
  Ingredient (`ingred`), ... F28 Process (`process`), ... F34 Host-sampled
  (`hostsampled`).

## Enums

`-c` writes one source with an enum for the food list and one per facet:

| Enum | Hierarchy | Values (17.2) |
|---|---|---|
| `EFSA_FOODEX2_FOOD` | `expo` (Exposure) | 4,581 |
| `EFSA_FOODEX2_F01_Source` | `source` | 21,318 |
| `EFSA_FOODEX2_F02_Part_nature` | `part` | 535 |
| `EFSA_FOODEX2_F03_Physical_state` | `state` | 26 |
| `EFSA_FOODEX2_F04_Ingredient` | `ingred` | 4,536 |
| `EFSA_FOODEX2_F27_Source_commodities` | `racsource` | 2,512 |
| `EFSA_FOODEX2_F28_Process` | `process` | 201 |
| `EFSA_FOODEX2_F33_Legislative_classes` | `legis` | 295 |
| `EFSA_FOODEX2_F34_Host_sampled` | `hostsampled` | 2,036 |
| ... | | (29 facet enums in all) |

The entry's `enums:` list (which `-a` writes with every enum) says which to
build, by enum name or facet code (`F28`); remove the ones a project does not
need.  `hierarchy:` (default `expo`) names the base hierarchy of the food
list enum, e.g. `report`.

## Values

Each term is keyed by its code as a CURIE, `foodex2:A01DJ`, and is `is_a` its
parent in the enum's hierarchy (top terms have none).  FoodEx2's master
hierarchy places some terms under a different parent; where that parent is
a value of the same enum, it is added as a **mixin**, so a term with two
parents is one value (70 food list values in 17.2):

```yaml
      'foodex2:A02ED':
        title: Northern bluefin tuna
        description: Marine fishes classified under the species Thunnus thynnus,
          commonly known as Northern bluefin tuna. ...
        is_a: foodex2:A02DX          # Tuna (exposure hierarchy)
        mixins:
          - foodex2:A02EB            # Tuna, bluefin (generic) (master hierarchy)
        see_also:
          - https://en.wikipedia.org/wiki/Thunnus_thynnus
        annotations:
          term_type: r
          detail_level: E
          implicit_facets: F01.A052Y$F02.A0EMD$F27.A02ED$F33.A0C39
          scientific_name: Thunnus thynnus
          gems_code: WS4989
          matrix_code: P1100000
          foodex_old_code: A.01.000891
```

| Field | From |
|---|---|
| `title` | the term's extended name |
| `aliases` | its short name (where it differs) and its common names (attribute A02, in various languages) |
| `description` | its scope note, without the links EFSA appends to it |
| `see_also` | those links (Wikipedia, FishBase, WoRMS, ...; Google searches left out) |
| `is_a` | its parent in the enum's hierarchy |
| `mixins` | its master-hierarchy parent, where that differs and is in the same enum |
| `exact_mappings` | `asfis:<3-alpha code>` where EFSA gives FAO's 3-alpha code (organisms in F01 Source: 11,801 terms, 11,574 of them in ASFIS 2026.1), linking to the [ASFIS](asfis.md) enum |
| `status` | `obsolete` for EFSA's DEPRECATED terms (kept, as in the catalogue: 43 in the food list) |
| `annotations` | `term_type`, `detail_level`, `reportable` (only when false in this hierarchy), `implicit_facets` (FoodEx2's allFacets string), `scientific_name`, `efsa_status` (PRELIMINARY), and the catalogue's other codes: `langual_code`, `eppo_code`, `gems_code`, `matrix_code`, `foodex_old_code`, `isscaap`, `taxonomic_code`, `eurings_code`, `eu_feed_reg`, `ifn_code`, `addfood_code`, `vectornet_code`, `prod_treat`, `prod_meth`, `prod_pack` |

`term_type` is EFSA's type of term: `n` natural source, `r` raw primary
commodity (RPC), `d` RPC derivative or ingredient, `s` simple composite food,
`c` aggregated composite food, `g` broad or mixed group, `f` facet.

### Prefix

`foodex2:` expands to a **placeholder**, `https://foodex2.placeholder.invalid/`
(`FOODEX2_PREFIX` in `source_efsa_foodex2.py`), until the term URL is settled.
The entry's `prefixes: {foodex2: ...}` overrides it.

## Filtering

`include.concepts` / `minus.concepts` name branches by value key
(`foodex2:A01BS`, fruit and fruit products); each keeps or drops everything
under it by `is_a` or `mixins` (and `include` keeps the groups above), in
every enum built.  An enum left empty by `include.concepts` is not written.
As for `ASFIS` and `US_CFR`, these are applied at `-c`, not at `-b`.

```yaml
  EFSA_FOODEX2_FOOD:
    content_type: EFSA_FOODEX2
    enums:
      - EFSA_FOODEX2_FOOD
      - F28                      # EFSA_FOODEX2_F28_Process
    minus:
      concepts:
        - foodex2:A0F0S          # Other ingredients
```

## Command line

```bash
python sources/source_efsa_foodex2.py MTX.ecf     # count each enum's values, mixins and obsolete terms
```
