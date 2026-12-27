# Codes, text and photographs

## Read a code

From the checkout, install with `pip install .` in your virtual environment. Try `examples/images/qr_code.png` in place of `label.png`.

```bash
blindsight label.png -m codes -f json
```

```python
from blindsight import extract

result = extract("label.png", modules=["codes"]).get("codes")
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

Engine mode changes the order of `text`, `lines`, `paragraphs` and `line_boxes` together. JSON `reading_order` records the actual engine's contiguous block and paragraph runs, with their native IDs and zero-based, end-exclusive `line_range` indices into `lines` / `line_boxes`. A block is an OCR engine group, not a semantic article, form field or section. `human_order_verified: false` is always explicit; an inset, table, side panel or complex page may not have a unique human order.

The recognized words, confidence, original word center/extent order, caps and OCR pass selection are unchanged. This adds no OCR call. Tables, diagrams and geometry modules, including the derived layout's spatial link priority, are unchanged. A crop gets its own engine sequence. Missing words and wrong text remain missing or wrong.

[Run the staggered-column example](../../examples/ocr-engine-order/README.md) and [see the independent real-page evidence](../../benchmark/ocr-engine-order/README.md).

## Locate words in dense documents

OCR returns full recognized text and line boxes. Individual word centers in JSON are limited to 80 by default. `word_count` is the total recognized word count; `word_boxes_count` is the number of centers returned, and `word_boxes_truncated` tells you whether more recognized words lack returned centers. This is not an estimate of unread or misrecognized words.

Use a higher limit (80–2000) when you need a word's location:

```sh
blindsight document.png -m ocr -f json --ocr-word-limit 2000
```

In Python: `extract("document.png", modules=["ocr"], ocr_word_limit=2000)`. For MCP, use `ocr_word_limit: 2000` and `format: "json"` in `describe_image` or `inspect_region`. Crop coordinates stay local to the crop. If the expanded result is still truncated, inspect the region you need.

Centers are normalized fractions, not bounding rectangles, and follow the OCR engine's word order. Expanding the limit does not rerun OCR, alter recognized text, or change existing derived layout. The cap only bounds the number of returned word centers, not the size of the entire descriptor. A confidently recognized number may still be wrong. Verify important text and amounts against the image.

## Ordinary photographs and diagrams

Select stats, colors, regions, structure and shapes to inspect ordinary photographs and diagrams. Color swatches sample the analyzed visual raster. The grid describes a representative color in each third of the image when the working raster has at least three pixels on both axes; on smaller axes it uses halves or a single whole-axis cell. The dominant palette is deliberately small and may omit real colors. Shape results describe selected contours, not objects, and can miss or merge symbols. The shapes module skips extremely elongated contours classified as blobs. This favors precision over recall: it also skips some genuine thin filled bars. Identical pixels can represent either a drawn stroke or a filled rectangle; Blindsight cannot infer which was intended. Use structure for line evidence and inspect the source when an exact count matters.

In JSON, `colors.grid` is a row-major matrix with one to three rows and one to three columns, based on the working raster (which may be downscaled). Each axis is partitioned without overlap or empty cells. On three-cell axes the text labels mean top/middle/bottom or left/center/right thirds; on two-cell axes the outer labels mean halves. A missing axis label means that cell spans that whole axis, and `ALL` is the single cell of a 1×1 grid. Ordinary 3×3 grids keep their existing text and JSON format.

[See the public-domain photo and diagram benchmark](../../benchmark/natural_photos/README.md) for per-category measurements and examples of the limitations.


## Measure word bounds

To find which recognized words fit entirely inside a region, request their actual OCR boxes rather than just their centers.

```python
from blindsight import extract

ocr = extract("document.png", modules=["ocr"], ocr_word_extents=True).get("ocr").data
inside = []
for word in ocr["word_extents"]:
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

Extraction describes the selected decoded frame (index zero by default) on a white canvas when any pixel is not fully opaque. This includes PNG alpha, grayscale alpha and palette/transparency-key images. Another background can look different. Fully transparent pixels contribute white, not their stored hidden RGB values. Counts and rendering use decoded 8-bit samples, not the original higher-precision channel values.

