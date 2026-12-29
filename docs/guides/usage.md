# Python and command line

## Usage

Use `-f json -o result.json` to write a report to a file. The parent directory must already exist. If that file cannot be written, the CLI reports the error on stderr and exits with status 1. Errors raised while printing to stdout also get a short diagnostic; a buffer that fails only after the CLI returns is handled by the host.

### Command line

```bash
# Full descriptor to stdout
python blindsight.py photo.jpg

# JSON instead of text
python blindsight.py photo.jpg --format json

# Only specific modules
python blindsight.py photo.jpg --modules ocr,colors,codes

# Grid estimates without reading table cells
blindsight sheet.png -m tables --no-table-text

# Write to a file
python blindsight.py photo.jpg --output descriptor.txt
```

If installed (`pipx install .` or `pip install -e .`) the `blindsight` command and `python -m blindsight` work the same way — the `pipx` install works from any directory with no venv activation needed.

### Library

```python
from blindsight import extract

descriptor = extract("photo.jpg")
print(descriptor.to_text())      # LLM-friendly text block
data = descriptor.to_json()      # structured dict

ocr = descriptor.get("ocr")
if ocr is not None and ocr.available:
    print(ocr.data["text"])
```

The Python path can be a string or a string-backed `pathlib.Path` (or other `os.PathLike`). For a full image, the returned `source` is the exact filesystem path string, so `json.dumps(descriptor.to_json())` works without a custom path serializer. It is not resolved to an absolute path or expanded. Byte paths and file-like objects are not part of this filesystem API; use a string path. MCP has a separate source transport for URLs and inline images.

Before sending a descriptor to a model, [choose and review the fields you share](model-handoff.md). The default includes EXIF and the source label.

The committed [full QR-code descriptor](../../examples/results/qr_code.descriptor.txt) shows all default sections on the original example. It is a historical snapshot; output can differ by environment.

