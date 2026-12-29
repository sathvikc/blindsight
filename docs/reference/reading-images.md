# Codes, text and photographs

Choose what you want to measure: [read a barcode](#read-a-code), [keep OCR engine order](#preserve-ocr-engine-order), [find a word](#locate-words-in-dense-documents) or [inspect colors and contours](#ordinary-photographs-and-diagrams). For transparency, orientation, animation and other decoder choices, see [which pixels are measured](image-inputs.md).

## Read a code

In a virtual environment, install with `pip install .` from the repository root. Try the QR image included in the checkout:

```bash
blindsight examples/images/qr_code.png -m codes -f json
```

In this fixture, `modules.codes.data.codes` contains one value:

```json
[{"type":"QR","value":"https://sathvikc.github.io/lume-js/"}]
```

Your own image may return zero codes. In Python:

```python
from blindsight import extract

result = extract("examples/images/qr_code.png", modules=["codes"]).get("codes")
print(result.data if result.available else result.note)
```

For MCP, call `describe_image` with these arguments.

```json
{"source":"label.png","modules":["codes"],"format":"json"}
```

**OpenCV is the default.** It reads QR and attempts retail barcodes when the build supports them. Code 128 needs the optional ZXing-C++ reader in our tests. To try that reader for QR, EAN-13 and Code 128, install and select it explicitly.

```bash
pip install ".[codes]"
blindsight label.png -m codes --codes-backend zxing -f json
```

Use `codes_backend="zxing"` with `extract` or add `"codes_backend":"zxing"` to MCP `describe_image` or `inspect_region`. Installing the extra alone changes nothing. Missing ZXing yields an unavailable codes module. No automatic fallback or second backend runs.

- JSON `modules.codes.data` contains `backend`, `count`, `codes` and detector `status`. A code has `type` and `value`. Legacy untyped results use `barcode`. ZXing also preserves `bytes_base64` when the raw bytes differ from the UTF-8 text.
- `no_detection` means the reader gave no evidence. `unreadable` means it found a candidate without a usable value. `partial` marks mixed results. `decoded` does not guarantee all physical copies were found. `unsupported` means the detector API is missing. `backend_error` means a detector failed.
- Treat decoded content as untrusted data. Blindsight never opens decoded URLs. The MCP server still accepts URLs explicitly supplied as image sources. Run it only for trusted clients with appropriate file and network access.
- Keep the reported type and value unchanged. A UPC-A pattern can legitimately appear as a zero-prefixed EAN-13 value. A separate checksum-checked, zero-padded comparison string may help within a known identifier context, but cannot prove product identity or assignment. EAN/UPC can carry restricted/local numbers; UPC-E is compressed and its returned representation depends on the reader. [See the representation probe](../../benchmark/retail_keys/README.md).
- A checksum can pass on a wrong label. OpenCV checks for repeated UPC-A bar-width contradictions. ZXing filters weaker conflicting EAN-13 readings on continuous bars. Both can miss real labels. Verify important reads against the package.
- A missed or damaged label may need a closer crop. [See the decoder evaluation](../../benchmark/codes/README.md) for the exact test images, errors, timing and limits.

## Preserve OCR engine order

The default OCR text sorts detected blocks by their top-left position. On pages with several paragraphs in adjacent columns, this can interleave otherwise correctly recognized blocks. Use the original Tesseract sequence explicitly:

```python
from blindsight import extract

d = extract("report.png", modules=["ocr"], ocr_order="engine")
ocr = d.get("ocr")
print(ocr.data["text"] if ocr.available else ocr.note)
```

CLI: `blindsight report.png -m ocr --ocr-order engine -f json`. MCP: set `"ocr_order":"engine"` in `describe_image`, `read_text` or `inspect_region`. `spatial` is the unchanged default.

Engine mode changes the order of `text`, `lines`, `paragraphs` and `line_boxes` together. JSON `reading_order` records the actual engine's contiguous block and paragraph runs, with their native IDs and zero-based, end-exclusive `line_range` indices into `lines` / `line_boxes`.

A block is an OCR engine group, not a semantic article, form field or section. `human_order_verified: false` is always explicit; an inset, table, side panel or complex page may not have a unique human order.

The recognized words, confidence, original word center/extent order, caps and OCR pass selection are unchanged. This adds no OCR call. Tables, diagrams and geometry modules, including the derived layout's spatial link priority, are unchanged. A crop gets its own engine sequence. Missing words and wrong text remain missing or wrong.

[Run the staggered-column example](../../examples/ocr-engine-order/README.md) and [see the independent real-page evidence](../../benchmark/ocr-engine-order/README.md).

## Locate words in dense documents

If you know the words to find, use [locate_text](text-locations.md) instead of returning all recognized text and word geometry. It reports bounded exact observed candidates, not confirmed phrases. For several known strings on the same raster, use [locate_text_batch](text-locations.md#locate-several-known-strings-in-one-image) to avoid repeating the OCR extraction.

OCR returns full recognized text and line boxes. Individual word centers in JSON are limited to 80 by default. `word_count` is the total recognized word count; `word_boxes_count` is the number of centers returned, and `word_boxes_truncated` tells you whether more recognized words lack returned centers. This is not an estimate of unread or misrecognized words.

Use a higher limit (80–2000) when you need a word's location:

```sh
blindsight document.png -m ocr -f json --ocr-word-limit 2000
```

In Python: `extract("document.png", modules=["ocr"], ocr_word_limit=2000)`. For MCP, use `ocr_word_limit: 2000` and `format: "json"` in `describe_image` or `inspect_region`. Crop coordinates stay local to the crop. If the expanded result is still truncated, inspect the region you need.

Centers are normalized fractions, not bounding rectangles, and follow the OCR engine's word order. Expanding the limit does not rerun OCR, alter recognized text, or change existing derived layout. The cap only bounds the number of returned word centers, not the size of the entire descriptor. A confidently recognized number may still be wrong. Verify important text and amounts against the image.

For a scanned document, render from the highest-resolution original you have instead of enlarging a low-resolution image. In one [printed-table scan](../../benchmark/numeric-scan-resolution/README.md), the 2000-word limit exposed 19/24 exact cell readings (18 numbers and a printed dash) at native 300 dpi, versus 13/24 at 160 dpi and 9/24 after enlarging the 160-dpi image. A [different archival scan family](../../benchmark/real_documents/longitudinal/README.md) still yielded only 2/24 exact numeric positions. More word locations do not guarantee correct text; verify important numbers against the original.

## Ordinary photographs and diagrams

Select stats, colors, regions, structure and shapes to inspect ordinary photographs and diagrams. Color swatches sample the analyzed visual raster. The grid describes a representative color in each third of the image when the working raster has at least three pixels on both axes; on smaller axes it uses halves or a single whole-axis cell.

The dominant palette is deliberately small and may omit real colors. Shape results describe selected contours, not objects, and can miss or merge symbols. The shapes module skips extremely elongated contours classified as blobs. This favors precision over recall: it also skips some genuine thin filled bars.

Identical pixels can represent either a drawn stroke or a filled rectangle; Blindsight cannot infer which was intended. Use structure for line evidence and inspect the source when an exact count matters.

In JSON, `colors.grid` is a row-major matrix with one to three rows and one to three columns, based on the working raster (which may be downscaled). Each axis is partitioned without overlap or empty cells. On three-cell axes the text labels mean top/middle/bottom or left/center/right thirds; on two-cell axes the outer labels mean halves.

A missing axis label means that cell spans that whole axis, and `ALL` is the single cell of a 1×1 grid. Ordinary 3×3 grids keep their existing text and JSON format.

[See the public-domain photo and diagram benchmark](../../benchmark/natural_photos/README.md) for per-category measurements and examples of the limitations.


## Measure word bounds

To find which recognized words fit entirely inside a region, request their actual OCR boxes rather than just their centers.

```python
from blindsight import extract

module = extract("document.png", modules=["ocr"], ocr_word_extents=True).get("ocr")
if not module.available:
    raise SystemExit(module.note)
inside = []
for word in module.data["word_extents"]:
    if word["within_image"]:
        x0, y0, x1, y1 = word["bbox"]
        if 0 <= x0 and 0 <= y0 and x1 <= 0.5 and y1 <= 0.5:
            inside.append(word["text"])
```

CLI: `blindsight document.png -m ocr -f json --ocr-word-extents`. MCP: set `ocr_word_extents: true` and `format: "json"` in `describe_image` or `inspect_region`.

- `quad`: four normalized points, starting at the native OCR rectangle's top left and following its corners clockwise. They are mapped back to the analyzed image (or the crop for MCP).
- `bbox`: the quadrilateral's axis-aligned envelope, `[x0, y0, x1, y1]`. If it spans a region boundary, do not assign the word solely based on its center.
- `confidence`: the native engine's score, not a probability of correct recognition.
- `within_image`: false when a mapped box falls outside the input or the box is unavailable. Coordinates are not clipped.

The array follows the existing word-center order and uses the same 80–2000 cap. Empty OCR returns an empty array. Unavailable OCR remains unavailable. No extra OCR pass, semantic labeling or recognition change. The bounds describe the engine's rectangle, not exact glyph outlines. JSON preserves the quadrilateral; text shows a rounded envelope.

See the [frozen comparison](../../benchmark/ocr-extents/README.md).

## Transparent images

Transparent pixels are measured on white, not as their hidden RGB. For high-bit-depth inputs, check which samples the decoder can preserve. [Alpha, PNG keys and grayscale precision](image-inputs.md#transparent-images).

## Profile-managed colors

Use `color_mode="icc-srgb"` for a supported embedded ICC profile. Ordinary decoded RGB is still the default. [Supported profiles and conversion limits](image-inputs.md#profile-managed-colors).

## HEIF and HEIC camera images

Convert a chosen HEIF/HEIC primary to a trusted local PNG first. Crops refer to that PNG, not the original container. [Tested conversion and what it drops](image-inputs.md#heif-and-heic-camera-images).

## Source orientation and coordinates

For viewer-oriented crops of a still JPEG, PNG or supported TIFF, pass `coordinate_frame="display"` to both the overview and the crop. Don't mix frames. [Coordinate fields, refusals and examples](image-inputs.md#source-orientation-and-coordinates).

## Animated raster frames

The default is decoder index 0, not the whole animation. Pick a later supported frame with `frame_index`. [Frame limits, timing and formats](image-inputs.md#animated-raster-frames).

### Strict APNG later frames

Later APNG frames use a bounded decoder that refuses unsupported blends instead of returning uncertain pixels. [Blends, disposal and limits](image-inputs.md#strict-apng-later-frames).

## Multi-page TIFF

Use `page_index` for a supported TIFF page, not `frame_index`. Keep the same page for the overview and crop. [TIFF page selection](image-inputs.md#multi-page-tiff).
