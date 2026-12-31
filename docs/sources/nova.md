# NOVA food classification (NOVA)

NOVA sorts foods into four groups by the extent and purpose of the
industrial processing they have been through.  It was developed by Carlos
Monteiro and colleagues at the University of São Paulo (NUPENS) and is
widely used in nutrition research and dietary guidelines:

| Group | Name |
|---|---|
| 1 | Unprocessed or minimally processed foods |
| 2 | Processed culinary ingredients |
| 3 | Processed foods |
| 4 | Ultra-processed foods |

```bash
python term_harvester.py -a NOVA            # the groups, with Open Food Facts' names in other languages
python term_harvester.py -a nova_groups.txt # or a saved copy of Open Food Facts' file
python term_harvester.py -b
```

## Sources and licence

NOVA's authors publish no machine-readable list, so the four groups, their
descriptions, examples and processes are written into `source_nova.py`
(`GROUPS`), in Term Harvester's own words, from the authors' papers:

- Monteiro CA, Cannon G, Levy RB, et al. (2019) Ultra-processed foods: what
  they are and how to identify them.  *Public Health Nutrition* 22(5),
  936–941.  https://doi.org/10.1017/S1368980018003762
- Monteiro CA, Cannon G, Moubarac J-C, et al. (2018) The UN Decade of
  Nutrition, the NOVA food classification and the trouble with
  ultra-processing.  *Public Health Nutrition* 21(1), 5–17.
  https://doi.org/10.1017/S1368980017000234

Both DOIs are the source's and the enum's `see_also`.  The group names follow
the 2019 paper; group 4's earlier name, "Ultra-processed food and drink
products", is an alias.

Names in other languages come from Open Food Facts' NOVA taxonomy,
[`taxonomies/nova_groups.txt`](https://github.com/openfoodfacts/openfoodfacts-server/blob/main/taxonomies/nova_groups.txt)
in the `openfoodfacts-server` repository (33 languages).  The repository is
under AGPL-3.0, and Open Food Facts' data under the Open Database License;
the taxonomy files carry no licence of their own.  `-a NOVA` and `-f NOVA`
store that file as `sources/NOVA.zip`; `-c` reads it when it is there and
builds an English-only enum when it is not.  The file's "Not applicable" and
"Unknown" entries are Open Food Facts' own product states, not NOVA groups,
and are left out.

## Values

One enum, `NOVA`, with the four groups in order and no hierarchy:

| Field | Holds |
|---|---|
| key | `nova:<group number>` (`nova:1` … `nova:4`) |
| `title` | the group's name |
| `description` | what the group holds, the processes it allows, and their purpose |
| `examples` | foods the authors name for the group |
| `aliases` | other English names (the earlier papers', Open Food Facts') |
| `exact_mappings` | Open Food Facts' `nova_groups` tag, `off_nova_groups:4-ultra-processed-food-and-drink-products` |
| `annotations` | `nova_group`: the group number, an integer, as Open Food Facts' `nova_group` product field holds it |

No value has a `meaning`: the groups are not terms of an OBO Foundry
ontology (FoodOn has no NOVA classes).

### Prefixes

- `nova:` is a **stub**.  NOVA has no web page per group, so the prefix is
  `https://github.com/ClimateSmartAgCollab/term-harvester/NOVA/`, under this
  repository like the INFOODS and USDA stubs, until one is chosen.  The entry's
  `prefixes: nova:` overrides it.
- `off_nova_groups: https://world.openfoodfacts.org/nova-group/` —
  Open Food Facts' page listing the products of a NOVA group.  Local parts
  leave out the `en:` locale prefix of Open Food Facts' own tag ids, as
  English is the default (`4-ultra-processed-food-and-drink-products`).

```yaml
      'nova:4':
        title: Ultra-processed foods
        description: 'Formulations of ingredients, mostly of exclusive industrial use, ...'
        aliases:
          - Ultra-processed food and drink products
        examples:
          - value: carbonated soft drinks and energy drinks
          - ...
        exact_mappings:
          - off_nova_groups:4-ultra-processed-food-and-drink-products
        annotations:
          nova_group: 4
```

-c checks each group's Open Food Facts tag (its English name, lower-cased,
other characters as `-`, no `en:`) against the stored file and warns when it differs.

### Other languages

For each language in the entry's `locales:` (else the config file's
top-level `locales:`) that Open Food Facts names the groups in, `-c` writes
`extensions.locales.<lang>` with each group's name there as `title` (the
"N - " number in front dropped) and any other names as `aliases`.

## Config entry

```yaml
  NOVA:
    title: NOVA food classification
    name: NOVA
    version: '2019'
    content_type: NOVA
    file_format: zip
    reachable_from:
      source_ontology: https://raw.githubusercontent.com/openfoodfacts/openfoodfacts-server/main/taxonomies/nova_groups.txt
    see_also:
      - https://doi.org/10.1017/S1368980018003762
      - https://doi.org/10.1017/S1368980017000234
```

## Not included

Open Food Facts also assigns NOVA groups to products from "markers" (the
ingredients, additives and categories that place a product in group 2, 3
or 4).  Those markers are part of Open Food Facts' product scoring rather
than NOVA's definitions and are not read here.
