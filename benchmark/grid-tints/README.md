# Local color shifts on a common raster grid

**Rejected on 2026-12-25.** The candidate localized 85 of 90 controlled changes on held-out public images. A simple OpenCV median filter, signed averaging and grouping by dominant signed channel localized 86. The candidate also produced more extra regions and more false alarms. Blindsight stays at 0.24.1 with no API, package dependency or default changes.

To check the decision offline from the checkout, run `python benchmark/grid-tints/audit.py`. The [summary](summary.json) identifies the strongest eligible baseline as `axis5` and the lead as −1. The [protocol](PROTOCOL.md) and [cases](manifest.json) were frozen locally at `d02404c`. [Development results and selection](SELECTION.md), [scorer](score.py) and [candidate](candidate.py) were locked locally at `b74f800` before opening confirmation. The GitHub transfer recreated these commits at `b0fd217` and `786d2db` respectively, with identical Git trees and later commit timestamps. [Full held-out payloads](holdout.json.gz) include all predicted boxes, RGB measurements, grades and abstentions. Missing counter keys in the summary mean zero.

## What failed

The caller supplies two equal-sized opaque stills whose pixels already correspond. A useful result would give local bounding boxes and the mean signed RGB8 difference in each box, query minus reference. These are decoded color codes with no claim about physical color, semantic content, object identity, authenticity or editing history. The candidate pools clipped differences in 8×8 tiles and connects similar directions. It neither finds nor validates a registration. The installed comparator spends work registering images to measure salient residuals and found none of these mild positive interventions.

A complete pair requires exactly the intended boxes, each at least 0.65 intersection over union with its target and within three codes on each channel. False alarms count negative pairs with any region. Extra regions on positive pairs are unmatched at 0.35 IoU. All simple masks use the same connected-area floor. The stronger filters average signed differences before thresholding. Pixelmatch uses its published mask with default anti-alias handling.

| Method | Complete / 90 | False alarms / 90 | Extra boxes | JPEG complete / 30 |
|---|---:|---:|---:|---:|
| Installed compare_images | 0 | 1 | 0 | 0 |
| Exact RGB inequality | 29 | 45 | 137 | 0 |
| Max channel ≥ 5 | 31 | 29 | 394 | 2 |
| Max channel ≥ 8 | 37 | 10 | 73 | 9 |
| Pixelmatch 8 at .1 | 0 | 0 | 0 | 0 |
| Pixelmatch 8 at .03 | 18 | 14 | 100 | 1 |
| Pixelmatch 8 at .015 | 24 | 38 | 246 | 1 |
| Signed mean ≥ 5 | 70 | 35 | 16 | 20 |
| Signed mean ≥ 7 | 78 | 28 | 23 | 20 |
| Median then signed mean | 78 | 1 | 3 | 28 |
| Same, split by dominant signed channel | 86 | 1 | 4 | 27 |
| Directional tiles | 85 | 2 | 9 | 26 |

- Both leaders got all 24 photo, 30 chart/diagram and 18 document pairs. The candidate got 13/18 UI pairs (72.2%, below the 75% family minimum), versus 14/18. It needed a five-pair lead with gains in two families. The strongest baseline itself exceeded the two-extra-box tolerance.
- Both false alarms were JPEG-only exports, exceeding the limit of one. In `dashboard-reexport` a 24×24 patch at [152, 96, 176, 120] averaged [−2.59, −2.06, −7.59]. The same unwanted box spoiled `dashboard-jpeg` and `dashboard-two`. Three boxes on `pricing-reexport` reappeared in `pricing-two`. Three extra boxes also spoiled `pricing-jpeg`. A coherent decoded color difference can arise from compression alone.
- Even lossless `pricing-plain` split the intended [300, 196, 380, 246] rectangle into two bands averaging [−7.5, 0.78, −3.75] and [−1.68, 5.91, −4]. Clipping changes direction across different underlying fills. Best IoU was 0.521. Altogether nine extras exceeded the limit of two. Of 120 intended boxes, 119 met 0.65 IoU with median IoU 0.925 among those matches and maximum channel error 2.573 or less. None of those 119 failed the color tolerance. Pair scores penalize all spurious boxes.
- No candidate exceptions or abstentions on the scored data. All four held-out synthetic controls passed. Candidate output matched exactly across both calls for each of the 82 development and 201 confirmation inputs. [Separate boundary checks](verification.json) include unequal size, alpha, color key, APNG, pixel and side limits, widespread change and 32-of-36 truncation.

## Scope of the evidence

