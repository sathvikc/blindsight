<p align="center"> <img src="examples/images/blindsight_logo.png" alt="Blindsight" width="420"> </p>

# Blindsight

Extract checkable facts from images as text or JSON on a local CPU. No hosted inference, GPU requirement or automatic model downloads. Some modules use trained components, including the face cascade and optional Tesseract OCR.

## Start with the question

| Task | Select | What to check |
|---|---|---|
| Trace box connections and arrowheads | `diagram` | Inspect the path and check gaps or crossings. Select explicitly. |
| Find which visible frames share a panel | `containment` | Inspect the four sides and parent IDs. Select explicitly. |
| Follow a route inside an outlined panel | `scoped_diagram` | Inspect frame ancestry and each local path. Experimental; select explicitly. |
| Read a QR or product label | `codes` | Check both the decoded value and the reported format. Printed digits are separate OCR evidence. |
| Read a receipt or drawn grid | `ocr` or `ocr,tables` | Verify critical digits against the original. OCR confidence can be misleading. |
| Compare chart bars or locate a label | `regions` or `ocr,regions,colors` | Layout is derived when OCR text and regions overlap. |
| Check size or capture metadata | `stats,exif` | Metadata can be missing or wrong. |

Omit the selector for the default descriptor. Select `diagram` for box connections, `containment` for nested rectangular outlines, or `scoped_diagram` for routes inside measured frames. Selecting fewer modules saves work and omits other evidence. Unknown names and empty selections are errors. Use `ocr,regions` to request the inputs for `layout`. Plugins remain opt-in.

### Follow a route through a diagram

Can you get from box 0 to box 2 by following the arrows? The [runnable example](examples/diagram_paths.py) draws two diagrams with the same boxes. The first has a bent path through box 3. In the second, a gap breaks the path. Both leave box 1 isolated even though it sits between 0 and 2.

```sh
# From the checkout with dependencies installed. Choose a new directory.
PYTHONPATH=. python examples/diagram_paths.py demo-routes
python blindsight.py demo-routes/whole.png -m diagram -f json
```

```python
from blindsight import extract

d = extract("demo-routes/whole.png", modules=["diagram"])
print(d.to_text())
route = d.diagram_path(0, 2)  # [0, 1] are indices into links
if route is not None:
    graph = d.get("diagram").data
    for index in route:
        print(graph["links"][index])  # ends, arrowheads and measured path
```

For MCP use `{"source":"demo-routes/whole.png","modules":["diagram"],"format":"json"}` with `describe_image` or add crop coordinates with `inspect_region`.

- `nodes` have local integer IDs and approximate `box` bounds [left, top, right, bottom], right and bottom exclusive. Box candidates can include table cells and empty loops. IDs can change after cropping or rescaling.
- A link joins two `ends`. Its ordered `path` runs from the first end to the second and includes bend points. All coordinates are normalized to the image or crop. `heads` lists endpoint IDs where the detector found a filled arrowhead. Either, both or neither can have one. The order in `ends` alone carries no direction.
- `diagram_path(start, end)` returns a shortest sequence of link indices following heads. Use `directed=False` to follow any supported stroke. The same node gives `[]`. Invalid IDs or malformed available graph data raise `ValueError`. `None` means the route lacks evidence or the module was omitted or unavailable. Check `d.get("diagram")` for status.
- `rejected` counts unresolved components near detected boxes by reason. It cannot count everything missed. Thin antialiased lines, touching text, crossings, dashed or diagonal routes, nesting and dark fills can defeat tracing.

This opt-in module uses only local pixel geometry. It needs no OCR, model, color key, region hint or extra dependency. Selecting `ocr` separately invokes a trained recognizer. Blindsight makes no claim about the boxes' meanings or the real-world process.

On [21 held-out cases](benchmark/diagrams/README.md), it found 25/31 synthetic and 7/19 public connections with zero extra connections and two extra box candidates. [Design and next steps](docs/design/DIAGRAMS.md).

### Find nested rectangular enclosures

Which small control sits inside which panel? The [offline example](examples/containment_paths.py) draws faint rectangular outlines. Moving the small rectangle changes its measured parent; removing the outside border changes the root set. No text, caller-supplied boxes, or model is used.

