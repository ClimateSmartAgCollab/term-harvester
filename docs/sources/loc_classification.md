# Library of Congress Classification (LOC_CLASSIFICATION)

The [Library of Congress Classification](https://www.loc.gov/catdir/cpso/lcco/) is
a hierarchical system of subject headings used to organise library collections across
all areas of knowledge.  As a broad, well-maintained subject taxonomy it is useful for
picklists that require general topic or discipline selection — for example, a metadata
field for the subject area of a dataset or publication.

The classification is structured in two levels: top-level lettered classes (e.g. `S` —
Agriculture, `Q` — Science, `R` — Medicine) with subclasses beneath them (e.g. `S1-972`
— Agriculture general, `SF1-1100` — Animal culture).  Hierarchy within each subclass
is determined by numeric range containment.  The single enum produced is
`LOCClassification`.

```bash
python term_harvester.py -a "https://www.loc.gov/catdir/cpso/lcco/"
python term_harvester.py -b
```

The source downloads the HTML index page plus approximately 20 class PDFs, extracts
their text immediately via `pypdf`, and stores all text files in
`sources/LOC_CLASSIFICATION.zip`.  The PDFs are not retained after extraction.
The source key is always `LOC_CLASSIFICATION`.

To refresh:

```bash
python term_harvester.py -f LOC_CLASSIFICATION
python term_harvester.py -c LOC_CLASSIFICATION
python term_harvester.py -b
```

---


← [Back to README](../../README.md)

