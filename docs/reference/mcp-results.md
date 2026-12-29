# Read an MCP result

Check `result.isError` before using a tool response. With `format: "json"` and a modern client, read `result.structuredContent`. If your client only receives text, parse the JSON in `result.content[0].text`. An empty list or an unavailable module is not proof that the image contains nothing.

For example, after initialization, send:

```json
{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"describe_image","arguments":{"source":"/absolute/path/qr.png","modules":["codes"],"format":"json"}}}
```

Use `format: "json"` when your code needs exact measured fields. After negotiating MCP `2025-06-18`, the tools that support JSON also return the same object as native `result.structuredContent`. The original pretty-printed JSON remains in `result.content[0].text` for clients that render it. Text requests are unchanged; clients using `2025-03-26` or `2024-11-05` still receive only the old text block. Python `to_json()` and CLI `-f json` are unchanged.

## Opt in to output schemas

If your client discovers and validates output schemas, set this server environment variable:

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

In this opt-in mode, a modern session advertises an `outputSchema` for each tool that supports JSON and defaults them to JSON. Explicit text requests fail instead of returning an invalid schema result; `max_chars` is text-only. `read_text` and `capabilities` remain text tools. Older negotiated versions ignore the opt-in.

For machine-readable OCR, request `describe_image` with `modules: ["ocr", "tables"]`; for one known literal query, use `locate_text`; for several in one image, use `locate_text_batch` to return ordered observed candidates. Only these two tools accept optional locally installed `ocr_language`; an explicit result records the requested choice even when initialization cannot be verified. It is not a language detection or recognition guarantee. To use compact text and native JSON in the same session, omit the environment variable; the normal tool definitions do not advertise an output schema because an ordinary successful text call has no structured result.

For text-only OCR, `read_text` with `include_positions: true` returns the same three-decimal line coordinates as the JSON descriptor. Use the same source, orientation and frame/page selection with `inspect_region`. These are approximate OCR line boxes, not exact glyph bounds; a very small or out-of-image box may still be refused.

## Distinguish a tool error from no measurement

For the QR request above, read the `modules.codes` entry from the descriptor. A successful measured abstention, unavailable module, omitted module, empty match list or capped/truncated evidence is not a transport error and does not prove absence. An actual call error has `isError: true` and no structured evidence.

Native JSON also refuses malformed non-object module data or nonfinite numbers from a faulty plugin rather than returning invalid structured evidence; the plugin module contract already requires a serializable dictionary.

The server version comes from the negotiated `initialize` result; no new version or confidence field is added to the measurement JSON.

Schemas describe the descriptor envelope (including crop mapping, alpha, frame and orientation metadata), module availability and pairwise/color result shapes and status-specific required fields.

Module-specific `data` is intentionally open because its optional fields depend on selected modules, OCR evidence and explicitly enabled plugins. The schemas do not validate the truth or completeness of image measurements, cross-field geometry invariants or a universal confidence score.

Coordinates retain their [operation-specific conventions](../guides/usage.md#output-budgets-and-crop-coordinates).

## Request and transport errors

Send one UTF-8 JSON-RPC 2.0 object per line. Use a string or integer request ID and object parameters; a one-way message without an ID gets no reply and does not invoke a tool or negotiate a session. An initialize request needs a nonempty string protocolVersion; an unsupported version string still negotiates the newest supported revision.

Malformed JSON or UTF-8 returns a JSON-RPC parse error (-32700). An invalid request envelope or ID returns -32600; invalid method parameters return -32602. These protocol errors are separate from a successful tool response with isError set to true. The next valid request can still be served. For older callers that send a nonempty JSON array on one line, the server retains its compatibility behavior of sending each reply on a separate line; modern MCP clients send individual messages. The stdio wire uses UTF-8 independently of the server environment's Python console encoding.

## Response size

Native JSON carries two representations on the wire for compatibility. This increases response bytes and serialization work for explicit JSON requests but does not rerun image extraction.

Use default text for a compact model context, select only needed modules for JSON, and read the native object rather than feeding both copies to a model. No client-side SDK or new runtime dependency is required by Blindsight.

See the [MCP 2025-06-18 tool specification](https://modelcontextprotocol.io/specification/2025-06-18/server/tools) and [transport evidence](../../benchmark/mcp-structured-evidence/README.md).

For an optional lossy color grid, select `modules: ["indexed_color"]` in `describe_image` or `inspect_region`. The default descriptor is unchanged; use JSON for the palette and grid fields or text for the complete legended grid. [Experimental scope](indexed-color.md).