```sh
PYTHONPATH=. python examples/containment_paths.py demo-panels
blindsight demo-panels/nested.png -m containment -f json
```

```python
from blindsight import extract

d = extract("demo-panels/nested.png", modules=["containment"])
print(d.containment_children(0))  # [1, 2]
print(d.containment_path(1, 3))   # [1, 3]
print(d.get("containment").data["frames"][3])  # actual coordinates and stroke evidence
```

MCP: use `{"source":"demo-panels/nested.png","modules":["containment"],"format":"json"}` with `describe_image`. Crops return crop-local coordinates.

- Each frame has an ID, outer `box`, `inner` bounds defined by its four side strips, `sides` (top, right, bottom, left), the actual luma threshold and polarity, and a nearest observed `parent` ID or null. All boxes are normalized half-open bounds [left, top, right, bottom]. Side strips may contain some background; they each contain a contiguous ink run. The inner bounds are **not** a promise of empty pixels.
- `containment_path(ancestor, child)` returns all frame IDs on the observed path, including endpoints; no supported path gives `None`. `containment_children(parent)` returns immediate child IDs. Both return `None` if the module was omitted or unavailable; invalid IDs or malformed available frame data (including parent cycles) raise `ValueError`. IDs can change after cropping or rescaling.
- `ambiguous_parents` lists candidates when no unique nearest enclosure exists. `overlapping_or_touching` records potentially conflicting boundaries. Shared-border cells, curved shapes, filled panels without an outline, partial occlusion, photos and text-heavy images can defeat detection. If the frame/segment budget is exceeded, the module returns no partial hierarchy and marks `frame_budget_exceeded`.
- These are visible geometric enclosures, **not** reconstructed DOM, semantic groups, UI roles, labels or event handlers. A missed frame can change the nearest observed parent. A missing parent or path is not proof that a container doesn't exist.

On [fresh tests](benchmark/containment/README.md), it recovered all 57 immediate parent relationships on 18 original synthetic images and 9/12 on four public diagrams, without extra relationships in those cases. The four public images are not a benchmark of arbitrary screenshots.

### Follow a route inside a frame (experimental)

The whole-image `diagram` detector removes outlined boxes before tracing the
remaining strokes. This can erase a wire inside a larger frame. Select
`scoped_diagram` to measure rectangular frames first, then run the same
diagram detector separately inside their observed interiors.

```sh
PYTHONPATH=. python examples/scoped_diagram_paths.py demo-scopes
blindsight demo-scopes/whole.png -m scoped_diagram -f json
```

```python
from blindsight import extract

d = extract("demo-scopes/whole.png", modules=["scoped_diagram"])
answer = d.scoped_diagram_path(1, 0, 2)
print(answer)  # {"frames": [0, 1], "links": [0, 1]}
data = d.get("scoped_diagram").data
graph = next(s["graph"] for s in data["scopes"] if s["frame"] == 1)
if answer is not None:
    for index in answer["links"]:
        print(graph["links"][index])
```

The example cuts one stroke and repeats extraction. The first-to-last route
disappears while the second-to-last route remains measurable.

- Frame IDs reference the embedded `containment.frames` evidence. Node and
  link IDs are local to each scope; the same number in another scope never
  proves identity. Each graph has a `crop` and uses coordinates normalized
  to the full descriptor image, **not** to that internal crop. MCP
  `inspect_region` uses its externally selected region as the descriptor image.
- `scoped_diagram_path(frame, start, end)` follows visible heads; pass
  `directed=False` for supported undirected strokes. It returns the measured
  ancestry and link indices, or `None` if the scope/route is not supported.
  Invalid frame IDs or invalid node IDs in a returned graph raise
  `ValueError`. Malformed frame/query graph data also raise `ValueError`.
- Ambiguous or overlapping frames and descendants are not traced. Crop-edge
  contacts are not connected. If more than 48 eligible frames or four
  image-equivalents of crop pixels would be traced, all scope graphs are
  withheld with `scope_budget_exceeded`. A containment budget refusal is
  also reported in the embedded evidence. No cross-scope path or text
  ownership is inferred.

