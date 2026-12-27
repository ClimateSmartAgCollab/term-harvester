# US Census Bureau geographic areas (USCENSUS_GEO)

The `source_uscensus_geo.py` module (content type and key `USCENSUS_GEO`)
builds one enum, `USCENSUS_GEO`, of the geographic areas in the Census
Bureau's [cartographic boundary (CB) files](https://www2.census.gov/geo/tiger/GENZ2025/2025_file_name_def.pdf):
each area's GEOID code and name, placed in the Census hierarchy.  Only the
attribute table (`.dbf`) of each CB shapefile zip is kept; the polygons are
dropped, and a later version can take them from the same downloads.

```bash
python term_harvester.py -a USCENSUS_GEO     # shorthand alias (2025 files)
# equivalent:
python term_harvester.py -a https://www2.census.gov/geo/tiger/GENZ2025/2025_file_name_def.pdf
# or a folder of CB zips (or .dbf files) already downloaded:
python term_harvester.py -a ~/Downloads/cb_2025
# add one area type ("layer"): fetches only its files, then rebuilds
python term_harvester.py -a USCENSUS_GEO_TRACT
python term_harvester.py -a USCENSUS_GEO_CBSA
```

The default layers are `nation`, `region`, `division`, `state` and `county`
(about 3,300 values).  Other layers, named as in the CB file names:
`cousub`, `subbarrio`, `estate`, `place`, `concity`, `tract`, `bg`, `cbsa`,
`csa`, `metdiv`, `cd119` (or `cd` for the newest congress), `county_within_cd119`,
`sldu`, `sldl`, `elsd`, `scsd`, `unsd`, `sdadm`, `aiannh`, `aitsn`, `anrc`,
`ttract`, `tbg`.  Tracts and block groups are large; `states` limits every
state-based layer (and the CBSAs, CSAs and metropolitan divisions to those
with a county in those states).

**Keys** are the layer in capitals plus the GEOID (`STATE_06`,
`COUNTY_06001`, `TRACT_06001400100`, `PLACE_0606000`, `CBSA_41860`,
`CD119_0612`), because GEOIDs repeat across layers.  **Titles** follow the
Census display style (`Alameda County, California`; `Census Tract 4001;
Alameda County; California`).  Each value's `meaning` is its fully
qualified GEOID (`census_geo:0500000US06001`, which opens the area on
data.census.gov).

**is_a** is the Census hierarchy: nation > region > division > state >
county > county subdivision > subbarrio or estate; county > tract > block
group.  Puerto Rico and the Island Areas are in no region and sit under the
nation.  Places, consolidated cities, congressional and state legislative
districts, school districts and Alaska Native Regional Corporations are
`is_a` their state; CBSAs, CSAs and AIANNH areas are `is_a` a group value
(`CBSA`, `CSA`, `AIANNH`); metropolitan divisions are `is_a` their CBSA;
tribal subdivisions and tribal tracts their AIANNH area; tribal block groups
their tribal tract.  Region and division membership of each state is built
in (fixed since 1984).

**mixins**, as in `STATCAN_SGC`, mean "lies wholly in": a CBSA gets its CSA;
a county gets its metropolitan division, CBSA or CSA (the lowest present)
from the OMB delineation workbook `list1_2023.xlsx`; a county with a single
part in `county_within_cd119` gets that congressional district, and each part
is `is_a` its district with a mixin to its county.  Mixins already implied
by another parent are dropped.

`-f` writes `sources/USCENSUS_GEO.zip` with `dbf/cb_{year}_{us|ss}_{layer}_{res}.dbf`
for each layer (the national file where the Census Bureau offers one, else
one file per state), plus `list1_2023.xlsx` when a CBSA, CSA or metropolitan
division layer is asked for.  Zips or `.dbf` files already in
`reachable_from.local_folder`, `sources/` or the working folder are used
instead of downloading.  `-c` reads only the zip.

```yaml
  USCENSUS_GEO:
    title: US Census Bureau geographic areas (2025)
    name: USCENSUS_GEO
    content_type: USCENSUS_GEO
    reachable_from:
      source_ontology: https://www2.census.gov/geo/tiger/GENZ2025/
      # local_folder: ~/Downloads/cb_2025     # optional: CB zips already downloaded
      # delineation_file: sources/list1_2023.xlsx
    year: 2025
    resolution: 500k     # 500k, 5m or 20m; the attributes are the same
    layers: [nation, region, division, state, county]
    states: []           # e.g. [CA, '41']; empty = all
```


← [Back to README](../../README.md)

