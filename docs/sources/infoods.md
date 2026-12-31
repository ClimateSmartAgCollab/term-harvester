# FAO/INFOODS food component identifiers (INFOODS tagnames)

INFOODS tagnames are the short codes that FAO's International Network of Food
Data Systems ([INFOODS](https://www.fao.org/infoods/infoods/standards-guidelines/food-component-identifiers-tagnames/en/))
gives food components: `PROCNT` (protein, total, calculated from total
nitrogen), `FAT`, `VITC` (vitamin C), `F18D2CN6` (fatty acid 18:2 cis n-6).
Food composition tables label their columns with them, and USDA's SR Legacy
nutrient table carries them in its Tagname column.  The list was published by
the United Nations University in 1989 (Klensin et al., *Identification of Food
Components for INFOODS Data Interchange*) and revised by FAO as tags were added
until about 2010.

```bash
python term_harvester.py -a INFOODS                # FAO's files (see below)
python term_harvester.py -a ~/Downloads/infoods/   # or saved files: a folder, a zip or one file
python term_harvester.py -c INFOODS
python term_harvester.py -b
```

## Files

FAO keeps the list as plain files in its food composition upload folder,
`https://www.fao.org/fileadmin/templates/food_composition/documents/upload/`:

| File | What it holds |
|---|---|
| `PART1.TXT` .. `PART4.TXT` | the 1989 list, alphabetical (`AAA` .. `ZN`): one `<TAG>` block per component with its description, `Unit:`, `Synonyms:`, `Comments:`, `Tables:` (the food tables that report it), `Keywords:`, `Examples:` and `Note#` paragraphs |
| `PART5.TXT` | the 1989 derived components: ratios and amounts per nitrogen, protein or fatty acid, which an INFOODS interchange file puts inside `<DRVD-COMP>` |
| `TAGREV.xls` | tagnames added or revised from 2006 (columns TAGNAME, Short description, Description, Recommended units, Comment, SYNONYMS) |
| `Tagname_new_April_2010.xls` | tagnames added in 2010, many from EuroFIR (same columns) |

The `PART*.TXT` addresses are confirmed; the two Excel files are assumed to sit
in the same folder.  The entry's `files:` list (written by `-a`) gives each
file's address or a saved path; edit it if FAO moves them.  fao.org may refuse
scripted downloads; then save the files in a browser and run `-a` with the
saved files (a folder or a zip holding them, or one file at a time).  Every
file goes into `sources/INFOODS.zip`, replacing one of the same name.

The Excel files are also written into the zip as `TAGREV.tsv` and
`Tagname_new_April_2010.tsv` when they are added, so `-c` needs no Excel
reader.  Adding an `.xls` file needs the `xlrd` package (`pip install xlrd`,
or `pip install .[xls]`); a CSV saved from Excel under the same name
(`TAGREV.csv`) works without it.

## Enums

| Enum | Values | Keys |
|---|---|---|
| `INFOODS_Component` | the 1989 list (PART1-4), the 2006 revisions and the 2010 additions: 736 tags | `infoods:<TAG>` (`infoods:PROCNT`) |
| `INFOODS_Derived_Component` | the 1989 derived components (PART5): 166 tags | `infoods_drvd:<TAG>` (`infoods_drvd:AAAN`) |

The derived components are a second namespace because INFOODS uses some tags
in both (`F24D6` is fatty acid 24:6 in grams in PART2, but grams per 100 g fatty
acid in PART5; `GLYN` is glycerine in the 2006 list, glycine per gram of
nitrogen in PART5).

INFOODS publishes no web page per tag, so `infoods:` and `infoods_drvd:` are
stub prefixes under this repository
(`https://github.com/ClimateSmartAgCollab/term-harvester/INFOODS/`), as
`usda_sr_nutrient:` is; the entry's `prefixes:` can point them elsewhere.
Both lists are flat, as INFOODS's are, and sorted by tag (natural number
order: `F4D0` before `F10D0`).

Each value has:

- `title`: INFOODS's description (`protein, total; calculated from total nitrogen`).
- `meaning`: a ChEBI term only (see below); no other value gets a `meaning`.
- `aliases`: its synonyms, and the common name some fatty acid units carry (`g/100g total fatty acid, nonadecanoic acid`).
- `unit`: the recommended unit as `ucum_code` (`mcg` -> `ug`, `IU` -> `[IU]`, `mcg DFE` -> `ug{DFE}`, `g/100 g fatty acid` -> `g/(100.g{fatty_acid})`, `mg/g nitrogen` -> `mg/g{nitrogen}`, `mg/100 g protein` -> `mg/(100.g{protein})`), with `descriptive_name` where INFOODS writes it differently.  Amounts are per 100 g edible portion, as in USDA's tables.  Tags whose unit is "none" (scores and some ratios) have no unit.
- `status: obsolete` where INFOODS's comment says "Obsolete" (`SUGIN` invert sugar, `SUGNRD`, `SUGRD`).
- `exact_mappings` / `narrow_mappings`: USDA nutrients (below).
- `comments`: INFOODS's comments, `Note#` paragraphs, keywords (INFOODS's codes for a method or factor set, such as `KJA` for ENERC) and the rest of the unit line (such as "may be expressed in kilocalories ... with the secondary tagname `<UNIT/>`").
- `examples`: INFOODS's interchange-file examples (ENERC, PROCNT and a few others).
- `annotations`: `short_description` (the Excel lists' short label, `AA 7 ess. excl.TRP`), `infoods_tables` (the food tables the 1989 list names: `USDA 401, SFK, MW, ...`; `USDA nnn` is the 1989 USDA Handbook 8 nutrient number), `infoods_list` (`1989 list`, `2006 revisions`, `2010 additions`; several when a later list revises a tag).

### Revisions

The lists are read oldest first, and a later list's row replaces an earlier
one; its text wins, and a changed description keeps the 1989 one in
`comments`.  Two cases are handled apart:

- `MALAC` is malic acid in the 1989 list (with USDA and Souci-Fachmann-Kraut
  data) and malonic acid in the 2006 list.  The 1989 meaning is kept and the
  2006 row is in `comments` (`KEEP_EARLIER` in `source_infoods.py`).
- `FACIS` is listed twice in the 2010 list ("fatty acids, total" and "fatty
  acids, total, cis"); the second row is kept.

## USDA links

`sources/source_infoods_usda.sssom.tsv` (shipped with the module) links 133
tags to USDA SR nutrient numbers and FDC nutrient ids.  It comes from the
Tagname column of USDA's SR28 `NUTR_DEF` table, so the link is USDA's own:

- a tag USDA uses as is (`PROCNT` 203) is an exact match;
- USDA tagnames that add a unit (`ENERC_KCAL` 208, `ENERC_KJ` 268, `VITA_IU`
  318, `TRP_G` 501, and the other amino acids in grams) are exact matches of
  the INFOODS tag; the unit is only how the amount is given;
- USDA's `FLD` (fluoride) is INFOODS's `FD`;
- `VITA_RAE` (320, vitamin A as retinol activity equivalents) is a narrow
  match of INFOODS `VITA`, which predates RAE.

Eight USDA tagnames have no INFOODS tag (`LUT+ZEA` lutein + zeaxanthin, and
seven fatty acids USDA named itself: `F22D1T`, `F18D2TT`, `F18D2CLA`,
`F22D1C`, `F18D3CN6`, `F21D5`, `F18D1TN7`).  The values get
`exact_mappings: [usda_fdc_nutrient:1003, usda_sr_nutrient:203]` (and
`narrow_mappings` for VITA_RAE).  A project's own
`sources/INFOODS_usda.sssom.tsv`, or the entry's `usda_mapping:`, replaces the
shipped file.  To rebuild it from a newer NUTR_DEF:

```bash
python sources/source_infoods.py sources/INFOODS.zip \
    --nutr-def NUTR_DEF.txt --fdc-nutrient nutrient.csv
```

## ChEBI meanings

When the config has a USDA FDC source (`uses:`, written by `-a`; default the
first `USDA_FDC` source) and its CDNO file (`sources/<USDA key>_cdno.owl`,
fetched by the USDA source for `CDNO_Nutrient`), each tag's exact FDC links are
followed through CDNO to ChEBI, by the USDA source's own matching.  A tag whose
links all reach one ChEBI term exactly, which no other tag reaches, takes it
as `meaning` (93 tags with CDNO of 2026-11-17: `infoods:VITC` `CHEBI:176783`,
`infoods:F16D0` `CHEBI:15756`); other hits go in `close_mappings` (14 tags,
such as `F18D1C`, whose USDA nutrient CDNO matches only closely, and `FOL` and
`FOLFD`, which reach the same term).  Without the USDA source or its CDNO
file the values have no `meaning`.

## Licence

INFOODS tagnames are FAO copyright (the list was first published by the United
Nations University).  [FAO's terms of use](https://www.fao.org/contact-us/terms/en/)
allow copying and downloading for private study, research and teaching, or for
non-commercial products or services, with acknowledgement of FAO as the source
and copyright holder; translation, adaptation and commercial use need FAO's
permission (copyright@fao.org).  The schema's `license` field and every enum
description say so.  This repository ships no FAO file: `-a` / `-f` download
them into the project.  The USDA link file holds the tags and their short
labels next to USDA's public domain nutrient numbers.
