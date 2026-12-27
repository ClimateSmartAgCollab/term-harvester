# Statistics Canada Census Dictionary tables (STATCAN_TABLE)

Census Dictionary reference tables from Statistics Canada's 2021 Census (and
other years), e.g. province/territory abbreviation tables.

```bash
# Table 1.8 — Abbreviations and codes for provinces and territories
python term_harvester.py -a "https://www12.statcan.gc.ca/census-recensement/2021/ref/dict/tab/index-eng.cfm?ID=T1_8"
python term_harvester.py -c STATCAN_TABLE_T1_8
python term_harvester.py -b
```

The source key is `STATCAN_TABLE_{ID}` (e.g. `STATCAN_TABLE_T1_8`).  The
enum key and title are derived from the first column header of the table (the
row-stub label, e.g. `ProvinceTerritory` / `Province/Territory`).  The alpha
code column (header containing "alpha") is used as the permissible value key;
if absent, the row-stub text is slugified.  Both English and French pages are
fetched automatically; French names appear in the locale extension.

---


← [Back to README](../../README.md)

