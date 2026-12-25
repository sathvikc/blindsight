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

Eight tools: start with an overview and request details as needed; use explicit location or change comparison for two images.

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
| `capabilities` | What's installed (e.g. whether Tesseract is present) and how to combine the tools |

Use `inspect_region` when the overview cannot resolve small details. Set `ocr_order: "engine"` on describe, read or crop to preserve the actual Tesseract sequence instead of spatial block sorting; it is not verified human order. For photo-viewer coordinates, set `coordinate_frame: "display"` on both the initial request and crop (still JPEG/PNG/single-page classic TIFF only). Missing or uncertain output is not proof a feature is absent. The server accepts explicit file paths, URLs and inline images, so use it only with trusted clients and appropriate file/network permissions. Decoded URLs are never automatically opened. See [output budgets and coordinate conventions](usage.md#output-budgets-and-crop-coordinates).
