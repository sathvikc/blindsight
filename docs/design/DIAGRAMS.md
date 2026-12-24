# Following a visible path

## Why this problem first

The existing structure module reports whether horizontal or vertical lines
occur. Shapes sees external contours, so a wire can turn several shapes into
one outline. Neither tells a caller whether two specific boxes connect.
In diagrams, removing a short stretch of one line can reverse a reachability
answer without changing a single box. That makes a useful, falsifiable test
of relations across the whole raster.

The [UI study](../../benchmark/ui-occupancy/README.md) recovered 25 of 106
fresh label IDs. [Bar measurements](../../benchmark/charts/README.md)
already got the order right for all 42 recovered pairs, but only 74 of 143
positioned OCR tokens matched. [Historic tables](../../benchmark/ruled_numbers/README.md)
gave 6 of 16 exact locations on the older confirmation crop. The conditional
[line probe](../../benchmark/line_samples/README.md) required a plot, color
and sample coordinates from the caller. The [profile](../../benchmark/performance/README.md)
also shows that OCR can dominate latency. Building a general scene graph
on guessed labels or another OCR pass would make these errors harder to audit.
A box connection can be located and checked independently from text.

## What other tools establish

- [OpenCV's hierarchy tutorial](https://docs.opencv.org/4.x/d9/d8b/tutorial_py_contours_hierarchy.html)
  distinguishes external contours from two-level contours and holes. This
  explains why a closed interior can survive attachment. [Directional morphology](https://docs.opencv.org/4.5.5/dd/dd7/tutorial_morph_lines_detection.html)
  separates long rules well. Its kernel length is a scale choice and the
  separated rules alone do not establish which branches join. We keep the
  original ink at turns and tips.
- [FlowCraft](https://github.com/tejas-terdale/FlowCraft) documents a
  classical mode alongside YOLO, masks shapes, checks two contacts and
  uses a thickness ratio for direction. It can export editable diagrams
  with OCR labels and diamonds. Its [evaluation program](https://github.com/tejas-terdale/FlowCraft/blob/main/eval_pipeline.py)
  targets generated charts and degradations. Its mode checks test fallback
  behavior. Those results don't measure fidelity on this corpus. Here a
  single thick mark is insufficient. We require a taper, shoulder and shaft
  and reject unexplained branch ink.
- [diag-vectorizer](https://github.com/raliev/diag-vectorizer) separates
  containment and shape detection from multimodal calls for text, style and
  connections. That enables richer exports. Its documented connector switch
  affects debug images, while exported edges depend on model responses.
  Our query instead returns references into measured paths. We didn't run
  either competitor or submit images to any model.
- [Graphviz plain output](https://graphviz.org/docs/outputs/plain/) provides
  node locations independently of image detection. Use [orthogonal routing](https://graphviz.org/docs/attrs/splines/)
  as a second renderer and retain failures. Layout files stay on the truth
  side of the benchmark.

## Decision record

1. **Explicit selection.** Register `diagram` for discovery and validation.
   The default resolver skips it, including in MCP. This reserves the plugin
   name `diagram`. The extractor still decodes once and handles failures per
   module. There is no trained component in this path.
2. **Recover boxes before lines.** Choose polarity from perimeter luma.
   Threshold the working raster, inspect contour holes, and estimate border
   widths from median normal runs. Area and inward deviation tests reject
   many nonrectangular holes. Erase each accepted rectangle including its
   contents. Nested boundaries can hide real connectors. A rectangular
   negative space can still look exactly like a box.
3. **Require a witness.** With 8-connected residual ink, collect side
   contacts within three working pixels to accommodate antialiasing. Require
   two ports on distinct boxes. Follow contiguous horizontal or vertical
   rays and turn only on a supported one-sided continuation. Never bridge an
   internal gap deliberately. The tip test checks bilateral widening and
   contraction. Account for all component ink within stroke and tip
   tolerances. A short spur inside those tolerances can still escape rejection.
   The working copy is at most 1600 on its long side. Resampling itself can
   erase or join strokes. Minimum interior span, maximum border width and
   minimum run are resolution assumptions, not a box count limit.
4. **Keep observations inspectable.** The path follows endpoint order.
   Arrowheads are independent observations. A breadth-first search costs
   O(nodes + links), returns link indices and can distinguish two separate
   routes joining the same pair. A path in the measured graph establishes
   no causality or process behavior. Neither the boxes nor the links have
   calibrated confidence. See the [actual misses](../../benchmark/diagrams/README.md).

## Nested outlines (0.9.0)

The separate opt-in `containment` module makes geometry usable without OCR and
leaves the existing diagram graph unchanged. It opens directional masks on
fixed luminance thresholds in both polarities, retains narrow runs with a
contiguous row or column, and joins four actual corner intersections only.
Long shared lines are not sliced into arbitrary frames. Repeated threshold
observations within two working pixels are represented by a witnessed medoid,
not an averaged box. Each emitted frame contains all four side strip bounds
and the threshold/polarity. The working raster has the existing maximum
1600-pixel side; antialiasing, gaps, color contrasts, resampling and the minimum
19-pixel interior span are limitations. No OCR ownership or semantic labels
are inferred. If two nearest candidates overlap rather than nest, the caller
gets both and no immediate parent. Extreme candidate counts cause an explicit
whole-tree abstention.

The [separate fresh evaluation](../../benchmark/containment/README.md) shows
where this works and fails, with a direct 0.8.0 box-nesting baseline. It is
not sufficient evidence to auto-enable the module or to infer general UI
structure.

## What to test next

1. **Recover thin paths without inventing bridges.** On new renderers and
   raster scales, freeze parallel strokes, one-pixel offsets, caption contact,
   small gaps and arrow-like dots. Compare independent traces from both ends
   against this version and require compatible geometry. Report contacts, pair
   and head errors separately. Keep ambiguous branches unresolved. A fresh
   evaluation must improve public recall without increasing false links.
2. **Associate text without guessing ownership.** Independent rectangular containment is now measured. For OCR-enabled calls,
   reference original word indices and crop transforms and preserve multiple
   candidate associations. Measure box recall, exact text, unique ownership
   and incorrect ownership on new labeled diagrams and nested UI screenshots.
   Keep geometry usable without Tesseract. No guessed roles or DOM events.
3. **Reuse the evidence for questions.** Test queries such as which labels
   occupy boxes along a route, which elements share a panel and which paths
   survive rescaling. Score the entire answer including every supporting
   relation. Publish risk versus coverage, bytes, CPU time and peak memory
   by image family before adding more automatic passes. Keep chart axes,
   numerical calibration and object identity outside the graph until
   independently evidenced.

## Scoped paths (0.10.0, experimental)

A global graph erases pixels inside every accepted box, so nested frame
interiors can disappear from the available route evidence. The opt-in
`scoped_diagram` module instead uses the four-side containment witnesses
to select local interiors, traces each independently, and translates all
geometry back to descriptor-image coordinates. This adds a route query with
frame ancestry without guessing ownership, merging graphs or reconnecting
across boundaries.

Overlap and parent ambiguity cause scope refusal; a residual component
touching the crop edge cannot form a supported link. Work is bounded by
the number and aggregate area of eligible crops. The
[actual scoped trial](../../benchmark/scoped_diagrams/README.md) found 14 of
15 complete synthetic routes versus zero in the original global graph, but
found no new public routes. Keep this opt-in; improve local trace support on
real layouts before composing text identity or enabling wider defaults.