[Source pins and credits](sources.json) cover public originals, including public-domain government images and [Bootstrap example screenshots](https://getbootstrap.com/docs/5.3/examples/) by the Bootstrap authors under [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). The [generator](prepare.py) rasterizes, composites, scales and creates controlled variants locally. No downloaded images or filled-in private documents are included. Each split uses different originals. The fifteen confirmation sources provide repeated trials, not 180 independent scenes. In particular, the UI evidence comes from three small screenshots of a single framework. This experiment cannot estimate general accuracy or say which arbitrary edits people will notice.

All fifteen one-pixel horizontal rolls violate the grid assumption. Four regions appeared on the shifted bear photograph, none on the other fourteen. The candidate reported eight boxes between the two [NASA observations](https://svs.gsfc.nasa.gov/5058/) and eleven on successive W-4 editions. The original comparator found five on the former and abstained on the latter. No corresponding-region ground truth or alignment guarantee exists for either published pair. Some box means exceeded 40 codes in magnitude, so the tile clip does not impose a mild upper bound on the observed box means. These challenges carry no credit.

## Resource and compatibility checks

Maxima across the [two 1920×1080 tests](stress.json) and [additional strongest-baseline profile](axis-cost.json), Linux x86-64 AMD EPYC 9V74, single fresh process per input and method. Times include decode and exclude imports. Peak RSS includes imports. Simple methods return boxes before scoring. Pixelmatch wall time covers all three settings, child startup and mask transfer. Its CPU and RSS columns refer to the Python parent only. Node figures appear separately in the raw receipt. Timings depend on host load and are descriptive.

| Method | Wall seconds | CPU seconds | Peak KiB |
|---|---:|---:|---:|
| Exact | 0.154 | 0.178 | 137956 |
| Median then mean | 0.217 | 0.234 | 178224 |
| Dominant signed channel | 0.334 | 0.405 | 202492 |
| Pixelmatch sweep | 0.541 | 0.249 | 142604 |
| Existing comparator | 0.693 | 1.333 | 312816 |
| Directional tiles | 0.204 | 0.204 | 162484 |

The candidate found the full-HD patch and omitted all small fragmented islands as expected. Passing the 220 MiB and one-second limits on these files does not establish worst-case bounds. No resource threshold or accuracy gate was revised after confirmation.

Before and after this archive, 1,347 tests passed with 13 warnings, no skips, in Python 3.12.16 with Tesseract 5.5.0. The existing setuptools license-table warning remains. [Verification](verify.py) compared every uncompressed member of the independently built wheels (42) and every regular sdist file (87), including dependency metadata. All matched. Archive container hashes differ. The package README had 39 Markdown links with absolute or fragment destinations. `pip check` passed. [Installed checks](check_wheel.py) compared Python against the actual CLI and MCP stdio commands in text and JSON outside the checkout, including initialization and tool discovery. Both wheels agreed on [14 operation/pair results](entrypoints.json) across seven inputs and preserved all nine tool schemas. No experiment is packaged. Other Python versions, OSes, decoders and CPU types were not tested.

## Reproduce

Use a clean checkout and a fresh Python 3.12 environment. Install Blindsight 0.24.1 from this branch, then install benchmark-only CairoSVG 2.8.2. The run used NumPy 2.5.5, Pillow 13.0.0, opencv-python 4.14.0.94, Cairo 1.18.4, Poppler pdftoppm 26.05.0 and Node 24.24.0. Optional test extras were pytest 9.2.0, pytesseract 0.3.13 and zxing-cpp 3.2.2. Fetching requires curl and network access. Font, encoder or source drift may break the manifest check. A second local render from the pinned downloads matched every case byte and manifest SHA-256 `2d60ddb41650b1dec49e0718ff4170393607940fe83aef2f853ed7430674f32f`.

```sh
D=benchmark/grid-tints
R=$(mktemp -d)
export OPENBLAS_NUM_THREADS=1 OMP_THREAD_LIMIT=1
npm install --prefix "$R" --ignore-scripts --no-audit --no-fund --save-exact pixelmatch@8.0.0
sha256sum "$R/node_modules/pixelmatch/index.js"
python "$D/prepare.py" "$R"
python "$D/score.py" "$R" dev all "$R/dev.json.gz"
python "$D/score.py" "$R" holdout all "$R/holdout.json.gz"
python "$D/stress.py" "$R" > "$R/stress.json"
python "$D/axis_cost.py" "$R" > "$R/axis-cost.json"
python "$D/audit.py"
```

Pixelmatch index.js SHA-256 was `5b8583627704b4e1fe4fea472c283c8ca03d10ae4c94e5e029ea3b271a998ee6`. The audit reads committed records. Compare reruns by case, ignoring timing fields. To check packaging, build with `python -m build` at d609268 and at the archive, with outputs in separate directories. Pass those directories to `python "$D/verify.py" BEFORE AFTER`. Install each wheel via `python -m pip install --no-deps --target TARGET WHEEL` into separate empty directories in the prepared environment. Use `python "$D/check_wheel.py" "$R" BEFORE_TARGET AFTER_TARGET` to reproduce the installed checks.
