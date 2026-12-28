# FAO ASFIS List of Species for Fishery Statistics Purposes (ASFIS)

FAO's [ASFIS list](https://www.fao.org/fishery/collection/asfis/en) names the
aquatic species items (fishes, crustaceans, molluscs, aquatic mammals, other
aquatic animals and plants) that fishery and aquaculture statistics are
reported for: 13,965 items in release 2026.1.  FAO's folder of ASFIS files,
https://www.fao.org/fishery/static/ASFIS/, holds the current list,
`ASFIS_sp.zip` (the table as CSV and Excel, `ASFIS_sp_2026.1.csv`), each
release's own zip (`ASFIS_sp_2025.zip`, `ASFIS_sp_2026.1.zip`, ...) and the
reference and structure PDFs.

```bash
python term_harvester.py -a ASFIS          # FAO's current ASFIS_sp.zip
python term_harvester.py -a https://www.fao.org/fishery/static/ASFIS/   # the same
python term_harvester.py -a https://www.fao.org/fishery/static/ASFIS/ASFIS_sp_2025.zip
python term_harvester.py -a ASFIS_sp.zip   # or a saved copy (zip or the CSV)
python term_harvester.py -b
```

The current list's source key and enum are `ASFIS`, and `-f ASFIS` fetches
whatever FAO's current list is then.  A release's own zip gets its own key,
`ASFIS_<release>` (`ASFIS_2025`, `ASFIS_2026_1`, `ASFIS_2022_Rev1`), so
releases sit side by side.  `version` is the release in the table's file
name (`2026.1`), `see_also` the folder.  `-a` and `-f` keep the zip as
`sources/{key}.zip`.

The hierarchy below follows the 12-digit taxonomic code of the 2024 and
later releases (FAO revised the list in 2024); `-c` warns when a table's
codes have another length, as older releases may.

## Values

Every ASFIS item is a value keyed by its **3-alpha code**, ASFIS's own
permanent, unique short code, as a CURIE: `asfis:COD`.  The prefix is
`asfis: https://www.fao.org/fishery/species/`, FAO's pages for the items;
FAO's site wants the code in lower case there
(https://www.fao.org/fishery/species/cod; `/COD` is not found), so a link
built from a key needs its local part lower-cased.  Keys that hold a colon
are written in quotes (`'asfis:COD':`) in the YAML files.  Each value has:

| Field | From |
|---|---|
| `title` | `Scientific_Name` (`Gadus morhua`) |
| `aliases` | the English common name, the default language (`Atlantic cod`) |
| `meaning` | its NCBITaxon term, where the scientific name matches one (`NCBITaxon:8049`) |
| `broad_mappings` | otherwise the NCBITaxon term of the nearest ASFIS group above with one |
| `is_a` | the ASFIS group above it (see Hierarchy) |
| `mixins` | its ISSCAAP group (`ISSCAAP_32`) |
| `annotations` | `taxonomic_code`, `asfis_level`, `fishstat_data` (true / false), and `author` only where no NCBITaxon term names the item |

```yaml
      'asfis:MYU':
        title: Eptatretus stoutii
        is_a: Eptatretus
        mixins:
          - ISSCAAP_33
        aliases:
          - Pacific hagfish
        meaning: NCBITaxon:7765
        annotations:
          asfis_level: species
          taxonomic_code: '101103101004'
          fishstat_data: true
```

`fishstat_data` is ASFIS's FishStat_Data column: true where FAO's FishStat
database holds production statistics reported under the item (4,065 items
in 2026.1), false for the other 9,900.

**Other languages.**  ASFIS gives common names in French, Spanish, Arabic,
Chinese and Russian too.  For each of these languages in the entry's
`locales:` list, or else the config file's top-level `locales:`, `-c` (also
run by `-a` and `-f`) writes `extensions.locales.<lang>`, with each item's
name in that language as its `aliases`; `-b` carries them into schema.yaml:

