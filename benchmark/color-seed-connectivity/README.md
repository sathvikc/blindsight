# Exact color membership at known pixel points

A caller knows a color and selects particular native pixel points. Can those points be connected through that matching color mask? The old connected-component boxes cannot establish membership when boxes overlap or the region list is withheld above its 128-component cap.

![Actual maze evidence showing selected matching seed groups before and after a controlled break or bridge](maze-connectivity-proof.png)

All observations concern decoded samples of a specific raster. They do not establish physical electrical connections, transit routes, graph reachability, maze solutions or semantic object identity.

## Results

Primary frozen cohort: five independent public source families, 261 requested real seeds, 153 matching seeds. Existing safe membership recipe uses full color-region boxes and exact point samples from color runs. If a matching point is inside exactly one reported component box, that is sufficient. If none/multiple boxes or a capped list, do not guess.

| Published source | Real seeds | Matching | Unresolved by prior box/point recipe | Why |
|---|---:|---:|---:|---|
| Maze SVG | 32 | 29 | 21 | Interlacing component bounding boxes |
| MTR map SVG | 35 | 27 | 0 | Unique boxes suffice |
| Trace silhouette SVG | 58 | 56 | 56 | 289 components; region list withheld |
| Land raster mask | 48 | 23 | 23 | 136 white / 134 black components; lists withheld |
| Still-life class label mask (stride-four raster) | 88 | 18 | 0 | Unique boxes suffice; gray probes all nonmatching |
| **Total** | **261** | **153** | **100 (65.4%)** | Three independent families |

The actual product matches independent raw-byte BFS and direct OpenCV labeling, including group ordering, exact counts and boxes, nonmatching status and duplicates, on **all 370 frozen seeds in 19 plans**. The actual primary group results match an independently reconstructed full mask from existing color-run strips too. No semantic recognition score: 108 real seeds were nonmatching. This is useful evidence of sample-level limitations, not a detector's missed objects. All nonmatching seeds have null group, not a negative connection assertion.

The existing full mask reconstruction is a viable, but verbose, composition of color-run calls. It scans every native row (and splits capped rows into bounded spans if needed), reconstructs the byte mask, and labels it externally. All reconstructed byte hashes agreed with the complete independently thresholded masks. The simpler query returns only touched groups, not the full raster label map.

| Representative plan | Existing box/point compact JSON bytes | Full color-run mask calls / bytes | One new call: compact bytes |
|---|---:|---:|---:|
| Maze | 5,024 | 19 / 77,645 | 2,646 |
| MTR purple | 1,863 | 50 / 150,529 | 1,218 |
| Trace silhouette 1 | 11,857 | 22 / 309,911 | 3,405 |
| Land white | 4,173 | 24 / 112,034 | 2,195 |
| Still-life brown | 3,589 | 29 / 97,201 | 1,776 |

The first existing recipe has two calls and does not resolve the ambiguous/capped cases. Full mask reconstruction is complete, but needs external labeling. Region and run JSON includes unrelated pixels/regions. Bytes are compact JSON objects, not wire bytes or model tokens. The direct local label-map method remains straightforward and should be used if you already have the raster in your code.

## Controlled witnesses

An authored white break on the original left maze wall changes measured components 7→8. A gray bridge across the original top entrance changes 7→6 and flips 90 matched seed pairs from separate to same group. These are not observed source defects. The frozen original cut seeds did not witness a same/different pair flip; a separately frozen **post-score development addendum** selected authored wall coordinates [50,150] and [50,260], confirming both match before/after the cut but split from group 1/1 to 1/2. The bridge connects [50,150] and [905,200] in the group output. Addendum adds 18 seeds, not an additional independent family or primary score.

Synthetic ring/holes, diagonal contacts, tolerance boundary, absent-color, duplicate seed, and 160-isolated-dot cap controls all agree with the independent byte oracle. Distinct group IDs are request-local and first-seen, not persistent. The complete product replay, including development addendum, is 22 plans / 388 seeds. No point moved after score.

## Speed and memory

The initial selected label slab proof was slower on dense masks; the incomplete old box recipe was faster than that prototype on the land mask (about 20 ms vs 86 ms). Geometry-only optimization measured reusable OpenCV compare/count/boundingRect masks against that prototype on identical label rasters. Dense near-size-limit group geometry dropped from 1,148 to 1.12 ms; near-max stripes (32 groups) were 41.4 vs 43.9 ms, and ~1 million isolated dots 33.0 vs 47.5 ms. These are isolated local medians, not labeling/decoder or universal latency results. [Raw geometry receipt](geometry-cost.json).

End-to-end actual product versus the stronger optimized direct OpenCV color mask + all-component stats baseline in a separate seven-round interleaved timing:

| Plan | Direct A1 / A2 ms | Product ms |
|---|---:|---:|
| Maze | 11.4 / 11.9 | 12.1 |
| MTR purple | 69.2 / 69.8 | 71.0 |
| Trace silhouette | 14.5 / 14.6 | 18.8 |
| Land white | 11.7 / 11.9 | 11.0 |
| Still-life brown | 19.9 / 18.9 | 17.7 |

