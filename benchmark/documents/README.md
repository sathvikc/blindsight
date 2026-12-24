# Ruled documents: 0.5.0 experiment

This is a synthetic English, machine-printed document experiment, not a representative real-document evaluation. No cloud OCR or image upload. Baseline is exact v0.4.0 commit `3901e8ae5322f36ed7d69006226e382055912a4e`; main's OCR/table module source is identical at `b1d77c8895b145d71b052fdd1d9476ca1639ae5b`, but main was not separately executed.

Ninety-six images per split: 48 drawn tables, 36 receipt-style text images, and 12 negatives. Seeds 71923 and 93811; generated before changing the runtime. The confirmation values are independent of development values; templates repeat, some negatives repeat. Font and layout variation is intentionally limited: DejaVu Sans normal/bold, several sizes, thin/thick/broken rules, low contrast, blur, blank cells, inverse receipts, rotated text, columns and noise. No real camera scans, handwriting, other languages or public image fixtures were tested.

## Confirmation

| Measurement | Baseline | Candidate |
| --- | ---: | ---: |
| Exact table cells at correct grid indices | 359/576 | 503/576 |
| Exact entire grid | 29/48 | 41/48 |
| Exact monetary cell | 83/138 | 119/138 |
| Wrong nonempty monetary cell within matching grids | 1 | 1 |
| Expected receipt lines present | 102/108 | 102/108 |
| Receipts containing every expected line | 30/36 | 30/36 |
| Exact Total line | 36/36 | 36/36 |
| Negatives with no output | 12/12 | 12/12 |
| Receipt numeric pass disagreements surfaced | 0 | 6 |

A malformed/missing grid earns no cell credit, even when a value appears somewhere in its OCR. Exact expected lines are literal inclusion, not exact page transcription, position or absence of unexpected text. Total line is a field-label association; no coordinate accuracy tolerance was evaluated. Incorrect nonempty monetary cells are counted only in correctly shaped grids. Both engines misread `77.52` as `7752` on table-16; this does not imply other omitted values are safe. Both fail all six rotated grids (72 cells). Six numeric disagreements are warnings about conflicting OCR readings, not verified mistakes. The chosen reading remains available; a consumer must verify the original image. No inference about error calibration follows from this study.

## Development ablation

| Table cell family (72 each) | Baseline auto | Original + PSM6 | Joint mask + auto | Joint mask + PSM6 |
| --- | ---: | ---: | ---: | ---: |
| Thin | 71 | 0 | 64 | 71 |
| Thick | 0 | 0 | 62 | 72 |
| Thicker | 0 | 0 | 64 | 72 |
| Contrast | 72 | 0 | 64 | 72 |
| Blur | 72 | 0 | 63 | 72 |
| Tilted | 0 | 0 | 0 | 0 |
| Broken | 72 | 0 | 64 | 72 |
| Blank | 72 | 5 | 61 | 72 |
| Total | 359 | 5 | 442 | 503 |

Development receipt Total lines: 33/36 each; expected line inclusion 92/108 each. The candidate development CSV precedes the numeric disagreement annotation (no table output change). The combined mask and block segmentation, not either in isolation, justifies the change. Attempted confidence-independent deskew retry did not improve development receipt accuracy and was not included. Geometric skew handling and independent contrast recovery remain follow-up experiments, not claimed capabilities.

Rule masks are computed on the original thresholded crop and constrained to verified line positions, then removed together. A PSM6 block read avoids the thick-grid failure. The numeric pass warning compares at most 500 words from two inputs and emits at most 20 conflicts. Tesseract calls time out individually after 10 seconds (up to four OCR passes or three detected table reads); there is no complete request deadline nor OS memory or CPU quota. No additional runtime dependencies or model downloads.

## Reproduce

Use Python 3.12, DejaVu fonts, Tesseract 5.5.0/leptonica 1.84.1, OpenCV headless 4.14.0.94, NumPy 2.5.5, Pillow 13, pytesseract 0.3.13. Observed on AMD EPYC 9V74. From the candidate checkout with its dependencies installed:

```sh
export PYTHONPATH="$PWD"
python benchmark/documents/probe.py generate /tmp/doc-dev dev
python benchmark/documents/probe.py generate /tmp/doc-confirm confirm
python benchmark/documents/probe.py run /tmp/doc-confirm /tmp/candidate.json
python benchmark/documents/score.py /tmp/candidate.json /tmp/candidate.csv
git worktree add --detach /tmp/blindsight-baseline 3901e8ae5322f36ed7d69006226e382055912a4e
PYTHONPATH=/tmp/blindsight-baseline python benchmark/documents/probe.py run /tmp/doc-confirm /tmp/baseline.json
python benchmark/documents/score.py /tmp/baseline.json /tmp/baseline.csv
PYTHONPATH=/tmp/blindsight-baseline python benchmark/documents/ablate.py /tmp/doc-dev psm6 /tmp/psm6.json
python benchmark/documents/ablate.py /tmp/doc-dev mask-auto /tmp/mask-auto.json
```

Run from candidate root; baseline tree is selected via PYTHONPATH. Manifests generated before runtime change: dev SHA-256 `62bfa8f48e90e1ebce5d3bf289d799e07befee0825ba9da38c47a3eabefd5075`, confirmation `fe613cab4d9c4714d44a748b698e03614b8f49de9d3bc3e5384101d09e91cd4b` (exact file bytes depend on versions). CSVs contain per-image hashes and raw recognized cells/lines, accuracy fields, and exploratory elapsed wall milliseconds from overlapping runs. Timings are contended and **not comparable performance evidence**. CPU/RSS/token/vision-cost comparisons were not measured. Do not extrapolate from this table to camera receipts or cost savings.