For a multi-column document, try `extract("report.png", ocr_order="engine")` or `blindsight report.png --ocr-order engine` to preserve the original Tesseract sequence rather than the default spatial block order. [Engine groups and limits](../reference/reading-images.md#preserve-ocr-engine-order).

## Locate a crop in an image

Use `blindsight crop.jpg --locate-in original.jpg -f json` or `locate_image("crop.jpg", "original.jpg")`. This is a separate, explicit local two-image operation, not a descriptor module. See [the result contract](../reference/image-location.md).

## Compare local appearance changes

Use `blindsight query.jpg --compare-to reference.jpg -f json` or `compare_images("query.jpg", "reference.jpg")`. This is separate from the strict locator and returns supported local residual regions or abstains. See [the result contract and sensitivity limits](../reference/image-changes.md). If you already know both rasters share the same native coordinates, use `blindsight before.png --compare-pixels-to after.png -f json` or `compare_pixel_changes` for [exact pixel differences](../reference/pixel-changes.md). Add `--pixel-sample-mode gray16` only when both sources are opaque grayscale PNG16 and full sample precision matters.

## Check geometric crop retention

After locating a derivative in its master, use [`measure_region_retention`](../reference/region-retention.md) on a caller-selected master rectangle to distinguish fully retained, partial, outside and indeterminate geometry. It reuses the saved measurement without image I/O and does not measure pixel agreement.

## Output budgets and crop coordinates

Full text remains the default. To bound the text passed to a model, use `descriptor.to_text(max_chars=1200)`, `blindsight image.png --max-chars 1200`, or the MCP `describe_image` / `inspect_region` argument `max_chars: 1200`.

The budget counts Python string characters (not tokens or UTF-8 bytes, and excludes the CLI's final newline). Extraction still runs all selected modules. Whole sections are preferred in the order codes, OCR, tables, then the remaining selected modules. No individual result is shortened.

Each omitted module is named together with its availability; omission is not a negative finding. A short section can use fewer characters than its own omission entry, so the formatter considers it when fitting earlier-priority sections. The request fails only if no complete-section result with its required header and omission notice fits. Request a specific module or full output when more evidence is needed.

JSON is always full for the selected modules; a text budget with JSON is rejected. For exact selected fields instead of a whole-section text budget, select modules first, then pick fields in your caller (and retain required coordinate scope or availability). [Measured examples and limits](../../benchmark/budget-feasibility/README.md).

Inspect only a region without first saving a new image:

```python
detail = extract("report.png", modules=["ocr"], crop=(0.1, 0.2, 0.8, 0.9))
print(detail.region)
```

```sh
blindsight report.png --crop 0.1 0.2 0.8 0.9 -m ocr -f json
```

The same four edges are `x0`, `y0`, `x1`, `y1` in MCP `inspect_region`. Coordinates are fractions of the **analyzed source raster** (encoded JPEG/PNG or decoder-oriented TIFF by default). Set `coordinate_frame: "display"` consistently in overview and crop to follow EXIF display coordinates for supported still images. See [source orientation](../reference/reading-images.md#source-orientation-and-coordinates) before using coordinates from a photo viewer. Crop boundaries are rounded to integer source pixels. A crop smaller than 4×4 source pixels is rejected. Text and JSON preserve the original size, frame/page scope and actual crop bounds; JSON returns them in `region` and source metadata, alongside crop-local module output. The source label includes the requested region. The same rules apply to all three entry points. Python and CLI remain local-file operations.

For a normalized crop coordinate `(u, v)`, map back using `x=(left + u*(right-left))/original_width` and `y=(top + v*(bottom-top))/original_height`. Right and bottom are exclusive. Reported normalized geometry is approximate and some modules round their positions.

For source EXIF, inspect the original rather than the crop. The crop follows the selected source frame and the existing white-canvas transparency rule. [Evaluation and limitations](../../benchmark/evidence/README.md).

## Find repeated local patches

Use `blindsight icon.png --find-occurrences-in window.png -f json` or `find_occurrences("icon.png", "window.png")`. It checks same-scale raster appearance rather than semantic object identity. See [the result contract](../reference/image-occurrences.md).

## Measure overlap between viewport images

Use `blindsight first.png --overlap-with second.png -f json` or `measure_viewport_overlap("first.png", "second.png")`. It returns witnessed vertical raster displacement or abstains; no screenshot stitching. See [the result contract](../reference/viewport-overlap.md).

### Inspect one animation frame

Use `blindsight demo.webp --frame-index 3 -f json`, or `extract("demo.gif", frame_index=2)`. The same `frame_index` argument works in MCP describe_image, read_text and inspect_region. A crop is always taken from the selected decoder frame; keep the index unchanged when following up on a reported feature. Later indices are supported for GIF/WebP, decoder-supported AVIF (native decoded 8-bit view only) and strict noninterlaced 8-bit APNG, with bounded source size, frame index and cumulative canvas area. APNG index 0 may be a separate fallback. Partial-alpha OVER on nontransparent pixels in the selected APNG prefix is refused. See [animated raster frames](../reference/reading-images.md#animated-raster-frames) for exact semantics and limits.

## Find pixels of a specified color

Use `blindsight chart.png --measure-color '#002b5c' --color-min-pixels 16 -f json` or `measure_color_regions("chart.png", "#002b5c", min_pixels=16)`. Add `--crop x0 y0 x1 y1` (normalized native source edges) to measure a region directly. For several queries on the same source, use `measure_color_regions_batch` or `--measure-colors` with a JSON list. Exact decoded RGB pixel counts and 8-connected component bounds, not chart values or object counts. [Contract and limits](../reference/color-regions.md).

For caller-selected native rows or columns, use `measure_color_runs` or `--measure-color-runs` to return exact matching intervals rather than repeated component boxes. [Color runs contract](../reference/color-runs.md).

For selected native pixel indices, `measure_color_connectivity` or `--measure-color-connectivity` groups matching seeds by exact eight-neighbor connected color, without returning unrelated regions. [Connectivity contract](../reference/color-connectivity.md).

When the RGB code is unknown, `measure_color_palette` or `--measure-color-palette` reports actual exact RGB8 sample frequencies, a bounded list and omitted counts from the full native image or an explicit native crop. [Exact palette contract](../reference/color-palette.md).

## Profile-managed colors

Keep decoded colors by default, or use `extract("photo.jpg", color_mode="icc-srgb")` / `blindsight photo.jpg --color-mode icc-srgb -f json` for an explicit embedded RGB/gray matrix ICC conversion. It is independent of EXIF coordinate selection. For crops use the same color mode as the overview. [Supported profiles and refusals](../reference/reading-images.md#profile-managed-colors).

## Experimental indexed color

Select `indexed_color` to get a bounded letter grid with a quantized RGB legend: `blindsight image.png -m indexed_color` or `extract("image.png", modules=["indexed_color"])`. It is not part of the default descriptor. [Example and limits](../reference/indexed-color.md).

### Select one TIFF page

`blindsight book.tif --page-index 150 -m ocr,regions` (Python: `extract("book.tif", page_index=150)`). Requires supported classic TIFF and native decoded coordinates. [Page-local evidence and limits](../reference/tiff-pages.md).

For a known text query, `blindsight screenshot.png --locate-text "Help center access" -f json` returns bounded observed token candidates; see [exact text locations](../reference/text-locations.md).
