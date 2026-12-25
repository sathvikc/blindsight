# Native color-region evidence (0.24.0)

A user supplies a color; the query counts matching native decoded pixels and locates their connected components. No chart reading, OCR, map classification or vision model. The old regions summary uses a 256px quantization and ten largest regions, so it cannot answer exact color-location questions. This is a separate operation, not a replacement for that good compact overview.

[WebPlotDigitizer](https://www.automeris.io/docs/digitize/) already offers color masks and calibrated chart digitization. [ImageMagick](https://legacy.imagemagick.org/script/connected-components.php/) offers connected-component measurement. This is ordinary classical pixel thresholding and labeling, brought to Blindsight's Python/CLI/MCP workflow as a bounded, explicit query. No claim of algorithm novelty, semantic accuracy, or superiority to those tools or a naïve exact mask.

## Frozen results

Ten public federal publications from five agency families; 17 real chart/map/diagram/UI queries (including one absent-color negative), one actual photograph challenge and 14 controlled queries. Duplicate publisher/style cases are correlated, not additional independent sources. All image/query hashes and exact independent pixel oracle truth were frozen before the candidate. Public source rasters are not redistributed.

| Actual published family | Generic regions localized | Color query exact eligible components |
|---|---:|---:|
| CDC, two chart styles and a map | 8/72 | 72/72 |
| Census, chart/map/UI guide | 2/75 | 75/75 |
| NOAA, hail map | 0/59 | 59/59 |
| NASA, mission-color infographic | 0/66 | 66/66 |
| DOE, organization chart | 1/64 | 64/64 |
| **Real total** | **11/336** | **336/336** |

The baseline is existing generic regions, scored with generous color delta (at least 20 channel units) and IoU ≥0.5. It was designed for summaries, not this query. The strong baseline is the independent exact mask and connected-components oracle: new query equals it, not better. Count is of **eligible pixel components**, not depicted objects. Real localization gain 96.73 percentage points; excluding the strongest absolute gain family (Census), 9/261→261/261, so it does not depend on a single source. All five families satisfy the frozen ≥3 component improvement. All 18 real/challenge queries returned complete lists; the absent exact color reported zero.

The NASA InSight solar panel photograph is an explicit nonsemantic challenge: the dust-like queried color produced exactly 47,378 matching pixels in 17,662 raw components, of which 49 had at least 32 pixels. Generic regions localized none of those 49. This fragmentation is precisely why the result must not be mistaken for object count, material identification or dust coverage. On the DOE organization chart, one green chosen color also produced 33 components including small fragments, not 33 organizational units.

All **32/32** actual installed query records agree with independently generated truth in pixel count, total/eligible components and complete ordered region bboxes/pixel counts (or full-list refusal where required). The synthetic 40×40 isolated-pixel example has 400 matching components, returns exact aggregate count and no boxes at the cap; minimum area two yields zero listed components without changing the 400 matching pixels or components. Tests include transparent hidden colors, exact 50% alpha composite, palette transparency, diagonally connected pixels, holes, tolerance edges and thin raster. No fabricated match on absence/hidden-color controls.

For an inspectable real example see [the CDC chart and actual four-box output](../../docs/reference/color-regions.md). The first region is a color legend, not a fourth bar.

## What is and is not bounded

Use a channel-clamped inclusive RGB box threshold, OpenCV 8-connected label raster, count every label, then compute spatial bounds of at most 128 eligible labels in bounded row slabs. No per-component full-frame scan, no OpenCV global thread change. The full count is returned even when too many eligible regions prevent listing. The limits are not total decoder or compressed-header time/memory guarantees; see the reference.

Single-thread actual installed candidate on the 32 frozen queries: max .127s, peak process RSS 176,380 KiB. On the available default nine OpenCV threads, the separately frozen 2000×2000 every-other-row/column isolated-pixel stress returned exactly 1,000,000 components and matched pixels, no partial list, in .141s with peak RSS 213,132 KiB. A 4,000,000-matching-pixel single-component check took 1.032s, peak RSS 213,920 KiB. Machine- and raster-dependent; no universal speed or resource guarantee, and these are not equivalent operations to a generic descriptor.

## Reproduce

[Protocol](PROTOCOL.md), [immutable source and query manifest](manifest.json), [independent oracle](prepare.py), and [installed comparison scorer](measure.py). Source URLs and SHA256 are in the manifest; obtain exact files into a local scratch directory. PDF pages were rendered with PyMuPDF, all original source URLs/hashes are disjoint from earlier Blindsight studies. Actual raster source PNGs preserve dimensions and decoded pixels; no source image is redistributed. One acquisition detail correction to the frozen protocol: Pillow retained the Census poverty PNG ICC profile when re-saving, so the prepared PNGs are not universally metadata-free. The profile was not used by the decoded-channel query or grader; the exact frozen source/raster hashes and measurements are unchanged. The frozen data uses PyMuPDF 1.26.6, SciPy only as evaluation oracle, Pillow13.0.0, NumPy2.5.5, OpenCV4.14.0.94; runtime dependencies unchanged.

```sh
python benchmark/color-region-query/prepare.py /tmp/sources /tmp/color-cases /tmp/color-manifest.json
cmp /tmp/color-manifest.json benchmark/color-region-query/manifest.json
# Run each separately with actual 0.23.2 and 0.24.0 wheels installed.
python benchmark/color-region-query/measure.py /tmp/color-manifest.json /tmp/color-cases old /tmp/old.jsonl
python benchmark/color-region-query/measure.py /tmp/color-manifest.json /tmp/color-cases new /tmp/new.jsonl
```

[Full raw results and grades](results.json.gz). Compare without timing/RSS. [Verification receipts](verification.json): the final installed candidate replayed all 32 query records exactly after independently regenerating all raster hashes; recording the actual OpenCV mask confirmed all 32 mask digests exactly against the independent oracle. Python/CLI/MCP JSON and text agree on ten query cases, eight prior default outputs and all four existing pairwise operation outputs match the baseline. 1,340 tests passed; 44 focused tests also pass on Pillow 10.4, OpenCV 4.8.1 and NumPy 1.26. The wheel has 42 paths vs 41 before, adding only the new query implementation; unchanged prior runtime except package export/version and CLI/MCP additive interfaces, unchanged dependency metadata. New API is [documented here](../../docs/reference/color-regions.md); existing default and pairwise operations remain unchanged.
