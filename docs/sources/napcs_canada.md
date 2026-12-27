# NAPCS Canada

See https://www.statcan.gc.ca/en/subjects/standard/napcs/2022/index and
https://www.statcan.gc.ca/en/media/5274 for the CSV download.

```bash
# Content auto-detected from CSV headers; year extracted from URL to form the source key
python term_harvester.py -a "https://www.statcan.gc.ca/en/media/5274"
python term_harvester.py -c NAPCSCanada2022
```


← [Back to README](../../README.md)

