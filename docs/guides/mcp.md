# MCP server

Blindsight runs locally over [MCP](https://modelcontextprotocol.io) stdio. It reports measurements, not a general description of everything in a picture. The server adds no SDK dependency. Give it only to trusted clients: it accepts image paths, explicit URLs and inline data.

## Configure the MCP server

From a checkout, install with `pipx` to put `blindsight-mcp` on your PATH. For Claude Code:

```bash
pipx install .                # or pipx install ".[ocr]"
claude mcp add blindsight -- blindsight-mcp
```

For clients that use an `mcpServers` config:

```json
{
  "mcpServers": {
    "blindsight": {
      "command": "blindsight-mcp"
    }
  }
}
```

If you used a virtual environment instead, give the client the absolute path to its Python interpreter. The client starts in its own directory and does not activate your shell's environment:

```bash
claude mcp add blindsight -- /absolute/path/to/blindsight/.venv/bin/python -m blindsight.mcp_server
```

```json
{
  "mcpServers": {
    "blindsight": {
      "command": "/absolute/path/to/blindsight/.venv/bin/python",
      "args": ["-m", "blindsight.mcp_server"]
    }
  }
}
```

For other install options, see [installation](installation.md). [Third-party plugins](../reference/plugins.md) are off unless you set `BLINDSIGHT_ENABLE_PLUGINS=1` in the client's server environment.

## Try one image

For a quick overview, use `describe_image` with the modules that answer your question. For example, call it with these arguments and replace the path with an image on the server:

```json
{"source":"/absolute/path/qr.png","modules":["codes"],"format":"json"}
```

Read `modules.codes` from the returned descriptor. A missed code is not proof that no code exists. Use `inspect_region` for a closer look. The server never opens a URL just because a barcode contained one.

## Image sources

Overview, text and region inspection accept local paths, explicit HTTP(S) URLs, base64 data URIs (for example, `data:image/png;base64,...`) or bare base64 image data. For a data URI use the terminal `;base64` marker and raw base64 payload; plain or percent-encoded payloads are not supported. The header must have valid media-type and parameter token structure, including valid URL escapes in metadata tokens. Escaped metadata is not decoded. These labels are not interpreted as an image format declaration: the image decoder determines the actual format.

URL and inline downloads are bounded to 30 MiB (31,457,280 bytes). Incomplete declared HTTP bodies, structurally malformed response headers and invalid or ambiguous declared framing are errors, not partial image evidence. Lengthless responses and chunked framing recognized by Python's HTTP decoder are supported; other transfer codings are refused. This is not a wire validator: Python may accept malformed chunk delimiters, signed chunk sizes or a missing final trailer blank line. The 30-second network timeout applies to blocking socket operations, not a guaranteed whole-transfer deadline. Use trusted clients and explicit URLs; the server does not automatically fetch links found in an image. Exact native color and pairwise pixel tools take existing local files. Native RGB8 still PNG/JPEG color regions and palettes can select crops of at most 4 million pixels from originals up to 9 million pixels. For a larger-source color batch every query needs such a crop; aggregate work stays at 8 million measured pixels. Runs, connectivity and full native color queries retain their 4-million-pixel original cap.

## Pick a tool

For an exact color, row, seed, or known text query, go directly to the matching tool instead of requesting a full descriptor. The [measurement walkthrough](exact-measurements.md) shows how these tools work together.

| Tool | What it does |
|---|---|
| `describe_image` | Measure the selected modules for an image path, URL, base64 data URI or bare base64 input |
| `read_text` | Read OCR text and paragraphs, plus cells in supported ruled tables |
| `locate_text` | Find exact observed token candidates with measured word geometry and optional spacing and installed language choice ([contract](../reference/text-locations.md)) |
| `locate_text_batch` | Run 1–8 known literal queries on one OCR extraction with shared options ([contract](../reference/text-locations.md#locate-several-known-strings-in-one-image)) |
| `inspect_region` | Measure a region of the original pixels, within the usual analysis-size cap |
| `locate_image` | Compare two local image files; locate a whole query or abstain, with measured image-space evidence ([contract](../reference/image-location.md)) |
| `compare_images` | Report supported salient local differences after bounded alignment; never a proof of equality ([contract](../reference/image-changes.md)) |
| `compare_pixel_changes` | Exact decoded RGB8 changes, or opt-in unsigned grayscale PNG16 samples, at known matching native coordinates; no alignment ([contract](../reference/pixel-changes.md)) |
| `find_occurrences` | Find distinct same-scale raster patches using full RGB pixel checks; not an object count ([contract](../reference/image-occurrences.md)) |
| `measure_viewport_overlap` | Measure witnessed vertical displacement between two same-size local screenshot rasters; no stitching ([contract](../reference/viewport-overlap.md)) |
| `measure_color_regions` | Count pixels and list connected regions of an explicit RGB color in a local still raster or native crop ([contract](../reference/color-regions.md)) |
| `measure_color_palette` | List 1–64 most frequent actual RGB8 sample colors, exact counts and omitted tail ([contract](../reference/color-palette.md)) |
| `measure_color_connectivity` | Group 1–32 selected native pixels by matching-color adjacency ([contract](../reference/color-connectivity.md)) |
| `measure_color_runs` | Measure native color intervals on 1–32 selected rows or columns ([contract](../reference/color-runs.md)) |
| `measure_color_regions_batch` | Run 1–8 explicit color queries against one decoded local still image ([batch contract](../reference/color-regions.md#measure-several-colors-from-one-source)) |
| `map_region` | Map one supplied rectangle using an existing measured location; get an estimated polygon and enclosing native crop arguments without image decoding ([contract](../reference/region-mapping.md)) |
| `measure_region_retention` | Estimate the fraction of a reference region inside a located query; distinguish partial/outside/indeterminate geometry from unmeasured pixel agreement ([contract](../reference/region-retention.md)) |
| `capabilities` | What's installed (e.g. whether Tesseract is present) and how to combine the tools |

If OCR is unavailable, call `capabilities`. Install the `ocr` extra in the server's environment if its Python wrapper is missing. If the executable check fails, check Tesseract and the server's PATH. A successful version check does not verify language packs. Without OCR, measured table rows and columns can still be available; their text is unavailable, not blank. To skip table cell reading even with OCR installed, set `table_text: false` and `modules: ["tables"]` in `describe_image` or `inspect_region`. General OCR remains independent; `read_text` does not accept this option. [Grid estimates and limits](../reference/modules.md#grid-geometry-without-ocr).

For overview, text and crop requests, keep these choices consistent:

- `ocr_order: "engine"` keeps Tesseract's order instead of spatial sorting. Neither option verifies human reading order.
- `coordinate_frame: "display"` follows the supported still image's EXIF orientation. [Formats and crop coordinates](../reference/image-inputs.md#source-orientation-and-coordinates).
- `color_mode: "icc-srgb"` converts a supported embedded RGB/gray matrix profile. [Formats and profile limits](../reference/image-inputs.md#profile-managed-colors). Pairwise and exact pixel color tools still use decoded RGB.
- `read_text` with `include_positions: true` gives approximate three-decimal OCR line boxes, not glyph bounds. Keep the same frame/page when cropping. Very small or out-of-image boxes can be refused.

[Output budgets and coordinates](usage.md#output-budgets-and-crop-coordinates) apply to every client. Before sending results to a model, read [what the output reveals](model-handoff.md): source labels, selected metadata and visible details are not automatically anonymized.

## Machine-readable results

Request `format: "json"` when you need exact fields. Check `isError` first. On MCP 2025-06-18, supported tools also return native `structuredContent`. Older clients can parse the JSON text. For protocol versions, optional schemas, response costs and error examples, see [read an MCP result](../reference/mcp-results.md).

### TIFF page selection

Pass `page_index` to `describe_image`, `read_text` or `inspect_region`. Use the same zero-based main-directory index for overview and crop; a TIFF page is not an animation frame. [Example and supported subset](../reference/tiff-pages.md).

Pairwise tools do not select later animation frames or TIFF pages. Supplying a nonzero or invalid `frame_index`, or any explicit `page_index`, is a tool error; omit both. An explicit integer `frame_index: 0` keeps the normal default behavior for aligned/legacy pairwise tools. The pixel-change tool accepts `first`, `second`, optional `crop`, `sample_mode` (default `rgb8`, or explicit `gray16` for supported grayscale PNG16), `channel_tolerance` (RGB8 only; 0–254, exact by default) and `format`. A positive tolerance counts pixels with any channel difference greater than that value; zero reported changes is not equality. For a matching native RGB8 PNG/JPEG pair, an explicit crop permits originals up to 9,000,000 pixels each and a measured crop up to 4,000,000 pixels; both sources fully decode. Full comparisons and other formats keep their older original cap. For pairwise evidence from a selected frame or page, supply an explicit local decoded raster for that selection.
