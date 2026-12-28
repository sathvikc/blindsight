# MCP server

## Configure the MCP server

Blindsight ships an [MCP](https://modelcontextprotocol.io) stdio server for supplying measured image evidence to text-only clients. It adds no server SDK dependency. It does not give a text model the ability to see or answer every question about the image.

**Install the package first.** MCP clients launch the server command directly from their *own* working directory, not this repo, so a bare `python -m blindsight.mcp_server` only resolves if `blindsight` is actually installed somewhere that interpreter can import from — not just present in a checkout you happen to be `cd`'d into.

The simplest fix is the `pipx` install from [Install](installation.md) above — it puts `blindsight-mcp` on `PATH` with no venv for the client to worry about. For Claude Code:

```bash
pipx install .                # or pipx install ".[ocr]"
claude mcp add blindsight -- blindsight-mcp
```

or any client that takes the standard `mcpServers` JSON (Cline, Roo, Continue, LibreChat, custom agents running DeepSeek/Qwen/Llama…):

```json
{
  "mcpServers": {
    "blindsight": {
      "command": "blindsight-mcp"
    }
  }
}
```

If you used the editable `.venv` install instead, point the client at the **venv's interpreter by absolute path** — the client does not activate your virtualenv for you, so a bare `python` on `PATH` is a common way this silently breaks:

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

Either way, to also load [third-party plugin modules](../reference/plugins.md) in the server, set `BLINDSIGHT_ENABLE_PLUGINS=1` in the client's `env` block for this server.

Eleven tools: start with an overview and request details as needed; use explicit location or change comparison for two images.

| Tool | What it does |
|---|---|
| `describe_image` | Full descriptor for a path, URL, data URI, or base64 image — the first call for any image |
| `read_text` | Document-shaped deep read: OCR in reading order with paragraph breaks, plus ruled tables cell by cell |
| `inspect_region` | Re-runs extraction on one region *from original pixels (subject to the usual analysis-size cap)* — the model's way to "zoom in" on low-confidence text or small detail |
| `locate_image` | Compare two local image files; locate a whole query or abstain, with measured image-space evidence ([contract](../reference/image-location.md)) |
| `compare_images` | Report supported salient local differences after bounded alignment; never a proof of equality ([contract](../reference/image-changes.md)) |
| `find_occurrences` | Find distinct same-scale raster patches using full RGB pixel checks; not an object count ([contract](../reference/image-occurrences.md)) |
| `measure_viewport_overlap` | Measure witnessed vertical displacement between two same-size local screenshot rasters; no stitching ([contract](../reference/viewport-overlap.md)) |
| `measure_color_regions` | Count pixels and list connected regions of an explicit RGB color in a local still raster ([contract](../reference/color-regions.md)) |
| `map_region` | Map one supplied rectangle using an existing measured location; get an estimated polygon and enclosing native crop arguments without image decoding ([contract](../reference/region-mapping.md)) |
| `measure_region_retention` | Estimate the fraction of a reference region inside a located query; distinguish partial/outside/indeterminate geometry from unmeasured pixel agreement ([contract](../reference/region-retention.md)) |
| `capabilities` | What's installed (e.g. whether Tesseract is present) and how to combine the tools |

If `capabilities` reports that Python OCR support is unavailable, install the `ocr` extra in the environment that runs the server. If it cannot run Tesseract, check that executable and the server's PATH. A version check is not a test of every language pack. Without OCR, a ruled table can still have measured rows and columns; its cell text is unavailable, not blank.

Use `inspect_region` when the overview cannot resolve small details. Set `ocr_order: "engine"` on describe, read or crop to preserve the actual Tesseract sequence instead of spatial block sorting; it is not verified human order. For photo-viewer coordinates, set `coordinate_frame: "display"` on both the initial request and crop (still JPEG/PNG/single-page classic TIFF only). Set `color_mode: "icc-srgb"` on describe, read or crop to convert a supported embedded RGB/gray matrix ICC to 8-bit sRGB; keep the same choice for both overview and crop. [Profile limits](../reference/reading-images.md#profile-managed-colors). Pairwise and exact pixel color tools keep their decoded-RGB contract. Missing or uncertain output is not proof a feature is absent. The server accepts explicit file paths, URLs and inline images, so use it only with trusted clients and appropriate file/network permissions. Decoded URLs are never automatically opened. See [output budgets and coordinate conventions](usage.md#output-budgets-and-crop-coordinates).

Before sharing MCP output or tool arguments with a model, read the [model handoff guide](model-handoff.md). Source labels, selected metadata and visible image evidence are not automatically anonymized.

## Machine-readable results

Use `format: "json"` when your code needs exact measured fields. After negotiating MCP `2025-06-18`, the nine tools that support JSON also return the same object as native `result.structuredContent`. The original pretty-printed JSON remains in `result.content[0].text` for clients that render it. Text requests are unchanged; clients using `2025-03-26` or `2024-11-05` still receive only the old text block. Python `to_json()` and CLI `-f json` are unchanged.

For a client that discovers and validates tool output schemas, set this server's environment variable:

```json
{
  "mcpServers": {
    "blindsight": {
      "command": "blindsight-mcp",
      "env": { "BLINDSIGHT_MCP_JSON_ONLY": "1" }
    }
  }
}
```

In this opt-in mode, a modern session advertises an `outputSchema` for each of the nine JSON tools and defaults them to JSON. Explicit text requests fail instead of returning an invalid schema result; `max_chars` is text-only. `read_text` and `capabilities` remain text tools. Older negotiated versions ignore the opt-in. For machine-readable OCR, request `describe_image` with `modules: ["ocr", "tables"]`. To use compact text and native JSON in the same session, omit the environment variable; the normal tool definitions do not advertise an output schema because an ordinary successful text call has no structured result.

For text-only OCR, `read_text` with `include_positions: true` returns the same three-decimal line coordinates as the JSON descriptor. Use the same source, orientation and frame/page selection with `inspect_region`. These are approximate OCR line boxes, not exact glyph bounds; a very small or out-of-image box may still be refused.

For example, after initialization, send:

```json
{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"describe_image","arguments":{"source":"/absolute/path/qr.png","modules":["codes"],"format":"json"}}}
```

In a modern session read `result.structuredContent.modules.codes` directly; if unavailable in an older client, parse the JSON text. Check `isError` first. A successful measured abstention, unavailable module, omitted module, empty match list or capped/truncated evidence is not a transport error and does not prove absence. An actual call error has `isError: true` and no structured evidence. Native JSON also refuses malformed non-object module data or nonfinite numbers from a faulty plugin rather than returning invalid structured evidence; the plugin module contract already requires a serializable dictionary. The server version comes from the negotiated `initialize` result; no new version or confidence field is added to the measurement JSON.

Schemas describe the descriptor envelope (including crop mapping, alpha, frame and orientation metadata), module availability and pairwise/color result shapes and status-specific required fields. Module-specific `data` is intentionally open because its optional fields depend on selected modules, OCR evidence and explicitly enabled plugins. They do not validate the truth or completeness of image measurements, cross-field geometry invariants or a universal confidence score. Coordinates retain their [operation-specific conventions](usage.md#output-budgets-and-crop-coordinates).

Native JSON carries two representations on the wire for compatibility. This increases response bytes and serialization work for explicit JSON requests but does not rerun image extraction. Use default text for a compact model context, select only needed modules for JSON, and read the native object rather than feeding both copies to a model. No client-side SDK or new runtime dependency is required by Blindsight. See the [MCP 2025-06-18 tool specification](https://modelcontextprotocol.io/specification/2025-06-18/server/tools) and [transport evidence](../../benchmark/mcp-structured-evidence/README.md).

For an optional lossy color grid, select `modules: ["indexed_color"]` in `describe_image` or `inspect_region`. The default descriptor is unchanged; use JSON for the palette and grid fields or text for the complete legended grid. [Experimental scope](../reference/indexed-color.md).

### TIFF page selection

Pass `page_index` in describe_image, read_text or inspect_region. Use the same zero-based main-directory index for overview and crop; a TIFF page is not an animation frame. [Example and supported subset](../reference/tiff-pages.md).

Pairwise tools do not select later animation frames or TIFF pages. Supplying a nonzero or invalid `frame_index`, or any explicit `page_index`, is a tool error; omit both. An explicit integer `frame_index: 0` keeps the normal default behavior. For pairwise evidence from a selected frame or page, supply an explicit local decoded raster for that selection.
