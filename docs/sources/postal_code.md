# Postal codes (POSTAL_CODE)

The `source_postal_code.py` module (content type `POSTAL_CODE`) builds one
enum of a country's postal codes, keyed by the code itself.  Canada is the
default and the country it is built around: `POSTAL_CODE_CA`.

```bash
python term_harvester.py -a POSTAL_CODE            # = POSTAL_CODE_CA, forward sortation areas
python term_harvester.py -a POSTAL_CODE_CA_FULL    # full six-character codes (see Licensing)
python term_harvester.py -a POSTAL_CODE_US         # another country's GeoNames file
python term_harvester.py -a https://download.geonames.org/export/zip/CA.zip
python term_harvester.py -a CA.zip                 # or a saved copy (CA.zip, CA.txt, CA_full.csv.zip)
python term_harvester.py -c POSTAL_CODE_CA
python term_harvester.py -b
```

## Data sources and licensing

| Source | Covers | Licence | Used |
|---|---|---|---|
| [GeoNames postal codes](https://download.geonames.org/export/zip/) `CA.zip` | Canada's forward sortation areas (FSAs, the first three characters), each with a place name and province | Creative Commons Attribution (credit GeoNames) | default |
| GeoNames `CA_full.csv.zip` | full six-character codes with a place name | Creative Commons Attribution, but GeoNames does not say where the Canadian full codes come from, and its own page says it has only FSAs for Canada "for copyright reasons" | `level: full` only |
| Statistics Canada, [2021 Census Forward Sortation Area Boundary File](https://www150.statcan.gc.ca/n1/pub/92-179-g/92-179-g2021001-eng.htm) (92-179-X), attribute table only | the 1,643 census FSAs and their province (`CFSAUID`, `PRUID`) | Statistics Canada Open Licence; the guide notes it includes information copied with permission from Canada Post | default for CA |
| Canada Post licensed data products (Postal Code Address Data, Postal Code Latitude/Longitude Data, ...) | every postal code | commercial licence, internal or commercial use, fees on request | not used |
| Statistics Canada Postal Code Conversion File (PCCF) | postal code to census geography | licensed (also through the Data Liberation Initiative for universities); no redistribution | not used |

"Postal code" is an official mark of Canada Post Corporation.  The FSA
level rests on openly licensed files.  Before publishing a schema built at
the full level, check that its use fits your organization's position on
Canada Post's licensing of the full list.

`-f` writes `sources/{key}.zip`: `geonames/<file>.txt` (for a full-level
entry also the FSA file, `fsa_file:`, for FSA names),
`statcan_cfsa_2021.json` (CA) and `manifest.json` (files read and date).
The Statistics Canada list is read from its map service as JSON
(`statcan_fsa:`, the layer
`geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/14`,
attributes only); `statcan_fsa:` may also name a saved copy: that JSON, or
the boundary file zip `lfsa000b21a_e.zip` (its `.dbf` table is read).  Set
`statcan_fsa: false` to leave it out.

## Values (Canada)

`is_a` follows Canada Post's code structure:

| Level | Key | Title | is_a |
|---|---|---|---|
| province or territory | ISO 3166-2 code, `CA-ON` | `Ontario` | (top) |
| place | its CURIE, `STATCAN_SGC:3506008` (or `wd:Q1930`) | its title, `Ottawa (ON, CSD)` | its province |
| postal district | first letter, `K` | Canada Post's district, `Eastern Ontario` | (top) |
| forward sortation area | `K1A` | GeoNames place name | its district |
| postal code (`level: full`) | `K1A 0B1` | GeoNames place name | its FSA |

Values are written in tree order, each followed by what lies under it by `is_a`: provinces by title, each with its places by title, then the districts, each with its FSAs and their codes in code order.

Provinces and places are reached by `mixins`, each meaning "lies in":

- A district lies in one province (`K` has `mixins: [CA-ON]`), except `X`
  (Northwest Territories and Nunavut), whose FSAs carry `CA-NT` or `CA-NU`
  (from Statistics Canada's `PRUID`, else GeoNames' province).
- An FSA or code that lies in one place gets that place (`K1A` has
  `mixins: ['STATCAN_SGC:3506008']`).  A place mixin that already implies the province
  replaces the province mixin.  Rural FSAs (second character `0`, annotation
  `rural: true`) span many places, so their GeoNames name gets no place;
  their full codes do.  At the full level, a place shared by all of an FSA's
  codes goes on the FSA instead of each code.

So `include.concepts: [CA-NU]`, `[X]` or `['STATCAN_SGC:3506008']` keeps the codes of
Nunavut, of district X or of Ottawa (applied at `-c`, like ASFIS and
US_CFR; ignored at `-b`).

Provinces carry `exact_mappings` to their Wikidata item (when a GeoWiki
source names it) and to their SGC code (`STATCAN_SGC:35`), and the
annotation `sgc_code`.  An FSA in GeoNames but not in Statistics Canada's
2021 list, or the other way round, says so in `comments`.

## Places (`uses:`): STATCAN_SGC, and Wikidata through GeoWiki

Place names are matched against the sources the entry `uses:`, in order,
each built first:

- **`STATCAN_SGC`** (the default for Canada): every census subdivision
  (CSD, the SGC's municipality level) by its title, then the place names the
  SGC element file lists inside each CSD (communities, neighbourhoods,
  about 27,000 names).  Read from `sources/STATCAN_SGC.zip`, so the SGC
  source's variants don't matter.
- **`GeoWiki_Settlement_CA`** (or `GeoWiki_ADM3_CA`, `GeoWiki_ADM3ADM4_CA`):
  Wikidata settlements by title, French title and alias.  A value's
  province comes from its `STATCAN_SGC:` exact mapping (the code's first two
  digits), else its `is_a` chain, followed through every
  `sources/GeoWiki_*.yaml` (an ADM3 file leaves its provinces to the ADM1 and
  ADM2 files it inherits) up to a province's Wikidata item, else a province
  named in its description.  Where a GeoWiki value's `STATCAN_SGC:` exact
  mapping names a census subdivision used as a place, its Wikidata item goes
  on that place as an `exact_mappings` entry, with no name matching.  When several
  values share a name, settlements (values with a settlement-type mixin, not
  historical) win over administrative units of the same name, and
  `Quebec City` also answers to `Quebec`.

`-a POSTAL_CODE` writes `uses:` from those already in the config, else
`[STATCAN_SGC]`, and says when one is missing:

```bash
python term_harvester.py -a STATCAN_SGC
python term_harvester.py -a GeoWiki_Settlement_CA     # optional: Wikidata links
python term_harvester.py -a POSTAL_CODE
```

Matching ignores accents, case, punctuation and St./Ste., and stays inside
the province.  Names are tried as given, then the part before a
parenthesis, the parts inside it and the name without compass words
(`Calgary Northwest` -> `Calgary`); titles with a qualifier answer to their
bare name (`Victoria (BC)`, `Lancaster (St. Catharines)`).  A name that fits
more than one value stays unmatched (`ambiguous`; New Brunswick has two
`Sackville` CSDs, the town and the parish).

The first source that matches gives the place value, keyed by its CURIE
(`STATCAN_SGC:3506008` titled `Ottawa (ON, CSD)` as STATCAN_SGC shows it,
or `wd:Q1930`), `meaning` the same CURIE, `is_a` its province.  A name match in
a later source becomes `close_mappings` (the Ottawa CSD gets `wd:Q1930`),
unless it is already an exact mapping.
`STATCAN_SGC:` uses the same prefix URI as the GeoWiki sources.

Measured on SGC 2021 and the example `GeoWiki_Settlement_CA` (about 11,000
current settlements), within provinces: 92% of the Wikidata settlement names
are an SGC CSD title or element place name, while only 34% of the SGC names
(39% of CSD titles) are Wikidata settlement titles.  So STATCAN_SGC lines up
far more completely, and GeoWiki mainly adds the Wikidata link.

`sources/{key}_places.tsv` lists every place name with its province, how
many values carry it, its status (`matched`, `matched place name` (an SGC
element name), `ambiguous`, `unmatched`, `override`), the place, its close
mappings and the candidates.  Fix a match in the entry:

```yaml
    place_overrides:
      "Sackville|NB": STATCAN_SGC:1307008       # place name|province: a CSD (or wd:Q...)
      "Eastern Alberta (St. Paul)|AB": null     # no place
```

## Other countries

`POSTAL_CODE_<CC>` reads GeoNames' `<CC>.zip`: admin level 1 (`US-CA`) >
admin level 2 (`US-CA-037`) > code by `is_a`, place mixins as above from
`GeoWiki_Settlement_<CC>`.

## Config entry

```yaml
  POSTAL_CODE_CA:
    title: Canadian forward sortation areas
    name: POSTAL_CODE_CA
    content_type: POSTAL_CODE
    file_format: zip
    reachable_from:
      source_ontology: https://download.geonames.org/export/zip/CA.zip
    country: CA
    level: fsa                     # or full (CA_full.csv.zip)
    statcan_fsa: https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/14/query?...
    uses:
      - STATCAN_SGC
      - GeoWiki_Settlement_CA
    see_also: https://www.geonames.org/postal-codes/
    license: CC BY 4.0 (GeoNames); Statistics Canada Open Licence (census FSA list)
```

A full-level entry (`POSTAL_CODE_CA_FULL`) also has `fsa_file:` (default
GeoNames' `CA.zip`) for the FSA names.
