# OCR skew estimation in 0.7.3

**The rectangle fit now uses at most twice the image height in points.** The largest observed benefit was on dense masks, including images with no readable text. Whole-request results were mixed. None of the Tesseract calls, recovery conditions, deskew bounds or scoring rules changed.

## Why this step

The [0.7.2 profile](../performance/README.md) showed that OCR dominated all eight 0.7.1 warm stage medians. Calls inside the OCR module use different input pixels. The separate table call uses a cleaned, full-resolution crop and `--psm 6`. Reusing ordinary page words would change cell evidence. The working grayscale array also differs from the full-resolution OpenCV luminance used for retries. The OpenCV QR single-symbol fallback can recover multi-symbol misses, and ZXing is selected explicitly. None of these operations was removed or substituted.

Skew detection runs only after a shaky or empty first pass. The old code gathered every minority pixel into two index arrays, stacked them, converted to float32 and passed the entire cloud to OpenCV. This can be millions of points on a textured image.

The new code counts the same Otsu foreground before reducing it, keeping the original 200-pixel minimum and choosing dark ink on a 50% tie. When there are more than twice as many ink pixels as rows, it retains the two ends of each occupied row, omitting duplicates. All discarded points lie on a segment joining retained points. The convex hull is therefore unchanged, including across gaps in a row. [OpenCV fits the rectangle to that hull](https://github.com/opencv/opencv/blob/4.8.0/modules/imgproc/src/rotcalipers.cpp#L342-L359). Row order is kept for ties. For smaller point counts the code collects every point directly. Thresholding, scanning and the flipped mask still take image-sized work and storage.

## Comparison against 0.7.2

The [protocol](protocol.txt) and [six synthetic cases](cases.json) were frozen locally before measuring the alternative. The manifest SHA-256 was `25d3a527ca49690b2c6c13758746f02ddcff45b4241b2d0f6c72b6207a222f75`. This sequence is self-reported. No earlier holdouts were used for tuning. Both paths ran in one Python process, changing only the estimator by loading the old function from commit `2cc5d1cc77932b82a8378539a83e6097c5e941f9`. Measurements preceded the version bump.

Every public `extract()` ran stats, OCR, tables, colors, regions, structure, shapes and OpenCV codes. This is the common workload, excluding faces and EXIF. All selected modules were available. One priming pair per case was excluded, then six pairs alternated old-first and new-first. The [raw pairs](paired.jsonl) store each time as [wall, self CPU, reaped child CPU] in ms. Pair −1 is the prime. The harness asserts identical evidence before recording one shared copy per pair. A null angle is a rejected tilt. An empty angle array means the estimator never ran.

Medians below show old → new. CPU sums self and children for each request. The ratio is the median of paired old/new wall times, which can differ from the ratio of the medians. Wins count pairs with lower new extraction wall time.

| Case | Skew wall ms | Extract wall ms | Extract CPU ms | Ratio | Wins | OCR calls | Text / JSON bytes |
|---|---:|---:|---:|---:|---:|---:|---:|
| Dispatch +11° | 5.33 → 1.92 | 1006 → 1023 | 1157 → 1138 | 1.075 | 4/6 | 3 | 843 / 2537 |
| Dark terminal −13° | 5.55 → 2.96 | 1449 → 1528 | 1608 → 1704 | 0.979 | 3/6 | 4 | 758 / 2467 |
| Upright | unused | 350 → 369 | 404 → 428 | 0.937 | 1/6 | 1 | 734 / 2478 |
| Blank | 3.44 → 1.34 | 746 → 794 | 831 → 897 | 0.911 | 2/6 | 2 | 691 / 1957 |
| Stripes | 143.25 → 4.49 | 2034 → 1888 | 2673 → 2409 | 1.089 | 5/6 | 2 | 1357 / 4019 |
| Texture | 97.18 → 2.42 | 3759 → 3572 | 7337 → 6913 | 1.031 | 4/6 | 2 | 1220 / 3685 |

All 36 measured pairs and six primes matched for UTF-8 text and compact sorted JSON hashes and sizes, angle, OCR pass and call configuration. Rendering ran outside extraction timing with the source normalized to the case ID. Both versions returned the exact three expected texts including digits and no words on all three negatives. Both tilted cases selected deskew. The earlier eight common cases also retained their exact hashes, evidence counts and call counts in two runs each. These checks measure preservation on a small set. They establish no general recognition gain.

The estimator was faster in all 12 measured pairs for stripes and texture. Four of six overall wall medians increased, including the upright control where this code never runs. Extraction still pays for real OCR and other modules. The shared host also ran other work during portions of the tests. These samples support a stage improvement only.

## Memory and geometry checks

[Isolated measurements](memory.jsonl) used separate Linux processes in old/new/new/old order on each 3000×2000 mask. Each process made four calls, excluding its first for timing. Each entry contains [wall, self CPU] ms per call and whole-process peak RSS in KiB including imports and the first run. These probes fit rectangles only and skip extraction entirely.

| Mask | Ink points before → after | Median wall ms | Median CPU ms | Peak RSS range MiB |
|---|---:|---:|---:|---:|
| Solid block | 2,900,000 → 4,000 | 700.41 → 8.89 | 706.28 → 17.36 | 238.7–239.3 → 128.9–129.0 |
| Spaced rules | 112,500 → 90 | 45.16 → 11.08 | 53.17 → 21.80 | 132.9 → 128.9–129.0 |

[Direct checks](verify.py) found identical full rectangles and decisions on 4,386 deterministic masks, with 1,333 accepted angles, separately on OpenCV 4.14.0 and 4.8.1. The second environment used NumPy 1.26.4 and Pillow 10.4.0 without OCR extras. The 18 regression tests cover the pre-reduction count gate, ties, singleton rows, sparse and dense masks, noncontiguous inputs, polarity, rotation and degenerate dimensions. Full suite with OCR installed passed 249 tests.

## Reproduce

Use trusted local checkouts and a Linux Python environment with DejaVu Sans Bold. The primary run used Python 3.12.16, NumPy 2.3.5, Pillow 13.0.0, OpenCV 4.14.0 (9 threads), pytesseract 0.3.13 and Tesseract 5.5.0. ZXing-C++ 3.2.2 was installed but unselected. The generator writes only local synthetic PNGs. Font and encoder differences may change the hashes.

```sh
# From the new checkout, set PRIOR to an absolute path to a pristine 0.7.2 checkout.
export OMP_THREAD_LIMIT=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH="$PWD"
D=$(mktemp -d)
B=benchmark/ocr_skew
python "$B/fixtures.py" "$D" > "$D/cases.json"
cmp "$D/cases.json" "$B/cases.json" || exit 1
python "$B/verify.py" "$PRIOR"
python "$B/measure.py" "$PRIOR" "$D" > "$D/paired.jsonl"
python "$B/memory.py" "$PRIOR" > "$D/memory.jsonl"
python -m pytest tests -q
```