MCP: `{"source":"demo-scopes/whole.png","modules":["scoped_diagram"],"format":"json"}`
with `describe_image`. No OCR or model is used by this module. The original
`diagram`, `containment` and default extraction stay unchanged.

On [frozen confirmation cases](benchmark/scoped_diagrams/README.md), 14/15
complete synthetic route questions were recovered, up from 0/15 for the
whole-image baseline; all 21 measured negative answers were preserved. On
eight public sources, no new positive route was recovered. This is a bounded
geometry capability, not general image or diagram understanding.

### Read a code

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
- Keep the reported type and value unchanged. A UPC-A pattern can legitimately appear as a zero-prefixed EAN-13 value. A separate checksum-checked, zero-padded comparison string may help within a known identifier context, but cannot prove product identity or assignment. EAN/UPC can carry restricted/local numbers; UPC-E is compressed and its returned representation depends on the reader. [See the representation probe](benchmark/retail_keys/README.md).
- A checksum can pass on a wrong label. OpenCV checks for repeated UPC-A bar-width contradictions. ZXing filters weaker conflicting EAN-13 readings on continuous bars. Both can miss real labels. Verify important reads against the package.
- A missed or damaged label may need a closer crop. [See the decoder evaluation](benchmark/codes/README.md) for the exact test images, errors, timing and limits.

## Locate words in dense documents

OCR returns full recognized text and line boxes. Individual word centers in JSON
are limited to 80 by default. `word_count` is the total recognized word count;
`word_boxes_count` is the number of centers returned, and
`word_boxes_truncated` tells you whether more recognized words lack returned
centers. This is not an estimate of unread or misrecognized words.

Use a higher limit (80–2000) when you need a word's location:

```sh
blindsight document.png -m ocr -f json --ocr-word-limit 2000
```

In Python: `extract("document.png", modules=["ocr"], ocr_word_limit=2000)`.
For MCP, use `ocr_word_limit: 2000` and `format: "json"` in
`describe_image` or `inspect_region`. Crop coordinates stay local to the
crop. If the expanded result is still truncated, inspect the region you need.

Centers are normalized fractions, not bounding rectangles, and follow the
OCR engine's word order. Expanding the limit does not rerun OCR, alter
recognized text, or change existing derived layout. The cap only bounds the
number of returned word centers, not the size of the entire descriptor.
A confidently recognized number may still be wrong. Verify important text
and amounts against the image.

## Ordinary photographs and diagrams

Select stats, colors, regions, structure and shapes to inspect ordinary photographs and diagrams. Color swatches sample the encoded raster. The grid describes a representative color in each third of the image when the working raster has at least three pixels on both axes; on smaller axes it uses halves or a single whole-axis cell. The dominant palette is deliberately small and may omit real colors. Shape results describe selected contours, not objects, and can miss or merge symbols. The shapes module skips extremely elongated contours classified as blobs. This favors precision over recall: it also skips some genuine thin filled bars. Identical pixels can represent either a drawn stroke or a filled rectangle; Blindsight cannot infer which was intended. Use structure for line evidence and inspect the source when an exact count matters.

In JSON, `colors.grid` is a row-major matrix with one to three rows and one to three columns, based on the working raster (which may be downscaled). Each axis is partitioned without overlap or empty cells. On three-cell axes the text labels mean top/middle/bottom or left/center/right thirds; on two-cell axes the outer labels mean halves. A missing axis label means that cell spans that whole axis, and `ALL` is the single cell of a 1×1 grid. Ordinary 3×3 grids keep their existing text and JSON format.

[See the public-domain photo and diagram benchmark](benchmark/natural_photos/README.md) for per-category measurements and examples of the limitations.

## Full descriptor example

> **Blindsight** is a neurological condition in which people with damage to the
> visual cortex respond accurately to visual stimuli they report not consciously
> seeing — their brain processes the signal without the experience of sight.
> That is exactly what this tool does for a language model: it extracts real,
> actionable information from an image the model never actually *sees*.

