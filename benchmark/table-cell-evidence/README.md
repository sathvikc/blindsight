# Ruled cells: measured borders and actual OCR boxes

**Decision: do not add this API yet.** Cell geometry is promising, but real
recognized text failed the frozen three-source-family gate. Runtime remains
0.16.1; there is no new option, dependency, or claim of improved OCR.

A table's global line positions can imply cells that do not exist locally.
The experiment checks all four actual ruling sides and excludes OCR words
whose full boxes are not safely inside a supported cell. It uses the same
single native Tesseract call as the existing tables module.

| Selected real case | Genuine cells: old / candidate / truth | Exact nonblank strings: old / candidate / truth |
|---|---:|---:|
| Expense spreadsheet | 13 / 11 / 13 | 1 / 1 / 13 |
| VisualEditor merged screenshot | 6 / 6 / 6 | 3 / 4 / 6 |
| VisualEditor split screenshot | 8 / 8 / 8 | 4 / 6 / 7 |
| Accounting screenshot | 0 / 0 / 6 | 0 / 0 / 6 |
| IRS blank form 8949 crop | 8 / 8 / 8 | 0 / 0 / 4 |
| IRS blank form 4562 crop | 12 / 12 / 12 | 10 / 9 / 12 |
| Dense EU tender table | 8 / 8 / 8 | 0 / 0 / 8 |
| Total | 55 / 53 / 61 | 18 / 20 / 56 |

Two of the required three real families passed the combined geometry and
actual exact-text criterion (VisualEditor and IRS). The two related
screenshots count once, as do the two federal forms. All four annotated
real pseudo-cells were implied by the old grid and refused by the
candidate. All three negative images produce no accepted cells on either
method. The actual 360-cell tender grid passes geometry in the selected
eight cells but zero of eight text strings match exactly; 137 native words
fall across or too close to detected boundaries. Do not mistake a plausible
grid or a successful controlled test for usable document extraction.

Synthetic controls: 60/60 genuine cells, 58/58 exact nonblank strings
on both methods. All four knowingly missing/broken pseudo-cells are
refused, versus four implied by baseline. The crossing-word control leaves
one native token unassigned. Synthetic negative emits zero cells. These
are controlled geometry/OCR tests, not independent real document evidence.

The selected boxes are sparse annotations, not an exhaustive precision
assessment of all emitted rectangles. A supported closed rectangle is not
a semantic cell or proof of correct text. Removing an intrusive token can
increase exact strings without making recognition itself more accurate.

## Reproduce

Use the Python dependencies of BlindSight 0.16.1, Tesseract and DejaVu Sans.
The [protocol](PROTOCOL.md) and [freeze manifest](freeze.json) were committed
before the candidate was evaluated. Exact image hashes, crops, manual
source-coordinate truth, licenses and source URLs are recorded in the
manifest; no fixture images are redistributed here. Download the named
Wikimedia originals, the official IRS PDFs (first page rendered at 170 DPI
using `pdftoppm -png -r 170 -f 1 -l 1 -singlefile`), and DocLayNet test
rows 2550 and 2575 from the recorded revision, using the local filenames
defined in `freeze.py`. The exact metadata for both dataset rows is in
[doclaynet-sources.json](doclaynet-sources.json). Run in a temporary fixture
directory; the freeze generator must reproduce the committed hashes, not
replace them with newer assets.

```sh
python benchmark/table-cell-evidence/freeze.py /tmp/source /tmp/frozen
git diff --exit-code -- benchmark/table-cell-evidence/freeze.json
PYTHONPATH=. python benchmark/table-cell-evidence/measure.py /tmp/frozen /tmp/results.jsonl
```

The [selected results](results.json) retain each graded rectangle and both
recognized strings. Full JSONL includes all candidate cells, native
recognized boxes and unassigned words. OCR version or public source
updates can change outcomes; the manifest fails closed on changed bytes.
