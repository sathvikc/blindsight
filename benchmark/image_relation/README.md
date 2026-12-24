# Locate a transformed crop by measured image correspondence

Blindsight previously had no pairwise image-location API. This trial tests a narrow useful task: locate a whole query inside a reference, without receiving a crop region, color, angle or scale hint. The exact source pixels are publicly licensed photographs, diagrams and charts, plus generated interface illustrations; the transformation is independently specified. It is not an arbitrary-image semantic match, provenance detector, person recognition or population study.

## A measured result

The [USGS photograph of Balanced Rock](https://www.usgs.gov/media/images/balanced-rock-arches-national-park), credited to Lisa Zolly, is public domain and pinned in [sources.json](sources.json). A 474×632 crop of the 1336×1781 original was rotated -23° in the query-to-reference sampling transform and re-encoded at JPEG quality 72. Given only the two files, the candidate found 423 distinct inliers with full checked interior coverage, mean RGB error 1.73 after fixed smoothing, and maximum corner error 0.25312 original pixels against the independently stored warp. Run the exact reproducible fixture:

```bash
python benchmark/image_relation/prepare.py /tmp/image-relation
blindsight /tmp/image-relation/inputs/balanced-rotate.jpg --locate-in /tmp/image-relation/inputs/balanced.png -f json
```

The measured top-left/top-right/bottom-right/bottom-left corners in reference fractions were approximately (0.116, 0.288), (0.622, 0.127), (0.909, 0.633), (0.402, 0.794). They describe the raster placement, not the scene or source identity. The public A Basic Computer diagram's rotated crop also mapped (74 inliers, 0.395 original pixel maximum corner error); chart and diagram recall was not uniformly high.

## Frozen trial

The [protocol](PROTOCOL.md), [original source hashes and attribution](sources.json), [truth matrices, decoded rasters and query hashes](manifest.json), [generator](prepare.py), and [scorer](score.py) were frozen in local commit `f9d3c18b0d9e4911596d7f361faaa6f1a0e295fe` before candidate code; the candidate `a0522f7631d25485624a26c7e6773cfbf0763470` was fixed before running the confirmation. The corresponding immutable remote commits are [truth freeze](https://github.com/sathvikc/blindsight/commit/5b8a6c9ca77e45c4f7f86607f75451034341ab5f) and [fixed candidate](https://github.com/sathvikc/blindsight/commit/7810c0360e32f4f0999e5ecc4a4054e0061c4db8), whose trees match exactly. They were recorded after the local trials; chronology is the local freeze chain, not remote timestamps. Dev and confirmation use disjoint positive source groups. These original public images appeared in earlier unrelated Blindsight benchmarks, so we do not claim that they were unseen across all prior work. The query transforms and pairwise task are new. Negative controls include same-category photos, similar charts/diagrams and mock layouts, exact duplicate tiles, identical but periodic/featureless inputs, and one shared patch in otherwise unrelated synthetic interfaces. No public raster files are committed.

| Split | Correct positive locations | Positive abstentions | Wrong positive maps | Negative emitted maps | Negative abstentions |
|---|---:|---:|---:|---:|---:|
| Development | 21/23 | 2 | 0 | 0 | 7/7 |
| Confirmation | 48/54 | 6 | 0 | 0 | 17/17 |

| Confirmation category | Correct / total |
|---|---:|
| Real public photographs | 23/23 |
| Public charts | **9/14** |
| Public diagrams | 9/10 |
| Chart + diagram aggregate (predeclared gate group) | 18/24 |
| Generated interfaces (not actual screenshots) | 7/7 |
| Crop | 13/16 |
| Rotate + JPEG | 14/16 |
| Near-full resize + JPEG | 16/16 |
| Quarter-turn | 5/6 |

The gate required zero false matches, ≥75% overall, ≥70% each public-photo and public chart/diagram aggregate, ≥2/3 per transform, and real positive coverage in each split. It passed literally: the chart/diagram aggregate was 75%, **but charts alone were only 64.3%**. The tested false-positive count is not an estimate of a real-world false-positive rate. All 48 correct confirmation maps had median maximum corner error 0.2883 original pixels and worst 0.72703 pixels; six misses were US population chart crop/rotation, sales chart crop/rotation/quarter-turn and Shannon diagram crop. Those were insufficient unique or consistent features or clustered support, not wrong locations. A supplemental sparse synthetic glyph unit family also abstained on three of four transformed examples before richer nonrepeated texture was used for positive API tests; the sparse case remains a separate no-wrong-location probe. The detector thresholds were not adjusted after confirmation.

A simple whole-image 32×32 luma DCT hash with Hamming distance ≤8 flagged 13/54 confirmation positives and also two negative flat-image pairs; exact decoded RGB equality flagged zero. These controls do not produce coordinates, so none count as correct locations. They are not competitive registration methods. Median actual location time was 244.5 ms across 71 confirmation pairs in this shared host, including decode and the bounded all-pairs feature stage. Development median was 279.75 ms. The hash timing in the result archive excludes image decoding, so do not interpret the values as a matched speed comparison. No general timing or model-equivalence claim.

## Reproduce

Python 3.12.16, OpenCV 4.14.0, Pillow 13.0.0, NumPy 2.5.5, Inkscape 1.4 (for four SVG rasters); source and transformed file hashes are pinned. Renderer/font/runtime revisions can change generated raster bytes, and OpenCV versions/hosts can change detected features.

```bash
python benchmark/image_relation/prepare.py /tmp/image-relation
PYTHONPATH=. python benchmark/image_relation/score.py /tmp/image-relation dev /tmp/dev.json
PYTHONPATH=. python benchmark/image_relation/score.py /tmp/image-relation confirm /tmp/confirm.json
```

Compare [dev payloads](dev.json) and [confirmation payloads](confirm.json), excluding timing columns. The generator checks all file hashes and exact matrices against the frozen manifest; it never downloads at library runtime. See [API semantics and limitations](../../docs/reference/image-location.md).

## Existing descriptor compatibility

All 407 tests passed, including nine new pairwise cases (deterministic transformed coordinates, negative/abstention probes, actual CLI and MCP, invalid inputs). On 29 same-path raster inputs, compared the default descriptor plus diagram, containment and scoped diagram against exact 0.10.1. **115/116 complete text and JSON pairs were byte-identical**. One default output differed on rocks.png; repeated full descriptors isolated only the existing faces position-list order with the count and multiset unchanged. Repeated baseline faces-only runs reproduced both orders (18/20 and 2/20) and candidate six runs produced each order three times. No face code or other extraction module changed. Exact hashes and the reproduced difference are in [descriptor-parity.json](descriptor-parity.json). Use `regression.py` with the two exact checkouts on the same fixture paths; existing face ordering can vary across runs. No claim of 116 identical outputs.

The wheel check script exercises twelve held-out positive and abstaining examples through actual installed Python, CLI and real MCP stdio in both text and JSON formats.
