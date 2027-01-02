# EU food quality schemes (EU_FOOD_QUALITY_SCHEMES)

The European Union's quality schemes and labelling terms for food, wine and
spirit drinks, grouped by country as well as at EU level:

| Enum | Holds |
|---|---|
| `EU_Food_Quality_Scheme` | The EU schemes and terms: geographical indications (PDO, PGI, GI), traditional specialities guaranteed (TSG), optional quality terms (mountain product, product of island farming), the outermost regions and their logo, and organic labelling (the EU organic logo, organic terms in the sales description or only in the ingredient list, in-conversion products, EU Agriculture / non-EU Agriculture / EU/non-EU Agriculture) |
| `EU_National_Quality_Term` | A cluster per EU member state: its languages' names for the EU schemes (AOP, DOP, g.U., ΠΟΠ, ...) and, for France, Italy, Spain, Germany, Austria, Portugal and Greece, its own designations (AOC, Label Rouge, DOC, DOCG, IGT, DOCa, Vino de pago, Prädikatswein and its Prädikate, DAC, IPR, ΟΠΑΠ, ...) |
| `EU_PDO` | Names registered as protected designations of origin in eAmbrosia, the Union register, under their country, then product type |
| `EU_PGI` | Names registered as protected geographical indications (and spirit-drink and aromatised-wine GIs), the same way |
| `EU_TSG` | Names registered as traditional specialities guaranteed, the same way (see "TSGs" below: the API's lists leave them out) |

```bash
python term_harvester.py -a EU_FOOD_QUALITY_SCHEMES   # downloads the register from eAmbrosia's API
python term_harvester.py -a eambrosia_v2.json eambrosia_v1.json   # or saved copies
python term_harvester.py -b
```

## Getting started

The scheme list and the country clusters are written into
`source_eu_quality_schemes.py`, so they need no download.  The register
names come from eAmbrosia's public API, which needs no account or key.
`-a EU_FOOD_QUALITY_SCHEMES` and `-f EU_FOOD_QUALITY_SCHEMES` call it and
store the answers in `sources/EU_FOOD_QUALITY_SCHEMES.zip`.

### Where to find the files

If the API can't be reached from the machine that runs Term Harvester, open
these two addresses in a browser, save each page as a `.json` file, and run
`-a` with the saved files' paths:

- <https://webgate.ec.europa.eu/eambrosia-api/api/v1/geographical-indications?lang=en>
  (the older API: every name in one answer, 4,029 on 2027-01-02, with
  spirit drinks as `GI` and numeric product category ids)
- <https://webgate.ec.europa.eu/eambrosia-api/api/geographical-indications?size=2000&page=0>,
  then `page=1`, ... (the current API, at most 2,000 names a page; 3,940 on
  2027-01-02, spirit drinks as `PGI`)

Either is enough; with both, the current API's copy of a name wins.

The API's documentation page is <https://webgate.ec.europa.eu/eambrosia-api/>;
each register entry's own page is
`https://ec.europa.eu/agriculture/eambrosia/geographical-indications-register/details/<EUGI id>`.

Each `-a` with a saved file adds that file to the zip (a file of the same
name is replaced), and `-c` merges all of them by register identifier, the
most recently modified copy of a name winning and any field it lacks taken
from the other copies.  EUIPO GIview answers (`resultRecords` with
`basicData`) are read too.

### TSGs

On 2027-01-02 neither list endpoint returned any TSG (about 72 are
registered; the register's web page lists them under
`geographical-indications-register/tsg`).  The API's detail endpoint,
`/api/v2/geographical-indications/<EUGI id>`, takes one identifier, so the
entry's `tsg_ids:` can list TSG identifiers for `-f` to fetch one by one, and
a saved detail answer can be added with `-a`:

```yaml
    tsg_ids: [EUGI00000016983, EUGI00000014285]
```

## Sources and licence

- **eAmbrosia**, the Union register of geographical indications (European
  Commission, DG AGRI): the register names.  Reused under the Commission's
  reuse policy (Decision 2011/833/EU; CC BY 4.0), as the enum descriptions
  and the schema `license` say.
- **EU law**, summarised in Term Harvester's own words in
  `SCHEMES` and `NATIONAL_TERMS` (the values' `see_also` give the EUR-Lex
  address of each act):
  Regulation (EU) 2024/1143 (geographical indications, TSGs and optional
  quality terms, taking over from Regulation (EU) No 1151/2012);
  Regulation (EU) No 1308/2013 (wine, and its Articles 112-113 on
  traditional terms); Regulation (EU) 2019/787 (spirit drinks);
  Regulation (EU) No 251/2014 (aromatised wine products); Delegated
  Regulation (EU) No 665/2014 (mountain product); Regulation (EU) No 228/2013
  (outermost regions); Regulation (EU) 2018/848 (organic production and
  labelling).

**To review:** the descriptions of the schemes and national terms, the
language names and abbreviations in `LANG_SCHEME_NAMES` (from the language
versions of the Union symbols), and the national terms chosen in
`NATIONAL_TERMS` were written from knowledge of these texts, not read from
EUR-Lex (blocked where this module was written).

## EU_Food_Quality_Scheme

Keys are `eu_quality_scheme:<id>` (`eu_quality_scheme:PDO`,
`eu_quality_scheme:mountain_product`), a stub prefix under this repository
(`https://github.com/ClimateSmartAgCollab/term-harvester/EU_FOOD_QUALITY_SCHEMES/`)
since the schemes have no page each; the entry's `prefixes:` overrides it.
The tree:

```
EU geographical indication
    Protected designation of origin (PDO)
    Protected geographical indication (PGI)
    Geographical indication (spirit drinks and aromatised wines) (GI)
EU traditional speciality
    Traditional speciality guaranteed (TSG)
EU optional quality term
    Mountain product
    Product of island farming
EU outermost regions
    Outermost regions logo
    Guadeloupe, French Guiana, Martinique, Mayotte, Réunion, Saint-Martin,
    Azores, Madeira, Canary Islands
EU organic production labelling
    EU organic production logo
    Organic terms in the sales description
    Organic terms only in the list of ingredients
    In-conversion product
    Indication of the place of farming
        EU Agriculture, non-EU Agriculture, EU/non-EU Agriculture
```

Open Food Facts label tags are exact mappings where they match
(`off_labels:pdo`, `off_labels:pgi`, `off_labels:tsg`,
`off_labels:eu-organic`, `off_labels:eu-agriculture`, ...), as are the
Wikidata items for PDO, PGI and TSG.  Open Food Facts' generic
`off_labels:organic` and Wikidata's item for the EU organic logo are close
mappings.

When the config lists `locales:` (the entry's own, else the ones `-c` is
given, else the config file's), each language's names for PDO, PGI and TSG,
with their abbreviations as aliases, and "mountain product" where the module
has it, are written as `extensions.locales.<lang>`.

## EU_National_Quality_Term

A cluster per member state, keyed by its English name (`France`, annotation
`country: FR`), holding:

- `eu_national_term:<CC>_<lang>_<scheme>`: the country's official language
  names for PDO, PGI and TSG (`eu_national_term:FR_fr_PDO`, "appellation
  d'origine protégée", alias `AOP`), and for mountain product where the
  module has it, with an **exact** mapping to the EU scheme.  Belgium,
  Finland and Luxembourg have a name per official language.
- `eu_national_term:<CC>_<term>`: the country's own designations, with a
  **broad** mapping to the EU scheme they belong to:
  - wine traditional terms for PDO or PGI wines (AOC, vin de pays, DOC,
    DOCG, IGT, DO, DOCa, Vino de pago, Vino de la tierra, Qualitätswein,
    Prädikatswein, Landwein, DAC, IPR, Vinho regional, ΟΠΑΠ, ΟΠΕ, Τοπικός
    Οίνος);
  - complementary traditional terms (Grand cru, Premier cru, Classico,
    Riserva, Superiore, Crianza, Reserva, Gran reserva, and the Prädikate
    Kabinett to Eiswein `is_a` Prädikatswein);
  - national labels with no EU scheme (Label Rouge, Italy's PAT list) and
    France's AB organic logo (close mapping to the EU organic logo).
  VDQS, ended in 2011, is `status: obsolete`.

Annotations: `country`, `language`, `national_term_kind`
(`eu_scheme_name`, `wine_traditional_term`, `complementary_traditional_term`,
`national_label`, `national_list`, `national_organic_logo`).

## EU_PDO, EU_PGI, EU_TSG

| Field | Holds |
|---|---|
| key | `eambrosia:<giIdentifier>` (`eambrosia:EUGI00000001005`); the prefix is the register's page for one name |
| `title` | the protected name(s), joined by " / " as the register shows them |
| `aliases` | each protected name when there are several, and transcriptions into the Latin alphabet |
| `is_a` | `<Country> - <product type>` (`France - Wine`), under `<Country>` |
| `status` | `obsolete` when cancelled or removed |
| `broad_mappings` | the EU scheme (`eu_quality_scheme:PDO`, `:PGI`, `:GI`, `:TSG`) |
| `see_also` | the EUR-Lex address of the registering act, when the register gives one |
| `annotations` | `eambrosia_file_number`, `eu_gi_type`, `eu_product_type`, `countries` (ISO 3166-1 alpha-2; eAmbrosia's `UK(NI)` as `GB-NIR`), `third_country` (true only), `registration_date`, `cn_codes`, `eu_product_category` (when the register names it), `eambrosia_product_category_ids` (the older API's numbers), `eambrosia_status` (when not REGISTERED) |

Countries come in alphabetical order, then "Several countries" (names shared
by two or more countries, such as Ouzo) and "Country not given"; product
types in the order Food, Wine, Spirit drink, Aromatised wine.  Third-country
names protected in the EU (China, Türkiye, India, ...) have their own country
clusters.  Spirit-drink GIs, which eAmbrosia now lists as PGIs, are in
`EU_PGI`; when the older API still says `GI` but the file number starts
`PGI-`, the file number wins.

No value has a `meaning`: none of these is an OBO Foundry term.

## Entry options

```yaml
  EU_FOOD_QUALITY_SCHEMES:
    content_type: EU_FOOD_QUALITY_SCHEMES
    enums: [EU_Food_Quality_Scheme, EU_National_Quality_Term, EU_PDO, EU_PGI, EU_TSG]
    product_types: [Food]     # keep only these register product types (default all)
    group_by: country         # or product: product type > food category (register
                              # product category, else CN chapter) / wine country
    groups: true              # false writes the register enums flat
    pending: false            # true keeps applications not yet registered (APPLIED, PUBLISHED)
    locales: [en, fr, it]
    prefixes:
      eu_quality_scheme: https://example.org/eu_quality_scheme/
```

Rejected applications are always left out.

## Not included

- Third-country names protected only through trade agreements (eAmbrosia's
  `/api/v1/g3c`), which are not in the Union register.
- The register of wine traditional terms as a whole; the national terms here
  are the main ones of seven wine countries.
- National and private schemes other than those above (Fairtrade, regional
  labels, ...).
