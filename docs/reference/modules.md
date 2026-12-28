# Module reference

## Start with the question

| Question | Select | Verify |
|---|---|---|
| How are visible boxes connected? | `diagram` | Follow paths and inspect gaps or crossings. |
| Which visible rectangles enclose others? | `containment` | Inspect side strips and parent IDs. |
| Is there a route inside a measured outline? | `scoped_diagram` | Check frame ancestry and local links. Experimental. |
| What is the estimated outline of a marked sheet? | `page_outline` | Check sampled contrast along all four edges; opt-in. |
| Where do repeated small outlines contain visible ink? | `control_marks` | Check outline samples, interior ink and ambiguity; opt-in. |
| What does a QR or product label encode? | `codes` | Check format and value; printed text is separate OCR evidence. |
| How many row and column bands form a ruled grid? | [`tables` without OCR](#grid-geometry-without-ocr) | Check the outside box; merged and split cells can give the same grid. |
| What text appears in a drawn grid? | `ocr,tables` | Confirm important digits and cell associations. |
| What is the coarse spatial color arrangement? | `indexed_color` | Lossy letter grid and palette; experimental opt-in. |
| Which colored regions and labels are present? | `ocr,regions,colors` | Inspect positions and confirm label/value pairings. |
| What's the size or capture metadata? | `stats,exif` | Metadata can be missing or wrong. |

Omit the selector for the default descriptor. `diagram`, `containment`, `scoped_diagram`, `page_outline`, `control_marks` and `indexed_color` run only when explicitly selected. Choosing fewer modules omits other evidence; unknown names and empty selections fail before image loading. To request derived layout, select `ocr,regions`. Plugins remain opt-in.

## What it extracts

| Module      | Output                                                            |
|-------------|-------------------------------------------------------------------|
| `stats`     | resolution, orientation, aspect ratio, brightness, contrast       |
| `ocr`       | text in reading-order lines and paragraphs, confidence, position, size; extra recovery passes for small/faint, light-on-dark, and tilted text *(optional)* |
| `tables`    | estimated row/column counts and outside boxes of ruled grids; optional OCR assigns words to the estimated cells |
| `colors`    | dominant + accent palette (hex + name), up to 3×3 colour grid, grayscale |
| `regions`   | coloured regions with geometry, plus relations: bands, gradients, row stacks, shared baselines/left edges with per-element sizes |
| `layout`*   | links OCR text to the region it sits in; labels baseline elements with the text below them |
| `structure` | edge density, dominant line orientations, layout character        |
| `diagram`   | opt-in box graph with normalized polylines, detected arrowheads and unresolved contact counts |
| `containment` | opt-in rectangular frame bounds, four measured side strips and nearest enclosing frames |
| `scoped_diagram` | experimental opt-in local diagram graphs and frame ancestry |
| `page_outline` | opt-in estimated quad with sampled boundary contrast |
| `control_marks` | opt-in small outlined geometry, interior ink state and sampled evidence |
| `indexed_color` | [experimental letter grid with indexed RGB palette](indexed-color.md), no semantic labels |
| `shapes`    | reported contour count, shape class, size, position                         |
| `faces`     | face count and rough positions (classical Haar cascades)          |
| `codes`     | QR / barcode values                                               |
| `exif`      | capture date, device, GPS presence, orientation                   |

\* `layout` is derived from OCR and regions after extraction. It can withhold a line association when the pixels of a large, sparse region do not support it. Missing links do not imply that text is absent; see the [UI benchmark](../../benchmark/ui-occupancy/README.md). It appears only when both produced content, and cannot be selected directly.

This set is extensible: third-party packages can add their own modules to the list — see [Plugins](plugins.md).

## Grid geometry without OCR

If you only need the rough grid, use a fresh environment with the base package, **without `pytesseract`**. From a checkout of this version:

```sh
python -m venv .venv-tables
.venv-tables/bin/python -m pip install .
.venv-tables/bin/blindsight sheet.png -m tables -f json
```

On Windows use `.venv-tables\Scripts\python.exe` and `.venv-tables\Scripts\blindsight.exe` instead. The Python call is `extract("sheet.png", modules=["tables"])`. With the same base-only MCP server, call `describe_image` using `{"source":"sheet.png","modules":["tables"],"format":"json"}`; provide a permitted local path. Keep plugins off (the default).

Read `modules.tables.data.tables`. Each detected grid has an estimated `rows`, `cols` and normalized outside `bbox`; it does not provide measured rectangles for every cell. No detected grid gives an empty list, not proof the image contains no table.

Selecting `tables` alone **does not turn off OCR**. On a machine with the OCR wrapper installed, a detected grid can still start Tesseract. A null `cells` field means text is unavailable; it doesn't prove the reader never ran. See the [nine-image comparison and merged-cell example](../../evidence/maintenance/0.32.9/model-free-tables/README.md).