```
$ blindsight photo.jpg

=== IMAGE DESCRIPTOR ===
source: photo.jpg
size: 640x360
modules: 11/11 available

[Stats]
  resolution: 640x360
  orientation: landscape
  aspect_ratio: 16:9
  brightness: bright
  contrast: high

[OCR]
  text: "Welcome to Hyderabad SALE 50% Off"
  confidence: 95.8% (reliable)
  position: top-center
  size: large

[Tables]
  none

[Colors]
  dominant: white #F0F5FA (62%), navy blue #1A3C5E (19%), red #DC1E1E (6%)
  grid:
    TL:navy blue  TC:navy blue  TR:navy blue
    ML:light gray MC:white      MR:beige
    BL:white      BC:white      BR:light gray
  grayscale: false

[Regions]
  - white #F0F5FA, 64%, background, smooth
  - navy blue #1A3C5E, 19%, top-center, wide, smooth
  - red #DC1E1E, 6%, right, tall, smooth
  bands top->bottom: navy blue (0%-22%)

[Layout]
  "Welcome to Hyderabad" inside navy blue region (top-center)
  "SALE 50% Off" inside red region (right)

[Structure]
  edge_density: low
  lines: horizontal=true, vertical=true, diagonal=false
  layout: structured

[Shapes]
  count: 3
  - rectangle, large, left
  - circle, medium, right
  - blob, small, top-center

[Faces]
  count: 0

[Codes]
  none

[EXIF]
  none

=========================
```

A text-only client can use the measured facts without receiving the image. For scene meaning, expression, identity or any unsupported answer, seek better evidence. The extractor does not automatically forward images to a model.

## What it extracts

| Module      | Output                                                            |
|-------------|-------------------------------------------------------------------|
| `stats`     | resolution, orientation, aspect ratio, brightness, contrast       |
| `ocr`       | text in reading-order lines and paragraphs, confidence, position, size; extra recovery passes for small/faint, light-on-dark, and tilted text *(optional)* |
| `tables`    | ruled tables reconstructed cell by cell — rows of pipe-separated values with row/column associations intact |
| `colors`    | dominant + accent palette (hex + name), up to 3×3 colour grid, grayscale |
| `regions`   | coloured regions with geometry, plus relations: bands, gradients, row stacks, shared baselines/left edges with per-element sizes |
| `layout`*   | links OCR text to the region it sits in; labels baseline elements with the text below them |
| `structure` | edge density, dominant line orientations, layout character        |
| `diagram`   | opt-in box graph with normalized polylines, detected arrowheads and unresolved contact counts |
| `containment` | opt-in rectangular frame bounds, four measured side strips and nearest enclosing frames |
| `scoped_diagram` | experimental opt-in local diagram graphs and frame ancestry |
| `shapes`    | reported contour count, shape class, size, position                         |
| `faces`     | face count and rough positions (classical Haar cascades)          |
| `codes`     | QR / barcode values                                               |
| `exif`      | capture date, device, GPS presence, orientation                   |

\* `layout` is derived from OCR and regions after extraction. It can withhold a line association when the pixels of a large, sparse region do not support it. Missing links do not imply that text is absent; see the [UI benchmark](benchmark/ui-occupancy/README.md). It appears only when both produced content, and cannot be selected directly.

