# Tiny color grids (0.7.4)

A valid 1×137 image used to return the entire colors module as unavailable (`cannot convert float NaN to integer`). A fixed three-way split on an axis shorter than three pixels creates empty slices. The failure also affected thin working rasters produced by downscaling otherwise valid full-resolution images.

The fix uses `min(3, working dimension)` cells per axis, preserving the existing integer partition boundaries and bucketed color measurement. Each cell has at least one pixel; the cells partition the working raster exactly once. JSON `modules.colors.data.grid` is a row-major matrix with one to three rows and columns. Full-axis cells have no location letter for that axis, halves use the two outer labels, thirds use all three, and a whole-image cell is `ALL`. This is about raster evidence, not scene meaning. The MCP crop minimum remains 4×4 original pixels; ordinary valid thin crops can still downscale below three pixels.

## Regression evidence

On exact 0.7.3 (`b6a7dbed48d719203f9bc5097ca26b0312823ab4`), the original suite passed 249 tests. Before changing the runtime, 27 new checks were frozen in a local test-only commit (tree `ec1a5195c08519c937f609b224a8cc715bca7f88`): 23 failed and four ordinary-size controls passed. The corrected implementation passed all 27 and the complete 276-test suite.

The fixtures are synthesized, not external images: eight tiny direct dimensions, two ordinary controls, seven explicit pixel-partition checks, four thin downsampled working cases, five decoded image modes (1-bit, L, P, RGBA, CMYK) and one real framed MCP thin-crop regression. The test asserts exact swatch cells and text labels, no duplicate or empty cells, and the existing minimum-crop rejection. The frozen chronology is local and not independently witnessed.

```sh
python -m pytest tests/test_colors_tiny_grid.py \
  tests/test_mcp_server.py::test_color_grid_on_downsampled_thin_crop -q
python -m pytest tests/ -q
```

## Ordinary-image output preservation

The unchanged baseline was run first. After the patch, raw stdout from the actual `python -m blindsight` CLI was re-extracted using the same file path and format for each input. All eight paired text and JSON outputs respectively matched byte-for-byte (SHA-256 equality). Six synthetic showcase images used the normal default module selection; two already verified public-domain photographs used `stats,ocr,tables,colors,regions,structure,shapes,codes`, excluding face and EXIF processing. No new external images were acquired or copied into the repository. Source SHA-256 values were checked against the first eight entries in [the existing frozen performance manifest](../performance/fixtures.json); photograph credits and source links are in [the public-domain photo manifest](../natural_photos/sources.json).

| Case | Text bytes | JSON bytes | Baseline/candidate stdout |
|---|---:|---:|---|
| Synthetic receipt | 1,198 | 12,948 | identical |
| Synthetic ruled table | 1,759 | 13,041 | identical |
| Synthetic bar chart | 1,321 | 9,964 | identical |
| Synthetic UI | 1,765 | 11,252 | identical |
| Synthetic QR | 1,145 | 7,080 | identical |
| Synthetic barcode | 901 | 5,237 | identical |
| Rose photograph | 1,368 | 8,539 | identical |
| Produce photograph | 1,232 | 7,741 | identical |

The sizes include CLI newlines and path labels, so absolute sizes depend on the common input path. Reproduce by running the following in each checkout with the same absolute input path and comparing both captured outputs. For the two photo cases add `--modules stats,ocr,tables,colors,regions,structure,shapes,codes` in both versions.

```sh
# Before and after must read the same image file; compare per format.
(cd "$BASELINE_CHECKOUT" && python -m blindsight "$IMAGE" --format text) > before.txt
(cd "$CANDIDATE_CHECKOUT" && python -m blindsight "$IMAGE" --format text) > after.txt
cmp before.txt after.txt
(cd "$BASELINE_CHECKOUT" && python -m blindsight "$IMAGE" --format json) > before.json
(cd "$CANDIDATE_CHECKOUT" && python -m blindsight "$IMAGE" --format json) > after.json
cmp before.json after.json
```

Python 3.12.16, NumPy 2.3.5, Pillow 13.0.0, OpenCV 4.14.0, pytesseract 0.3.13 and Tesseract 5.5.0. An offline built and installed 0.7.4 wheel was additionally checked: all 24 packaged Python files matched the source byte-for-byte, and installed Python API, CLI text/JSON and MCP JSON agreed on a 1×137 red image. No dependency change, no performance or broad recognition-accuracy claim. Other modules are not changed or guaranteed to be available for tiny rasters.