1-, 2-, 4- and 8-bit grayscale and palette PNG keys are supported, as are 8-bit RGB transparency keys. Associated grayscale TIFF alpha is unpremultiplied before compositing when the installed Pillow decoder supports it; Pillow 10.4.0 cannot open those files and raises a decoding error. A 16-bit PNG with a transparency key is rejected before extraction or cropping (even if that key is unused): the decoder can lose the precision needed to distinguish matching from nonmatching samples. Composite such an image with a decoder that preserves its original key first, then supply the opaque result. For an ordinary, still 16-bit **grayscale** PNG without a key, extraction reduces the full unsigned sample range to 8 bits: 0 → 0, 32768 → 128 and 65535 → 255 (nearest sample fraction). This corrects clipped-to-white measurements in earlier versions. Native and display-coordinate crops use the same conversion before resizing; the exact native color-region query uses this same RGB8 proxy. The original decoded samples remain available to plugins through `ctx.pil`. This is not a gamma or ICC conversion, observed-range normalization, HDR tone mapping or measurement of original scientific values.

For a decoder-supported, opaque, single-image unsigned grayscale TIFF16 with MINISBLACK (zero is black), the same mapping is used for ordinary overviews and crops in the existing decoder-oriented coordinate frame. It requires retained uint16 samples, one sample per pixel and matching TIFF metadata; no page enumeration, profile application or scientific calibration. Explicit later/main-IFD selection and exact color-region queries still do not support TIFF16. Other TIFF sample layouts (including MINISWHITE, signed and float, RGB/alpha and multi-page default-first behavior), RGB/alpha PNG, APNG and legacy pairwise decoding retain their previous behavior. If you need a particular tone curve, calibrated scientific samples or a layout outside this scope, convert the intended raster yourself to a local RGB8 proxy. [TIFF16 correction and evidence](../../benchmark/gray16-tiff/README.md).

