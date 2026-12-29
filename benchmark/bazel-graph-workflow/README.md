# Can a rendered build dependency diagram answer a route question?

**No new detector.** The current image-only graph finds the rectangular nodes on this public diagram but misses most of its diagonal and curved connectors. If the original vector or graph description is available, read that instead of inferring its topology from pixels.

The [official Graphviz Bazel gallery example](https://graphviz.org/Gallery/directed/bazel.html) represents an Abseil C++ build dependency query. Its literal DOT source and original SVG edge titles independently agree on eight named boxes and 15 directed edges. Vector node polygon bounds supply independent normalized geometry; all four predicted sides have corresponding dark raster borders in every frozen variant. The published raster and two fixed source SVG renders (not a scaled bitmap) were frozen before running BlindSight. [Source hashes and truth](freeze.json), SHA-256 `72da712234c1692615bf3bd28610182146a2b0d1e5ace7bc50b2b784e0e75ae6`. No original DOT, SVG or bitmap is redistributed; the gallery link is the visual source. Graphviz publishes its [software license](https://graphviz.org/license/), but this evidence does not assume blanket rights over gallery artwork.

## Actual installed measurement

| Source | Rectangles (of 8) | Directed links (of 15) | Exact OCR groups (of 8) | Source-assisted local OCR exact (of 8) |
| --- | ---: | ---: | ---: | ---: |
| Published PNG 672×396 | 8 | 1 | 0 | 0 |
| Original SVG rendered at 672px | 8 | 1 | 0 | 0 |
| Original SVG rendered at 1,344px | 8 | 1 | 3 | 2 |

Node matching uses the unique highest IoU at the same fixed 0.8 threshold as earlier diagram studies. No unmatched rectangle or extra directed link was emitted on these three images. The one correctly recovered directed edge is `seed_sequences → nonsecure_base`; each output reports nine unsupported-path components and two contact-count rejections, not a complete accounting of missed arrows. Higher source resolution does not add a directed link. The simple fixed OpenCV rectangular contour baseline also matches all eight nodes in every variant, but does not identify directed edges. The direct source DOT/SVG baseline gives all 15 authored links.

| Fixed source question | Literal source answer | Image-only measured route |
| --- | --- | --- |
| Can `random` reach `strings`? | Yes, e.g. via `distributions` | No supported route |
| Does `seed_sequences` connect to `nonsecure_base`? | Yes | Correct one-link route |
| Can `strings` reach `random`? | No source route | No supported route; not proof of absence |
| Can `distributions` reach `seed_sequences`? | No source route | No supported route; not proof of absence |

All three variants give these same route answers; exact OCR word-path queries return `None` for all four. At the higher source resolution, the exactly observed groups correspond to `distributions`, `salted_seed_seq` and `strings`, but the source-assisted fixed box crop instead reads two exact labels (`seed_sequences`, `strings`). Long slash-delimited code identifiers are often misrecognized. This is not a claim that other tokens or labels are accurate. Source-assisted crop OCR uses independently known source geometry, not evidence of an image-only label detector. The separate containment module emits 8, 8 and 4 frames; scoped diagram contains no traced scope graphs, as this drawing has no enclosing route frame.

[Actual measured graph, label and route receipts](proof.json). All three complete installed descriptor results (diagram, containment, scoped diagram and OCR) agree across Python, CLI and strict structured MCP: [transport receipt](transport.json).

## Practical decision

If you have the DOT or SVG, follow its explicit authored edge identities. If only a raster is available, the current rectangular geometry can help locate boxes and establish the one observed straight directed edge, but it cannot reconstruct this build dependency graph. Do not use missing measured links to decide whether a build dependency exists. Earlier [public diagram topology](../diagram_topology/README.md) and [scoped diagram](../scoped_diagrams/README.md) work already documented real orthogonal/curved/nesting limits; no threshold or source change is justified by this one additional graph.

## Reproduce

Use installed Blindsight 0.36.0 at [21ab3623](https://github.com/sathvikc/blindsight/tree/21ab3623472bec3f1b39b5da6b27c94ad9e3ffed), Python 3.12.16, Pillow 13.0.0, NumPy 2.5.5, OpenCV 4.14.0.94, Tesseract 5.5.0, pytesseract 0.3.13 and the Inkscape version recorded in the freeze. Work in a new writable directory; original source hashes must match.

```sh
D=/path/to/blindsight/benchmark/bazel-graph-workflow
cd /tmp/bazel-graph-workflow
for file in bazel.gv.txt bazel.svg bazel.png; do
  curl -fL "https://graphviz.org/Gallery/directed/$file" -o "$file"
done
python "$D/freeze.py"
cmp freeze.json "$D/freeze.json"
OMP_THREAD_LIMIT=1 python "$D/measure.py"
OMP_THREAD_LIMIT=1 python "$D/transport.py"
cmp proof.json "$D/proof.json"
cmp transport.json "$D/transport.json"
```

No product code, dependencies, version or detector threshold changed.
