# Automatic plot traces: promising geometry, not yet a module

**Decision: keep Blindsight 0.10.1 unchanged.** Two independent confirmation gates failed. We did obtain a useful result on a real public chart: the experimental detector received only the image of U.S. historical population, recovered all 19 fixed sample positions, and matched the original vector path to a median absolute vertical error of **0.61 pixel** (maximum 0.95 pixel) at 960×560. It also found one thin colored run in 744 of 748 interior columns. That does not validate other chart styles, numeric values, or a production API.

[Actual public chart and source](https://commons.wikimedia.org/wiki/File:U.S._Historical_Population.svg) (Douglas Perkins, US Census data, CC0). Its independently available SVG supplied the scoring geometry; the detector never opened the vector source, read the chart labels, or received the plot coordinates. For example, measured image position (238.5, 478.5) matched source path y=479.128 at that x. This is a visible raster stroke, not an inferred population value.

## What we tried

The [previous line study](../line_samples/README.md) required a caller-supplied region, color and x position; its real confirmation was 9/12 coarse visual matches. The current 0.10.1 baseline has no sampled trajectory contract. The experiment attempts to find a substantial visible neutral left and bottom axis-like stroke, select one dominant thin chromatic trace, and return 19 fixed x samples with actual ink witnesses. It reports full-column support and leaves missing, thick or multi-run columns unmeasured. No interpolation, original data recovery, inferred numeric axes or series/legend identity. No new dependencies or model downloads.

A full rectangle is not required. Two edge strokes are the measured extent; no implied top/right side or chart classification. A decoration drawn with those same pixels may satisfy the geometry. The method intentionally abstains on borderless, dark, filled and competing-color cases, and may miss valid charts. A second black trace can coexist with a colored trace; the geometry is not a reliable count of semantic series.

First candidate: long neutral strips with shared ink at the corner; hue grouping and a unique, thin contiguous chromatic run. A development failure joined two panels through residual bottom ink; a full-height adjacent-divider gutter check fixed that exposed failure.

Second candidate: join only separately long neutral strips with aligned transverse bounds, up to four missing working pixels, and at least 95% actual directional support. Record support count and largest gap; accept physically adjacent diagonal corner ink and modest tick overshoot. Keep the original chromatic ambiguity limits. A broader morphological closing attempt was rejected in development because it extended the axis into text and reintroduced the panel error. Never fill missing trace pixels.

## Results

The [first protocol](PROTOCOL.md), [first frozen manifest](manifest.json) and [second frozen protocol](SECOND_TRIAL.md) with [fresh public manifest](manifest2.json) precede their corresponding implementations in the local investigation. The report-only branch preserves the two freeze manifests separately; exact experimental source is archived as [v1.patch](v1.patch) and [v2.patch](v2.patch). The remote branch contains benchmark artifacts only, not the experimental module. On the first trial, the overall results must not be represented as an automatic-vs-oracle accuracy comparison.

| Set | First candidate | Second candidate |
|---|---|---|
| Development synthetic (7 positive, 11 negative) | 7/7 positive, 11/11 abstained | Same |
| Confirmation synthetic (7 positive, 11 negative) | 7/7 positive, 11/11 abstained | Same, retrospective |
| Original public development (1 positive) | Rain 7/9 coarse matches | Same, retrospective |
| Original public confirmation (5 positive) | 1/5 passed (Watertown) | 2/5 passed (Watertown and reserves), retrospective |
| Original public confirmation (7 unsupported / negative) | 7/7 abstained | Same, retrospective |
| Known repository controls (5) | 5/5 abstained | Same, retrospective |
| Fresh public second confirmation (3 positive, 5 unsupported / negative) | Not run | 1/3 passed; 5/5 abstained |

All 14 synthetic positive scenes met their frozen gate in both trials: 260/262 eligible sample positions correct, two unmeasured JPEG columns, no incorrect emitted position, no emitted sample in the four deliberate gap columns. The three Yellowstone charts are the same plotting family; rain was development, daily and geyser confirmation. They are not three independently produced plotting styles. The old probe charts were not reused.

| Public positive | Trial 1 | Trial 2 (old inputs exposed) |
|---|---|---|
| USGS rain | 7/9 coarse labels, 1 mismatch, 1 unmeasured | Same |
| USGS daily temperature | no measured corner | 6/9, 3 mismatches; does not pass |
| USGS geyser | abstain, too many ambiguous runs | Same (66.2% unique; 25.2% ambiguous) |
| Pakistan reserves, original Gnuplot SVG truth | abstain, shortened axis | 18/19, one unmeasured, median 0.277 px, max 1.781 px; retrospective |
| Watertown population | 9/9 coarse labels | Same |
| US trade | no measured corner | 4/9, 5 unmeasured; does not pass |

The reserves trace crossed its left rule, obscuring four neutral pixels. Joining independent long runs recovered the complete extent. The daily chart used diagonally adjacent thin axis endpoints. Its remaining mismatches are kept exactly as frozen, even though the labels were coarse. The trade chart had a six-pixel tick extension and colored marker interruptions. Neither its emitted points nor the reserves retrospective results count as a new independent validation.

Fresh second confirmation (no tuning after these results):

- Matplotlib U.S. historical population: all 19 compared to original SVG geometry. Mean 0.509 px, median 0.611 px, maximum 0.947 px. Axis-box errors [0, 1, 1, 0] original pixels.
- Gnuplot Aub population: no corner reported. Its actual horizontal and vertical strips have 13–14-pixel tick overhangs; the fixed tolerance was six. It has a separately preserved SVG path for truth, but no measured samples to score.
- Orania: abstained because 17.2% of columns contained multiple or overly thick same-color runs (threshold 16%). The image has a visible line and detached same-color marks. Guessing which mark belongs to the line is not justified.
- Five controls (album, Iceland, console sales, Potsdam and Wikipedia edits): no trace. Three Gnuplot transparent renditions were explicitly white-composited, not hidden raster edits; original and derived SHA256 are frozen, with reproducible alpha compositing. All original source descriptions are in [sources](sources.json) and [fresh source records](holdout2.json). Source binaries are not committed.

The first gate required a useful fresh real result in at least two styles. The second required independently validated vector results from two distinct styles. Only Matplotlib passed the second gate. No threshold relaxation or additional detector tuning followed. Zero false reported traces on these controls is not a general false-positive rate; the controls are small and selected to challenge this contract.

## Evidence and costs

The first exact development and confirmation results are [v1 dev](v1-dev.json) and [v1 confirmation](v1-confirm.json). The second candidate is recorded as [v2 dev](v2-dev.json), [v2 retrospective confirmation](v2-confirm.json) and [v2 fresh public holdout](v2-holdout2.json). Each includes per-case raw detector geometry, reason, score and timing. First-trial archives omit filesystem-dependent source strings and hashes; the data and frozen labels are unchanged. The first development renderer had an extra indentation level removed before confirmation, so its text byte measurement is not an exact replay claim. The second archive also includes portable hashes of prior/default text and JSON with the source field normalized.

All 54 first-trial same-path baseline/candidate comparisons, and 62 second-trial comparisons, checked exact prior explicit (containment, structure, regions, shapes) and default JSON/text pairs, i.e. 464 actual equality checks. Original output content remained unchanged. The candidate's post-hoc witness audit independently checked 80 neutral strip support records and all 366 observed V2 sample runs against the raster, including actual chromatic eligibility and no filled gaps. This proves the reported runs are ink, not that they convey the intended series.

On a single shared host, V2 median candidate extraction (three runs) was 68.6 ms on development, 67.7 ms on retrospective confirmation and 152.2 ms on the eight fresh inputs. These include image decode and the new module only, not serialization or old modules. Baseline timing is for four different modules and one run, so it is not a speed comparison. Timing, rendering and OCR depend on machine and versions. Python 3.12.16, NumPy 2.5.5, Pillow 13.0.0, OpenCV 4.14.0, Tesseract 5.5.0, no model downloads. Pillow warned on palette transparency; no runtime behavior changed. All 398 existing tests passed in the experimental candidate and in the final unchanged source. A scratch wheel (0.10.1, experimental only, never published) passed actual installed API, CLI and MCP stdio text and JSON comparison for all eight fresh chart images. Its SHA256 was 551cdea71e54d3c2f62df1da5a2c3a5396ef6c84f2697d2575f147ecb3567302 (wheel build timestamps vary); existing setuptools license-table warning remained.

## Reproduce safely

Start from this report-only branch. Use an isolated worktree for the baseline and a separate worktree for the experimental patch. Never apply this to a production checkout. Requires the project's existing Python dependencies and Tesseract for default descriptor parity. Source downloads are the explicitly licensed URLs and are checked against full hashes; changes fail, rather than silently substituting a different image.

```bash
root="$(pwd)"
work="$(mktemp -d)"
git worktree add --detach "$work/base" 1d587fc6625110def06ab45e6b3e67ec2e786d00
git worktree add --detach "$work/experiment" HEAD
python benchmark/plot_traces/prepare.py "$work/images" --download
python benchmark/plot_traces/prepare_holdout2.py "$work/images" --download
cmp "$work/images/manifest.json" benchmark/plot_traces/manifest.json
cmp "$work/images/manifest2.json" benchmark/plot_traces/manifest2.json

cd "$work/experiment"
git apply benchmark/plot_traces/v2.patch
OMP_THREAD_LIMIT=1 OPENBLAS_NUM_THREADS=1 python benchmark/plot_traces/score.py "$work/images" "$work/base" dev "$work/v2-dev.json"
OMP_THREAD_LIMIT=1 OPENBLAS_NUM_THREADS=1 python benchmark/plot_traces/score.py "$work/images" "$work/base" confirm "$work/v2-confirm.json"
OMP_THREAD_LIMIT=1 OPENBLAS_NUM_THREADS=1 python benchmark/plot_traces/score.py "$work/images" "$work/base" holdout2 "$work/v2-holdout2.json"
python benchmark/plot_traces/audit_witness.py "$work/images" "$work"/v2-*.json
```

For V1, use a different clean experiment worktree and apply `v1.patch`; run only dev and confirm. V1 patch SHA256 `b31559ffc23ce865ca8413784e0d1772b9c083dc35bee4d387f7c5f21b52b46c`; V2 patch SHA256 `84be28e9145043892fc6501cdd0c335e0966926b6e9be75d17d6b1c0119a7cf0`. Compare per-case data and scores rather than runtime bytes or indentation; the V1 development byte count reflects an older renderer indentation. The final scorer removed a redundant `pass_` alias in first-trial path scores; compare `pass`.

For an actual installed V2 check, build an isolated wheel with `pip wheel --no-deps --no-build-isolation -w "$work/wheel" .` from the experimental checkout and install it only into a disposable separate environment (`pip install --no-deps --target "$work/installed" "$work/wheel/"*.whl`), reusing existing dependency environment. Do not publish: package version is intentionally unchanged for the rejected experiment.

## Future prerequisite

Do not keep tuning on these exposed charts. A new independent proposal needs a wider known-source corpus across plotting packages and unlabeled formats, with independently frozen original SVG paths or actual source data; axis stroke endpoints/ticks, gaps and overlaps must have inspectable evidence. A calibrated numeric layer would separately need verified ticks, units and scale (including non-linear/reversed scales); interpolation between measured pixels is not original data. In the meantime the existing region, OCR and structure signals remain the supported behavior. The experiment demonstrates a useful measured primitive without falsely shipping a general chart parser.