JSON includes `image_view` with `alpha_composite` (#ffffff) and counts of zero, partial and fully opaque source pixels. Text includes the same rendering assumption even if you omit Stats. In a region request these counts describe the crop. Fully opaque images do not get this field or notice. EXIF still describes the original source, not the composite. The default keeps native decoder coordinates; opt in to display orientation below. By default no color-profile conversion is applied.

All built-in visual modules use the same rendering, including OCR, code detection and table cells. This is a rendering correction, not a promise of perfect recognition or a privacy/security tool. Optional plugins can access the raw source. The older explicit two-image locator/comparator keep their original loading behavior; occurrence and viewport overlap operations keep their existing input rules. Composite images yourself before a pairwise operation if that is the intended comparison.

## Profile-managed colors

A photo tagged Display P3 or Adobe RGB can look different in a color-managed viewer than its raw RGB numbers suggest. Blindsight normally measures decoded channel values. If you want the sRGB rendering of a supported embedded profile, opt in:

```python
from blindsight import extract

d = extract("photo.jpg", modules=["colors"], color_mode="icc-srgb")
print(d.color_view)
print(d.get("colors").data["dominant"])
```

CLI: `blindsight photo.jpg -m colors --color-mode icc-srgb -f json`. MCP: set `"color_mode": "icc-srgb"` on describe_image, read_text and inspect_region. Use the same choice for overview and crop. The default is `decoded`. The independent `coordinate_frame` option still controls EXIF rotation.

- Supported: still JPEG RGB or gray, and still 8-bit PNG RGB, RGBA, palette, gray and gray-alpha, with a complete matching embedded ICC v2/v4 RGB or gray matrix-shaper profile and a LittleCMS relative-colorimetric input transform. Pillow must include ImageCms/LittleCMS. No new dependency is required.
- Refusals: no embedded profile (even if other metadata suggests sRGB), wrong sample color space, CMYK, lookup-table/device-link profiles, invalid or incomplete profile metadata (including PNG iCCP after PLTE or IDAT), competing PNG sRGB/cICP chunks, 16-bit/low-bit-depth PNG, animation/later frame, TIFF, WebP and other formats. There is no silent fallback.
- The color view converts unassociated samples to 8-bit sRGB with relative colorimetric intent, no black-point compensation, then composites alpha onto the same white matte. All built-in visual modules share that raster. Source EXIF and the native decoder image remain accessible through the original metadata/plugin contract. A crop is transformed once before extraction; its alpha counts describe the crop. Orientation and geometry are not inferred from ICC.
- Extra source limits: 32 MiB file, 16 million decoded pixels, 8192 pixels per side, 1 MiB ICC payload, bounded PNG metadata chunks, JPEG pre-scan ICC segments, ICC header/tag table, bounds and matrix-profile checks. These limits are not a full file/profile validator or a guarantee of decoder or CMS security. Decoder errors may occur before a result is returned.
- JSON `color_view` identifies the explicit method, source space, sRGB output, rendering intent, ICC major version and profile byte length. The text notice is present even if Colors is omitted. It never reports a monitor/device profile or an arbitrary embedded profile name. This is a defined sRGB rendering, not physical colorimetry, HDR gamut mapping, or a guarantee of exact agreement with every browser or monitor.

In [the frozen evaluation](../../benchmark/icc-display/README.md), the explicit view reduced mean browser RGB-code error on a real Adobe RGB nature image from 10.97 to 0.045, and all eight actual supported RGB/gray sources had at most one code of sampled channel error against native Chrome. Tagged CMYK did not meet its separate browser gate and remains unsupported. [Run the small literal profile example](../../examples/icc-color/README.md).

Pairwise location, comparison, occurrences, viewport overlap and exact pixel color queries keep their existing decoded-RGB contract. If you need those operations on profile-managed colors, explicitly convert both inputs to the intended opaque sRGB rasters first.

## HEIF and HEIC camera images

Direct HEIF/HEIC (including a caller-registered Pillow decoder) is unsupported. A HEIF decoder may already have transformed a selected primary item, so its pixels are not necessarily stored-frame coordinates. It can also expose a single cover image without exposing the sequence.

If you need to inspect a trusted local camera image, explicitly install a decoder of your choice and convert a chosen primary to a local PNG first. The [tested optional pillow-heif recipe](../../benchmark/heif-primary/README.md) records which decoder-selected primary it converted and retains decoded RGB or RGBA samples. It omits source metadata and profiles, does not preserve original bit depth, HDR, depth maps or all container items, and does not establish stored-frame geometry. Analyze and crop the proxy, not the original HEIF. No decoder is installed or registered automatically by BlindSight.

## Source orientation and coordinates

By default, JPEG and PNG extraction retain the stored raster. Pillow can orient TIFF during decoding. Positions refer to the actual analyzed raster, which may differ from what a photo viewer displays.

If you want coordinates that follow the EXIF display orientation, choose it explicitly:

```python
from blindsight import extract

d = extract("phone.jpg", coordinate_frame="display", modules=["ocr", "colors"])
print(d.width, d.height)
print(d.source_orientation)
```

CLI: `blindsight phone.jpg --coordinate-frame display -f json`. MCP: set `"coordinate_frame":"display"` on `describe_image`, `read_text` and `inspect_region`. Keep the same choice when following a position into a crop. `native` is the unchanged default.

- Display mode supports still JPEG, PNG and single-page classic TIFF (not BigTIFF). All eight valid EXIF transforms apply exactly once (including mirrors). Decoder-oriented TIFF is not rotated again. Absent Orientation in the checked raw IFD0 and decoder report means identity. A malformed, duplicate, out-of-bounds, invalid or unverifiable Orientation refuses display extraction. The check is bounded to the classic IFD0 entry table, for TIFF and decoder-exposed JPEG/PNG EXIF bytes; it requires one SHORT value if present and agreement with the decoder. It does not validate unrelated metadata or every decoder behavior. Orientation reported outside that checked IFD0 is not accepted. Other formats, APNG, animated images and later frame selection are unsupported in this mode.
- JSON `source_orientation` reports the source code, transform, encoded size, metadata-directed display size, actual decoded size, coordinate frame and `exif_applied`. Display mode also reports `requested_frame: "display"`, `analyzed_size` and `applied_by` (`blindsight`, `tiff-decoder` or `none`). With no decoder-reported tag, `code` and `valid` are null; the declared display view is identity. The notice appears even when Stats and EXIF are omitted. The EXIF module still reports the original metadata, not a rewritten file.
- The full visual raster is transformed before resizing and before crop coordinates are interpreted; no interpolation is used for these orthogonal transforms. Transparency still uses the declared white matte. The extra full-resolution raster may increase peak memory; existing decoded pixel limits still apply. No claim is made about a viewer's extra crop, rotation or color-management preferences.
- `inspect_region` returns `original_width/height` and the integer crop box in the selected source frame; its own module positions are crop-local. Display crops use `crop-local-display` even for identity. Native TIFF decoder-oriented crops keep their original display label; native stored-raster crops use `crop-local-encoded`. The crop does not carry original EXIF tags; inspect the original for those.
- The pairwise APIs keep their original coordinate contract and reject nonidentity oriented TIFF. They do not accept display selection. Supply physically pre-oriented opaque rasters if those are the intended pairwise inputs.

[Run the document and QR example](../../examples/display-coordinates/README.md), or see [the exact pixel and crop evaluation](../../benchmark/display-coordinates/README.md). This option changes visual coordinates, not the recognition algorithms. OCR and code reads can still be wrong.

## Animated raster frames

The default descriptor measures **decoder index 0 only**. JSON `source_frame` and the text notice state the measured index, role, and animation status for GIF, APNG, WebP and animated AVIF when known or uncertain. No whole-animation conclusion follows from one frame. APNG can supply a fallback/poster at index 0, separate from its actual animation. Explicit later APNG selection uses a separate strict subframe decoder; it never trusts the existing dependency's animation compositor for that path.

Animated AVIF requires a Pillow build with an AVIF decoder. When Pillow reports multiple frames, BlindSight reports the selected decoder index (zero by default), its reported count and selected delay if available. AVIF loop metadata is unavailable (`loop_field` is `null` and `loop_field_kind` is `"unavailable"`). Pillow supplies 8-bit RGB or RGBA even for higher-bit-depth sources. Use the native decoded view for AVIF, including explicit later indices on compatible builds. Coordinates refer to the decoder's returned raster, not necessarily the container's display layout; some track display transforms are not exposed by Pillow. The count and delay are decoder reports, not a playback or whole-sequence guarantee. No display, ICC, HDR or original sample-precision claim. [First-frame disclosure](../../benchmark/avif-frame-scope/README.md), [later-frame evidence and limits](../../benchmark/avif-later-selection/README.md).

To inspect one later GIF, WebP, decoder-supported AVIF or supported APNG frame:

```python
from blindsight import extract
d = extract("demo.gif", frame_index=2, modules=["ocr", "codes"])
print(d.to_json())
```

`frame_index` is a zero-based decoder index (0–31), not a timestamp. Later selection is limited to 16 MiB compressed source files and 32 million cumulative canvas pixels through the selected index. These limits reduce work; they are not a guarantee of total memory, decode time or compressed-header safety. Invalid, oversized or unavailable indices fail instead of returning a different frame. GIF default probing reads at most a 4 MiB prefix, stops at a second image header or trailer, and does not decode later pixels or enumerate the frame count. An incomplete/malformed probe reports unknown animation status. GIF total count stays unknown.

WebP, AVIF and default APNG `decoder_frame_count` is the decoder's reported count. Selected later APNG validates the declared count against frame-control chunks; neither is verification that every frame is decodable. APNG count includes a separate fallback image. `duration_ms` is the selected-frame delay (raw frame-control rational delay for strict APNG), not actual playback pacing. `loop_field` is the raw format-specific field; `loop_field_kind` explains which field it is (GIF Netscape, APNG num_plays, WebP loop count). Do not compare them as a shared loop-count definition. A selected frame uses the existing alpha and source-coordinate rules.

### Strict APNG later frames

Strict APNG accepts local non-interlaced 8-bit grayscale, RGB, indexed, grayscale-alpha and RGBA PNGs only. Its separate fallback is not part of animation composition. It validates bounded chunks, sequence, CRC, palette/transparency, dimensions and selected compressed scanlines, then decodes each selected subframe as a still PNG.

- SOURCE, opaque/transparent OVER and partial-alpha OVER onto clear pixels are exact in this subset. Any partial-alpha OVER onto a nontransparent pixel in the selected prefix is refused. All three disposal modes are supported; first-frame PREVIOUS clears the affected rectangle.
- Additional selected APNG limits: 4 million canvas pixels, 16,384 chunks and 4,096 declared animation frames. Unselected compressed frame pixels are not verified. Hidden RGB under zero alpha is not measured.
- The existing white matte and native coordinate rules apply; no color management, playback timing guarantee, or whole-animation claim. See the [frozen evaluation](../../benchmark/apng-selected-frames/README.md).

Legacy locate/compare operations remain frame-zero-only; still-only occurrence and viewport searches abstain on animated or uncertain GIF inputs.

## Multi-page TIFF

Select a supported classic TIFF main-directory index with `page_index` or `--page-index`; [examples, scope and page-local coordinates](tiff-pages.md). This is separate from animation frame selection. The default first TIFF image and single-page display option remain unchanged.
