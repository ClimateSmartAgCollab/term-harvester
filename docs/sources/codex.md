# Codex Alimentarius (GSFA food additives) (CODEX)

The [Codex General Standard for Food Additives](https://www.fao.org/gsfaonline/)
(CXS 192-1995) is the FAO/WHO international standard governing permitted food
additives.  The source PDF is parsed into three enums per revision year:

| Enum key | Contents |
|---|---|
| `CODEX_{year}_FoodCategories` | Hierarchical food category tree (dotted-decimal codes, e.g. `01.0`, `01.1.1`) |
| `CODEX_{year}_Additives` | Permitted additives from TABLE ONE (INS codes as keys, sorted numerically by INS code) |
| `CODEX_{year}_FOOTNOTES` | Footnote definitions referenced by the permission tables |

```bash
# Add the current revision (URL always points to the latest PDF)
python term_harvester.py -a "https://www.fao.org/gsfaonline/docs/CXS_192e.pdf"

# Or add a specific dated edition:
python term_harvester.py -a "https://www.fao.org/input/download/standards/4/CXS_192_2015e.pdf"

# Rebuild schema.yaml
python term_harvester.py -b
```

The source key is `CODEX_{year}` (e.g. `CODEX_2025`), where the year is extracted
from the "CODEX STAN" or "CXS" revision line in the PDF.  The PDF is extracted
with `pdfplumber` (visual reading order, correct for multi-column tables) and
cached in `sources/{key}.zip` for fast reprocessing.  Requires the `pdfplumber`
package (`pip install pdfplumber`).

To refresh after a new Codex revision is published:

```bash
python term_harvester.py -f CODEX_2025   # re-downloads PDF, re-extracts text
python term_harvester.py -c CODEX_2025   # regenerates sources/CODEX_2025.yaml
python term_harvester.py -b              # rebuilds schema.yaml
```

---


← [Back to README](../../README.md)