```yaml
extensions:
  locales:
    tag: locales
    value:
      fr:
        in_language: fr
        enums:
          ASFIS:
            permissible_values:
              'asfis:COD':
                aliases:
                  - "Morue de l'Atlantique"
```

In 2026.1 there are French names for 5,833 items, Spanish 4,917, Chinese
2,698, Arabic 2,075 and Russian 598.

## Hierarchy

ASFIS's own hierarchy is its taxonomic code: digit 1 is the functional group
(1 Pisces, 2 Crustacea, 3 Mollusca, 4 Mammalia, 5 Amphibia, Reptilia, Aves,
6 Invertebrata aquatica, 7 Plantae aquaticae), digits 2-4 the order or other
higher taxon, 5-7 the family, 8-10 the genus and 11-12 the species.  Items
above species level have X in the lower places, and ASFIS has items of its
own at every level (`asfis:CDZ` Gadus spp, 1480051026XX; `asfis:GAD`
Gadiformes, 1480XXXXXXXX).  Each value is `is_a` the level above it:

```
Pisces              Pisces (fishes)        added: no ASFIS item
  asfis:GAD         Gadiformes             order item
    Gadidae         Gadidae                added: no ASFIS item
      asfis:CDZ     Gadus spp              genus item
        asfis:COD   Gadus morhua           species item
```

Where ASFIS has no item for a group (most genera and families), the level is
added, keyed by its name, so every species sits in a complete tree: 6,307
levels added in 2026.1.  A genus or family is keyed by its name (`Gadidae`);
an order by the most specific taxon its ASFIS name gives (`Brachyura` for
DECAPODA (PLEOCYEMATA) BRACHYURA), or by the whole name where that is no
single taxon (`Pisces_Miscellanea`, `Cephalopoda_Cuttlefishes`); a functional group
by its Latin name (`Pisces`).  Keys with the `asfis:` prefix are ASFIS's own
items; any other key is an added level.  Added levels also carry
`asfis_level: family (no ASFIS item)` (or genus, order, group) and their
taxonomic code padded with X, the way ASFIS writes its own group items:

```yaml
Gadidae:
  title: Gadidae
  is_a: asfis:GAD
  meaning: NCBITaxon:8045
  annotations:
    asfis_level: family (no ASFIS item)
    taxonomic_code: 1480051XXXXX
```

A few items carry three more
digits after their 12-digit position (hybrids such as `asfis:OXW` Oreochromis
aureus x O. niloticus, 1601021514XX001, and multi-taxon aggregates); they sit
under the item or level at that position, with `asfis_level: aggregate`.

The ISSCAAP classification (International Standard Statistical
Classification of Aquatic Animals and Plants) is a second, commercial
grouping: 9 divisions (`ISSCAAP_3` Marine fishes) over 50 groups
(`ISSCAAP_32` Cods, hakes, haddocks), each item listing its group in `mixins`.

## Which branches: include / minus

`include.concepts` / `minus.concepts` name branches by value key: an item
(`asfis:GAD`), an added level (`Pisces` for all fishes) or an ISSCAAP
division or group (`ISSCAAP_3`).  Each keeps or drops everything under it by
`is_a` or `mixins`; `include` also keeps the groups above.  As for US_CFR and
OWL, these act at `-c`, not at `-b`.

```yaml
  ASFIS:
    include:
      concepts: [Pisces]    # fishes only: 9,424 items
```

## NCBITaxon mappings

The `meaning` / `broad_mappings` come from the SSSOM file
`sources/source_asfis_ncbitaxon.sssom.tsv` shipped with the module (ASFIS
2026.1 against NCBITaxon 2026-11-09, the OBO Foundry build of the NCBI
taxonomy of 2026-11-01).  Its subjects are the item keys (`asfis:COD`); an
added level, which has no FAO page, is `asfis_group:Gadidae` (prefix
`asfis_group: https://www.fao.org/fishery/species/en?q=`, FAO's species
search for the name).  A file `sources/ASFIS_ncbitaxon.sssom.tsv` in the
project folder, or `ncbitaxon_mapping:` in the entry, is used instead.

