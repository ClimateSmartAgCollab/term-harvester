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
  every concept under it, as one enum `SNOMED_CT_<concept id>`, with each
  value's Causative agent as an annotation, plus an enum
  `SNOMED_CT_<concept id>_Causative_Agent` of the organisms and substances
  they point to (see [Infectious diseases](#infectious-diseases)).

```bash
# 1. put the RF2 zips, as downloaded, in sources/SNOMED_CT/
#    (see "How to Download SNOMED CT RF2 Files in Canada" below)
python term_harvester.py -a SNOMED_CT              # the entry, no components yet
python term_harvester.py -a SNOMED_CT_NCPT         # add the NCPT component
python term_harvester.py -a SNOMED_CT:255620007    # add a branch (Foods); also SNOMED_CT_255620007
python term_harvester.py -a SNOMED_CT:40733004     # all infectious diseases, with their organisms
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

## Infectious diseases

SNOMED CT keeps its infectious diseases under
`40733004 |Disorder due to infection (disorder)|` (formerly *Infectious
disease*).  Each disease is linked to its organism by the Causative agent
attribute.

- **Main branch:** `40733004`.  SNOMED defines it as any disorder whose
  Pathological process (`370135005`) is Infectious process (`441862004`).
  It holds about 7,100 concepts (7,149 in an OpenCodelists list of the UK
  Clinical Edition, January 2022, which includes UK extension concepts; the
  International Edition is likely a little smaller).
- **Sub-branches:** `87628006` Bacterial infectious disease, `34014006` Viral
  disease, `3218000` Mycosis, `17322007` Disease caused by parasite
  (Pathological process Parasitic process, `442614005`), `8098009`
  Sexually transmitted infectious disease and `408678008` Healthcare
  associated infectious disease, plus about 100 more groupings by body system
  (e.g. `275498002` Respiratory tract infection) or by course (`63171007`
  Acute infectious disease, `177010002` Chronic infectious disease).
- **Organisms:** the Organism hierarchy starts at `410607006` Organism.  Its
  top levels, from SNOMED's proposal for them (not checked against a
  current release), are Domain Bacteria `409822003`, Virus `49872002`,
  Domain Eukarya `415671008` (fungi, `414561005` Kingdom Fungi, sit under
  it), Domain Archaea `419036000`, Prion `84676004` and Kingdom Protista
  `370570004`.  Its size is not confirmed here; `-a SNOMED_CT:410607006`
  reports it.
- **Causative agent:** the attribute `246075003`.  Its value can be an
  organism, a substance (a toxin), a physical force or a vaccine product, but
  never a vector, such as the mosquito that carries malaria.  SNOMED CT's
  inferred relationships carry it on every disease that has it, inherited
  ones included, so Pulmonary tuberculosis has Mycobacterium tuberculosis as
  well as Tuberculosis.
- **Notifiable or reportable lists:** SNOMED International publishes no
  reference set of notifiable or reportable diseases (the May 2026
  International Edition release notes name no infection refset).  The US
  Reportable Condition Trigger Codes (RCTC) for electronic case reporting are
  a value set mixing SNOMED CT, LOINC and ICD-10-CM codes, not a refset, and
  the CDC's NNDSS list of notifiable conditions uses the CDC's own event
  codes.  No public pan-Canadian notifiable disease subset was found
  (Infoway's Terminology Gateway needs a sign-in); `--list-refsets` on the
  Canadian Edition shows whether there is one.

```bash
python term_harvester.py -a SNOMED_CT:40733004   # all infectious diseases
python term_harvester.py -a SNOMED_CT:87628006   # bacterial only
python term_harvester.py -a SNOMED_CT:34014006   # viral only
python term_harvester.py -a SNOMED_CT:410607006  # organisms (large)
python term_harvester.py -a http://snomed.info/id/40733004   # the same branch via OLS4 (snomed.md), no RF2 files
```

`-a SNOMED_CT:40733004` gives two enums:

| Enum | Holds |
|---|---|
| `SNOMED_CT_40733004` | Disorder due to infection and every disease under it.  Each value's annotation `causative_agent` lists its Causative agent keys, e.g. `SNOMED:154283005` Pulmonary tuberculosis has `causative_agent: [SNOMED:113861009]` (Mycobacterium tuberculosis) |
| `SNOMED_CT_40733004_Causative_Agent` | The organisms (and toxins and other agents) those diseases point to, with the ancestors that group them under Organism, Substance and the other top-level hierarchies (compact, as for a refset's enums; `ancestors: all` keeps every ancestor) |

Every branch component reads Causative agent by default; a branch without
any (such as Foods) just gets no `causative_agent` annotations and no
`_Causative_Agent` enum.  A branch's `attributes:` replaces the default:
`attributes: {}` turns it off, and more attributes add one annotation and
one `_<Attribute>` enum each, e.g.

```yaml
      '40733004':
        branch: SNOMED:40733004
        attributes:
          causative_agent: SNOMED:246075003
          finding_site: SNOMED:363698007      # SNOMED_CT_40733004_Finding_Site
```

Run `-f SNOMED_CT` after changing `attributes:` (`-c` warns when the stored
zip was read without one of them).

Sources: [SNOMED CT concept 40733004 on ART-DECOR](https://art-decor.org/terminology/snomed/viewConcept/40733004),
[OpenCodelists: Infectious disease + all descendants](https://www.opencodelists.org/codelist/user/kate-mansfield/infectious-disease-all-descendants/7a299437/),
[SNOMED CT Editorial Guide: clinical finding defining attributes](https://docs.snomed.org/education/snomed-ct-education-editorial-guide/readme/authoring/domain-specific-modeling/clinical-finding-and-disorder/clinical-finding-defining-attributes),
[SNOMED proposal on the top levels of the Organism hierarchy](https://conf.spaces.snomed.org/wiki/spaces/IHTSDO1/pages/130978672/IHTSDO-1003+Clarification+simplification+and+correction+of+the+top+levels+of+the+SNOMED+CT+Organism+hierarchy),
[May 2026 International Edition release notes](https://conf.spaces.snomed.org/wiki/spaces/RMT/pages/806125569/SNOMED+CT+May+2026+International+Edition+-+SNOMED+International+Release+notes),
[RCTC value set (HL7 eCR)](https://hl7.org/fhir/uv/ecr/2018Jan/ValueSet-rctc.html).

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

Written by `-a SNOMED_CT`, then `-a SNOMED_CT_NCPT`,
`-a SNOMED_CT:255620007` and `-a SNOMED_CT:40733004`:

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
      '40733004':
        branch: SNOMED:40733004    # reads causative_agent by default
```

Optional keys on the entry:

| Key | Effect |
|---|---|
| `rf2:` | List of RF2 zips or unzipped folders to read, in place of everything in `rf2_folder:` |
| `language_refsets:` | `{lang: [SNOMED:<language refset id>, ...]}`, in place of picking the language refsets by language |
| `ancestors:` | `compact` (default) or `all`, for every refset component and every branch's attribute target enums |
| `include.concepts` / `minus.concepts` | Value keys (`SNOMED:386373004`) applied at `-c` to every enum: `include` keeps each named value with everything under it (and the values above it); `minus` drops a value with everything under it |

Optional keys on a component (NCPT's defaults are in the module; a key set
here replaces the default):

| Key | Effect |
|---|---|
| `title`, `description` | The branch enum's title and description (a branch's title defaults to its root's preferred term) |
| `enums:` | A refset's member split: `{suffix: {title, description, roots: [SNOMED:<id>, ...]}}` |
| `attributes:` | `{annotation name: SNOMED:<attribute id>}`, the attribute links to keep (NCPT: `direct_substance: SNOMED:363701004`, `using_substance: SNOMED:424361007`, `component: SNOMED:246093002`, `has_focus: SNOMED:363702006`, `interprets: SNOMED:363714003`; a branch: `causative_agent: SNOMED:246075003`, and `{}` for none); run `-f` after changing it |
| `derived:` | A branch's attribute target enums: `{annotation name: {title, description}}`, in place of the default title (`Causative agents of <root>`) and description |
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
definitions, Canadian French, every parent (`mixins`), inactive concepts
as `status: obsolete` and Causative agent links; it always includes the branch's own concept (OLS4's
`include_self: true`).  It reads your local RF2 files, so `-f SNOMED_CT`
takes the place of `-l`.

---

← [SNOMED CT (via OLS4)](snomed.md) · [Back to README](../../README.md)
