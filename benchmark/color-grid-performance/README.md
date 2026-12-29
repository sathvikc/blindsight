# Faster color grid, identical RGB evidence

The 3×3 grid describes the dominant coarse RGB bucket in each nonempty cell, then averages the original pixels in that bucket. The old NumPy implementation built a three-channel integer bucket array, keys, counts and a selected-pixel copy. The candidate uses an existing OpenCV 8×8×8 histogram, masks the winning bin and sums the original uint8 channels. The underlying bins, RGB-ascending tie order and floor of each representative channel mean are identical. No API, new dependency, quantizer or threshold changes.

The working raster is bounded to 1600 pixels per side; a largest normal grid cell is 534×534. Its count, and even 1600² working pixels, fit exactly in the histogram's float32 integer range (up to 2²⁴). Integer channel sums converted from OpenCV's double result also fit exactly, and floor division preserves the old arithmetic for these small exact sums. Tiny/odd/thin image cells remain nonempty.

![Measured paired color-only extraction times for all 11 actual inputs](color-grid-timing.png)

## Real inputs, not only synthetic noise

Five randomized alternating paired runs per case per workload per variant on the exact installed 0.41.3 base environment. 17 frozen cases (11 licensed real images, 6 seeded/size controls), 510 measured calls, JSON and text digest exact for every color-only and selected visual result. An independent scalar Counter oracle verified 700 random cells, noncontiguous/negative-stride views and three explicit ties. The two alternatives are NumPy packed integer keys and OpenCV bounded histogram; only the latter consistently paid for itself. [Frozen protocol](protocol.md), [inputs](manifest.json), [raw paired timings](results.json.gz), [summary with all minima/medians/maxima](summary.json).

Median end-to-end local extraction (milliseconds, baseline → OpenCV):

| Actual case | Color only | Selected visual modules |
|---|---:|---:|
| Public chart | 15.03 → 10.07 (-33.0%) | 33.30 → 29.05 (-12.8%) |
| CDC document | 107.35 → 86.24 (-19.7%) | 196.22 → 170.43 (-13.1%) |
| GNOME dialog | 29.33 → 19.84 (-32.3%) | 55.77 → 45.35 (-18.7%) |
| Transparent UI | 32.61 → 22.57 (-30.8%) | 56.33 → 44.64 (-20.8%) |
| Bootstrap | 51.72 → 28.93 (-44.1%) | 80.50 → 57.54 (-28.5%) |
| Pico | 50.57 → 27.70 (-45.2%) | 81.79 → 60.11 (-26.5%) |
| IRS W-9 document | 162.85 → 115.92 (-28.8%) | 304.96 → 238.78 (-21.7%) |
| Market photo | 158.08 → 152.05 (-3.8%) | 266.37 → 262.52 (-1.4%) |

Other actual cases: stacked chart color-only 33.7% improvement, swatches 22.1%, dither only 6.5%. Large random-noise visual workloads show approximately zero benefit; solid control visual 38.2%. Small synthetic visual overall median is 5.36→6.05ms (0.69ms slower), although its color-stage median improves 2.07→1.67ms. Tiny/strip times are small and mixed. No claim of universal speed.

## Memory and the unrelated default descriptor variation

Four fresh processes per variant per memory case. Grid-only 1600² native incremental peak RSS: seeded random baseline median 9,946KiB → 6,938KiB, solid 10,728→6,988KiB. Python/NumPy tracemalloc peak falls from 7.71→1.15 MB (random) and 8.85→1.15 MB (solid). OpenCV's native allocations are not fully visible to tracemalloc; RSS is a process high-water mark, not a heap attribution. Full color extraction peak RSS/trace was virtually unchanged because earlier decoding/context dominates. No total process memory reduction claim. [All raw memory runs](memory.json.gz).

With optional OCR, default end-to-end timings were noisy and did not show a reliable uniform improvement. In one run, the photo descriptor digest differed. The diagnostic replay retained all 40 full descriptors and field differences rather than dropping the case: three original-baseline repeats and two candidate repeats on the photo changed only the order of the two reported face positions (top-left, top-center vs reversed); no other field, count or color result changed. All other real default images matched. Four further full photo calls with OpenCV set to a single worker **only in the scratch benchmark** matched exact text/JSON digests in baseline/candidate/candidate/baseline order. No face behavior or global thread configuration changes shipped; only the grid calculation changed, not its results. No face-count accuracy claim. Default OCR and other modules dominate/ vary independently of color-stage timing. [Initial aborted run](default-first-attempt.log), [full diagnostic receipts](default-diagnostic-results.json.gz), [single-worker control](face-control.json.gz).

