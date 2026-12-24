# Line-chart evidence, not chart reconstruction

This study extends the earlier [rectangle-chart benchmark](../charts/README.md)
with sparse colored strokes and disconnected markers. It is **report-only**.
Blindsight remains 0.7.4. There is no line-chart parser, series/legend
association, inferred missing samples, or estimated original numeric values.

## What the current runtime yields

We ran the actual public API on 24 fixtures (20 original synthetic images
and 4 real USGS line charts), using stats, OCR, colors, regions, structure
and shapes; derived layout is archived when available. Faces and EXIF are
not run. The module contract has no sampled line trajectory output.
Structure returns orientation flags, not a line's endpoints or path.
Shapes can return the surrounding rectangular frame rather than individual
data marks. Even on the synthetic blank plot every run reported horizontal
and vertical structure. On all 24 images, the only two with nonbackground
regions within RGB distance 70 of the specified target color were the two
broad filled-band controls (one per split). Thin stroke and isolated-marker
evidence does not survive the existing 256-side quantization, morphology and
region area filters in this set. That is consistent with the existing
contract and not a negative verdict about all color, OCR or region evidence.

## Controlled conditional probe

We froze the [protocol](PROTOCOL.md), manifest (artist geometry and manually
judged real positions), image hashes, and a non-production probe before any
extraction. The fixed probe takes a **caller-specified** rectangular region,
RGB target and image column. At that column, it measures only a contiguous
run of target-like pixels, returning its midpoint or abstaining on no
match, multiple runs, thick spans or monochrome target. No continuity or
semantic promise follows from one column. These are pixel-coordinate
samples in this experimental archive, not a public schema; a production
descriptor would need normalized geometry. It receives hints the actual
extractor does not have, so this is not a comparison of automatic chart
recognition accuracies.

| Split / subset | Unique samples agreeing with frozen labels | Mismatch | Abstained | Ambiguous/absent controls without emitted midpoint |
|---|---:|---:|---:|---:|
| Development synthetic | 44/44 | 0 | 0 | 26/26 |
| Confirmation synthetic | 44/44 | 0 | 0 | 26/26 |
| Development real | 4/11 | 1 | 6 | none |
| Confirmation real | 9/12 | 3 | 0 | none |

Seven unique samples per synthetic split are an intentional **identical-raster**
decorative counterpart to a chart (same PNG bytes). Counting each raster once
leaves 37/37 unique synthetic agreements per split. The semantic label
"chart" is unknowable from these pixels alone. Multi-run, gap, broad fill,
blank and isolated-marker gaps do not emit midpoints on these 52 combined
synthetic query controls. This does not establish a false-positive rate on
ordinary real-world images.

Four real charts are individually marked public domain by the agency:
[water quality](https://www.usgs.gov/media/images/water-quality-hydrograph),
[Smith Valley](https://www.usgs.gov/media/images/smith-valley-water-level-decline),
[streamflow comparison](https://www.usgs.gov/media/images/streamflow-comparison-graph),
and [baseflow calibration](https://www.usgs.gov/media/images/baseflow-forecast-tool-example-calibration-hydrograph).
Exact rendition URLs, authorship credits, source SHA256 and visually
annotated preview coordinates are in [sources.json](sources.json). The
development and confirmation sets have distinct charts; the latter includes
a log-axis plot and an example with two panels (query constrained to one
panel). Real y labels are deliberately approximate visual transcriptions,
with 13 preview-pixel tolerance scaled to original dimensions. They are not
independently digitized reference trajectories. Five of six real
development abstentions are from the explicitly unsupported monochrome
Smith Valley chart.

Four real sample midpoints disagree with their frozen coarse labels (water
development x=210; stream confirmation x=656; baseflow confirmation x=960
and 2211, all original image coordinates). They are visible in
[summary.json](summary.json); the disagreement may include coarse annotation
error, especially on steep curves and overlapping traces. The labels were
not revised after seeing the probe. Do not characterize these as measured
numeric errors, WER, general data-recovery accuracy, or a verified
improvement over a supported line-chart feature.

## Decision and next prerequisite

A caller-directed color-run sampler can yield useful **conditional**
image-space evidence on simple clean traces. It needs separate evidence
for a reliable caller contract: correct ROI, palette selection and sample
placement rather than implicit chart recognition; a much broader real
holdout (monochrome, faint/anti-aliased, gradients, dense crossings, legend
swatches, decorative marks, aspect variants and occlusions), independently
reviewed geometric labels, and fail-closed behavior on ambiguous runs. It
cannot tell apart a decorative stroke and the same stroke in a chart, or
recover numeric values without verified axes and scale. No safe general
runtime correction is justified from the oracle-assisted synthetic result.
Keep the current default and schema unchanged; a later optional caller
query may be useful if its contract and real evidence are established.

## Reproduce

CPython 3.12.16, NumPy 2.3.5, Pillow 13.0.0, OpenCV 4.14.0.94, local
Tesseract installed. Source images are downloaded only into scratch or
verified against the input SHA256 if already there. The PNG normalization
and original generation depend on Pillow version; image files are never
committed. No source metadata values are examined.

```sh
work="$(mktemp -d)"
python benchmark/line_samples/probe.py prepare "$work"
cmp "$work/manifest.json" benchmark/line_samples/manifest.json
OMP_THREAD_LIMIT=1 OPENBLAS_NUM_THREADS=1 python benchmark/line_samples/probe.py dev "$work" "$work/dev.json"
OMP_THREAD_LIMIT=1 OPENBLAS_NUM_THREADS=1 python benchmark/line_samples/probe.py confirm "$work" "$work/confirm.json"
python benchmark/line_samples/summarize.py
```

Compare actual raw JSON excluding `wall_ms`. One wall time per baseline
extract on shared hardware is not a speed benchmark and excludes the
conditional probe and serialization. Freeze commit chronology is recorded
in the branch ancestry, not independently time-attested. No runtime,
dependency, public test or version update. The existing suite passed 276/276 tests (one unrelated pytest plugin
deprecation warning). A second preparation regenerated all 24 fixture hashes
and the manifest exactly, including the intentional same-raster pairs.
Raw descriptor archives are stored as compact JSON; compare parsed objects
excluding wall_ms, not indentation.
