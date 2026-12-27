# Blindsight

<img src="https://raw.githubusercontent.com/sathvikc/blindsight/fbc718adb2be5a2543bb621acf6fddd4ecc67a93/examples/images/blindsight_logo.png" alt="Blindsight logo" width="150">

Turn an image into checkable facts as text or JSON, on your own CPU. Use it from Python, the command line or an MCP client. No hosted inference, automatic model downloads or GPU; the face detector and optional OCR use trained components. Transparent images are measured on a declared white canvas. Opaque still grayscale PNG16 and supported unsigned single-image MINISBLACK TIFF16 use the full sample range reduced to 8 bits. 16-bit PNG transparency keys are unsupported; see [how transparency is handled](https://github.com/sathvikc/blindsight/blob/b1fcb8f86e8dbbe6a420064ce3d2d4a8efc60afe/docs/reference/reading-images.md#transparent-images).

[See eight image-to-data examples](https://github.com/sathvikc/blindsight/blob/d354defd32e5bc056c3e542b6098b191d60c18ac/examples/SHOWCASE.md#image-to-measured-data), with previews, actual results and runnable commands.

Native extraction reports the [actual coordinate frame](https://github.com/sathvikc/blindsight/blob/b1fcb8f86e8dbbe6a420064ce3d2d4a8efc60afe/docs/reference/reading-images.md#source-orientation-and-coordinates). Need photo-viewer coordinates? Use `--coordinate-frame display` for supported still JPEG, PNG and single-page classic TIFF; [run the document example](https://github.com/sathvikc/blindsight/blob/2995449c07c89644d387126f4163022e2c27cb07/examples/display-coordinates/README.md). [Inspect a later GIF, WebP, supported AVIF or APNG frame](https://github.com/sathvikc/blindsight/blob/5f74630f39727cc221c7622eda662fe2aefffdce/examples/animation-frames/README.md) with `--frame-index`. AVIF measures the native decoded 8-bit raster only, not track display transforms. APNG index zero may be a separate fallback; later selection uses a [strict 8-bit subset](https://github.com/sathvikc/blindsight/blob/b1fcb8f86e8dbbe6a420064ce3d2d4a8efc60afe/docs/reference/reading-images.md#animated-raster-frames) and refuses ambiguous partial-alpha blends.

For a supported multi-page TIFF, use `--page-index 150` to measure one main directory (zero-based) and keep crops local to that page. [Usage and limits](https://github.com/sathvikc/blindsight/blob/844a5723a7cafb15536fbabb13beee11f1f62235/docs/reference/tiff-pages.md).

For HEIF/HEIC camera images, convert an explicitly selected primary to a decoded PNG first; [optional local recipe](https://github.com/sathvikc/blindsight/blob/b1fcb8f86e8dbbe6a420064ce3d2d4a8efc60afe/docs/reference/reading-images.md#heif-and-heic-camera-images). Direct registered HEIF decoders are not supported.

For supported embedded RGB/gray color profiles, `--color-mode icc-srgb` measures the sRGB rendering; [scope and limits](https://github.com/sathvikc/blindsight/blob/b1fcb8f86e8dbbe6a420064ce3d2d4a8efc60afe/docs/reference/reading-images.md#profile-managed-colors).

## Example

Can you follow the arrows from the first box to the last? Here is an actual synthetic input, with two visible connections inside a panel:

![Three boxes connected by arrows inside two rectangular frames](https://raw.githubusercontent.com/sathvikc/blindsight/fbc718adb2be5a2543bb621acf6fddd4ecc67a93/examples/scoped-diagram/whole.png)

```python
from blindsight import extract

d = extract("examples/scoped-diagram/whole.png", modules=["scoped_diagram"])
print(d.scoped_diagram_path(1, 0, 2))
# {'frames': [0, 1], 'links': [0, 1]}
```

Cut one stroke and the unsupported route becomes `None`. The [runnable example and before/after images](https://github.com/sathvikc/blindsight/blob/fbc718adb2be5a2543bb621acf6fddd4ecc67a93/examples/scoped-diagram/README.md) show both results. This is experimental geometry, not general diagram understanding.

## Install

The examples use the source checkout, not files from the installed wheel. From the checkout with Python 3.10 or later (3.12 recommended):

```bash
python -m venv .venv
source .venv/bin/activate
pip install .
blindsight examples/scoped-diagram/whole.png -m scoped_diagram -f json
```

<a name="run-it-from-anywhere-recommended-for-just-using-the-cli"></a>
<a name="quick-run-no-install"></a>
<a name="editable-install-working-on-blindsight-itself"></a>
<a name="ocrs-system-dependency"></a>

Use `pip install ".[ocr]"` plus system Tesseract for OCR, or `pip install ".[codes]"` for optional ZXing. The [installation guide](https://github.com/sathvikc/blindsight/blob/fbc718adb2be5a2543bb621acf6fddd4ecc67a93/docs/guides/installation.md) covers pipx, editable installs and running from the checkout.

## A little more

```python
from blindsight import extract

d = extract("examples/images/qr_code.png", modules=["codes"])
print(d.to_text())
```

The output includes `QR: https://sathvikc.github.io/lume-js/`. [Other actual image descriptors](https://github.com/sathvikc/blindsight/blob/d354defd32e5bc056c3e542b6098b191d60c18ac/examples/SHOWCASE.md#more-image-descriptors) illustrate what transfers into text and what gets lost.

If adjacent columns interleave, use `--ocr-order engine` to preserve Tesseract sequence (not verified human order). [See the example](https://github.com/sathvikc/blindsight/blob/c1221b516394ad615b829637391d4cec71f7b9e9/examples/ocr-engine-order/README.md).

## Locate a crop in another image

```python
from blindsight import locate_image

result = locate_image("crop.jpg", "original.jpg")
print(result["status"], result.get("reference_quad"))
```

The explicit two-image operation locates a transformed whole crop or abstains. A [measured public-photo example](https://github.com/sathvikc/blindsight/blob/fbc718adb2be5a2543bb621acf6fddd4ecc67a93/benchmark/image_relation/README.md) includes exact geometry and misses; see [result semantics](https://github.com/sathvikc/blindsight/blob/e5f366eee0eecadd5cd9d0bfa42f2cb0990d402e/docs/reference/image-location.md). Two witnessed exact native copies cause an abstention with both reference boxes; the [measured correction](https://github.com/sathvikc/blindsight/blob/be2324da4f800d44edde008f6faf94299ee5c74a/benchmark/exact-placement-ambiguity/README.md) is bounded, not a proof of uniqueness. It measures local appearance, not identity or provenance. [Map a smaller measured region](https://github.com/sathvikc/blindsight/blob/69c1de3c8c64638a0861d32f2bcd2a1413dc7c9b/docs/reference/region-mapping.md) into a follow-up native crop without repeating detection (Python, CLI or MCP).

[Measure required-region retention](https://github.com/sathvikc/blindsight/blob/69c1de3c8c64638a0861d32f2bcd2a1413dc7c9b/docs/reference/region-retention.md) when a master rectangle may extend outside its located derivative. Get estimated full, partial, outside or indeterminate geometric coverage; it does not establish pixel agreement. The [published map crop pilot](https://github.com/sathvikc/blindsight/blob/69c1de3c8c64638a0861d32f2bcd2a1413dc7c9b/benchmark/region-retention/README.md) includes observed misses and an independent OpenCV baseline.

## Measure overlap between screenshots

```python
from blindsight import measure_viewport_overlap

result = measure_viewport_overlap("first.png", "second.png")
print(result["status"], result.get("offset"))
```

Find witnessed vertical pixel displacement between equal-size viewports, not actual page identity. [Run an actual browser screenshot pair](https://github.com/sathvikc/blindsight/blob/6c5c57a685cf4c8336d70c449c657fbcb3b048df/examples/viewport-overlap/README.md) and read [the measured limits](https://github.com/sathvikc/blindsight/blob/6c5c57a685cf4c8336d70c449c657fbcb3b048df/docs/reference/viewport-overlap.md): 34/36 real browser offsets exact, two abstentions and no wrong displacements on this frozen set.

## Find repeated local patches

```python
from blindsight import find_occurrences

result = find_occurrences("icon.png", "window.png")
print([m["box_pixels"] for m in result["matches"]])
```

Find distinct same-scale raster appearances, not objects. [Usage](https://github.com/sathvikc/blindsight/blob/d4e5ae8cad4e4bacdfc5619a32612a3f0bff8693/docs/reference/image-occurrences.md) and [frozen results](https://github.com/sathvikc/blindsight/blob/282ecb5d218364154d0cc0b7e15a3d645771cb72/benchmark/local-occurrences/README.md): 46/54 non-anchor real patches versus 43/54 for exact pixel equality; eight patches missed and no false matches on these particular images.

## Locate pixels of a color

```python
from blindsight import measure_color_regions

result = measure_color_regions("chart.png", "#002b5c", min_pixels=16)
print(result["matched_pixels"], result["regions"])
```

Find exact or tolerance-matched RGB pixels and connected-region bounds at native resolution. In a [published CDC chart](https://github.com/sathvikc/blindsight/blob/e48cff5db7f8b125a9d3c44946ac54f0824931c8/docs/reference/color-regions.md), the navy query finds three bars **and their legend swatch**, not four data values. [Measured scope and results](https://github.com/sathvikc/blindsight/blob/c745b40f6ee795fcfb4085cdbfb66a83654b99a1/benchmark/color-region-query/README.md).

## Find salient visual differences

```python
from blindsight import compare_images

result = compare_images("query.jpg", "reference.jpg")
if result["status"] == "compared":
    print([r["query_bbox"] for r in result["regions"]])
```

Compare aligned local images using observed pixel evidence, not an AI vision call. A [controlled public-photo example](https://github.com/sathvikc/blindsight/blob/fbc718adb2be5a2543bb621acf6fddd4ecc67a93/benchmark/aligned_changes/README.md) localized a known high-contrast patch; mild changes can be missed. See [the comparison contract](https://github.com/sathvikc/blindsight/blob/e5f366eee0eecadd5cd9d0bfa42f2cb0990d402e/docs/reference/image-changes.md). No regions is not proof that two images are equal.

## Find a photographed page outline

```python
page = extract("page.jpg", modules=["page_outline"]).get("page_outline").data
print(page.get("quad"))  # four estimated corners or no quad
```

A narrow geometry witness for brighter marked planes, not document recognition. [Usage and perspective preview](https://github.com/sathvikc/blindsight/blob/fbc718adb2be5a2543bb621acf6fddd4ecc67a93/docs/reference/page-outline.md) and [actual photographed-page evidence](https://github.com/sathvikc/blindsight/blob/fbc718adb2be5a2543bb621acf6fddd4ecc67a93/benchmark/page_geometry/README.md).

## Inspect repeated small outlines

```python
result = extract("checklist.png", modules=["control_marks"]).get("control_marks")
if result.available:
    print([(m["kind"], m["state"]) for m in result.data["controls"]])
```

The states describe visible interior ink, not whether a user selected something. See [what the states mean](https://github.com/sathvikc/blindsight/blob/149351b86bbd013e99bdc23d0e9afe9dfdc57210/docs/reference/control-marks.md) and [measured results, including missed marks](https://github.com/sathvikc/blindsight/blob/149351b86bbd013e99bdc23d0e9afe9dfdc57210/benchmark/control-proposal-only/README.md).

## Experimental indexed color

```sh
blindsight examples/indexed-color/simple.png -m indexed_color
```

A small letter grid maps coarse color placement to an RGB legend. For example, `a=#002b5c/sky blue` means cells marked `a` represent that quantized RGB color. The default descriptor stays unchanged; this does not identify objects or people. [See actual output and the limits](https://github.com/sathvikc/blindsight/blob/12676e45b2bd89f6173beaf4f835b61f0c0e573b/docs/reference/indexed-color.md).

## What it extracts

| Task | Module |
|---|---|
| Measure ink inside repeated small outlines (opt-in) | `control_marks` |
| Estimate the outline of a marked sheet (opt-in) | `page_outline` |
| Read text or drawn tables | `ocr`, `tables` |
| Decode QR and supported barcodes | `codes` |
| See coarse color placement (experimental opt-in) | `indexed_color` |
| Inspect colors, regions and contour shapes | `colors`, `regions`, `structure`, `shapes` |
| Measure box connections and enclosures (opt-in) | `diagram`, `containment`, `scoped_diagram` |
| Check image size, face detections and metadata | `stats`, `faces`, `exif` |

Omit the module selector for defaults; `layout` is derived from OCR and regions. [Full module reference](https://github.com/sathvikc/blindsight/blob/12676e45b2bd89f6173beaf4f835b61f0c0e573b/docs/reference/modules.md).

[Query observed words along box connections](https://github.com/sathvikc/blindsight/blob/c68d69877f6809ecd405402c15381b82a1eb2410/docs/reference/geometry.md#find-a-route-between-observed-words-python) in Python. It recovered only 2/11 expected public paths in a [newly annotated evaluation](https://github.com/sathvikc/blindsight/blob/c68d69877f6809ecd405402c15381b82a1eb2410/benchmark/word_diagram_labels/README.md).

## Documentation

<a name="start-with-the-question"></a>
- [Start here](https://github.com/sathvikc/blindsight/blob/81f73a938b94d848f8c6335e1c97f7709776cc7c/docs/README.md)

<a name="usage"></a>
<a name="command-line"></a>
<a name="library"></a>
<a name="output-budgets-and-crop-coordinates"></a>
<a name="full-descriptor-example"></a>
- [Python and CLI: output formats, budgets and crop coordinates](https://github.com/sathvikc/blindsight/blob/5f74630f39727cc221c7622eda662fe2aefffdce/docs/guides/usage.md)

<a name="mcp-server--give-any-text-only-model-sight"></a>
- [MCP setup and native JSON evidence](https://github.com/sathvikc/blindsight/blob/81f73a938b94d848f8c6335e1c97f7709776cc7c/docs/guides/mcp.md)
- [Share only the evidence your model needs](https://github.com/sathvikc/blindsight/blob/81f73a938b94d848f8c6335e1c97f7709776cc7c/docs/guides/model-handoff.md).

<a name="follow-a-route-through-a-diagram"></a>
<a name="find-nested-rectangular-enclosures"></a>
<a name="follow-a-route-inside-a-frame-experimental"></a>
- [Diagrams and frames](https://github.com/sathvikc/blindsight/blob/c68d69877f6809ecd405402c15381b82a1eb2410/docs/reference/geometry.md)

<a name="read-a-code"></a>
<a name="locate-words-in-dense-documents"></a>
<a name="ordinary-photographs-and-diagrams"></a>
- [Codes, OCR and photographs](https://github.com/sathvikc/blindsight/blob/b1fcb8f86e8dbbe6a420064ce3d2d4a8efc60afe/docs/reference/reading-images.md)

<a name="plugins"></a>
- [Plugins](https://github.com/sathvikc/blindsight/blob/2995449c07c89644d387126f4163022e2c27cb07/docs/reference/plugins.md)

<a name="design-notes"></a>
- [Architecture and design](https://github.com/sathvikc/blindsight/blob/c1221b516394ad615b829637391d4cec71f7b9e9/docs/ARCHITECTURE.md)

## Benchmark

<a name="what-the-scores-cover"></a>

We test extraction against labelled images and keep the failures visible. The scoped diagram module recovered 14/15 synthetic positive routes versus 0/15 for the baseline; its public-image positive results did not improve. See [results and limitations](https://github.com/sathvikc/blindsight/blob/fbc718adb2be5a2543bb621acf6fddd4ecc67a93/benchmark/scoped_diagrams/README.md) and the [benchmark index](https://github.com/sathvikc/blindsight/blob/12676e45b2bd89f6173beaf4f835b61f0c0e573b/docs/reference/benchmarks.md). These measurements are not proof of broad image understanding.

## What it deliberately won't do

Blindsight cannot reliably identify people, objects, landmarks, scene meaning, handwriting or emotions. It can miss visible features and misread text or codes. Verify important facts against the original image; do not interpret a missing result as proof of absence.

## Tests

```bash
pip install ".[dev]"
python -m pytest tests/
```

See [AGENTS.md](https://github.com/sathvikc/blindsight/blob/844a5723a7cafb15536fbabb13beee11f1f62235/AGENTS.md) for contribution rules and [CHANGELOG.md](https://github.com/sathvikc/blindsight/blob/844a5723a7cafb15536fbabb13beee11f1f62235/CHANGELOG.md) for changes.

## License

[MIT](https://github.com/sathvikc/blindsight/blob/fbc718adb2be5a2543bb621acf6fddd4ecc67a93/LICENSE)
