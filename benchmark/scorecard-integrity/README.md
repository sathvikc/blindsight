# Keep graded benchmark evidence intact

Base: 85c5ca9335fa9e552d41b5417f78e63cf5935144 (0.32.7).

The old documented worksheet command opened the checked-in graded scorecard with write mode. In a disposable copy it replaced Git blob `3ebaed4e6fbad4cc7909e0ceaccc3b9ee9ca4eda` with the blank-grade blob `072a84aab4fbdfd2106af3933502266436042717`. The old scorer accepted an unknown category as factual, accepted an out-of-range number and NaN, silently omitted a nonnumeric grade, and printed a cost claim without reading a cost measurement.

The worksheet now defaults to `benchmark/out`, checks both artifact names before creating either, and uses exclusive creation. There is no overwrite flag. An I/O failure can leave a newly created partial artifact; use a fresh directory to retry. Existing artifacts are not overwritten. The scorer validates category, required columns, row width and finite exact grades 0, 0.5 or 1. Blanks remain ungraded; no aggregate cost claim is made. Separate counts can differ when some grades are missing.

## Reproduce

```sh
python benchmark/scorecard-integrity/verify.py
python benchmark/score.py --scorecard benchmark/scorecard.csv
python benchmark/token_savings.py --images examples/images --results examples/results
```

[Results](results.json): five overwrite refusals, 20 invalid grade cells in both conditions, three unknown categories, four malformed CSV cases, fresh 36 blank rows and partial-grade controls. Historical file hashes and the entire score table are unchanged. The fresh documented workflow processed 12 current example images and produced 36 blank questions for the 11 images in the ground truth, then reported 36 ungraded cells per condition. No model was called.

The token script uses the unchanged historical formulas and now labels its counting assumption. On this machine the current 12-image command used the rough four-character fallback, estimating 3,891 descriptor tokens and 6,970/7,587 image tokens. This is not the older 11-image measured score, billed tokens, a current price comparison or evidence of new accuracy. The original scorecard, test sheet, ground truth and generated example descriptors are unchanged.

Both wheels contain the same 49 filenames and byte-identical uncompressed member contents, 159,996 bytes each (container timestamps differ). Neither benchmark code nor this evidence is packaged. Version and library interfaces unchanged.

Full product suite: **1,736 passed, 14 warnings** (Python 3.12.16, Pillow 13.0.0, OpenCV 4.14.0.94, NumPy 2.5.5; 102.45 s on this machine).