One thread, same local machine, five representative plans. The direct method is comparable and sometimes faster. The new helper is a bounded, convenient measurement through Python/CLI/MCP, not a new segmentation algorithm or broadly faster implementation. See the [original direct and incomplete box recipe timings](results.json), [actual product replay](product-results.json) and [optimized direct timing](optimized-direct-results.json). For continuity, the replay uses the previous `prototype` timing key for actual product calls; the prototype is separately retained in `results.json`.

Near-limit 4,096 × 976 actual runtime checks (3,997,696 pixels): one dense component, 2,048 distinct stripes (32 touched), and 999,424 isolated dots (32 touched). The explicit arrays account for 15,990,784-byte label map, 3,997,696-byte color mask, reused 3,997,696-byte selection mask, and 11,993,088-byte RGB array. At most 32 full-raster selected passes; no stats allocation for hundreds of thousands of unrelated labels. Actual single-run responses 429–3,954 bytes, local elapsed 199–233 ms, process peak ~111,700 KiB including decoder, dependencies and fixture creation. Not a total memory/time guarantee. [Raw stress receipts](stress-results.jsonl).

## Reproduce

Reviewed source [e821d88dfd27cfdf332cf87fdb636a0d7103b152](https://github.com/sathvikc/blindsight/tree/e821d88dfd27cfdf332cf87fdb636a0d7103b152), docs-only bounds clarification [999bcaa7367162c6d70da1b236093d866adcea4d](https://github.com/sathvikc/blindsight/tree/999bcaa7367162c6d70da1b236093d866adcea4d). [Frozen protocol](PROTOCOL.md), [source and workload freeze](freeze.json), [scalar BFS oracle](oracle.json), [development addendum](occlusion-addendum.json), [development oracle](occlusion-oracle.json), [old API parity](old-query-parity.json) and [installed receipts](installed-results.json).

Python 3.12.16, Pillow 13.0.0, NumPy 2.5.5, OpenCV 4.14.0.94, ImageMagick 7.1.1-43 Q16; offline Chrome headless shell 156.0.8078.4 (archive SHA256 c3e50596aef52c58f8fda3c6b3411c33d34c88b177b3ed1c2243359fd3b8ba20), Playwright 1.62.1. No external raster source is in the repo.

In a writable copy of this benchmark folder:

1. `python fetch_sources.py`; `CHROME_PATH=/path/to/chrome-headless-shell node capture.js`; `python prepare_rasters.py`. All SVG external requests blocked, browser scripts disabled, authored stroke/fill coordinates used. The 5,543 × 3,695 still-life mask exceed source cap; the measured raster is the explicit stride-four sample (1,386 × 924), no interpolation or original-mask topology claim. Land RGBA proved opaque before explicit RGB export.
2. Save the tracked `freeze.json` elsewhere; run `python freeze.py` and compare with the tracked copy (exact SHA). This creates controlled raster variants as well. Reject any mismatch in original raster, sample, authored anchor or source hash; if fonts/browser differ, declare a fresh cohort. `python oracle.py` and `python occlusion_oracle.py` produce exact scalar hashes.
3. With the reviewed 0.40 product installed or explicit `PYTHONPATH` to the checkout, run `python measure_product.py`, `python optimized_direct.py` and `python geometry_cost.py`. Initial `measure.py` used read-only prototype with 0.39. Timing values are not expected to reproduce exactly. `python stress.py dense` (also `stripes`, `dots`) repeats near-limit controls. `python make_proof.py` regenerates visual proof.
4. Run `old_query_parity.py` with exact 0.39 and 0.40 checkout paths; canonical results must match for existing full region, per-seed crops, batch and row runs. `python -I installed_receipt.py` in clean 0.40 wheel environment checks all 22 plans using Python, CLI, modern structured MCP, strict modern and legacy text MCP.

## Source credits

All public CC0. Exact bytes and author/source pages in [sources.json](sources.json); only the annotated CC0 maze crop is redistributed.

- [Maze simple.svg](https://commons.wikimedia.org/wiki/File:Maze_simple.svg): Jkwchui.
- [MTR System Topological Map.svg](https://commons.wikimedia.org/wiki/File:MTR_System_Topological_Map.svg): Emphrase, 2019 vector revision by Minorax; an old rendered diagram, not current travel guidance.
- [Circuit Board Traces Silhouette.svg](https://commons.wikimedia.org/wiki/File:Circuit_Board_Traces_Silhouette.svg): OpenClipart/FreeSVG, uploaded by YDK1122; silhouette artwork, not a real electronics/netlist analysis.
- [World Map Land.png](https://commons.wikimedia.org/wiki/File:World_Map_Land.png): Drummyfish; author labels it an approximate thresholded world mask.
- [EmiMa-099 semantic segmentation mask](https://commons.wikimedia.org/wiki/File:EmiMa-099-semantic-segmentation.png): MartinThoma. The known palette is used only to query exact decoded samples, not infer object labels.

[OpenCV connected components](https://docs.opencv.org/4.13.0/d3/dc0/group__imgproc__shape.html) and [scikit-image fixed-color flood fill](https://scikit-image.org/docs/stable/auto_examples/segmentation/plot_floodfill.html) explain conventional approaches. This is a standard connectivity operation exposed as compact image evidence, not a recognition breakthrough.