How names are matched: the scientific name is cleaned (subgenus, `spp` and
`(=...)` notes dropped; for an added order level the most specific taxon in
its "Order or higher taxa" name, e.g. DECAPODA (PLEOCYEMATA) BRACHYURA ->
Brachyura, and none for miscellanea, "others" or English groupings such as
CEPHALOPODA (SQUIDS)) and looked up among NCBITaxon names, then among NCBITaxon
scientific synonyms (`synonym`, `equivalent_name`, `genbank_synonym`, ...;
never common names).  A hit must lie in the functional group's NCBITaxon
clade (Chordata for groups 1, 4 and 5, Arthropoda, Mollusca, Metazoa, and
outside Metazoa for plants), which rules out homonyms in other kingdoms, and
species and genera must hit a species-level or genus-level rank.  Hybrids and
multi-taxon aggregates get no exact match.

Coverage, ASFIS 2026.1 against NCBITaxon 2026-11-09:

| ASFIS items | Items | Exact | Broad only | None |
|---|---|---|---|---|
| species | 12,720 | 10,913 (85.8%) | 1,807 | 0 |
| genus (`spp`) | 792 | 759 | 33 | 0 |
| family | 300 | 296 | 4 | 0 |
| order or higher | 70 | 61 | 0 | 9 |
| aggregates and hybrids (15-digit) | 83 | 46 | 30 | 7 |

Of the 10,913 species, 10,546 match an NCBITaxon name and 367 an NCBITaxon
synonym (NCBI uses another name).  The 1,807 without an exact match are
missing from NCBITaxon (NCBI lists only taxa with sequence data); each gets
a broad match to its genus or family.

To rebuild the mapping for a newer ASFIS or NCBITaxon release, give the entry
`ncbitaxon:` (a path or URL of `ncbitaxon.obo` / `ncbitaxon.obo.gz`, from
https://github.com/obophenotype/ncbitaxon/releases) and run `-f ASFIS`; or,
for the shipped file, from the term-harvester folder:

```bash
python sources/source_asfis.py --asfis ASFIS_sp.zip --ncbitaxon ncbitaxon.obo.gz
```

## FoodOn comparison (review file)

`sources/source_asfis_foodon.sssom.tsv` compares ASFIS with FoodOn; the enum
does not use it.  Made with

```bash
python sources/source_asfis.py --asfis ASFIS_sp.zip \
    --foodon FOODON_Reference_Ingredient.zip   # or a FoodOn src/ontology folder
```

| Predicate | Justification | Rows | What |
|---|---|---|---|
| skos:exactMatch | semapv:ManualMappingCuration | 954 | FoodOn's own `hasDbXref` to the ASFIS code (9 marked "review": FoodOn's taxon differs from the one the ASFIS name matches) |
| skos:exactMatch | semapv:MappingChaining | 50 | FoodOn class in the same NCBITaxon taxon, with the same name |
| skos:relatedMatch | semapv:MappingChaining | 177 | FoodOn material or part from the same taxon |
| skos:exactMatch | semapv:LexicalMatching | 49 | FoodOn category whose label (or synonym, for names with a rank ending) is the ASFIS genus, family or order name (`Percidae` = perch family) |
| skos:narrowMatch | semapv:MappingChaining | 246 | the smallest ASFIS group holding every ASFIS item mapped under a FoodOn category (`Oncorhynchus spp` narrowMatch pacific salmon) |

FoodOn's own `asfis:` prefix expands to
`https://www.fao.org/fishery/en/aqspecies/`, where the code pages are not
found; this module's `asfis:` is FAO's species page, so the two differ.

FoodOn's fish and seafood categories are mostly common-name groups taken
from LanguaL ("cod family", "pacific salmon"), so few equal an ASFIS family
or genus by name; the narrowMatch rows show which ASFIS group each one falls
in.
