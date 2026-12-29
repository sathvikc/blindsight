# Discover actual decoded RGB color counts

The approximate palette and spatial grid help describe a picture. If a caller instead needs the exact RGB code to use in a color-region, scanline or connectivity query, approximations may not be exact sample values. This optional native operation lists bounded literal color counts and the unlisted tail.

![CC0 color swatch chart with actual measured top colors and deterministic cutoff ties](swatch-inventory-proof.png)

The source swatch chart has 25 exact RGB8 codes at this raster size. All 24 color swatches have equal area. Limit 32 is complete. At limit 16, nine equal-sized colors and 72,900 pixels remain in the tail. RGB order resolves ties; it does not select the visually important colors.

## Actual authored color discovery

Four independent source families, 101 declared literal target-color instances in correlated queries. All targets actually had at least one exact decoded sample according to the independent raw oracle. The generous baseline takes every RGB hex reported by the existing ordinary `colors` (dominant/accent/grid), `regions` and experimental `indexed_color` in the same crop. These are approximate by design; a missing exact match is not a bug in those summaries. The new count inventory defaults to top16; the full swatch plan expressly requests 32.

| Source family | Exact target color instances | Prior combined summaries | Native exact palette |
|---|---:|---:|---:|
| Bootstrap solid/outline button examples | 53 | 32 | 53 |
| Pico CSS solid/outline examples | 17 | 9 | 17 |
| Stacked chart plot and legend | 6 | 5 | 6 |
| ColorChart swatches + background (limit 32) | 25 | 10 | 25 |
| **Total** | **101** | **56 (55.4%)** | **101 (100%)** |

This is a 44.6 percentage-point increase on the declared exact-color query instances; not 101 independent images or semantic recognition accuracy. The chart family already did relatively well (5/6). The predeclared gate requires three independent families with at least two additional exact target discoveries; Bootstrap, Pico and swatches meet it. All newly discovered exact codes verified counts through existing native color-region batches, which can now be queried without first knowing the hex value.

Of 462 distinct per-query prior combined hex entries (repeats across crops counted separately), 285 had no exact sample in the relevant native crop. That is expected for median-cut, downsampling and bucket averages; do not reuse a representative palette hex as literal pixel equality without checking. This result does not imply the approximate palette is wrong as an image summary. No foreground/background pair, chart-series identity, object label, perceived hue, physical/calibrated color or contrast is inferred.

## Scope controls

- Actual CC0 fruit/vegetable photo: 460,363 distinct decoded RGB8 values; the top16 cover only **0.608%** of 3,393,024 pixels, so 99.392% remain in the exact tail. This is *not* a good perceptual palette; use the existing approximate summaries for visual color meaning.
- Published dither test: 27 actual codes, top16 cover 80.97%; apparent mixed colors need not be RGB codes present in any individual pixel.
- Controlled equal-frequency values, rare colors, K=1/16/32, one-pixel native crop, transparent and palette-key alpha all match the independent expected counts/order/tail. Fully transparent black and red both become white; partial alpha is explicitly composited on white.
- The actual product gives explicit abstention for unsupported TIFF, animation and over-side-cap PNG, without invented counts. Full suite also checks source bytes/area cap, too-small admitted crop before pixel decode, native EXIF and opaque grayscale PNG16 reduction.

