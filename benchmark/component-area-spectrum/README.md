# Component sizes: keep the direct recipe

**Decision: no new API.** Native color regions already count every
8-connected group of explicitly matched RGB8 pixels. At more than 128
eligible groups, they withhold boxes, not counts. A compact size spectrum
or largest-N preview would fill a real output gap, but this study did
not establish an adopter workflow that needs another tool.

## What happened

Frozen 19 plans: all exact selected-color component counts, threshold
counts, available boxes and independent scalar or analytic area truth
agree. Two large synthetic cases use literal known geometry instead of
building a million Python objects. Thresholds 1,2,4,8,16,32,64,128 were
fixed before scoring; last bin ends at the native 4-million-pixel limit.
No tuning or new cohort followed.

| Input | Exact components | Full first-query boxes? |
|---|---:|---|
| Published 1000-dot illustration, 1024px | 1,000 | No |
| Same illustration, 256px | 62 | Yes |
| Published scatter plot | 11 | Yes |
| GNU Unifont bitmap charts 0000 / 0004 | 3,775 / 2,122 | No |
| Vega chart thumbnail, chosen exact color | 0 | Empty, complete |
| 8 human-authored BBBC039 masks, first sorted examples | 29–127 | All yes |
| 4M synthetic isolated pixels / solid | 1,000,000 / 1 | No / yes |
| Missing / transparent-black / diagonal-near controls | 0 / 1 / 2 | Yes |

The 1000 dots illustrate resolution dependence: 256px yields only 62
exact-black groups despite the same source artwork. Groups are not
glyphs, cells, points, objects, or physical quantities. Eight mask
annotations are from one dataset, not eight independent source families;
selected red=1 label pixels are not a biological cell count. The chart's
exact selected RGB may change through alpha/matting and antialiasing;
zero exact RGB does not mean zero plotted marks.

The fixed 8-threshold batch gives all **component counts per bin** by
subtracting cumulative counts. Pixel sums per bin can be calculated
directly when the full group list is returned. In both Unifont pages only
4/8 pixel sums were straightforwardly reconstructible from this fixed
batch, using available complete lists, one-pixel size bins and the global
sum when only one bin was unknown. This is not proof that another adaptive
recipe or integer constraints cannot recover more. The same fixed queries
expose largest 8 witnesses for one of two font pages but not the
equal-size/tied 1000 dots. Direct CCL exposes exact bounded largest 8
with a fixed tie order in all cases.

All eight actual masks are below the cap; one existing call supplies
every group (4,121–16,369 JSON bytes before protocol wrapping). For these,
the 8-query workload is unnecessary. The font cases have compact
experimental payloads of 349/350 bytes compared to 3,594/4,207 bytes for
the eight-query response array; a single existing cap reply is only
419/420 bytes but lacks distribution. These are JSON bytes, not model
tokens, and the compact projection is not a proposed wire schema.

Single-machine one-pass timings are mixed, not a speed claim. On the max
fragmentation synthetic case direct CCL + histogram/top sort took
333 ms, repeated library batch 310 ms and subsequent single query 139
ms. On the solid 4M control direct took 261 ms, repeated batch 9.43 s,
single existing query 1.15 s. The batch deliberately splits work to
respect the existing 8M aggregate cap: four requests for both 4M
controls. It is not a fair default-workload comparison with one direct
query. The single query is sufficient for the solid case. No resource
or runtime change is proposed.

## Recipe when a caller really needs the distribution

Use an already-verified native opaque RGB8 PNG raster and explicit color
of interest, or the caller's documented white-matte proxy. Do not silently
convert high-depth or unknown alpha/format input. Native BlindSight's
normal [color contract](../../docs/reference/color-regions.md) is unchanged.

```python
import cv2
import numpy as np
from PIL import Image

# Explicitly verified RGB8 still raster, known native coordinates.
with Image.open("mask.png") as image:
    assert image.mode == "RGB"
    rgb = np.asarray(image)
mask = np.all(rgb == [1, 0, 0], axis=2).astype("uint8")
n, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
area = stats[1:, cv2.CC_STAT_AREA]   # exclude the background
edges = [1, 2, 4, 8, 16, 32, 64, 128, 4_000_001]
for lo, hi in zip(edges, edges[1:]):
    selected = area[(area >= lo) & (area < hi)]
    print(lo, hi, len(selected), int(selected.sum(dtype=np.int64)))
```

The direct method owns its resource policy; it is not protected by
BlindSight source limits. Keep a checked pixel cap; do not export every
component dictionary. The area and geometry describe matching pixels only.

## Reproduce

- Exact promoted BlindSight 0.48.0 ef46364dfa6f6ed5bebda1f3c2d52072f56ebdc7.
- Python 3.12.16, Pillow 13.0.0, NumPy 2.5.5, OpenCV 4.14.0;
  measure.py set OpenCV to one thread process-wide, for both direct and
  library batch measurements. The subsequent single.py run used the
  environment default threading and a different workload; timings are
  illustrative, not a matched performance comparison. Installed library
  unchanged.
- [Pre-engine protocol](prospective.md), [freeze](freeze.json)
  SHA256 c2a8daddf23fb93e76fdef660d26d1e70ec869e324d603cfcf1c2f545f9ae618,
  [all primary receipts](results.json) and [fair single-query
  follow-up](single-receipts.json). The latter used the identical freeze.
- Retrieve named source files into sources/ from exact URLs and verify
  hashes in freeze. SVG originals:
  [1000 black dots](https://commons.wikimedia.org/wiki/File:1000_black_dots.svg)
  (Hunsvotti, CC BY 4.0) and
  [scatter figure](https://commons.wikimedia.org/wiki/File:A_scatter_plot_without_missing_categories.svg)
  (Smallman12q, CC0). Render Inkscape with opaque white background and
  widths 1024, 256, and 1728 respectively, save to
  raster/dots-1024.png, raster/dots-256.png, raster/scatter-1728.png.
  Exact SVG and rendered raster hashes are recorded. A changed rendering
  must be declared as such.
- Original [GNU Unifont](https://unifoundry.com/unifont/) public bitmap
  charts 0000 and 0004 (OFL 1.1/GPL 2+ font notices); [BBBC039](https://bbbc.broadinstitute.org/BBBC039)
  actual human-annotated masks, Caicedo et al. 2018 CC0 (Broad Bioimage
  Benchmark Collection, Ljosa et al. 2012); [Vega chart thumbnail](https://vega.github.io/vega/examples/labeled-scatter-plot/)
  (Vega project BSD-3-Clause; underlying dataset rights not inferred).
  No third-party images, SVGs, fonts or dataset files are redistributed.
- Run python freeze.py then verify exact freeze SHA above; run
  python measure.py and python single.py with installed library.
  Fixture selection by sorted archive member names is fixed in the
  freeze. Synthetic controls regenerate deterministically. No additional
  runtime dependency.
