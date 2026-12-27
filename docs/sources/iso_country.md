# ISO 3166-2 country subdivisions (ISO_COUNTRY)

Provinces, states, territories, and other first-level subdivisions for any
country listed in ISO 3166-2.  Use the source-key shorthand as the `-a`
identifier — no URL lookup needed:

```bash
# Canada — provinces and territories (English + French)
python term_harvester.py -a ISO_COUNTRY_ADM1_CA
python term_harvester.py -c ISO_COUNTRY_ADM1_CA
python term_harvester.py -b

# United States
python term_harvester.py -a ISO_COUNTRY_ADM1_US

# All countries in one enum-per-country source
python term_harvester.py -a ISO_COUNTRY
```

The full ISO OBP URL is also accepted:

```bash
python term_harvester.py -a "https://www.iso.org/obp/ui/#iso:code:3166:CA"
```

Because the ISO OBP page is a JavaScript application, data is sourced from the
[Wikidata Query Service](https://query.wikidata.org/) via SPARQL.  The alpha-2
code drives three queries at `-a`/`-f` time:

1. **P297** (ISO 3166-1 alpha-2) — resolves the country's English name and
   Wikidata QID, used as the enum key (e.g. `Canada`) and `enum_uri`.
2. **P300** (ISO 3166-2 code) filtered by the alpha-2 prefix — fetches all
   subdivisions with `rdfs:label` for every project locale listed in
   `config.yaml`.
3. **P31** (instance of) — fetches the Wikidata type of each subdivision
   (e.g. "province of Canada", "territory of Canada") to enable grouping.

The enum description combines Wikidata's `schema:description` with a
type-count sentence, e.g. *"country in North America. Includes 10 provinces
of Canada and 3 territories of Canada."*

When two or more distinct subdivision types are found a synthetic group-header
permissible value is inserted for each type (most-common type first), and each
subdivision PV receives an `is_a:` pointing to its header.  Countries with only
one subdivision type (Japan — 47 prefectures; Germany — 16 federal states) produce
a flat list with only the type-count sentence added to the description.

Each subdivision permissible value carries `meaning: wd:Q…` — the Wikidata QID
(e.g. `wd:Q1951` for Alberta), a stable semantic anchor.  The `wd:` prefix is
written to the source YAML and to the config entry's `prefixes:` block so that
`-b` can sync it into `schema.yaml`.  Results are cached in
`sources/{key}.zip`; the canonical ISO OBP URL is retained in
`source_ontology` for reference.

**Config entry produced:**

```yaml
ISO_COUNTRY_ADM1_CA:
  title: Canada (ISO 3166-2)
  name: ISO_COUNTRY_ADM1_CA
  content_type: ISO_COUNTRY
  file_format: zip
  reachable_from:
    source_ontology: https://www.iso.org/obp/ui/#iso:code:3166:CA
  download_date: '2026-11-19'
  prefixes:
    iso: https://www.iso.org/iso-3166-country-codes.html
    wd: http://www.wikidata.org/entity/
```

**Enum in `sources/ISO_COUNTRY_ADM1_CA.yaml`:**

```yaml
prefixes:
  iso: https://www.iso.org/iso-3166-country-codes.html
  wd: http://www.wikidata.org/entity/
enums:
  ISO_Canada_ADM1:
    name: ISO_Canada_ADM1
    title: Canada (ISO 3166-2)
    description: country in North America. Includes 10 provinces of Canada and 3 territories of Canada.
    permissible_values:
      Province of Canada:          # group header
        title: Provinces of Canada
        meaning: wd:Q11828004
      Territory of Canada:         # group header
        title: Territories of Canada
        meaning: wd:Q9357527
      AB:
        title: Alberta
        meaning: wd:Q1951
        is_a: Province of Canada
      BC:
        title: British Columbia
        meaning: wd:Q1973
        is_a: Province of Canada
      # … 8 more provinces …
      NT:
        title: Northwest Territories
        meaning: wd:Q2007
        is_a: Territory of Canada
      NU:
        title: Nunavut
        meaning: wd:Q2023
        is_a: Territory of Canada
      YT:
        title: Yukon
        meaning: wd:Q2009
        is_a: Territory of Canada
extensions:
  locales:
    value:
      fr:
        enums:
          ISO_Canada_ADM1:
            permissible_values:
              AB: {title: Alberta}
              BC: {title: Colombie-Britannique}
              # … remaining French labels …
```

To refresh the data when Wikidata updates:

```bash
python term_harvester.py -f ISO_COUNTRY_ADM1_CA   # re-queries Wikidata SPARQL, updates sources/ISO_COUNTRY_ADM1_CA.zip
python term_harvester.py -c ISO_COUNTRY_ADM1_CA   # regenerates sources/ISO_COUNTRY_ADM1_CA.yaml
python term_harvester.py -b                        # rebuilds schema.yaml
```

---


← [Back to README](../../README.md)