All 38 measured plans exactly match the raw scalar decoded Counter, including tie order, counts, distinct-color total and omitted tails; all three unsupported controls abstain. Independent source review included 600 scalar full/crop checks, a shuffled near-limit 3,997,696-color raster, and 99 cross-chunk full-sort comparisons of the corrected tie selection. The test expectations originally had three authored mistakes (lexicographic green precedes #010101, the chunk fixture shape was wrong, integer white matte rounds to #818282); the independent frozen oracle and runtime output were already correct. No benchmark score was changed. A mathematically unreachable exhausted-loop branch was replaced with explicit finite remaining-tie iteration rather than artificial coverage.

## Costs and tradeoffs

Compact JSON lengths for primary sample selections (existing complete selected descriptor versus new palette object):

| Plan | Prior summary bytes | New exact palette bytes |
|---|---:|---:|
| Bootstrap full solid row | 4,062 | 963 |
| Pico full outline row | 3,496 | 949 |
| Stacked legend | 2,593 | 943 |
| Swatches top32 | 3,988 | 1,260 |
| Photo (scope control) | 3,255 | 987 |

These are compact object bytes, not token count or wire overhead. The previous descriptor contains different information; smaller does not mean more informative for every task. Full matrix is in the actual product receipt.

The read-only optimized direct check used the **same histogram kernel**, with an opaque RGB-only Pillow decode instead of the shared native wrapper. Seven interleaved rounds, one thread, one CPU host: Bootstrap direct 12.49–12.65 / native 12.45 ms; Pico 11.77–12.07 / native 11.57 ms; legend 3.06–3.30 / native 3.21 ms; swatches 6.28–6.70 / native 6.46 ms; photo 292.50–296.34 / native 299.40 ms. The direct local script is comparable, so no new algorithm or universal speed claim. Actual product timings vs the earlier compound approximate query are in `product-results.json` (the previous `prototype` key is retained for continuity; that run calls the real new API), and were concurrent with other local tests. They are indicative, not isolated performance benchmarks.

Actual installed source stress near the existing 4M-pixel limit (4,096 × 976, 3,997,696 pixels) independently checked against fixed RGB24 count accumulation on the same PNG bytes:

| Source | Distinct colors | Installed product elapsed | Whole process peak RSS |
|---|---:|---:|---:|
| All unique, reverse RGB order | 3,997,696 | 316 ms | 222,376 KiB |
| Solid | 1 | 73 ms | 159,684 KiB |
| Deterministic random RGB | 3,557,266 | 999 ms | 217,956 KiB |

These are single-source runs including decode; process peak includes dependencies, fixture generation and decoder, not incremental allocation or a total bound. The explicit packed RGB input array is 15,990,784 bytes at this size; exact distinct RGB values and counts are bounded by the raster pixel count (at most 15,990,784 and 31,981,568 bytes respectively for 32-bit values and 64-bit counts). The cutoff partition also has at most that count-array size; cutoff ties scanned in fixed 65,536-entry chunks rather than allocating a full matching tie list. Temporary sorting and decoder allocations are additional. Output is bounded at 64 colors, not a complete list of all millions of distinct samples.

## Reproduction

Reviewed runtime [88fc1933fb807e70d9019221ee9bafaf1e1082d5](https://github.com/sathvikc/blindsight/tree/88fc1933fb807e70d9019221ee9bafaf1e1082d5). Frozen [protocol](PROTOCOL.md), [source and query manifest](freeze.json), [independent raw oracle](oracle.json), [initial prototype](results.json), [actual product](product-results.json), [unsupported receipts](product-unsupported-receipt.json), [direct comparison](optimized-direct-results.json), [installed stress](installed-stress-results.jsonl), [old exact parity](old-query-parity.json), [installed replay](installed-results.json).

Python 3.12.16, Pillow 13.0.0, NumPy 2.5.5, OpenCV 4.14.0.94, ImageMagick 7.1.1-43 Q16; Chrome headless shell 156.0.8078.4 (archive SHA256 c3e50596aef52c58f8fda3c6b3411c33d34c88b177b3ed1c2243359fd3b8ba20), Playwright 1.62.1. Browser scripts/external requests blocked; local fallback fonts and published CSS in a simple explicit wrapper. These screenshots are actual captured public example markup with that stylesheet, not pixel-identical live page screenshots.

In a writable copy of this benchmark folder:

1. `python fetch_sources.py`; then `CHROME_PATH=/path/to/chrome-headless-shell node capture.js`; `python prepare_rasters.py`. Pin source bytes and renderer; the photo and dither sample are explicit opaque RGB exports from native decoded source, no resizing/ICC conversion. The swatch and chart source vectors are rendered at the declared raster size.
2. Save the tracked freeze copy; run `python freeze.py` (creates original controlled rasters), compare with frozen exact SHA and refuse changed captures. Rebuild raw oracle via `python oracle.py`. Do not replace frozen truth when renderer/source changes.
3. Use installed reviewed 0.41 or explicit `PYTHONPATH` to its checkout for `python measure_product.py`. Prior read-only `measure.py` and `optimized_direct.py` used exact 0.40; timing comparisons vary. `python make_proof.py` generates the visual proof.
4. Run `old_query_parity.py` separately with exact 0.40 and 0.41 checkout paths. All complete previous selected descriptors, four representative default descriptors and full/crop color-region/batch/runs/connectivity results must hash identically. With the clean installed 0.41 wheel, `python -I installed_receipt.py` checks all 38 measured/3 unsupported plans through Python, CLI, modern structured, strict modern and legacy MCP. `python -I installed_stress.py unique product` (also `solid`, `random`, and backend `oracle` in separate processes) repeats source stress and independent counts.

### Source licenses and credits

Source bytes and credits in [sources.json](sources.json); neither original external source bytes nor full captures are redistributed, except the annotated CC0 swatch image. Grant no rights or factual claims beyond the cited sources.

- [Bootstrap buttons v5.3](https://getbootstrap.com/docs/5.3/components/buttons/): Bootstrap authors, [MIT source code](https://github.com/twbs/bootstrap/blob/v5.3.8/LICENSE); documentation CC BY 3.0. The source code example and published stylesheet supplied literal computed colors.
- [Pico CSS buttons](https://picocss.com/docs/button): Pico authors; [MIT](https://github.com/picocss/pico/blob/main/LICENSE.md). Published markup/CSS only, no logo.
- [Charts SVG Example 9](https://commons.wikimedia.org/wiki/File:Charts_SVG_Example_9_-_Stacked_Bar_Chart.svg): Innesw, [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/); example chart source declares fills, no change inferred.
- [ColorChart SVG](https://commons.wikimedia.org/wiki/File:ColorChart.svg): Ccompagnon and Iketsi (2024 vector revision), CC0. Raster render at 610×410, annotated visual proof.
- [3-Level RGB dither test](https://commons.wikimedia.org/wiki/File:3-Level_RGB_Palette_Color_Test_Chart_Dither.png): 4throck, CC0.
- [Fruits and Vegetables at a Farmers Market](https://commons.wikimedia.org/wiki/File:Fruits_and_Vegetables_at_a_Farmers_Market.jpg): Alabama Extension/ACES Bruce Dupree, CC0.

Conventional independent exact histogram references: [NumPy unique/counts](https://numpy.org/doc/stable/reference/generated/numpy.unique.html) and [ImageMagick histogram](https://usage.imagemagick.org/files/). No claim of algorithmic superiority over direct raster tooling.