## Reproduce

Use the exact 0.41.3 installed base wheel (NumPy 2.5.5, Pillow 13.0.0, OpenCV 4.14.0.94) for the in-memory paired study, and the prior optional OCR wheel environment (NumPy 2.6.0, pytesseract 0.3.13, system Tesseract) for the default probes. The scripts alter only the current process's cell function, not repository files. Shared AMD EPYC host, OpenCV 9 workers, OMP/BLAS variables set to 1; no CPU reservation, no cold-cache claim. The manifest paths refer to the scratch working directories from the earlier licensed studies, not shipped example assets:

- `adoption-study` inputs and rasters: [source attribution and replay](../adoption-readiness/README.md).
- `palette-study` official Bootstrap/Pico examples, licensed chart/swatch/dither and public market photo: [source attribution/replay](../native-color-palette/README.md).
- `literal-text-study` W-9 raster: [source attribution/replay](../literal-text-localization/README.md).

Prepare these same inputs in a writable scratch root, verify the frozen manifest hashes, copy the scripts to a directory named `performance-next` inside the root, then run the installed interpreter from the root with `-I performance-next/measure.py`, `-I performance-next/memory.py`, and in the OCR environment `-I performance-next/default-diagnose.py` and `-I performance-next/face-control.py`. The measurement script reproduces the seeded stress arrays. The initial default script intentionally preserves its original fail-fast assertion for the previously observed variation; the diagnostic run records the actual field differences. No private inputs, external requests or additional vision models were used; optional OCR and the existing Haar cascade use their normal trained components.

## Verified separately installed releases

Both exact local 0.41.3 and 0.41.4 wheels installed cleanly with matching dependency versions. 204 timed color-only/selected-visual calls after warm-up from separate processes (three timed calls per case, mode, release) have identical JSON and text digests across all 17 inputs and both workloads. [All actual medians/ranges](release-checks.json) and [raw crossover results](installed-pair-results.json.gz). Separate-process timing has wider host variance than the paired in-process experiment. Color-only median chart 14.02→11.22ms, CDC 132.08→83.80ms, Bootstrap 60.74→29.58ms, Pico 52.62→29.01ms and W-9 193.47→128.28ms. The raw photo color-only timing reverses (172.42→196.50ms), dither visual is 71.69→111.04ms, and thin visual 3.14→6.82ms. Do not hide these.

We repeated the adverse cases in balanced randomized AB/BA process order (224 additional timed calls, 16 per release/case/mode), exact outputs still. Dither visual median 82.59→83.87ms (ranges 63.20–171.86 / 64.77–278.31ms), colors stage 26.03→26.88ms. Photo color-only median 179.19→180.93ms (ranges 164.50–244.70 / 154.96–341.22ms) while its color stage falls 55.43→47.26ms and decode/context varies 120.95→130.05ms. Thin visual 3.50→3.37ms (ranges 2.97–6.76 / 2.87–4.99ms); thin color-only 0.762→0.864ms, color stage about 0.524ms unchanged. Small color-only 1.543→1.645ms (ranges 1.40–2.03 / 1.36–2.31ms), small visual 4.31→4.26ms. Large synthetic noise visual 878.20→871.17ms (ranges 722.72–1091.00 / 730.28–1013.46ms). Full visual/decoding variance and sub-millisecond overhead on tiny cases are retained, not claimed as universal gains. [Raw balanced repeat](installed-adverse-results.json.gz); stage medians and ranges in [release checks](release-checks.json).

All 17 actual/controlled images also returned identical selected-color values through installed Python, CLI, modern MCP, strict modern MCP and legacy MCP on both wheels. [Transport receipts](installed-transport-results.json.gz). Eight prior real adoption/refusal measurement plans in each base/optional OCR environment, schema/annotations and prior refusals all equal; only the grid calculation and version files differ in the wheel. Actual OpenCV 4.8.0.76 with NumPy 1.26.4 and Pillow 10.4.0 also passes 700 scalar cell cases and max-cell/all-bucket ties; that is a targeted compatibility check, not a full historical dependency-matrix test.

Replay separately installed checks with `python -I installed-pair.py <old-venv-python> <candidate-venv-python>`, `installed-transport.py` and `installed-adverse.py` with the same arguments, from the previous scratch root. Each checks actual wheel imports, not source checkout. The actual archive and coverage receipts include exact immutable source and artifact hashes. The chart above summarizes the paired in-process color-only experiment, not the broader default or isolated timing conditions.
