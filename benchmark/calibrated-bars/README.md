# Rejected caller-calibrated bar endpoints (0.18.0 unchanged)

**Do not ship this experiment.** On nine independently published charts, 66 of 90 nonzero source values were recovered within 1% of the supplied axis range. Original-resolution connected components recovered 65 of 90 with the same inputs. The prototype also emitted a false value from white space and incorrectly accepted a real stacked chart. It missed the frozen recall, safety and incremental-value gates. No public numeric chart API, CLI or MCP tool has been added.

## What it measures

A caller supplies the plot rectangle, axis orientation and at least three numeric tick coordinates. The experiment checks that the supplied ticks fit an affine mapping, then searches from visible zero for coherent colored bands, with original-resolution pixel witnesses. No bar values, source table or expected lane centers enter the detector. A measured endpoint converts to the caller's supplied numeric scale. This does **not** prove that the ticks, axis units or chart interpretation are correct; it does not infer labels, legend, absent zero bars, hidden/offscreen values or semantic chart structure. The EIA failure below demonstrates that apparent color support is not sufficient to identify a whole bar.

Current native region geometry is deliberately generic and at 256px; it is useful for relative layout but cannot infer absolute chart values. See [the earlier synthetic chart study](../charts/README.md) and [rejected automatic traces](../plot_traces/README.md). [WebPlotDigitizer's official documentation](https://www.automeris.io/docs/digitize/) describes interactive bar calibration and color-based extraction, including grouped/stacked bars. It already offers a richer human-in-the-loop workflow. We did not benchmark its product, and make no claim of outperforming it.

## Independent source data

The [frozen protocol](PROTOCOL.md), [value and coordinate truth](freeze.json), [source document hashes](source-pages.json) and [original chart asset hashes](image-sources.json) were committed before the experiment. Plot/tick positions were read from printed axes and grid lines, not bar endpoints. Cross-axis slots and table values are evaluator-only. All nonzero source entries stay in the denominator, including values too small to occupy a full pixel; absent zero entries must not create synthetic bars.

| Family | Published chart and independent data | Origin |
|---|---|---|
| CDC/NCHS | [Data Brief 545, figures 1–2](https://www.cdc.gov/nchs/products/databriefs/db545.htm), [Data Brief 555, figure 1](https://www.cdc.gov/nchs/products/databriefs/db555.htm), their HTML data tables | Original public US government PNGs; percent |
| Statistics Canada | [Charitable giving by individuals, charts 2–4](https://www150.statcan.gc.ca/n1/pub/89-652-x/89-652-x2015008-eng.htm), accompanying data tables | Archival GIFs converted losslessly to RGB; dollars/percent. Statistics Canada, 2013 General Social Survey on Giving, Volunteering and Participating; 2004 Canada Survey of Giving, Volunteering and Participating. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence) |
| ONS | [Long-term international migration, YE December 2025, figure 11](https://www.ons.gov.uk/peoplepopulationandcommunity/populationandmigration/internationalmigration/bulletins/longterminternationalmigrationprovisional/yearendingdecember2025), downloadable same-edition CSV | Original PNG; persons; UK Open Government Licence |
| EIA | [Annual Energy Review 2011](https://www.eia.gov/totalenergy/data/annual/pdf/aer.pdf), PDF page 24, lower-left plot and separate table 1.1 on page 25, 2011 preliminary figures | Public US government PDF rendered by Poppler 26.05.0 at 144 dpi, quadrillion Btu; printed bar labels rounded to whole numbers, source table uses finer published precision |
| UK Ministry of Justice | [Justice in Numbers, updated December 18, 2026](https://assets.publishing.service.gov.uk/media/6b255c21e5a4867a05ed29b5/JiN_Pocketbook_2026-12-18.pdf), PDF pages 19 and 20 with annual tables | PDF render at 144 dpi, UK Open Government Licence. Plot rectangle restricted to last eight bars (2018–2025) with independent table values; earlier chart years not scored. The initially linked PDF redirects to this exact downloaded edition. |

Five independent source families, nine real positive charts; charts from the same publisher/renderer are correlated. Includes horizontal/vertical, grouped and signed bars. Source values may themselves be rounded, especially ONS values reported to the nearest thousand and Statistics Canada selected integer percentages; the test compares published source numbers, not unobservable underlying raw data. The EIA chart labels are rounded, so source numbers rather than labels are scored. No source image or PDF binary is redistributed here. Original sources and license links identify all externally supplied content; an OWID CC BY chart with no numeric axis ticks is an unsupported negative, not counted as a calibrated positive. The initial exploratory source acquisition included additional images not selected as frozen cases; selection preceded the implementation.

## Results

Correct means a one-to-one cross-axis slot match and absolute error no greater than 1% of the supplied numeric tick range. All real nonzero source values count, not just emitted values. The table gives correct/total; unmatched or rejected values are not correct.

| Published chart | Candidate | Native region geometry + supplied anchors | Original-res quantized connected components + same anchors |
|---|---:|---:|---:|
| CDC 545 Figure 1 | 4/4 | 0/4 | 4/4 |
| CDC 545 Figure 2 | 12/12 | 9/12 | 12/12 |
| CDC 555 Figure 1 | 11/11 | 9/11 | 10/11 |
| StatCan Chart 2 signed | 13/20 | 0/20 | 13/20 |
| StatCan Chart 3 grouped | 10/10 | 2/10 | 10/10 |
| ONS Figure 11 grouped | 12/13 | 0/13 | 12/13 |
| EIA Overview 2011 | 4/4 | 1/4 | 4/4 |
| Justice civil judgments | 0/8 | 0/8 | 0/8 |
| Justice family disposals | 0/8 | 0/8 | 0/8 |
| **Total** | **66/90 (73.33%)** | **21/90 (23.33%)** | **65/90 (72.22%)** |

Native baseline is an experimental calibrated adaptation of existing 256px region geometry on the supplied plot, not an existing public value extractor. Original-resolution connected components is the strong baseline, with the same calibration and plot. Candidate precision 66/67 (98.51%); native 21/31, strong baseline 65/67. Candidate: 24 missing, one extra, zero wrong matched (>1% range), zero gross matched (>3% range). Strong baseline: 25 missing, two extra, no wrong/gross matched. Native: 59 missing, ten wrong matched, no extras/gross. Candidate has only one more correct value than strong baseline, and all of that gain is in CDC. Leaving out CDC yields 39/63 correct (61.90%) for both candidate and strong baseline.

Mean absolute error among emitted matched values (normalized to supplied range): candidate **0.135407%**, native **0.721943%**, strong baseline **0.137415%**, only ~1.46% lower than the strong baseline. Compare on the reported matched subsets, not as full-chart error. Candidate maximum matched error 0.6962% on ONS Chinese study-related 42,000 → 41,582.28 with rounded published values. Mean absolute errors in source units are CDC 0.0120 percentage points across 27 matches; StatCan signed chart 3.1922 dollars across 13 and grouped chart 0.1153 percentage points across ten; ONS 139.24 persons across 12; EIA 0.1240 quadrillion Btu across four. Justice has no valid matches. These are not exact recovered source values to the decimal precision printed in the raw JSON.

For one inspectable positive, CDC 545 Figure 1 uses the visible 0, 15 and 35 ticks. The table truth is [31.7, 25.2, 7.7, 6.7]%; the candidate measured [31.704, 25.185, 7.704, 6.667]% from endpoints at y=[134, 222, 458, 472] pixels, respectively, with four witnessed source rectangles. See the raw records; no OCR reading or automatic axis calibration is credited.

### False claims and missing data

- The real EIA stacked chart (upper-right on page 24) incorrectly produced two values of about 41.95. White labels inside the bars interrupted the blue color run before the actual segment end, and the continuation test missed the stack. This is a genuine false accept on an unsupported chart, not a partial success.
- The Justice plots have unusually high bar coverage. Dominant color became the dark fill instead of background. Civil judgments abstained at the plot boundary; family disposals falsely reported the white gap centered at x=697.5 as a bar of 248,166.2. It is unmatched and an extra.
- StatCan Chart 2 missed seven small red signed values (-1, 8, -13, -16, -1, -13, 18), including actual sub-pixel bars. No invented zeros. The ONS 1,000-person bar was too short for the five-pixel support threshold, and two source zero slots were correctly not emitted.
- The other real negatives (StatCan stacked, EIA line plot, OWID no calibration ticks) abstained. Thus 3/4 real unsupported controls abstained, not 4/4.
- All eight controlled positives, 40/40 values within 1% (floating-point arithmetic residual only), exact seeded geometry. All twelve controlled negative plots (stacked, line, scatter, blank, nonlinear ticks, clipped endpoint, each orientation) abstained. These synthetic controls were insufficient to capture real in-bar text and dominant chart-fill failure.

### Gate decision

Five source families and nine positives: pass. Four source groups over 70%: pass (CDC 27/27, StatCan 23/30, ONS 12/13, EIA 4/4; Justice 0/16). Overall ≥80% recall: **fail (73.33%)**. ≥98% precision: pass (98.51%), but zero extra claims: **fail (1)**. Leave strongest family out ≥75%: **fail (61.90%)**. Real negative abstention: **fail (EIA stacked)**. Strong-baseline meaningful improvement ≥5 percentage points or ≥30% MAE with no coverage loss: **fail (+1.11 points, ~1.46% MAE reduction)**. Controlled gate and ≤3 s runtime: pass. No gate relaxation or detector retuning followed. No release.

Median candidate time 0.0115s, max 0.0669s across 33 cases, excluding decode, one host; Python 3.12.16, NumPy 2.5.5, OpenCV 4.14.0.94, Pillow 13.0.0. No new dependency, training or OCR/model calls. Future work needs measured background/foreground contrast anchored outside bars, bar-end evidence robust to in-bar text and explicit stack detection, on fresh independent sources rather than this exposed set.

## Reproduce

Use a fresh scratch directory, copy the benchmark scripts and the committed manifests, download the exact original source bytes with `acquire.py` and `images.py`; compare to the committed manifests. `rebuild-raster.py` checks hashes and renders official PDF pages with Poppler 26.05.0 and converts GIF to RGB. Run `freeze.py` in scratch only to regenerate controlled images and compare the frozen manifest, not revise truth. Evaluate `measure.py` with the original 0.18.0 package and `candidate.py`. The first evaluator invocation stopped before printing a record because NumPy `int64` was not JSON serializable; the sole follow-up changed JSON scalar serialization, not thresholds, scoring or candidate. The second invocation completed all 33 records. Compare structured results, not machine-dependent timing. Concatenate `results-*.jsonl` in lexical order. SHA-256 of original complete raw results: `380383782029265ee987b131a35a297682ff3a2e01645a25c66bba11b895b391`.

Verification: full existing suite 488 passed (one environment/plugin warning). Archive and baseline wheels have all 40 members byte-identical (ZIP timestamps differ). Installed 0.18.0 native baseline plus experimental benchmark code replayed all 33 structured result records exactly, ignoring timing. Actual installed Python, CLI and MCP stdio JSON outputs agreed on the CDC Figure 1 stats/regions descriptor and were byte-identical before/after archive. Wheel SHA-256 archive `e7b3787bdc5f1b0da2a49d53fa864e9c7ce4dcf578ed00aee72076184eb1e465`, baseline `4e95089ca231215bbeb67a523aba3766eed066ed7a6bcc799f1a7062e0b6394e`. No runtime, dependency, default or version change.
