# Engineering ToolBox food tables (Engineers_Toolbox) (ETB)

[The Engineering ToolBox](https://www.engineeringtoolbox.com/) "provides a
wide range of free tools, calculators, and information resources aimed at
engineers and designers. [...] The content in The Engineering ToolBox is
copyrighted but can be used with NO WARRANTY or LIABILITY."  The
`source_engineers_toolbox.py` module (content type `ETB`) reads nine of its
tables, each with its own parser (`parse_etb_bd`, `parse_etb_shc_isobaric_food` and so on).
Each table is an enum of its materials and a data table of its values, in
metric units only:

| Key | Title (from the page's citation) | Columns | Unit |
|---|---|---|---|
| `ETB_BD` | The Engineering ToolBox (2012). Food Products - Bulk Densities | `bulk_density_min/max_kg_per_m3` | `kg/m3` |
| `ETB_SHC_Isobaric_Food` | The Engineering ToolBox (2003). Food and Foodstuff - Specific Heat | `specific_heat_above_freezing_min/max_kJ_per_kg_K`, `specific_heat_below_freezing_min/max_kJ_per_kg_K` | `kJ/(kg.K)` |
| `ETB_SHC_Isobaric_Liquid` | The Engineering ToolBox (2003). Specific Heat of Common Liquids and Fluids | `temperature_min/max_C` (from a temperature in the name, "Ammonia, 238 oF"), `specific_heat_min/max_kJ_per_kg_K` | `Cel`, `kJ/(kg.K)` |
| `ETB_SHC_Isobaric_Solid` | The Engineering ToolBox (2003). Solids - Specific Heats | `temperature_min/max_C` (from a temperature in the name, "Ice -40 oF", "Iron, 20 oC"), `specific_heat_min/max_kJ_per_kg_K` | `Cel`, `kJ/(kg.K)` |
| `ETB_SHC_Isobaric_Water` | The Engineering ToolBox (2004). Specific Heat Capacity of Water: Temperature-Dependent Data and Calculator | `temperature_min/max_C`, `specific_heat_min/max_kJ_per_kg_K` (cp of liquid water as the page gives it, at 0.01, 20 and 100 °C only; below 0 °C water is ice, in `ETB_SHC_Isobaric_Solid`) | `Cel`, `kJ/(kg.K)` |
| `ETB_DENSITY` | The Engineering ToolBox (2010). Densities of common Products | `density_min/max_kg_per_m3` (converted from lb/ft3) | `kg/m3` |
| `ETB_PH` | The Engineering ToolBox (2003). Food and Foodstuff - pH Values | `ph_min/max` | `[pH]` |
| `ETB_STORAGE` | The Engineering ToolBox (2004). Fruits and Vegetables - Optimal Storage Conditions | `storage_temperature_min/max_C`, `chill_point_C`, `freezing_point_C` (converted from °F), `relative_humidity_min/max_percent`, `top_ice_accepted`, `water_sprinkle_accepted`, `ethylene_production`, `ethylene_sensitive`, `storage_life` (as given), `storage_life_min/max_days` (a month as 30 days), `comments` | `Cel`, `%`, `d` |
| `ETB_WATER` | The Engineering ToolBox (2003). Water Content in Food and other Products | `water_before_drying_min/max_percent`, `water_after_drying_min/max_percent` | `%` |

Values the page gives in US customary units are read as such and converted
here: °F to °C (one decimal) on the storage page and in liquid and solid names
(a °C value in a name is kept as given), lb/ft3 to
kg/m3 (four significant figures) on the density pages.  Their "(deg C)" and
"(kg/m3)" header buttons show or hide metric values across several columns
at once, so those values are not used.  The specific heat tables give the
isobaric specific heat capacity, cp (the liquids and solids pages label it
so), and are read from their kJ/(kg K) columns.  A storage comment's "35-40 F (2-4 C)" becomes
"2-4 C".

```bash
# All nine tables under one ETB entry (the description is the site's own)
python term_harvester.py -a https://www.engineeringtoolbox.com/
# One table as its own entry, with the page URL as source_ontology
python term_harvester.py -a https://www.engineeringtoolbox.com/food-ph-d_403.html
# A table page saved from a browser (HTML or a .mhtml web archive), if the
# site refuses the download
python term_harvester.py -a downloads/Food_and_Foodstuff_-_pH_Values.mhtml
python term_harvester.py -f ETB_PH
```

`-a` and `-f` download each table page as HTML and store its table as
`{key}.tsv` in `sources/ETB.zip` (one row per material: `id`, `material`, then
the table's columns; a single value fills both its min and max, and rows with
no values are kept).  A material the table lists twice is kept once when its
values are the same, and otherwise again as `_2` (`etb_storage:cauliflower_2`),
with a warning.  The entry's `title` is the page's citation line ("The
Engineering ToolBox (2003). Food and Foodstuff - pH Values"), read again on
each download.  The main `ETB` entry lists its tables in `tables:` (default
all nine) and skips any table that has its own entry.  ``-c` writes
`sources/{key}.yaml` with one enum per table (`ETB_PH` and so on): the key is
the local id, `title` the material name and `meaning` the CURIE
(`etb_ph:apples`).  It also writes the tables' schema there, in place of the
one-slot-per-enum menus other sources get:

- **A slot per TSV column**, named for its header (`id`, `material`, `ph_min`,
  `specific_heat_above_freezing_min_kJ_per_kg_K`, `storage_life`, ...), with a
  title, description, `range` (`float`, or `string` for a text column; `id` is
  the `uriorcurie` identifier) and `unit: {ucum_code: ...}`.  A column two
  tables share (`temperature_min_C`) is one slot.
- **A slot per variable** the tables measure (`ph`, `bulk_density`,
  `specific_heat`, `storage_temperature`, `water_content`, ...): each min and
  max column is `is_a` its variable, and a narrower variable `is_a` a broader
  one (`specific_heat_above_freezing` is_a `specific_heat`).  A variable
  carries its unit and, where known, its mappings (`ph` exact NCIT:C45997,
  `bulk_density` exact NCIT:C134260, `water_content` exact AGROVOC:c_4886,
  `specific_heat` exact OM:SpecificHeatCapacity).
- **A class per table**, named in `TABLES[key]["class"]` (`ETBpH`,
  `ETBBulkDensity`, `ETBStorageConditions`, ...), whose slots are the table's
  columns in TSV order.

With `slots:` set on the entry (or globally), `-b` copies these slots and
classes into `schema.yaml` as the source gives them, and drops the source's
slots it no longer has (such as the old `etb_ph` menu slots).  Auto-slots
leaves ETB yaml files alone.

```yaml
  ETB_PH:
    title: The Engineering ToolBox (2003). Food and Foodstuff - pH Values
    name: ETB_PH
    content_type: ETB
    file_format: zip
    reachable_from:
      source_ontology: https://www.engineeringtoolbox.com/food-ph-d_403.html
    see_also: https://www.engineeringtoolbox.com/
    slots: all
```

---

## Prefixes

Each table has its own lowercase prefix; CURIEs are keyed by the local material
id (the material name lower-cased with non-alphanumeric characters replaced by
`_`).  Each prefix expands to the table's page URL plus `#`.

| Prefix | Expansion |
|---|---|
| `etb_bd` | `https://www.engineeringtoolbox.com/foods-materials-bulk-density-d_1819.html#` |
| `etb_density` | `https://www.engineeringtoolbox.com/density-materials-d_1652.html#` |
| `etb_ph` | `https://www.engineeringtoolbox.com/food-ph-d_403.html#` |
| `etb_shc_isobaric_food` | `https://www.engineeringtoolbox.com/specific-heat-capacity-food-d_295.html#` |
| `etb_shc_isobaric_liquid` | `https://www.engineeringtoolbox.com/specific-heat-fluids-d_151.html#` |
| `etb_shc_isobaric_solid` | `https://www.engineeringtoolbox.com/specific-heat-solids-d_154.html#` |
| `etb_shc_isobaric_water` | `https://www.engineeringtoolbox.com/specific-heat-capacity-water-d_660.html#` |
| `etb_storage` | `https://www.engineeringtoolbox.com/fruits-vegetables-storage-conditions-d_710.html#` |
| `etb_water` | `https://www.engineeringtoolbox.com/water-content-d_131.html#` |

---


← [Back to README](../../README.md)