This set is extensible: third-party packages can add their own modules to the list — see [Plugins](#plugins).

## Install

Requires **Python 3.10–3.13** (3.14 currently lacks prebuilt OpenCV wheels).

There are three install paths — pick based on what you need:

### Run it from anywhere (recommended for just using the CLI)

Want a `blindsight` command that works in any directory, in any new shell, without activating a virtualenv or remembering where the repo lives? Use [`pipx`](https://pipx.pypa.io) — it builds an isolated environment for the package once and puts just the commands on your `PATH`, the same idea as `npm install -g`:

```bash
pipx install .                # from inside this repo, one-time
pipx install ".[ocr]"         # + OCR/tables support (pytesseract)
```

```bash
cd ~/anywhere/at/all
blindsight photo.jpg          # just works — no cwd, no venv activation
blindsight-mcp                # ditto for the MCP server
```

This is also the cleanest way to register the [MCP server](#mcp-server--give-any-text-only-model-sight) with a client, since the client launches the command from *its* working directory, never yours — see that section for why a bare `python -m blindsight.mcp_server` trips people up otherwise.

### Quick run, no install

Just want `python blindsight.py photo.jpg` to work from inside a checkout?

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt        # includes pytesseract (OCR's Python side)
```

This does **not** register the `blindsight` / `blindsight-mcp` commands, and
`import blindsight` only resolves from the repo root (it's not on `sys.path`
anywhere else). For those, use `pipx` (above) or the editable install (below)
instead.

### Editable install (working on Blindsight itself)

For hacking on the source — changes take effect immediately, no reinstall:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e .              # base: stats, colors, regions, structure, shapes, codes, exif
pip install -e ".[ocr]"       # + adds pytesseract, for the ocr/tables modules
pip install -e ".[codes]"     # + optional ZXing-C++ reader
pip install -e ".[dev]"       # + pytest, to run the test suite
```

Extras compose, e.g. `pip install -e ".[ocr,dev]"`. This also gives you the
`blindsight` / `blindsight-mcp` commands and `import blindsight` from any
directory, but only while `.venv` is activated — for a command that works in
a fresh shell with no activation step, use `pipx` above instead.

### OCR's system dependency

Any install path above gives you the `pytesseract` *Python* package (if you
used the `[ocr]` extra, or `requirements.txt`), but OCR also needs the
system **Tesseract** binary — a separate install:

```bash
# macOS
brew install tesseract
# Ubuntu / Debian
sudo apt-get install tesseract-ocr
```

OCR (and the `tables` module, which depends on it) is optional end to end —
without the Python package, the system binary, or both, every other module
still runs and OCR reports `unavailable` instead of failing; Tables can still report geometry with text unavailable.

## Usage

### Command line

```bash
# Full descriptor to stdout
python blindsight.py photo.jpg

# JSON instead of text
python blindsight.py photo.jpg --format json

# Only specific modules
python blindsight.py photo.jpg --modules ocr,colors,codes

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
if ocr.available:
    print(ocr.data["text"])
```

### MCP server — give any text-only model sight

Blindsight ships an [MCP](https://modelcontextprotocol.io) server, so models with **no vision input at all** — DeepSeek, cheap text endpoints, local models — can answer factual questions about images through any MCP-capable client. The server implements MCP's stdio transport directly on the standard library, so it adds **zero dependencies**: if Blindsight runs, the server runs.

**Install the package first.** MCP clients launch the server command directly from their *own* working directory, not this repo, so a bare `python -m blindsight.mcp_server` only resolves if `blindsight` is actually installed somewhere that interpreter can import from — not just present in a checkout you happen to be `cd`'d into.

The simplest fix is the `pipx` install from [Install](#install) above — it puts `blindsight-mcp` on `PATH` with no venv for the client to worry about. For Claude Code:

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

Either way, to also load [third-party plugin modules](#plugins) in the server, set `BLINDSIGHT_ENABLE_PLUGINS=1` in the client's `env` block for this server.

Four tools, designed as a loop rather than a single shot:

| Tool | What it does |
|---|---|
| `describe_image` | Full descriptor for a path, URL, data URI, or base64 image — the first call for any image |
| `read_text` | Document-shaped deep read: OCR in reading order with paragraph breaks, plus ruled tables cell by cell |
| `inspect_region` | Re-runs extraction on one region *from original pixels (subject to the usual analysis-size cap)* — the model's way to "zoom in" on low-confidence text or small detail |
| `capabilities` | What's installed (e.g. whether Tesseract is present) and how to combine the tools |

The zoom loop is the part that pushes past a single descriptor: the overview honestly flags what it couldn't read (low OCR confidence, small regions), and the model calls `inspect_region` on exactly that area — where the crop comes from original encoded pixels before the usual working-size cap. Tool descriptions tell the model to say "this needs a vision model" for perceptual questions instead of guessing, keeping the project's honesty contract intact end to end.

### Output budgets and crop coordinates

Full text remains the default. To bound the text passed to a model, use
`descriptor.to_text(max_chars=1200)`, `blindsight image.png --max-chars 1200`,
or the MCP `describe_image` / `inspect_region` argument `max_chars: 1200`.
The budget counts Python string characters (not tokens or UTF-8 bytes, and
excludes the CLI's final newline). Extraction still runs all selected modules.
Whole sections are preferred in the order codes, OCR, tables, then the
remaining selected modules. No individual result is shortened. Each omitted
module is named together with its availability; omission is not a negative
finding. Request a specific module or full output when more evidence is needed.
If even the header and omission notice cannot fit, the request fails explicitly.
JSON is always full for the selected modules; a text budget with JSON is rejected.

For MCP `inspect_region`, coordinates are fractions of **encoded** source
pixels (EXIF orientation is not applied). Crop boundaries are rounded to integer
source pixels. Text includes original size and actual crop bounds; `format:
"json"` returns the same information in `region`, alongside the crop-local
module output. For a normalized crop coordinate `(u, v)`, map back using
`x=(left + u*(right-left))/original_width` and
`y=(top + v*(bottom-top))/original_height`. Right and bottom are exclusive.
Reported normalized geometry is approximate and some modules round their
positions. For source EXIF, inspect the original rather than the crop. The crop
is converted to RGB, not reoriented; transparency-aware analysis is not
provided. [Evaluation and limitations](benchmark/evidence/README.md).

## Plugins

Third-party packages can register additional extraction modules without
forking Blindsight, through a standard Python entry point — install a
plugin package alongside Blindsight and it becomes available under
`--enable-plugins`.

A plugin package declares its modules under the `blindsight.modules` group
in its own `pyproject.toml`:

```toml
[project.entry-points."blindsight.modules"]
my_module = "my_package.my_module"
```

The dotted path must resolve to an object satisfying the same module
contract every built-in module follows — `NAME`, `TITLE`, `run(ctx)`,
`render(data)` (see [`CLAUDE.md`](CLAUDE.md#the-module-contract) for the
exact shape). Once such a package is installed in the
same environment, opt into loading it — plugins are **off by default
everywhere**, since loading one means running arbitrary third-party code:

```bash
python blindsight.py photo.jpg --enable-plugins
```

```python
from blindsight import extract
descriptor = extract("photo.jpg", enable_plugins=True)
```

```bash
BLINDSIGHT_ENABLE_PLUGINS=1 python -m blindsight.mcp_server   # MCP server
```

Plugins always run *after* every built-in module — the built-in output
order stays exactly as deliberate as it always was (see `REGISTRY` in
`blindsight/modules/__init__.py`) — and a plugin cannot claim a `NAME`
already used by a built-in module or another plugin. A plugin that fails
to import or doesn't match the contract is skipped with a warning: one
bad plugin never breaks discovery of the others, or of the built-ins,
following the same graceful-degradation contract every built-in module
already honors for its own failures.

## Benchmark

`benchmark/run_benchmark.py` measures the actual point of the project: how well a text model answers questions from the descriptor alone versus from the real image. It generates descriptors and ready-to-paste evaluation packets for a folder of images — no model API key required.

```bash
python benchmark/run_benchmark.py --images ./images --out benchmark/out \
    --questions questions.json
```

`questions.json` maps each image filename to its ground-truth questions:

```json
{
  "receipt.jpg": ["What is the total?", "What store is this?"],
  "chart.png":   ["How many bars are shown?"]
}
```

For each image you get a `*.descriptor.txt` and a `*.packet.txt`. Feed the packets to your text model, feed the real images to a multimodal model as the control, and score both against your ground truth. `benchmark/make_test_sheet.py` turns the ground truth into a gradeable `scorecard.csv`, `benchmark/score.py` tallies it, and `benchmark/token_savings.py` reports the cost side with no API key. See [`benchmark/README.md`](benchmark/README.md) for the full loop.

### What the scores cover

The [synthetic decoder evaluation](benchmark/codes/README.md) compares exact payloads and symbologies with v0.3.0. The [product-photo follow-up](benchmark/photos/README.md) compares 169 actual photographed labels and documents two confirmed wrong reads. Both use local extraction only; neither measures a language model's answers.

The [0.6.1 regression check](benchmark/holdout/RESULTS.md) removed those two wrong outputs in the exposed set. Results on 231 fresh cases were unchanged. ZXing reported UPC-A targets as zero-prefixed EAN-13 when it read them, and one photographed package still produced a suspected wrong extra.

The [local performance profile](benchmark/performance/README.md) separates startup, extraction and rendering; it records output bytes and per-module timings on selected images. A faster grayscale check preserves identical output in paired tests. The [OCR skew study](benchmark/ocr_skew/README.md) measures a separate reduction in point storage and fitting time on dense masks. Whole-request results vary by image.

The [historical scorecard](benchmark/scorecard.csv) records a single graded pass on 11 selected images. On 27 factual questions it awarded 25 points to descriptor answers and 25.5 to image answers. The sample is too small to establish equivalence. The historical token estimate depends on the example mix, tokenizer and image pricing assumptions. See the [dated audit](https://github.com/sathvikc/blindsight/blob/abcc147d6a7e43ae78adc7976231c76423435992/docs/research/audit.md) for the recount.

## Design notes

- **Graceful degradation.** A missing dependency or a failing module never aborts extraction; it is reported as `unavailable` with a reason.
- **Few system dependencies.** QR decoding uses OpenCV's built-in detector rather than zbar. Dominant colours use Pillow's quantiser rather than an extra library. Tesseract is the only optional system dependency.
- **Named colours.** Every colour ships with both a hex code and a human-readable name, since the name is what a language model reasons with most reliably.
- **Adaptive thresholds.** Edge detection derives its thresholds from each image's own intensity, so it adapts to dark and bright images alike.
- **Recovery passes, gated by evidence.** Hard text images get targeted extra OCR passes — binarised for small/faint text, inverted for light-on-dark (slides, terminals), deskewed for tilted scans. A pass only wins by scoring strictly higher on total word confidence, and a pass that starts from *zero* first-pass words must clear a stronger bar (several words at solid confidence), reducing (not eliminating) false text on empty or noisy images. When overlapping numeric words disagree between passes, the descriptor marks the reading uncertain; verify the digits on the image. Each Tesseract call has a 10-second timeout, not a whole-request deadline.
- **Ruled tables, reconstructed — aligned columns, left alone.** Tables carry the densest facts an image can hold, and flat OCR destroys exactly the row/column associations they depend on. The `tables` module finds ruling lines morphologically, rebuilds the cell grid, removes verified horizontal and vertical rule masks together, and buckets one block-OCR pass's words into cells — but only when the grid is *drawn*: at least three lines each way, spanning, actually crossing, with text-sized cells. Whitespace-only column alignment is deliberately not inferred; inventing an invisible grid is the kind of unmeasured structure this project refuses to emit.
- **Symbolic geometry, not ASCII art.** The obvious way to give a text model "sight" is to rasterise the image into a character grid — and it fails twice: token count scales with pixel count, and BPE tokenisation destroys the 2D alignment the picture depends on. The `regions` module takes the opposite route: segment the image classically and ship a handful of *measured facts* (region colours, positions, full-width bands, repeated row stacks, elements sharing a baseline with their heights). On a bar chart it emits `baseline: 4 elements aligned at y=86% — left→right: blue h=29%, orange h=48%, green h=39%, red h=66%`, which lets a text model answer *which bar is tallest* — a question type even multimodal models get wrong on precise values — with no chart-specific parser, in a dozen tokens. The module only measures; interpreting "blue band over green band" as *sky over grass* is left to the model, which is exactly what it is good at.

## What it deliberately won't do

- Interpret scene meaning, mood, or narrative ("a man running from a dog").
- Identify specific people, brands (beyond OCR), or landmarks.
- Reliably read handwriting or heavily stylised fonts.
- Detect non-frontal faces consistently (Haar cascades miss many profiles).

These are the signals that the descriptor is *insufficient* and the real image should be sent instead.

## Tests

```bash
pip install pytest
python -m pytest tests/
```

Beyond unit tests, `tests/test_random_property.py` is a property-based suite: each test draws random instances of an image *family* (bar charts, horizontal bars, gradients, UI row layouts, flat/noise images) from seeded RNGs and asserts that the regions module recovers counts, orderings and proportions — and invents no structure on featureless images. New seeds are new images, so the suite tests the families, not a fixed set of pictures. CI runs it on every push.

## License

MIT
