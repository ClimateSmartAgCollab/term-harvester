# EPPO Codes and pest lists (EPPO)

EPPO, the European and Mediterranean Plant Protection Organization, gives
every plant, pest and pathogen it deals with a short code, the EPPO Code:
`SOLTU` *Solanum tuberosum*, `BEMITA` *Bemisia tabaci*, `XYLEFA` *Xylella
fastidiosa*, and codes for groups of them (`1SOLF` Solanaceae, `2VEGP`).
The [EPPO Global Database](https://gd.eppo.int) shows each code's names in
many languages, its taxonomy, the hosts of a pest and the regulated pest
lists it is on.  This source turns the codes into LinkML enums keyed by the
code, and the pest lists into enums of their own.

## Getting started

1. **Account:** get a free account at https://data.eppo.int/ and accept
   EPPO's Open Data Licence there.  Both the code download and the API key
   come from that account.
2. **Code download:** save the SQLite file and the Bayer flat files from
   your data.eppo.int dashboard, then add each with `-a <file>`.  The
   SQLite file may not have the taxonomy links, but the Bayer LINK files
   do.  [Where to find the files](#where-to-find-the-files) says what
   they are called.
3. **API key:** put it in `EPPO_API_KEY`, then `-f EPPO` fetches the pest
   lists (EPPO A1/A2 by default) and their hosts.

```bash
python term_harvester.py -a EPPO                   # the entry (lists: rppo:9A)
python term_harvester.py -a ~/Downloads/bayer.zip  # the Bayer flat files
python term_harvester.py -a ~/Downloads/sqlite.zip # the SQLite file, if offered
export EPPO_API_KEY=...                            # your key from data.eppo.int
python term_harvester.py -f EPPO                   # pest lists, hosts, missing codes
python term_harvester.py -b
```

## What you need from EPPO

Both parts need a free account at [EPPO Data Services](https://data.eppo.int).
Creating it, and accepting EPPO's Open Data Licence there, is yours to do;
Term Harvester downloads nothing that needs the login.

### Where to find the files

After you sign in at https://data.eppo.int and accept the Open Data
Licence, your dashboard has a **Download EPPO codes** section.  It lists
the files by format, not by name
([EPPO Codes files](https://data.eppo.int/documentation/eppocodesfiles)):

- **Bayer flat file (TXT)**: the one to get.  A set of text files named
  `PFLNAME.TXT`, `PFLGROUP.TXT` and `PFLLINK.TXT` for plants, plus the
  `GAI…` files for animals and the `GAF…` files for microorganisms
  (probably as one zip).  The LINK files hold the taxonomy.
- **SQLite database**: EPPO's 2025 slides still mark it "in preparation"
  ([EPPO data on pests](https://pestrisk.org/wp-content/uploads/2025/02/EPPO-data-on-pests-what-we-collect-what-you-can-do-with-it-Muriel-Suffert.pdf)),
  so it may not be offered.  If it is, get it too: it has names in every
  language and which codes are deactivated.
- **XML Access**: names only, no taxonomy; an option if the Bayer file is
  not there.
- **XML Full, XML Datapacket, SQL and LogShipping**: not read by this
  source yet.

Your API key should be in the same dashboard.

### What each part gives

1. **The EPPO Codes download.**  In the data.eppo.int dashboard, download
   the EPPO Codes in one or more of these formats and add the saved file
   with `-a <file>` (a zip, a single file or a folder):
   - **SQLite** (`sqlite.zip`, holding `eppocodes.sqlite`): codes, names in
     every language, code and name status, authorities.  Tables read:
     `t_codes` (codeid, eppocode, dtcode, status) and `t_names` (codeid,
     fullname, codelang, isocountry, preferred, idauth, status).  An
     authorities table (a table with `idauth` and a text column) and a
     links table (a table with `codeid` and a column named like
     `parent`/`grp`/`group`) are used when the file has them.
   - **Bayer flat files** (`PFLNAME.TXT`, `PFLGROUP.TXT`, `PFLLINK.TXT` and
     the `GAI` and `GAF` sets; UTF-16, comma separated, quoted): names and,
     in the LINK files, each code's groups, which give the taxonomy.
   - **XML Access** (`<dataroot><name>…`): names with their status.
   Names come from the first of SQLite, XML Access and Bayer files that the
   zip holds; taxonomic links from every file that has them.  If the
   SQLite file has no links table, add the Bayer files too, or the enums
   are flat.  "XML Full", "XML Datapacket", the SQL file and the
   LogShipping method are not read yet.
2. **The EPPO Global Database API** (v2, `https://api.eppo.int/gd/v2`).
   Copy the API key from your data.eppo.int account into the environment
   variable `EPPO_API_KEY` (or the variable the entry's `api_key_env:`
   names; never into `config.yaml`).  `-f EPPO` then fetches, for the
   entry's `lists:`, each list's pests (`/rppo/<code>/categorization`,
   `/country/<ISO>/categorization`), the hosts of each listed pest
   (`/taxons/taxon/<code>/hosts`, with `hosts: true`, the default), and
   the taxonomy, names and overview of listed pests and `codes:` that the
   download lacks.  The answers are stored under `api/` in
   `sources/EPPO.zip`, so `-c` runs offline.  Without a download the
   source still works from the API alone, for the listed pests and
   `codes:` and the groups above them.

## Licence

The EPPO Codes are used under the
[EPPO Codes Open Data Licence](https://data.eppo.int/media/Open_Licence.pdf):
free, also commercially, to copy, publish and build on, with attribution:
"Contains EPPO Codes (www.eppo.int)" and the date they were last
downloaded.  Every EPPO enum's description carries that line with the
download date, and the schema's `license` is the licence's address.

The licence covers the codes.  The pest lists and hosts come from the
Global Database, whose pages say "All Rights Reserved" and ask to be cited
as "EPPO (year) EPPO Global Database (available online).
https://gd.eppo.int".  Enums built with API data say so in their
description; check EPPO's terms before passing that data on.

## Config

```yaml
sources:
  EPPO:
    content_type: EPPO
    file_format: zip
    files:                 # saved downloads; -f stores them again
      - /home/me/Downloads/sqlite.zip
    lists:                 # pest lists from the API
      - rppo:9A            # EPPO A1 and A2 Lists
      - rppo:9L            # EU
      - country:CA         # Canada
    hosts: true            # hosts of listed pests (annotations)
    codes: [SOLTU, ZEAMX]  # extra codes to fetch when the download lacks them
    enums:                 # which enums to write (default: all with values)
      - EPPO_Plant
      - EPPO_List_RPPO_9A
    include:
      concepts: [eppo:1SOLF]   # branches to keep, applied at -c
    minus:
      concepts: [eppo:1POAF]
    ncbitaxon: /data/ncbitaxon.obo.gz   # -f builds the NCBITaxon mapping
    api_key_env: EPPO_API_KEY
```

`include.concepts` and `minus.concepts` are value keys; each keeps or drops
the value and everything under it by `is_a`, in every enum (applied at
`-c`, like ASFIS).  With the whole EPPO list (~99,000 codes) that is the
way to keep menus small.

## Enums

### `EPPO_Plant`, `EPPO_Animal`, `EPPO_Microorganism`, `EPPO_Non_Taxonomic`

Split by EPPO datatype: plants PFL and plant taxonomic groups SPT; animals
GAI and SIT; microorganisms and viruses GAF and SFT; codes starting with 2
(non-taxonomic groups such as `2PLAN`), commodities and any other datatype
in `EPPO_Non_Taxonomic`.

| Field | Holds |
|---|---|
| key | `eppo:<EPPO Code>` (`eppo:SOLTU`); the prefix is the code's own page, `https://gd.eppo.int/taxon/` |
| `title` | the preferred name (the preferred Latin name when there is one) |
| `aliases` | the other active Latin names (synonyms) and English common names |
| `is_a` | the deepest taxonomic group among the code's links (codes starting with 1) |
| `meaning` | the NCBITaxon term whose scientific name or synonym equals the title, at a fitting rank (plants within Viridiplantae, animals within Metazoa) |
| `broad_mappings` | the nearest EPPO parent's NCBITaxon term, when the code has none |
| `status` | `obsolete` for a deactivated code, with `replaced_by` when EPPO names the new code |
| `annotations` | `eppo_datatype` (plant, plant taxonomic group ...), `eppo_rank` (from the code: 1…K kingdom, P phylum, Q subphylum, C class, L subclass, O order, R suborder, F family, S subfamily, G genus; species for other organism codes), `authority` (only without an NCBITaxon meaning), `eppo_groups` (the non-taxonomic groups the code is in) |
| locales | names in other languages, as `aliases` in `extensions.locales.<lang>` for the config's `locales:` |

Values are in tree order.  Deactivated names are left out.

### `EPPO_List_<list>`

One enum per `lists:` entry: `rppo:9A` gives `EPPO_List_RPPO_9A`,
`country:CA` gives `EPPO_List_CA`.  The list's sections (`A1 list`,
`A2 list`, `Quarantine pest`, as the API names them) are values keyed by
their name, with the pests under them by `is_a` (a pest in two sections of
one list gets the second as a mixin).  Pests only ever deleted from the
list are under `Formerly listed`.  Pest annotations: `year_added`,
`year_deleted`, `year_transient`, `eppo_datatype`, and host codes by host
class (`eppo_major_host`, `eppo_host`, `eppo_wild_weed` ..., from the
host class labels).

## NCBITaxon mapping

`-f` with `ncbitaxon:` (the path or address of NCBITaxon's OBO file, e.g.
`https://github.com/obophenotype/ncbitaxon/releases/latest/download/ncbitaxon.obo.gz`)
writes `sources/EPPO_ncbitaxon.sssom.tsv`: `skos:exactMatch` when the
preferred name equals one NCBITaxon name or synonym at a fitting rank
(NCBI's disambiguated names such as "Drosophila <flies,genus>" count by
their plain name), `skos:broadMatch` to the nearest EPPO parent with an
exact match otherwise.  `-c` reads it (or the file `ncbitaxon_mapping:`
names) for `meaning` and `broad_mappings`.  On the 62 codes of the pestr
package's EPPO extract, 54 got an exact match.

## Not covered yet

- The XML Full, XML Datapacket, SQL and LogShipping formats.
- Replaced codes from the download (only the API's `replacedby`).
- Pest distribution, vectors, biological control agents, PRA documents.
- Names of the list enums' pests in other languages.
