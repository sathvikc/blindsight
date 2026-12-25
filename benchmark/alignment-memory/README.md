# Strict image alignment memory audit

The additive-color experiment's memory blocker is not caused by the new color statistic. It is already present in the existing SIFT feature detector. **No exact memory fix was identified through the current OpenCV Python API.** This archive leaves BlindSight 0.24.0 untouched; no altered feature limits, default resolution, thread setting, dependencies or photometric result.

[Protocol](PROTOCOL.md) · [fixture manifest](manifest.json) · [full stage receipts](profiles.json.gz) · [native diagnostics](native-diagnostics.json) · [replay](replay.py).

## Installed baseline

Seventy fresh processes, installed wheel, Python 3.12, OpenCV 4.14.0, NumPy 2.5.5, Pillow 13.0.0, nine OpenCV threads. Each of seven cases ran actual Python `locate_image` and `compare_images` three times uninstrumented and once stage-instrumented, plus direct SIFT detect-only and detect-and-compute. Every group of four public result digests matched exactly. Sources are the prior frozen USGS Grand Bay and NPS Denali photos plus NASA hurricane map (known source hashes), and four deterministic controlled rasters. These are performance fixtures, not a new source-disjoint accuracy evaluation. The full square recreates the earlier 1200-square stress image exactly. The actual decoded/resized image scope remains unchanged.

| Working input | Locate median peak KiB (3 runs) | Compare median peak KiB (3 runs) | Single-image SIFT detect only KiB |
|---|---:|---:|---:|
| 1200×1200 textured | 497,648 | 491,588 | 440,004 |
| 1200×600 textured | 301,428 | 291,136 | 272,152 |
| 600×600 textured | 197,308 | 201,880 | 188,020 |
| 1200×1200 flat | 482,508 | 462,780 | 437,420 |
| Grand Bay photo | 350,476 | 350,292 | 327,824 |
| Denali photo | 350,688 | 352,036 | 327,780 |
| Hurricane visualization | 260,056 | 255,140 | 241,824 |

The 1200-square locate measured 0.340–0.395 seconds and compare 0.918–0.935 seconds. Peak varied across A/A fresh processes (locate 469,892–498,584 KiB), while public output remained identical. Stage high-water marks do not measure allocated object bytes or distinguish temporary native allocator retention from live memory. They measure the actual whole-process Linux resident high-water mark.

An instrumented square locate reached 157,988 KiB after both decodes, 445,744 after first SIFT and 470,844 after second SIFT. Both brute-force nearest-neighbor phases, geometric fit, pixel checks and alternative-placement search stayed below that prior peak. The compare run similarly reached 492,200 KiB at second SIFT, including all later residual work without increasing it. Thus neither matching nor the similarity transform fit (not a general homography) was the measured peak contributor. The flat image has zero keypoints yet its detector still uses roughly the same peak.

## The allocation is upstream

OpenCV's exact [4.14.0 SIFT implementation](https://github.com/opencv/opencv/blob/4.14.0/modules/features2d/src/sift.dispatch.cpp#L508-L586) starts ordinary detection at octave -1 (double the raster dimensions), builds the entire Gaussian pyramid and then the entire difference-of-Gaussians pyramid before extrema detection and feature retention. The [intermediate type](https://github.com/opencv/opencv/blob/4.14.0/modules/features2d/src/sift.simd.hpp#L118-L129) is float (four bytes). For 1200×1200 working pixels, the default three octave layers imply six Gaussian and five DoG images at each of ten geometrically halved octave sizes, totaling approximately 322.26 MiB of image-array storage alone (337,916,260 bytes), before runtime, allocator, temporary, decoded image or keypoint overhead. This is source-level accounting, not a direct allocation trace. Exact fetched source SHA-256: `sift.dispatch.cpp` e591dcf0fd54a84d8ff1a89e890ecf7674f08c86f8712e45a02badd60c30b515 and `sift.simd.hpp` 86d62f311a1c6fbcdec47b5a6135603be113ace1e93847bab2f78d2a745d5129.

A second diagnostic invoked just OpenCV and NumPy, no BlindSight imports and only a single gray raster, three fresh processes per configuration:

| Diagnostic | Median peak KiB | Keypoints |
|---|---:|---:|
| Default nine threads, feature cap 1800 | 433,140 | 1800 |
| One thread (isolated diagnostic only) | 432,964 | 1800 |
| Feature cap 16 (isolated diagnostic only) | 433,484 | 16 |
| Flat image, cap 1800 | 429,644 | 0 |

Single-thread descriptor/keypoint digest was identical for this one fixed input, but memory did not materially improve and time increased (median 0.317s vs 0.081s). Lower cap discarded features without reducing peak. No runtime thread or feature changes. Split detect/compute cannot solve the detector's peak because detect-only already crosses the 350 MiB limit. Merely releasing Python references, chunking matching, or shortening the output cannot eliminate the native detection-pyramid cost. Process isolation does not meaningfully lower total memory; even the pure single-raster probe is above the gate.

## Decision

The frozen gate was >=25% lower peak RSS and <350 MiB while preserving the exact detector, cap, public results and negative behavior. No viable exact candidate was identified in the existing dependency/API scope. There is no candidate A/B or accuracy proof because no runtime candidate was implemented. No new photometric API was revived.

A native upstream SIFT redesign could stream one or several Gaussian/DoG scales or octaves and preserve the order, ties, extrema and descriptor calculations, but exact equivalence requires controlling and compiling that upstream source. This was neither implemented nor assumed. A practical alternative is an explicitly named lower-memory opt-in (e.g., smaller working raster), with its own accuracy contract and genuinely fresh source holdout across text/features/photos/crops/negatives; it cannot promise existing default accuracy. No silent default reduction. If a future alternative is proposed, measure it separately, not against the already exposed photometric gate.

Reproduce using an actual installed 0.24.0 wheel in a local target directory, then run `python benchmark/alignment-memory/replay.py /scratch/fixtures /scratch/installed`. It fetches only the three pinned public sources, checks hashes, generates the exact seven fixture pairs and replays the deterministic public evidence; fresh timing/RSS is host-specific. Native diagnostics use `native_probe.py` in a separate process (optional diagnostic thread/feature flags affect only that process).

The unchanged package passed all 1,340 tests (13 existing warnings). All 42 wheel members match byte-for-byte across baseline and archive. Actual installed Python, CLI and MCP JSON/text were checked on all seven pairs for both legacy operations (14 operation/pair cases), matching their original output. [Compatibility checker](check_wheel.py) and [receipt](compat.json). No accuracy or public API modification was made.
