# Estimate a bar's endpoint from known axis ticks

**Decision: use the existing color query.** It measured all 38 eligible real chart endpoints within the frozen raster/rounding tolerance, exactly matching a direct OpenCV implementation. A proposed projection method failed on bars with confidence-line overlays. No new API or version change.

## What already works

If you know a bar's fill color, where it sits, and two tick positions on its **linear** axis, convert the measured endpoint to a value. This is [the established chart digitization approach used by WebPlotDigitizer](https://automeris.io/docs/digitize/), not a new automatic chart reader.

For example, [NCHS Data Brief 546, Figure 1](https://www.cdc.gov/nchs/products/databriefs/db546.htm) shows a navy bar at the left. On the original 960 × 638 [PNG](https://www.cdc.gov/nchs/images/databriefs/501-550/db546-fig1.png), the manually selected 0 and 30 tick centers are y=521.5 and y=91.5.

```python
from blindsight import measure_color_regions

result = measure_color_regions("db546-fig1.png", "#002b5c",
                               tolerance=8, min_pixels=4)
assert result["regions_complete"]
# Confirm the relevant box in the caller-known bar band and plot.
bar = next(r for r in result["regions"]
           if r["box_pixels"][0] <= 150 < 226 <= r["box_pixels"][2])
top = bar["box_pixels"][1]
value = (top - 521.5) * 30 / (91.5 - 521.5)
print(top, round(value, 2))
# 100 29.41
```

The independently published number is 29.5. The estimate is close, but not the original number or a guarantee of the printed decimal. With both tick picks and the bar edge perturbed by ±2px, the estimate spans 29.13–29.69. This is sensitivity to assumed coordinate error, not a statistical confidence interval.

The short example is specific to this known bar. The full study checks plot and band bounds, a unique dense component, the measured common baseline, and calibration range before giving a value. Use the half-open left/top or right/bottom pixel edge depending on direction. Never interpret a same-colored legend, floating mark, partially hidden bar or overlapping series as data. Ask for confirmation of the linear axis and correspondences; two tick coordinates cannot establish that a chart is linear or verify mistaken caller assertions. If the actual source data is available, use it.

## Test results

The [frozen cases](freeze.json) include nine actual new published source files across three agency publishers. Six contain eligible endpoints: three CDC charts, two USDA charts (explicitly downsampled to half size, under the color-query pixel cap) and one rasterized UK Department for Transport chart. The source values come from the linked CDC data tables and USDA/DfT accompanying text, not from measured bar lengths. The UK transport series includes three separate real unsupported chart controls (unmarked scale, stacked, line), and the rail chart includes a bar beyond the last marked tick; a USDA striped bar is explicitly excluded. Repeated CDC and USDA styles are correlated, not independent publishers. Sixteen authored synthetic cases supplement these; source declarations catch unsupported cases, not automatic classification.

Acceptable error = half the published rounding unit + two pixels converted to source units. The fixed ±2px sensitivity interval is separate from that threshold. All source URLs, hashes, manual picks and published values were frozen before scoring. None of the actual source URLs, pages or SHA256 values appeared in the 883 earlier tracked benchmark paths (exact-text check, not proof of institution or topic independence). Rights: [NCHS public-domain policy](https://www.cdc.gov/nchs/products/citations.htm), [USDA federal works policy](https://www.nal.usda.gov/programs/speccoll), [UK Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Original images are downloaded only locally and are not redistributed.

| Eligible real endpoints | Existing color query and OpenCV | Proposed projection |
| --- | ---: | ---: |
| CDC Data Brief 546 (4, vertical) | 4/4 | 4/4 |
| CDC Data Brief 537 (8, horizontal) | 8/8 | 8/8 |
| CDC Data Brief 559 (11, horizontal, multiple colors) | 11/11 | 11/11 |
| USDA price growth (4, vertical) | 4/4 | 4/4 |
| USDA food security (10, vertical, confidence-line overlay) | 10/10 | 0/10 |
| DfT rail (1, horizontal) | 1/1 | 1/1 |
| **Acceptable overall** | **38/38** | **28/38** |
| Recorded binary-float error < half published rounding unit | 20/38 | 14/38 |
| Published interval overlaps ±2px sensitivity | 38/38 | 30/38 |
| Wrong accepted | 0 | 7 |
| Abstained eligible | 0 | 3 |

**Rounding erratum:** the recorded binary-float comparison counts two exact half-unit ties inconsistently: CDC537-5 estimates 24.15 vs 24.2, and CDC559-9 estimates 54.25 vs 54.3. Recomputing from the archived endpoint and supplied tick coordinates using exact decimal-to-rational conversions, strict error < half-unit is 19/38 for existing components/OpenCV and 13/38 for projection; inclusive error <= half-unit is 21/38 and 15/38, respectively (two ties in each method). To reproduce, convert each frozen tick position/value, reported endpoint, published value and rounding unit via Python `Fraction(str(x))`; evaluate `abs(v0 + (v1-v0)*(edge-p0)/(p1-p0) - published)` against `rounding/2`. The actual raw binary-float receipts and primary raster/rounding acceptance (38/38 vs 28/38) are unchanged.

All methods correctly abstain on all 18 unsupported/negative cases and recover 3/3 supplemental synthetic positives. Many controls intentionally declare unsupported geometry; this tests refusal, not discovery of chart type. Direct OpenCV component and existing color-region results agree exactly on all 59 cases including errors and abstentions. The component methods' maximum error on percent charts is 0.1233 percentage point; on DfT rail it is 0.16 million journeys. Median normalized absolute error across 38 eligible endpoints is 0.104% of the calibrated axis span (max 0.411%). The projection candidate's worst error is 3.522 percentage points, caused by confidence-line ink disrupting the longitudinal occupancy criterion. The candidate missed the frozen >=90% recovery and no-material-wrong-output gates, with no added value over existing components. No speed superiority or universal numeric accuracy claim.

The [DfT Chart 2 narrative](https://www.gov.uk/government/statistics/light-rail-and-tram-statistics-england-year-ending-march-2024/light-rail-and-tram-statistics-england-year-ending-march-2024) names its largest and smallest values; those two were selected before the freeze. The former lies beyond the last marked tick on the raster, so it was refused, not used as an extra calibration anchor or extrapolated. Table 1 of the same official release also lists the six intermediate values. They were not selected for the frozen study and have not been added after scoring; the plotted bars may differ from the revised table. The frozen protocol's reference to values named in the article refers to the Chart 2 narrative, not the availability of Table 1 data. The original premeasurement hashes are retained in the verification receipt; the freeze script's explanatory rail comment was clarified after independent review without changing executable code or frozen outputs. The BLS live page was not scored: the available local Chromium launcher lacked its binary. No claimed generalization to a chart library that was not tested.

## Reproduce locally

[Protocol](PROTOCOL.md), [freeze script](freeze.py), [fixed measurement comparison](measure.py), [raw results](results.json.gz), [verification](verification.json). The frozen manifest pins the source bytes. Use optional benchmark-only PyMuPDF 1.26.6 for SVG rendering and the reported Pillow, OpenCV and NumPy versions. Download sources into a scratch directory (not the checked-out repository).

```sh
cd benchmark/calibrated-bar-evidence
python download.py /tmp/bar-sources
python freeze.py /tmp/bar-sources /tmp/bar-fixtures
# Compare freeze.json to the committed manifest.
python measure.py /tmp/bar-fixtures /tmp/bar-results.json
gzip -dc results.json.gz | cmp - /tmp/bar-results.json
```

This study is a recipe and evidence, not a change to the public API. Runtime, default outputs and dependencies are unchanged.
