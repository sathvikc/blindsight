# Verify a known vector edge in its rendered raster

If you own the graph source, you can check whether a particular expected arrow survives a rendering or overlay. This is a source-aware QA recipe, not an image-only graph detector. It complements the earlier [Bazel public diagram audit](../bazel-graph-workflow/README.md), in which the image-only detector recovered only one of fifteen directed arrows.

Take the same fixed-layout SVG and render it three ways: full, target edge removed, and target edge alone. Keep the viewBox, coordinates and renderer fixed; do not relayout the graph. Compare these rasters at the same native coordinates. A pixel is an unambiguous expected contribution of the edge only when full differs from removed, removed is exactly white, and full exactly equals the isolated edge render. This excludes overlapping or composited source ink; it is a deliberately narrow white-background recipe. Then compare observed pixels with the full and removed references. The outcomes are exact preserved, exact deletion-like or other; none is semantic edge identity.

## Actual source-derived witnesses

The official [Graphviz Bazel/Abseil dependency diagram](https://graphviz.org/Gallery/directed/bazel.html) supplies three selected vector paths: diagonal `random → distributions`, long curved `seed_sequences → seed_material`, and vertical `seed_sequences → nonsecure_base`. Full and isolated renders use Inkscape at 1,344px, with the additional predefined 672px cross-render control. The controlled SVG variants remove the long curve, or cover the diagonal path at its actual cubic midpoint with an 8×8 source-unit white rectangle; the graph coordinates are unchanged. No source SVG or raster is redistributed. [Frozen exact inputs and control hashes](freeze.json), SHA-256 `2ccc07e5578db156df225b37e46ca7992358071da6eb9cfd2b09a66d890563dd`, set before measuring.

| Observed raster | Diagonal preserved / 1,144 | Curve preserved / 2,901 | Vertical preserved / 372 |
| --- | ---: | ---: | ---: |
| Intact source render | 1,144 | 2,901 | 372 |
| Curve removed | 1,144 | 0 | 372 |
| Diagonal partly occluded | 1,080 | 2,901 | 372 |
| Blank same-sized raster | 0 | 0 | 0 |

The removed curve has all 2,901 unambiguous witness pixels deletion-like. Its total visible contribution is 2,948 changed pixels; 47 are excluded because the simple independent white-background mask does not establish exclusive ink there. The diagonal occlusion has 56 deletion-like and eight other pixels (64 changed); the vertical and curve witnesses remain unchanged. These are controlled rendering edits, not actual observed defects on the published site.

The blank same-size negative is important: all three expected edge masks are deletion-like, but this does **not** establish that the raster ever depicted this graph. An unrelated different-size public UI capture is incompatible. Even the actual original published 672px PNG, known from the original DOT layout, preserves only 85/385 of the unambiguous diagonal source-render pixels exactly (6 deletion-like, 294 other) when compared to the separately rendered SVG. Different rendering/antialiasing can strongly change equality despite the same topology. Do not interpret these as missing edges when the renderer or pixel coordinate relationship is unknown.

## Existing operation and direct baseline

The existing 0.36.0 `compare_pixel_changes` reports the full exact native pixel differences; it does not attribute changes to semantic elements. In these controlled equal-coordinate renders:

| Pair | Exact changed pixels | Eight-connected components |
| --- | ---: | ---: |
| Intact → intact | 0 | 0 |
| Curve removed | 2,948 | 2 |
| Diagonal partly occluded | 64 | 1 |
| Blank equal-size | 64,273 | 253 (component cap) |
| Published PNG vs separately rendered 672px SVG | 21,634 | 127 |
| Unrelated different dimensions | abstain | — |

All six actual installed Python, CLI and strict MCP outputs agree exactly; a direct independent NumPy/SciPy pixel mask and connected-component oracle agrees on all supported measured cases. The source-specific exact masks and individual pixel counts above are an external direct recipe, not a new runtime detector. Use current exact pixel comparison to locate changes, then explicit source witnesses only when the source and rendering coordinates are known. No tolerance tuning, geometry prediction, source attribution or graph reconstruction is inferred.

## Reproduce

Prepare the pinned source `../graph-workflow/bazel.svg`, original PNG and source renders using the [Bazel graph replay](../bazel-graph-workflow/README.md); prepare the prior unrelated `../ui-contrast/govuk-default.png` using [the public UI capture replay](../ui-text-color-evidence/README.md). Work in a new writable scratch directory. Use installed Blindsight 0.36.0 at [21ab3623](https://github.com/sathvikc/blindsight/tree/21ab3623472bec3f1b39b5da6b27c94ad9e3ffed), Python 3.12.16, Pillow 13.0.0, NumPy 2.5.5, OpenCV 4.14.0.94, SciPy 1.17.0 (evaluation only), and the same Inkscape version.

```sh
D=/path/to/blindsight/benchmark/source-path-qa
cd /tmp/source-path-qa
python "$D/freeze.py"
cmp freeze.json "$D/freeze.json"
OMP_THREAD_LIMIT=1 python "$D/measure.py"
cmp proof.json "$D/proof.json"
```

[All actual source witness partitions, counts, exact change boxes and transport receipts](proof.json). No product source, API, dependency or version changed; no new feature justified by this controlled source-aware recipe.
