# Archival print scan replay: default and expanded word locations

The older version's OCR did not reliably return numbers from the scanned historical tables. Did later work improve that? We reran the exact original nine images and 49 visually annotated position targets, using both the exact historical 0.6.3 package and current 0.34.0.

**The default result did not improve.** The existing opt-in for more word locations exposes two previously missing exact numbers, but most of the newly located numeric strings are wrong or split. This is more evidence, not better recognition.

## Results

| Frozen targets | 0.6.3 default | 0.34.0 default | 0.34.0, 2000 word locations |
| --- | ---: | ---: | ---: |
| Exact position + text (49) | 13 | 13 | 15 |
| Wrong/fragmented | 12 | 12 | 28 |
| No returned location | 24 | 24 | 6 |
| Exact numeric word + position (24) | 0 | 0 | 2 |
| Wrong/fragmented numeric | 3 | 3 | 18 |
| Numeric with no returned location | 21 | 21 | 4 |

All 49 default classifications and every non-timing field of the nine actual scorer records agree exactly between the rerun versions. Neither default has a default accuracy win here. The one correct/four unresolved order pairs are unchanged, and both blank controls return zero words and zero tables. The statistical tables are not reconstructed by either version.

The 2000 limit returns every recognized word center on these images (largest recognized word count 1,232). Seventeen of 21 previously missing numeric locations now expose two exact strings and 15 wrong/fragmented strings. The two correct new positions are 112,887 and 9,507,786 on the full cotton table. The crop still splits some numbers (for example 112,887 into two words); the full table still reads 397,628 as 307 plus 628, and the county table reads $621,306 as $621,308. More located wrong strings do not establish worse recognition; the word count, OCR pass, confidence, numeric-disagreement diagnostics, tables and reading-order results are unchanged between the current default and expanded runs.

A public API, actual CLI and initialized MCP check of the full cotton table agreed exactly for each limit. Both recognize 738 words, with identical text and line boxes. At the default limit the first 80 centers are returned and truncation is explicit; at 2000 all 738 are returned, preserving the first 80 exactly. [Public transport receipt](public-api-cap-control.json).

## Historical comparison limits

All three pinned PDF hashes and all nine rendered PNG hashes reproduced exactly. Historical 0.6.3 commit `6ac5788a515f6436e6cb01462a592d2f3774e448` (tree `99fe75d6298716d5626955b7265949d2eb791be3`) was built as a wheel and separately installed. Current 0.34.0 is the reviewed wheel at [6090bdc](https://github.com/sathvikc/blindsight/tree/6090bdcb409900984278cce529e7d1bab53b1cb6). Both used the same available Python 3.12.16, NumPy 2.5.5, Pillow 13.0.0, OpenCV 4.14.0.94 (one thread as in the frozen scorer), Tesseract 5.5.0, pytesseract 0.3.13 and Poppler 26.05.0. We did not independently recreate the original machine or timing conditions.

The original archived 0.6.3 result for the general form used the original OCR pass (772 words, 73.8% mean confidence). In this rerun it chose the binarized pass (931 words, 63.7% confidence), adding disagreement diagnostics. All six target states there and the overall counts are still identical. No byte-identical historical archive or speed claim.

This is one historical scan family with correlated crops, not unseen images or a general OCR benchmark. The unchanged original annotation error remains in the score. The current code did not change, and no new feature is justified by this comparison alone.

## Reproduce

Prepare the [original frozen corpus](../README.md) with its unchanged `probe.py` and `manifest.json`. Install the two exact wheels separately with the pinned dependencies. Run the unchanged scorer for each:

```sh
PYTHONPATH=/path/to/old-target python benchmark/real_documents/probe.py run /tmp/fixtures /tmp/historical-rerun.json
PYTHONPATH=/path/to/current-target python benchmark/real_documents/probe.py run /tmp/fixtures /tmp/current-default.json
PYTHONPATH=/path/to/current-target python benchmark/real_documents/longitudinal/replay_expanded.py /tmp/fixtures /tmp
```

The last script sets only the existing context word-location limit before running the unmodified frozen scorer, then checks the public API/CLI/MCP option separately. [Historical rerun](historical-rerun.json), [current default](current-default.json), [current expanded](current-expanded.json), [expanded counts and hashes](current-expanded-metadata.json). A second run of the included script reproduced all expanded non-timing scorer fields and both metadata/transport receipts exactly. Original archive and grading script remain untouched; no source images are redistributed.
