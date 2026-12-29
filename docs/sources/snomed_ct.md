# SNOMED CT (RF2 release files) — `SNOMED_CT`

`SNOMED_CT` is a stand-alone SNOMED CT source, separate from
[SNOMED CT (via OLS4)](snomed.md).  You obtain a SNOMED CT Affiliate Licence
and download the SNOMED CT RF2 release files yourself; Term Harvester reads
them from disk.  This lets it read what OLS4 cannot serve, such as a
reference set whose members are spread over several hierarchies (the
[NCPT component](#ncpt-component)), and branches with their text definitions
and Canadian French terms.

One config entry, `SNOMED_CT` (content type `SNOMED_CT`, module
`sources/source_snomed_ct.py`), reads the RF2 files once for all of its
`components:` and writes `sources/SNOMED_CT.yaml` with each component's enums:

- a **reference set component** (`refset: SNOMED:<refset id>`): any SNOMED
  CT simple refset in the RF2 files, such as the pan-Canadian value sets of
  the Canadian Edition or a derivative package.  Its members go in one enum
  `SNOMED_CT_REFSET_<refset id>`, or are split into enums by SNOMED CT
  top-level hierarchy when the component has an `enums:` split, plus enums
  for the concepts the members point to when it has `attributes:`.  NCPT has
  its split and attributes set up already.
- a **branch component** (`branch: SNOMED:<concept id>`): the concept and
  every concept under it, as one enum `SNOMED_CT_<concept id>`.

```bash
# 1. put the RF2 zips, as downloaded, in sources/SNOMED_CT/
#    (see "How to Download SNOMED CT RF2 Files in Canada" below)
python term_harvester.py -a SNOMED_CT              # the entry, no components yet
python term_harvester.py -a SNOMED_CT_NCPT         # add the NCPT component
python term_harvester.py -a SNOMED_CT:255620007    # add a branch (Foods); also SNOMED_CT_255620007
python term_harvester.py -a SNOMED_CT_REFSET:<id>  # add any other simple refset
python term_harvester.py -b
```

Each `-a` that adds a component also reads the RF2 files (`-f`), if they are
in the folder.  After a new release, `-f SNOMED_CT` reads them again into
`sources/SNOMED_CT.zip`, which keeps only what the enums need; `-c SNOMED_CT`
rebuilds `sources/SNOMED_CT.yaml` from that zip.

---

## Licence

SNOMED CT is copyright SNOMED International.  Using it needs a **SNOMED CT
Affiliate Licence**.  In SNOMED International member countries the licence is
free through the national release centre (in Canada, Canada Health Infoway);
elsewhere it is obtained from SNOMED International through MLDS, and may cost
money.

- Every `SNOMED_CT_*` enum, its menu slot and the source class (`SnomedCT`)
  carry this licence in their `description`, with `see_also` pointing to MLDS,
  Canada Health Infoway's SNOMED CT page and, with NCPT, the NCPT
  implementation guide.  The schema's `license` is
  `SNOMED CT Affiliate Licence (SNOMED International)`.
- The RF2 zips, `sources/SNOMED_CT.zip`, `sources/SNOMED_CT.yaml` and any
  schema built from them hold SNOMED CT content: share them only with
  licensed users, and keep them out of public repositories (`.gitignore`
  lists `/sources/SNOMED_CT/` and `/sources/SNOMED_CT.*`).

---

## How to Download SNOMED CT RF2 Files in Canada

1. **Create a free account.**  Register on Canada Health Infoway's Accelero
   portal (formerly InfoCentral), on its
   [SNOMED CT and SNOMED CT CA page](https://accelero.infoway-inforoute.ca/en/standards/terminology-standards/snomed-ct-snomed-ct-ca).
   This gives you the SNOMED CT Affiliate Licence for use in Canada.
2. **Download the RF2 packages.**  Once signed in, open the *Download Latest
   Releases* section of the SNOMED CT CA page, or use Infoway's Terminology
   Server, or SNOMED International's MLDS for Canada
   (<https://mlds.ihtsdotools.org/#/landing/CA>), and download:
   - **SNOMED CT Canadian Edition (RF2).**  Released quarterly (February,
     May, August and November), it holds the International release plus
     Canadian English, Canadian French and the pan-Canadian value sets.
   - for a reference set published as its own package, such as **the SNOMED
     CT NCPT reference set package (RF2)**, that package too; it is a SNOMED
     International derivative release listed under SNOMED releases in MLDS.
3. **Put the zips in `sources/SNOMED_CT/`** of the folder that holds your
   `config.yaml`, as downloaded (no need to unzip), and run the `-a`
   commands above (or `-f SNOMED_CT` when the entry exists).

Only the `Snapshot` files are read: concepts, descriptions and text
definitions, relationships (inferred), language refsets and simple refsets.
The International Edition can stand in for the Canadian Edition, without the
Canadian French terms.

---

## Values

Values are keyed `SNOMED:<conceptId>`, as in the OLS4 SNOMED enums, so a
concept keeps one key across enums and across both SNOMED sources.

- `text` and `meaning` = its key; `title` = its preferred term; `description` =
  its SNOMED CT text definition, where there is one.
- `is_a` and `mixins`: SNOMED CT has many concepts with two or more parents.
  The first parent (a member first, then the deepest) is `is_a`, the others
  `mixins`.
- annotation `semantic_tag` (from the fully specified name, e.g.
  `regime/therapy`).
- `status: obsolete` for an inactive concept.
- Values are in tree order, siblings by title.

Languages: for each language in the entry's `locales:` (else the config's
top-level `locales:`), terms come from that language's language refsets
(`language_refsets:`, else every language refset with descriptions in that
language, national ones before US English and GB English).  The first
language gives the enums' titles; the others go to
`extensions.locales.<lang>` as `title` (and `description`), e.g. Canadian
French from the Canadian Edition.

---

## Reference sets

Which refsets you can use depends on the RF2 packages you download: the
Canadian Edition carries the International Edition's refsets plus the
pan-Canadian value sets, and some refsets come as separate derivative
packages.  The full list of the refsets in your files, with names, kinds and
member counts, comes from `--list-refsets` (see below).  These are the ones
known so far:

| Refset | Kind | Where | Use here |
|---|---|---|---|
| `1303957004` Nutrition Care Process Terminology reference set | simple | NCPT derivative package (module `1303956008`) | `-a SNOMED_CT_NCPT` ([NCPT component](#ncpt-component)) |
| `816080008` International Patient Summary | simple | IPS derivative package (module `827022005`) | `-a SNOMED_CT_REFSET:816080008` |
| `447562003` SNOMED CT to ICD-10 extended map | extended map | International Edition (in the Canadian Edition) | not read (map refsets are not yet supported) |
| Lateralizable body structure reference set | simple | International Edition | `-a SNOMED_CT_REFSET:<id>` (id from `--list-refsets`) |
| pan-Canadian value sets | simple | Canadian Edition | `-a SNOMED_CT_REFSET:<id>` (ids from `--list-refsets`) |

The SNOMED International Global Patient Set (GPS) is a free set under
CC BY 4.0 (concept ids and fully specified names only), published without a
refset of its own; it is not read here.

Sources: [NCPT reference set release notes](https://conf.spaces.snomed.org/wiki/spaces/RMT/pages/131958486),
[IPS refset package release notes (July 2025)](https://conf.spaces.snomed.org/wiki/spaces/RMT/pages/131988184),
[International Edition release notes (July 2024)](https://conf.spaces.snomed.org/wiki/spaces/RMT/pages/131958510),
[GPS implementation guide (2024)](https://conf.spaces.snomed.org/wiki/spaces/RMT/pages/131958392).

---

## NCPT component

The [Nutrition Care Process Terminology (NCPT)](https://docs.snomed.org/implementation-guides/ncpt-implementation-guide/2-what-is-ncp-and-ncpt)
is the Academy of Nutrition and Dietetics' terminology for the four steps of
the Nutrition Care Process: nutrition assessment and reassessment, nutrition
diagnosis, nutrition intervention, and nutrition monitoring and evaluation.
SNOMED International publishes its SNOMED CT concepts as the
`1303957004 |Nutrition Care Process Terminology reference set (foundation metadata concept)|`,
a derivative package of its own (the NCPT module, `1303956008`).  It covers
NCPT 2020 with 2023 additions: 583 concepts by the April 2025 release, and
1,115 more in April 2026.  The NCPT reference set is free for use in member
countries.  NCPT's own codes, definitions and mapping to SNOMED CT belong to
the Academy (ncpro.org, by subscription) and are not in these enums: titles
and descriptions are SNOMED CT's own terms.

`-a SNOMED_CT_NCPT` needs the edition and the NCPT package in
`sources/SNOMED_CT/`.  The refset does not record which NCP step a member
belongs to, so members are split by top-level hierarchy:

| Enum | Holds | Roots |
|---|---|---|
| `SNOMED_CT_NCPT_Intervention` | Nutrition interventions: food and nutrient delivery, nutrition education, counselling, coordination of nutrition care (e.g. `436681000124105` Increased carbohydrate diet, `61310001` Nutrition education) | `71388002` Procedure (regimes/therapies included) |
| `SNOMED_CT_NCPT_Diagnosis` | Nutrition diagnoses (e.g. `897491008` Inadequate intake of protein, `288939007` Difficulty swallowing), and also the nutrition-focused physical findings of assessment and the goal findings of monitoring, which the refset cannot tell apart | `404684003` Clinical finding, `243796009` Situation with explicit context |
| `SNOMED_CT_NCPT_Assessment` | Assessment, monitoring and evaluation measures (e.g. `868240000` Estimated intake of energy via oral route in 24 hours, `895533005` Mini Nutritional Assessment score) | `363787002` Observable entity |
| `SNOMED_CT_NCPT_Environment` | Environment members | `308916002` Environment or geographical location |
| `SNOMED_CT_NCPT_Substance` | Nutrients, foods and supplements that members point to by Direct substance, Using substance or Component; not members themselves | `105590001` Substance, `373873005` Pharmaceutical / biologic product |
| `SNOMED_CT_NCPT_Focus` | What an intervention treats (Has focus, e.g. an inadequate iron intake finding) and what a finding interprets (Interprets), when not members themselves.  These are nutrition problems; diseases such as diabetes are not in NCPT and come from a branch component or an OLS4 SNOMED entry | the top-level hierarchy of each |

A member under none of the roots goes to `SNOMED_CT_NCPT_Other`, with a
warning.  An enum with no values is left out.

Besides the value fields above:

- Each enum keeps the ancestors that connect its values to its roots, but
  (with `ancestors: compact`, the default) drops an ancestor that is not a
  member and groups only one value, linking through it, so the tree keeps
  SNOMED's groupings without its depth.  `ancestors: all` keeps them all.
- `ncpt_member: false` on every value that is not a refset member
  (groupings, substances, foci).
- The member's attribute links, as lists of keys: `direct_substance`,
  `using_substance`, `component`, `has_focus`, `interprets`; and on a
  non-member that members point to, `referenced_by` (which attributes).

---

## `config.yaml` entry

Written by `-a SNOMED_CT`, then `-a SNOMED_CT_NCPT` and
`-a SNOMED_CT:255620007`:

```yaml
sources:
  SNOMED_CT:
    title: SNOMED CT (RF2 release files)
    name: SNOMED_CT
    version: '20261130'          # the edition's release date, set by -f
    content_type: SNOMED_CT
    file_format: zip
    reachable_from:
      source_ontology: https://mlds.ihtsdotools.org/#/landing/CA
    download_date: '2026-12-29'
    description: 'SNOMED CT concepts read from SNOMED CT RF2 release files ... Licence: ...'
    rf2_folder: sources/SNOMED_CT
    see_also:
      - https://mlds.ihtsdotools.org/#/landing/CA
      - https://accelero.infoway-inforoute.ca/en/standards/terminology-standards/snomed-ct-snomed-ct-ca
      - https://docs.snomed.org/implementation-guides/ncpt-implementation-guide
    prefixes:
      SNOMED: http://snomed.info/id/
    components:
      NCPT:
        refset: SNOMED:1303957004
        module: SNOMED:1303956008
        title: SNOMED CT Nutrition Care Process Terminology (NCPT) reference set
      '255620007':
        branch: SNOMED:255620007
```

Optional keys on the entry:

| Key | Effect |
|---|---|
| `rf2:` | List of RF2 zips or unzipped folders to read, in place of everything in `rf2_folder:` |
| `language_refsets:` | `{lang: [SNOMED:<language refset id>, ...]}`, in place of picking the language refsets by language |
| `ancestors:` | `compact` (default) or `all`, for every refset component |
| `include.concepts` / `minus.concepts` | Value keys (`SNOMED:386373004`) applied at `-c` to every enum: `include` keeps each named value with everything under it (and the values above it); `minus` drops a value with everything under it |

Optional keys on a component (NCPT's defaults are in the module; a key set
here replaces the default):

| Key | Effect |
|---|---|
| `title`, `description` | The branch enum's title and description (a branch's title defaults to its root's preferred term) |
| `enums:` | A refset's member split: `{suffix: {title, description, roots: [SNOMED:<id>, ...]}}` |
| `attributes:` | `{annotation name: SNOMED:<attribute id>}`, the attribute links to keep (NCPT: `direct_substance: SNOMED:363701004`, `using_substance: SNOMED:424361007`, `component: SNOMED:246093002`, `has_focus: SNOMED:363702006`, `interprets: SNOMED:363714003`); run `-f` after changing it |
| `member_annotation:` | The annotation that marks non-members (NCPT: `ncpt_member`) |
| `ancestors:` | `compact` or `all` for this component |

To see which reference sets your RF2 files hold, with their names, kind
(`Simple`, `SimpleMap`, `Association`, ...) and member counts, as a TSV:

```bash
python sources/source_snomed_ct.py --list-refsets               # everything in sources/SNOMED_CT/
python sources/source_snomed_ct.py --list-refsets a.zip b.zip > refsets.tsv
```

`-a SNOMED_CT_REFSET:<refset id>` adds any other simple reference set as
component `REFSET_<refset id>`; with no `enums:` its members (and the
ancestors that connect them to their top-level hierarchies) go in one enum
`SNOMED_CT_REFSET_<refset id>`.  Give it `enums:`, `attributes:` and
`member_annotation:` to split it the way NCPT is split.

Compared with an OLS4 SNOMED entry (`-a http://snomed.info/id/<id>`), a
branch component gives the same values under the same keys, and adds text
definitions, Canadian French, every parent (`mixins`) and inactive concepts
as `status: obsolete`; it always includes the branch's own concept (OLS4's
`include_self: true`).  It reads your local RF2 files, so `-f SNOMED_CT`
takes the place of `-l`.

---

← [SNOMED CT (via OLS4)](snomed.md) · [Back to README](../../README.md)
