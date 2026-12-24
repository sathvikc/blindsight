# Word locations on dense printed pages

This is a test of **returned location evidence**, not OCR accuracy. The OCR
engine already recognized many words beyond the old first-80 cap. Returning
their centers can help find the area to inspect; it cannot make a wrong word
right.

## What changed

`word_count` is the number of recognized words. JSON now includes
`word_boxes_count` and `word_boxes_truncated`. The default still returns at
most 80 centers in engine order. Opt in to a limit of 80–2000 through Python,
CLI or MCP, including region inspection. A center is not a bounding box; the
text, paragraph and line-box payloads and derived layout keep their existing
behavior. Text descriptors flag truncated center evidence without listing the
centers. This cap bounds the center count, not OCR work or total JSON size.

There is no extra OCR pass, dependency or model download. Existing numeric
disagreement logic is unchanged. The earlier observed high-confidence
printed 30→80 mistake remains unresolved; no digit is silently corrected.

## Source and method

The development set is the [nine exposed real-document inputs](../real_documents/README.md).
The confirmation set contains three distinct physical print pages from the
same public-domain 1911 and 1913 US Census editions: Bulletin 111 pages 6 and
8, and Volume V county statistics PDF page 3. These pages were not used in
the earlier benchmark. Exact source URLs, PDF and raster SHA-256 hashes,
pixel sizes and 36 target windows are in [manifest.json](manifest.json).
The labels were read visually from the scan before candidate evaluation, not
from a PDF text layer or OCR output. They are targeted rather than random
words; they include near, middle and far page positions. They do not
represent an exhaustive transcription or an independent source collection.

The label freeze and candidate are separate commits in the branch history.
The gate requires identical first-80 and all non-center evidence, no default
exact location lost, and at least one new exact location per tested class
where recognizable targets were omitted. No runtime or label tuning followed
confirmation. Compare exact token strings in frozen pixel windows: one exact
matching center is exact, multiple exact centers ambiguous, any other nearby
center wrong/fragment, no nearby center missing. Strict punctuation and
segmentation count as wrong. Some annotations are imperfect: for example
the frozen `Periodic` label is actually printed `Periodical`, and the
`statistics` window on cotton page 8 points into the schedule; they remain
scored and weren't retrospectively moved or corrected.

## Results

| Confirmation class | targets | default exact / wrong / missing | expanded exact / wrong / missing |
|---|---:|---:|---:|
| Ruled cotton table | 12 | 2 / 1 / 9 | 3 / 7 / 2 |
| Two-column prose and table | 12 | 2 / 1 / 9 | 7 / 5 / 0 |
| Dense county statistics | 12 | 3 / 2 / 7 | 5 / 6 / 1 |
| **Total** | **36** | **7 / 4 / 25** | **15 / 18 / 3** |

No ambiguous matches or lost exact targets. All three confirmation pages
had identical first-80 and non-center hashes. Expanded evidence adds 8 exact
locations but also exposes 14 additional wrong/fragment matches. It is
not a recognition or numeric accuracy gain. Two distinct numeric targets
(printed page and archival code) still fail.

| Confirmation page | recognized words | default centers | expanded centers | compact center-array bytes default → expanded |
|---|---:|---:|---:|---:|
| Cotton 6 | 1272 | 80 | 1272 | 3092 → 48891 |
| Cotton 8 | 828 | 80 | 828 | 3135 → 32294 |
| County 3 | 823 | 80 | 823 | 3047 → 31191 |

No total payload or token-savings claim. A crowded scan can require region
inspection even with a higher cap.

For the exposed development scans, 29 prior word targets (line-target
labels are deliberately excluded) yielded exact/wrong/missing **1/5/23**
vs **4/19/6**. The original run on one county table had different chosen
OCR output (948 words on baseline vs 1232 in expanded). Keep the original
results, but do not attribute that difference to the limit. Eight other
development inputs matched the prefix and all non-center hashes, with
22 targets **1/3/18 → 3/13/6**. The 24 strict numeric targets gave 0 exact
in the initial baseline and 2 exact expanded; this is location evidence
only, including the mismatched county run. It does not establish numeric
recognition improvement.

The county mismatch was investigated in isolation with identical source
hash, OCR module, Tesseract version and OpenMP settings. Baseline, candidate
default, candidate expanded, repeated baseline all independently chose the
binarized pass, confidence 60.3%, 1232 words and identical prefix and
non-center hashes; returned counts were 80, 80, 1232, 80. See
[county-repeat.jsonl](county-repeat.jsonl). An initial attempt also hit a
dense image OCR timeout while the suite was running; the benchmark was
restarted with `OMP_THREAD_LIMIT=1` and records the original mismatch.
These observations are consistent with best-effort OCR pass timeout
variation, not an expanded-limit effect; we did not instrument timeout
events, so this is not proof of the cause.

Raw label/center matches, hashes, counts and bytes are in
[fresh-baseline.json](fresh-baseline.json), [fresh-expanded.json](fresh-expanded.json),
[dev-baseline.json](dev-baseline.json), [dev-expanded.json](dev-expanded.json).
An independent real scan corpus, richer row association and numeric OCR
validation remain future work.

## Reproduce

Use the baseline revision `b04011b906ab27564c5e378537b680a780f67f2b`
and the final candidate in separate checkouts with the same environment.
The measurement used Tesseract 5.5.0, Poppler 26.05.0, OpenCV 4.14.0,
Pillow 13.0.0, pytesseract 0.3.13, Python 3.12.
Copy verified PDFs from the manifest to a working folder named by source
key (cotton.pdf, census-tables.pdf); the probe renders missing confirmation
PNGs using 160 dpi and validates their hashes. Prepare development inputs
with the prior benchmark's prepare command and verify its manifest.

Run from a directory that is not either checkout, pointing PYTHONPATH to the
desired revision. Example:

```sh
export OMP_THREAD_LIMIT=1
PYTHONPATH=/path/to/baseline python /path/to/candidate/benchmark/ocr_locations/probe.py scans baseline.json
PYTHONPATH=/path/to/candidate python /path/to/candidate/benchmark/ocr_locations/probe.py scans expanded.json --limit 2000
# Use --development and the prepared development input folder for the old set.
# For the county repeat use --development --only county-table:
# baseline (omit limit), candidate default (omit limit), candidate expanded (--limit 2000), baseline again.
```

All existing regression tests plus new API, limit-boundary, no-text,
layout-invariance and CLI/MCP tests pass. Installed wheel checks on Cotton 8
returned 80 default centers and 828 expanded centers; Python/CLI/MCP
expanded OCR payloads matched. MCP inspected the bottom 35% and returned
351 centers, crop-local coordinates and exact original pixel bounds
[0,1152,1376,1773]. No hosted inference or model evaluation was performed.
