# Measuring a straight boundary near approximate anchors (rejected)

BlindSight reports image structure and some measured shapes, but does not return an arbitrary straight edge near user-supplied coordinates. This study asked whether a local, signed-contrast fitting algorithm could fill that gap. It did not earn a public API. Runtime stays at **0.24.1**.

## Results

Six actual public agency images (USGS diagrams, NPS photographs, CDC historical technical drawing), 15 manually annotated positive intervals and 12 real negatives. Twenty-four separate deterministic analytic controls. Truth for real endpoints is visual and approximate, not independent instrument measurement; the three agencies are not 27 independent sources.

| Source family | Positive intervals | Fixed grid fit | Simple normal fit | OpenCV LSD |
|---|---:|---:|---:|---:|
| USGS | 5 | 0 | 0 | 4 |
| NPS | 8 | 2 | 2 | 2 |
| CDC | 2 | 0 | 0 | 1 |
| **Real total** | **15** | **2** | **2** | **7** |
| Analytic straight controls | 12 | 3 | 12 | 12 |

Counts are correct fits (transverse error ≤3 px and angle error ≤2°). The grid fit also returned one wrong real measurement, the simple normal fit two wrong real measurements, and LSD none. All three abstained on all 12 real negatives. LSD returned one false positive on the 12 analytic negatives (parallel-boundary control 17); the other two estimators abstained on all 12. Do not interpret these negative counts as general false-positive rates.

The preregistered gate required ≥80% real positive coverage and ≥70% in each family, no wrong or negative acceptances, 12/12 analytic straight controls, and ≥3 extra real correct fits over the strongest baseline across ≥2 families and positive leave-best-family-out gain. The candidate fails several conditions and already loses to LSD in two families. No holdout tuning or rerun with revised thresholds.

The grid candidate measures two NPS roof intervals; on a bridge front beam, it returns a line 3.995 px transverse from the manually selected edge (0.448° angle error). Strong nearby beam edges are not uniquely identified by approximate anchors. The simple estimator also mislocates two bridge boundaries. On real and analytic boundaries, the signed contrast footprint spans several pixels; multiple grid lines can satisfy the same broad contrast evidence, so the ambiguity check over-abstains. A thin drawn stroke has two contrast sides; text, shading and hatched outlines make exact identity problematic. A stronger design may require an explicitly selected edge polarity and locally separated peak ridges, but no such algorithm was evaluated, nor is the exposed set a future confirmation holdout.

This benchmark is about a caller-directed **visible contrast boundary over a specified longitudinal interval**. Neither a fitted segment nor an abstention establishes a physical object's extent, true length, semantic identity or absence. Existing Canny/Hough structure extraction, page outlines and diagram topology are different operations. Classical rivals include the [LSD paper and reproducible implementation](https://www.ipol.im/pub/art/2012/gjmr-lsd/) and [OpenCV's LSD implementation](https://docs.opencv.org/4.x/db/d73/classcv_1_1LineSegmentDetector.html). The strongest baseline uses supplied approximate anchors and standard LSD, not an unconditioned global line detector.

## Reproduce

[Protocol](PROTOCOL.md), [frozen truth and source URLs/checksums](truth.json), [control generator](freeze.py), [evaluator](evaluate.py) and [raw measured results](results.json). The freeze is committed before the first estimator run. Source URLs and SHA-256 hashes have no matches in the preceding benchmark history at the immediate base tree (this checks tracked text references, not every possible derivative or source relationship).

Download the six source assets locally using the URLs in truth.json, save them as <id>.img below a scratch source/ directory, and verify sha256_source. With Pillow 13.0, convert each to RGB, thumbnail to at most 1000×1000 with LANCZOS, save as raster/<id>.png, verify sha256_rgb_png. The original data remain with the credited public agencies; photos and diagrams are not redistributed here. CDC PHIL asset 8625 is a historical plan; the NPS bridge photo is courtesy Zion National Park. The script uses source assets only as input, not as geometry truth.

Run the following from the repository root with the same dependencies used for evaluation (Pillow 13.0.0, NumPy 2.5.5, OpenCV 4.14.0). The freeze script also regenerates truth and hashes: use a disposable checkout, and verify that it reproduces the tracked truth file exactly rather than replacing it.

```sh
python benchmark/straight-boundaries/freeze.py /path/to/scratch
python benchmark/straight-boundaries/evaluate.py /path/to/scratch
```

The raw receipt records detector decisions, coordinates, errors, elapsed time and process peak RSS. The experimental process peaked at 89,048 KiB RSS (not isolated incremental allocations). Maximum observed candidate time 99.83 ms, simple fit 105.36 ms, LSD 8.13 ms; these are single-session observations, exclude prior frame preparation and are not a production latency guarantee. The runtime and public module defaults have not changed.

Package verification: 1,347 existing tests passed (13 warnings). Baseline and archived wheels contain 42 identical named entries with byte-identical uncompressed payloads. Independently installed each wheel and compared exact Python API JSON, installed module CLI JSON and real newline-framed MCP tool-list plus describe-image response on the NPS photograph; all three identical. No default operation, dependency, schema or version change.
