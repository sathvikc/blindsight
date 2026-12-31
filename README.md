# Blindsight

Get measurements from an image as text or JSON. Run Blindsight locally from Python, the command line or an MCP client. It can locate colors and compare image regions. Add OCR to read printed text. It cannot tell you what a scene means or who is in a photo.

## Example

Is there a path from the first box to the last?

![Three boxes joined by arrows inside two frames](https://raw.githubusercontent.com/sathvikc/blindsight/f7c2113ecd1b70df1c857b9a4dd444d8300f907e/examples/scoped-diagram/whole.png)

```python
from blindsight import extract

drawing = extract("examples/scoped-diagram/whole.png", modules=["scoped_diagram"])
print(drawing.scoped_diagram_path(1, 0, 2))
# {'frames': [0, 1], 'links': [0, 1]}
```

Cut one stroke and the same query returns `None`. [Try both drawings](https://github.com/sathvikc/blindsight/blob/f7c2113ecd1b70df1c857b9a4dd444d8300f907e/examples/scoped-diagram/README.md) or [see eight images beside their actual results](https://github.com/sathvikc/blindsight/blob/f7c2113ecd1b70df1c857b9a4dd444d8300f907e/examples/SHOWCASE.md#image-to-measured-data). This example measures a particular kind of diagram, not arbitrary arrows or flowcharts.

<a id="run-it-from-anywhere-recommended-for-just-using-the-cli"></a>
<a id="quick-run-no-install"></a>
<a id="editable-install-working-on-blindsight-itself"></a>
<a id="ocrs-system-dependency"></a>

## Install

From a source checkout, with Python 3.10 or later. Use a fresh environment. The package currently named `blindsight` on PyPI is unrelated; do not use `pip install blindsight` for this project.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install .
blindsight examples/scoped-diagram/whole.png -m scoped_diagram -f json
```

For a closer look at original image pixels, add `--crop 0.1 0.2 0.8 0.9` (Python: `extract(..., crop=(0.1, 0.2, 0.8, 0.9))`). Edges are normalized to the analyzed source raster; the result records the actual crop boundaries.

The example images live in the repository, not the wheel. The base package uses NumPy, Pillow and `opencv-python`. No GPU, desktop window or hosted model is required, but on minimal Linux systems the OpenCV wheel may need shared libraries such as `libGL.so.1`. For OCR, install `.[ocr]` plus system Tesseract. For the optional ZXing barcode reader, install `.[codes]`. [Installation options](https://github.com/sathvikc/blindsight/blob/b8fc86463a83180508747148a9ec7e641aed3e31/docs/guides/installation.md).

Building from source? Your installer normally supplies the build tools. For an offline or `--no-build-isolation` build, provide setuptools 77.0.3 or newer. Installing a wheel does not require setuptools.

## What can I check?

| Question | Start here |
|---|---|
| How many row and column bands make up a visible grid? | [Grid estimates without reading cells](https://github.com/sathvikc/blindsight/blob/b8fc86463a83180508747148a9ec7e641aed3e31/docs/reference/modules.md#grid-geometry-without-ocr) (existing rough geometry; skip only table OCR) |
| Where are these known words? | [Locate known text](https://github.com/sathvikc/blindsight/blob/b8fc86463a83180508747148a9ec7e641aed3e31/docs/reference/text-locations.md) with bounded OCR candidates and word boxes; batch several strings or request installed OCR languages. |
| What text or code was read, and where? | [OCR, codes and their limits](https://github.com/sathvikc/blindsight/blob/b8fc86463a83180508747148a9ec7e641aed3e31/docs/reference/reading-images.md) |
| Which exact RGB samples occur in a known region? | [Measure actual color counts](https://github.com/sathvikc/blindsight/blob/b8fc86463a83180508747148a9ec7e641aed3e31/docs/reference/color-palette.md) (literal decoded colors and omitted tail) |
| Which color appears in this region? | [Measure local color](https://github.com/sathvikc/blindsight/blob/b8fc86463a83180508747148a9ec7e641aed3e31/docs/reference/color-regions.md); [experimental coarse color grid](https://github.com/sathvikc/blindsight/blob/b8fc86463a83180508747148a9ec7e641aed3e31/docs/reference/indexed-color.md) |
| Where does a known color cross selected rows or columns? | [Measure color runs](https://github.com/sathvikc/blindsight/blob/b8fc86463a83180508747148a9ec7e641aed3e31/docs/reference/color-runs.md) (native pixel intervals, no interpolation) |
| Are selected pixels connected through a known color? | [Measure color connectivity](https://github.com/sathvikc/blindsight/blob/b8fc86463a83180508747148a9ec7e641aed3e31/docs/reference/color-connectivity.md) (literal matching pixel membership) |
| Does this screenshot contain a patch? Where do two screenshots overlap or differ? | [Locate an image](https://github.com/sathvikc/blindsight/blob/b8fc86463a83180508747148a9ec7e641aed3e31/docs/reference/image-location.md), [find appearance or exact patches](https://github.com/sathvikc/blindsight/blob/b8fc86463a83180508747148a9ec7e641aed3e31/docs/reference/image-occurrences.md), [measure overlap](https://github.com/sathvikc/blindsight/blob/b8fc86463a83180508747148a9ec7e641aed3e31/docs/reference/viewport-overlap.md) or [compare changes](https://github.com/sathvikc/blindsight/blob/b8fc86463a83180508747148a9ec7e641aed3e31/docs/reference/image-changes.md) |
| Which pixels or full 16-bit grayscale samples changed at known matching coordinates? | [Exact pixel changes](https://github.com/sathvikc/blindsight/blob/b8fc86463a83180508747148a9ec7e641aed3e31/docs/reference/pixel-changes.md) (exact by default, explicit 4K ROI or RGB8 tolerance; no alignment) |
| Where are the page corners or the marks inside small outlines? | [Page outline](https://github.com/sathvikc/blindsight/blob/b8fc86463a83180508747148a9ec7e641aed3e31/docs/reference/page-outline.md) and [outline marks](https://github.com/sathvikc/blindsight/blob/b8fc86463a83180508747148a9ec7e641aed3e31/docs/reference/control-marks.md) |
| Which shapes touch or connect? | [Diagram geometry](https://github.com/sathvikc/blindsight/blob/b8fc86463a83180508747148a9ec7e641aed3e31/docs/reference/geometry.md) |
| Which pixels were actually measured? | [Orientation, animation, transparency and color profiles](https://github.com/sathvikc/blindsight/blob/b8fc86463a83180508747148a9ec7e641aed3e31/docs/reference/reading-images.md); [select a TIFF page](https://github.com/sathvikc/blindsight/blob/b8fc86463a83180508747148a9ec7e641aed3e31/docs/reference/tiff-pages.md) |

A missing result is not proof that nothing is there. For example, the diagram method recovered 14 of 15 synthetic positive routes, but it did not improve the positive results on the public-image set. [Measurements and misses](https://github.com/sathvikc/blindsight/blob/f7c2113ecd1b70df1c857b9a4dd444d8300f907e/benchmark/scoped_diagrams/README.md).

<a id="start-with-the-question"></a>
<a id="usage"></a>
<a id="command-line"></a>
<a id="library"></a>
<a id="output-budgets-and-crop-coordinates"></a>
<a id="full-descriptor-example"></a>
<a id="mcp-server--give-any-text-only-model-sight"></a>
<a id="follow-a-route-through-a-diagram"></a>
<a id="find-nested-rectangular-enclosures"></a>
<a id="follow-a-route-inside-a-frame-experimental"></a>
<a id="read-a-code"></a>
<a id="locate-words-in-dense-documents"></a>
<a id="ordinary-photographs-and-diagrams"></a>
<a id="plugins"></a>
<a id="design-notes"></a>
<a id="what-the-scores-cover"></a>
<a id="a-little-more"></a>
<a id="locate-a-crop-in-another-image"></a>
<a id="measure-overlap-between-screenshots"></a>
<a id="find-repeated-local-patches"></a>
<a id="locate-pixels-of-a-color"></a>
<a id="find-salient-visual-differences"></a>
<a id="find-a-photographed-page-outline"></a>
<a id="inspect-repeated-small-outlines"></a>
<a id="experimental-indexed-color"></a>
<a id="what-it-extracts"></a>
<a id="benchmark"></a>
<a id="what-it-deliberately-wont-do"></a>
<a id="tests"></a>
<a id="license"></a>

## Documentation

- [Python and CLI](https://github.com/sathvikc/blindsight/blob/b8fc86463a83180508747148a9ec7e641aed3e31/docs/guides/usage.md): choose modules, set a text budget and inspect crops.
- [MCP](https://github.com/sathvikc/blindsight/blob/b8fc86463a83180508747148a9ec7e641aed3e31/docs/guides/mcp.md): connect a client and request structured measurements.
- [Exact measurement walkthrough](https://github.com/sathvikc/blindsight/blob/b8fc86463a83180508747148a9ec7e641aed3e31/docs/guides/exact-measurements.md): use colors, runs, seed groups, text and screenshot comparisons together.
- [What leaves your machine](https://github.com/sathvikc/blindsight/blob/b8fc86463a83180508747148a9ec7e641aed3e31/docs/guides/model-handoff.md): review text, file names and metadata before sharing a descriptor.
- [All modules](https://github.com/sathvikc/blindsight/blob/b8fc86463a83180508747148a9ec7e641aed3e31/docs/reference/modules.md), [plugins](https://github.com/sathvikc/blindsight/blob/b8fc86463a83180508747148a9ec7e641aed3e31/docs/reference/plugins.md) and [full documentation](https://github.com/sathvikc/blindsight/blob/b8fc86463a83180508747148a9ec7e641aed3e31/docs/README.md).
- [Benchmarks](https://github.com/sathvikc/blindsight/blob/b8fc86463a83180508747148a9ec7e641aed3e31/docs/reference/benchmarks.md), [changelog](https://github.com/sathvikc/blindsight/blob/b8fc86463a83180508747148a9ec7e641aed3e31/CHANGELOG.md) and [maintainer guide](https://github.com/sathvikc/blindsight/blob/ab8f2b4e26f35755a9811d1c905e1973508be775/AGENTS.md).

[MIT license](https://github.com/sathvikc/blindsight/blob/f7c2113ecd1b70df1c857b9a4dd444d8300f907e/LICENSE).
