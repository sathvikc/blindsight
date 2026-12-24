# Evidence presentation and crop inspection

## Scope

0.6.0 adds a text presentation budget, not a new decoder. Full output is still
the default. Whole selected-module sections preserve exactly what the previous
extractor reported; omissions are explicitly named with availability. A missing
section is not a claim of absence. This is intentionally more conservative than
a token-level compressor that could silently change a payload, price or caveat.
If the header plus omission notice cannot fit, the tool refuses the budget
rather than return ambiguous output. Character counts are not tokens, monetary
cost, runtime savings or a model-accuracy measurement.

The region tool previously reported crop-local coordinates without the actual
rounded source pixel box or machine-readable coordinate frame. It also accepted
only text. The new JSON region metadata and text header remove this ambiguity;
source EXIF is no longer copied into the RGB crop. Eight EXIF orientation
fixtures verify encoded (not visually rotated) coordinate handling, including
a fractional crop of an odd-sized image. Normalized module geometry remains
approximate, not stable object IDs; no cross-image region tracking is implied.

## Reproduce locally

Use the identical Python environment for both checkouts. Check out the
0.5.0 baseline at `55320f896d62b8498bf23945e136c470fb8273ab`, then run from
the 0.6.0 checkout:

```sh
python benchmark/evidence/run.py /path/to/blindsight-0.5 > results.csv
python -m pytest -q
```

The CSV contains exact SHA-256 fixture hashes, known factual literals, expected
module, full and budgeted character counts, whether the literal occurs in its
responsible section, explicit section omission and byte equality of the old
and new default output (excluding terminal newline). Absolute source path is
included in the descriptor; character counts can vary by checkout location.
Fixtures consist of generated odd-size indexed-color PNG, transparent PNG,
3200x1 extreme aspect image, solid-color image, fake-camera EXIF JPEG and five
already committed synthetic examples (QR, receipt, table, chart and UI).
No new outside imagery was fetched or committed. The real photographs already
in the showcase have no verified per-image source/license on this branch.
Consequently this evaluation does **not** establish real photographed/scan
accuracy, and no public positive corpus is claimed. Further evaluation should
use explicitly permitted image files, pinned hashes and independently checked
labels, including negative photos and actual printed-code captures.

## Observed results

| Text budget | Total characters (10 images) | Known literals present | Expected module omitted |
| --- | ---: | ---: | ---: |
| Full 0.5 and 0.6 (identical) | 10,957 | 10/10 | 0/10 |
| 1,200 | 9,318 (15.0% fewer) | 10/10 | 0/10 |
| 600 | 5,738 (47.6% fewer) | 3/10 | 7/10 |

Environment: Python 3.12, Pillow 13.0.0, NumPy 2.5.5, OpenCV headless
4.14.0, pytesseract 0.3.13, Tesseract 5.5.0, ZXing-C++ 3.2.2.

All 10 default outputs matched byte-for-byte; both budgets stayed within their
limits. Every tightly budgeted missing literal had explicit named-module
omission. The 600-character case is **not equivalent** to full evidence; it
requires reinspection to answer most targeted facts. The negative non-code
scene also returned no decoded payload in MCP, with no false positive, and a
boolean crop coordinate was rejected. These are small deterministic cases, not
a population-level accuracy or token-cost estimate.

The 0.4/0.5 code/table benchmarks remain separate and unchanged. The complete
199-test suite passed locally with the previous OCR/code extras installed;
an additional negative/boolean test passed separately (200 total cases).
A locally built 0.6.0 wheel was also installed outside the checkout and verified
via Python extraction, actual CLI script and MCP JSON-RPC over stdio; the
scripts agreed on an exact QR payload, compact rendering, crop region metadata
and invalid JSON+budget rejection. A clean wheel environment can use
`python benchmark/evidence/wheel_smoke.py examples/images/qr_code.png` from
outside the source directory with absolute script and image paths.

Known limitations: the 3200x1 strip retains its dimensions but the color-grid
module may be unavailable (empty cells in the existing 3x3 grid logic); the
new output neither repairs nor hides that. Transparent images are analyzed as
encoded RGB rather than a composited visual surface. Crops still undergo the
working-size cap; the input image is decoded locally before cropping. No paid
inference, remote image uploads or implicit model downloads took place.
