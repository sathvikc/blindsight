# Which pixels does Blindsight measure?

By default, Blindsight measures the first decoded image. It composites transparency on white and leaves color channels in the decoder's color space. A TIFF decoder may already have applied orientation. Pick a different view explicitly and use the same settings for the overview and crop.

| If you need… | Start here |
| --- | --- |
| An alpha or high-bit-depth image | [White background and sample precision](#transparent-images) |
| Colors as rendered by a supported profile | [Profile-managed colors](#profile-managed-colors) |
| A photo from an iPhone in HEIC format | [Convert a chosen HEIF/HEIC primary first](#heif-and-heic-camera-images) |
| Coordinates that follow a photo's EXIF orientation | [Source orientation](#source-orientation-and-coordinates) |
| A particular frame or page | [Animation frames](#animated-raster-frames) or [TIFF pages](#multi-page-tiff) |

## Transparent images

Extraction describes the selected decoded frame (index zero by default) on a white canvas when any pixel is not fully opaque. This includes PNG alpha, grayscale alpha and palette/transparency-key images. Another background can look different. Fully transparent pixels contribute white, not their stored hidden RGB values. Counts and rendering use decoded 8-bit samples, not the original higher-precision channel values.

1-, 2-, 4- and 8-bit grayscale and palette PNG keys are supported, as are 8-bit RGB transparency keys. Associated grayscale TIFF alpha is unpremultiplied before compositing when the installed Pillow decoder supports it; Pillow 10.4.0 cannot open those files and raises a decoding error.

For 1-, 2- and 4-bit grayscale PNGs, the original key's low bits determine transparency ([PNG specification](https://www.w3.org/TR/png-3/#11tRNS)). Encoders should zero unused high bits; decoders must ignore them. For supported keyed PNGs, Blindsight checks for a single valid transparency chunk after the palette (if present) and before image data. Indexed alpha tables can be shorter than the palette; the remaining entries are opaque. This is not a complete PNG validator. Do not modify an image source while it is being read.

A 16-bit PNG with a transparency key is rejected before extraction or cropping (even if that key is unused): the decoder can lose the precision needed to distinguish matching from nonmatching samples. Composite such an image with a decoder that preserves its original key first, then supply the opaque result.

For an ordinary, still 16-bit **grayscale** PNG without a key, extraction reduces the full unsigned sample range to 8 bits: 0 → 0, 32768 → 128 and 65535 → 255 (nearest sample fraction). This corrects clipped-to-white measurements in earlier versions.

Native and display-coordinate crops use the same conversion before resizing; the exact native color-region query uses this same RGB8 proxy. The original decoded samples remain available to plugins through `ctx.pil`.

This is not a gamma or ICC conversion, observed-range normalization, HDR tone mapping or measurement of original scientific values.

For a decoder-supported, opaque, single-image unsigned grayscale TIFF16 with MINISBLACK (zero is black), the same mapping is used for ordinary overviews and crops in the existing decoder-oriented coordinate frame.

It requires retained uint16 samples, one sample per pixel and matching TIFF metadata; no page enumeration, profile application or scientific calibration. Explicit later/main-IFD selection and exact color-region queries still do not support TIFF16.

Other TIFF sample layouts (including MINISWHITE, signed and float, RGB/alpha and multi-page default-first behavior), RGB/alpha PNG, APNG and legacy pairwise decoding retain their previous behavior.

If you need a particular tone curve, calibrated scientific samples or a layout outside this scope, convert the intended raster yourself to a local RGB8 proxy. [TIFF16 correction and evidence](../../benchmark/gray16-tiff/README.md).

JSON includes `image_view` with `alpha_composite` (#ffffff) and counts of zero, partial and fully opaque source pixels. Text includes the same rendering assumption even if you omit Stats. In a region request these counts describe the crop. Fully opaque images do not get this field or notice.

EXIF still describes the original source, not the composite. The default keeps native decoder coordinates; opt in to display orientation below. By default no color-profile conversion is applied.

All built-in visual modules use the same rendering, including OCR, code detection and table cells. This is a rendering correction, not a promise of perfect recognition or a privacy/security tool. Optional plugins can access the raw source.

The older explicit two-image locator/comparator keep their original loading behavior; occurrence and viewport overlap operations keep their existing input rules. Composite images yourself before a pairwise operation if that is the intended comparison.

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

If you need to inspect a trusted local camera image, explicitly install a decoder of your choice and convert a chosen primary to a local PNG first. The [tested optional pillow-heif recipe](../../benchmark/heif-primary/README.md) records which decoder-selected primary it converted and retains decoded RGB or RGBA samples.

It omits source metadata and profiles, does not preserve original bit depth, HDR, depth maps or all container items, and does not establish stored-frame geometry. Analyze and crop the proxy, not the original HEIF. No decoder is installed or registered automatically by BlindSight.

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

**When display mode works.** Use a still JPEG, PNG or single-page classic TIFF (not BigTIFF). Each of the eight EXIF transforms, including mirrors, is applied once. A TIFF the decoder has already oriented is not rotated again. APNG, other animated images and later frame selection are not supported in display mode.

**How orientation is checked.** The reader checks the bounded classic IFD0 entry table in a TIFF, or in the EXIF bytes exposed by the JPEG/PNG decoder. A present orientation must be one SHORT value that agrees with the decoder. If both report no orientation, use identity. Reject duplicates, invalid values, out-of-bounds entries, a tag reported only outside that IFD0, and unverified cases. This does not validate unrelated metadata or every decoder.

For explicit PNG display coordinates, Blindsight also checks that a source eXIf chunk is unique and agrees with the decoder's EXIF bytes by length and checksum. It rejects eXIf between IDAT chunks. One eXIf after image data remains supported for [older PNG files](https://rsync.osuosl.org/pub/libpng/documents/pngext-1.5.0.html). This is a bounded metadata check, not validation of all PNG chunks or proof that the file was not changed while reading.

**When orientation cannot be verified.** The requested display view fails rather than returning measurements in a different frame. Python raises `DisplayCoordinateError` (a `ValueError`) for conflicting or invalid orientation metadata; its `reason` identifies the problem and `native_retry` indicates whether explicitly trying native pixels may help. CLI and MCP show the same reason in an error message, for example `[display_coordinates:png_exif_duplicate]`. Other reason codes are `png_exif_misplaced`, `png_exif_decoder_mismatch`, `exif_orientation_unverified` and `invalid_exif_orientation`.

For these JPEG/PNG orientation failures, try a new request with `coordinate_frame="native"` (CLI: `--coordinate-frame native`) if decoder-native pixels are useful. Recompute any crop using that frame. It may still fail to decode; TIFF and unrelated decoding, profile or transparency errors do not receive this hint. The failed display request never returns native measurements automatically.

**What the descriptor says.** `source_orientation` records the source code, transform, encoded size, metadata-directed display size, actual decoded size, coordinate frame and `exif_applied`. Display mode adds `requested_frame: "display"`, `analyzed_size` and `applied_by` (`blindsight`, `tiff-decoder` or `none`).

If the checked tag is absent, `code` and `valid` are null and the display view is identity. The notice does not depend on selecting Stats or EXIF. The EXIF module always describes the source metadata, not a rewritten file.

**When cropping.** The full raster is oriented before resizing or interpreting the crop. These orthogonal transforms use no interpolation. Transparency still uses a white matte. The extra full-resolution raster may increase peak memory; decoded pixel limits still apply. A viewer may make other crop, rotation or color-management choices.

`inspect_region` returns `original_width`, `original_height` and the integer crop box in the chosen source frame. Positions inside its modules are local to the crop:

| Source | Crop coordinate label |
| --- | --- |
| Display selection, even identity | `crop-local-display` |
| Native TIFF already oriented by the decoder | `crop-local-display` |
| Native stored raster | `crop-local-encoded` |

The crop has no original EXIF tags; inspect the original for those. Pairwise APIs do not accept display selection and reject nonidentity oriented TIFF. If the comparison needs oriented, opaque pixels, supply those rasters yourself.

[Run the document and QR example](../../examples/display-coordinates/README.md), or see [the exact pixel and crop evaluation](../../benchmark/display-coordinates/README.md). This option changes visual coordinates, not the recognition algorithms. OCR and code reads can still be wrong.

## Animated raster frames

The default descriptor measures **decoder index 0 only**. JSON `source_frame` and the text notice state the measured index, role, and animation status for GIF, APNG, WebP and animated AVIF when known or uncertain. No whole-animation conclusion follows from one frame.

APNG can supply a fallback/poster at index 0, separate from its actual animation. Explicit later APNG selection uses a separate strict subframe decoder; it never trusts the existing dependency's animation compositor for that path.

Animated AVIF requires a Pillow build with an AVIF decoder. When Pillow reports multiple frames, BlindSight reports the selected decoder index (zero by default), its reported count and selected delay if available. AVIF loop metadata is unavailable (`loop_field` is `null` and `loop_field_kind` is `"unavailable"`).

Pillow supplies 8-bit RGB or RGBA even for higher-bit-depth sources. Use the native decoded view for AVIF, including explicit later indices on compatible builds. Coordinates refer to the decoder's returned raster, not necessarily the container's display layout; some track display transforms are not exposed by Pillow.

The count and delay are decoder reports, not a playback or whole-sequence guarantee. No display, ICC, HDR or original sample-precision claim. [First-frame disclosure](../../benchmark/avif-frame-scope/README.md), [later-frame evidence and limits](../../benchmark/avif-later-selection/README.md).

To inspect one later GIF, WebP, decoder-supported AVIF or supported APNG frame:

```python
from blindsight import extract
d = extract("demo.gif", frame_index=2, modules=["ocr", "codes"])
print(d.to_json())
```

`frame_index` is a zero-based decoder index (0–31), not a timestamp. Later selection is limited to 16 MiB compressed source files and 32 million cumulative canvas pixels through the selected index. These limits reduce work; they are not a guarantee of total memory, decode time or compressed-header safety.

Invalid, oversized or unavailable indices fail instead of returning a different frame. GIF default probing reads at most a 4 MiB prefix, stops at a second image header or trailer, and does not decode later pixels or enumerate the frame count. An incomplete/malformed probe reports unknown animation status. GIF total count stays unknown.

WebP, AVIF and default APNG `decoder_frame_count` is the decoder's reported count. Selected later APNG validates the declared count against frame-control chunks; neither is verification that every frame is decodable. APNG count includes a separate fallback image.

`duration_ms` is the selected-frame delay (raw frame-control rational delay for strict APNG), not actual playback pacing. `loop_field` is the raw format-specific field; `loop_field_kind` explains which field it is (GIF Netscape, APNG num_plays, WebP loop count). Do not compare them as a shared loop-count definition.

A selected frame uses the existing alpha and source-coordinate rules.

### Strict APNG later frames

Strict APNG accepts local non-interlaced 8-bit grayscale, RGB, indexed, grayscale-alpha and RGBA PNGs only. Its separate fallback is not part of animation composition. It validates bounded chunks, sequence, CRC, palette/transparency, dimensions and selected compressed scanlines, then decodes each selected subframe as a still PNG.

- SOURCE, opaque/transparent OVER and partial-alpha OVER onto clear pixels are exact in this subset. Any partial-alpha OVER onto a nontransparent pixel in the selected prefix is refused. All three disposal modes are supported; first-frame PREVIOUS clears the affected rectangle.
- Additional selected APNG limits: 4 million canvas pixels, 16,384 chunks and 4,096 declared animation frames. Unselected compressed frame pixels are not verified. Hidden RGB under zero alpha is not measured.
- The existing white matte and native coordinate rules apply; no color management, playback timing guarantee, or whole-animation claim. See the [frozen evaluation](../../benchmark/apng-selected-frames/README.md).

Legacy locate/compare operations remain frame-zero-only; still-only occurrence and viewport searches abstain on animated or uncertain GIF inputs.

## Multi-page TIFF

Select a supported classic TIFF main-directory index with `page_index` or `--page-index`; [examples, scope and page-local coordinates](tiff-pages.md). This is separate from animation frame selection. The default first TIFF image and single-page display option remain unchanged.
