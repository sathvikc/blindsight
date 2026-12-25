# Diagrams and frames

## Follow a route through a diagram

Can you get from box 0 to box 2 by following the arrows? The [runnable example](../../examples/diagram_paths.py) draws two diagrams with the same boxes. The first has a bent path through box 3. In the second, a gap breaks the path. Both leave box 1 isolated even though it sits between 0 and 2.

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

On [21 held-out cases](../../benchmark/diagrams/README.md), it found 25/31 synthetic and 7/19 public connections with zero extra connections and two extra box candidates. [Design and next steps](../../docs/design/DIAGRAMS.md).

## Find nested rectangular enclosures

Which small control sits inside which panel? The [offline example](../../examples/containment_paths.py) draws faint rectangular outlines. Moving the small rectangle changes its measured parent; removing the outside border changes the root set. No text, caller-supplied boxes, or model is used.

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

On [fresh tests](../../benchmark/containment/README.md), it recovered all 57 immediate parent relationships on 18 original synthetic images and 9/12 on four public diagrams, without extra relationships in those cases. The four public images are not a benchmark of arbitrary screenshots.

## Follow a route inside a frame (experimental)

The whole-image `diagram` detector removes outlined boxes before tracing the remaining strokes. This can erase a wire inside a larger frame. Select `scoped_diagram` to measure rectangular frames first, then run the same diagram detector separately inside their observed interiors.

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

The example cuts one stroke and repeats extraction. The first-to-last route disappears while the second-to-last route remains measurable.

- Frame IDs reference the embedded `containment.frames` evidence. Node and link IDs are local to each scope; the same number in another scope never proves identity. Each graph has a `crop` and uses coordinates normalized to the full descriptor image, **not** to that internal crop. MCP `inspect_region` uses its externally selected region as the descriptor image.
- `scoped_diagram_path(frame, start, end)` follows visible heads; pass `directed=False` for supported undirected strokes. It returns the measured ancestry and link indices, or `None` if the scope/route is not supported. Invalid frame IDs or invalid node IDs in a returned graph raise `ValueError`. Malformed frame/query graph data also raise `ValueError`.
- Ambiguous or overlapping frames and descendants are not traced. Crop-edge contacts are not connected. If more than 48 eligible frames or four image-equivalents of crop pixels would be traced, all scope graphs are withheld with `scope_budget_exceeded`. A containment budget refusal is also reported in the embedded evidence. No cross-scope path or text ownership is inferred.

MCP: `{"source":"demo-scopes/whole.png","modules":["scoped_diagram"],"format":"json"}` with `describe_image`. No OCR or model is used by this module. The original `diagram`, `containment` and default extraction stay unchanged.

On [frozen confirmation cases](../../benchmark/scoped_diagrams/README.md), 14/15 complete synthetic route questions were recovered, up from 0/15 for the whole-image baseline; all 21 measured negative answers were preserved. On eight public sources, the 2 positive route questions remained unanswered; 3 of 5 negative questions were measured and 2 abstained, unchanged from the baseline. This is a bounded geometry capability, not general image or diagram understanding.

## Find a route between observed words (Python)

If a box contains recognized words, you can query those words instead of
looking up its numeric node ID. Extract OCR and diagram geometry together.

```python
from blindsight import extract

d = extract("flowchart.png", modules=["ocr", "diagram"], ocr_word_extents=True)
print(d.diagram_word_evidence())
print(d.diagram_word_path(["Read", "file"], ["Write"]))
```

The evidence records list each OCR word's original index, text, status and
candidate box IDs. A definite word's full measured extent fits inside exactly
one observed rectangular box, with a small boundary margin. Other words are
`ambiguous`, `outside`, `outside_image` or `no_extent`. Contiguous definite
words in the original OCR order form groups; separate groups are not joined.

The query follows the existing directed diagram links between two exact,
unique definite word groups. Duplicate groups, unavailable or truncated OCR,
unlocated extents, separate groups on an endpoint or missing paths return
`None`. It returns `frames`, `links` and route `nodes` with their observed
groups and any ambiguous word indices. A node can have no recognized words.
Those groups are not guaranteed complete or true node labels. For a local
graph, select `scoped_diagram` instead and supply `frame=...`; IDs stay local
to that frame. No cross-frame links.

Both methods use the existing extraction only. The word/box comparison is
capped at 250,000 pairs; evidence then marks `budget_exceeded` and path queries
return `None`. CLI and MCP can return the underlying OCR and graph JSON
(`--ocr-word-extents` or `ocr_word_extents: true`); these query methods are
Python-only. No new OCR, model, dependencies or default output changes.

In [fresh confirmation tests](../../benchmark/word_diagram_labels/README.md),
only 2/11 expected public paths had exact words throughout. The synthetic
complete evidence recovered 13/18; 11/18 were unique endpoint queries.
Public word centers tied full extents on graded detections, but full extents
can reject boundary crossings a center alone cannot establish.
