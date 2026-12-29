# Same grayscale, much less working memory

![Measured selected-color peak memory before and after row blocking](context-memory-proof.png)

Image context previously computed the same truncated float Rec. 601 luma over the whole working RGB raster at once. NumPy's float64 conversion and result allocate tens of MiB on an ordinary large photo or document. A bounded row block uses the original dot and uint8 cast, storing exactly the same gray bytes. Small rasters keep the original call. No new dependency, changed pixel limit, decoding behavior, coordinate frame or recognition claim.

## Precision first

The [exhaustive oracle](exhaustive.py) compares every one of 16,777,216 RGB8 triples and 36 extra shape/stride controls on NumPy 2.5.5, 2.6.0 and 1.26.4. All three row-block targets (64, 128, 256 Ki pixels) give **zero** gray-byte mismatches in every environment, including 16,774 RGB triples on exact integer-luma boundaries. The three environments' original output hashes also match on this host. Direct per-channel float expression differs on 2,933 triples; integer floor differs on 3,815. Example [0,72,24]: original 44, integer formula 45 on this reference host. These alternatives are rejected, not deployed. [Base](exhaustive-base.json.gz), [OCR](exhaustive-ocr.json.gz), [older dependency](exhaustive-old-cv.json.gz) receipts. This is a tested-host/dependency result, not an unsupported-platform proof.

## Actual peak process memory

Three randomized fresh processes per tested case/mode/variant. RSS is process high-water, including runtime and prior decode allocations; tracemalloc is separately reported and does not capture every native allocation. The exact context/RGB/gray and selected descriptor digests match. Results with 256 Ki row target, median whole **selected color extraction** process peak:

| Actual or control | Old MiB | Row-block MiB | Saved MiB |
|---|---:|---:|---:|
| CDC document | 153.7 | 104.1 | 49.6 |
| IRS W-9 form | 161.3 | 106.9 | 54.4 |
| Market photo | 156.2 | 116.6 | 39.6 |
| Bootstrap example | 106.9 | 93.2 | 13.7 |
| Pico example | 106.9 | 93.2 | 13.7 |
| GNOME UI | 90.2 | 86.5 | 3.7 |
| Random 1600² control | 179.1 | 111.3 | 67.8 |
| Solid 1600² control | 179.1 | 111.1 | 68.0 |

The three real large inputs meet the predeclared ≥20 MiB reduction gate. Existing full-resolution decode/preparation can still dominate memory; the helper only bounds grayscale scratch on the working raster. [All 192 process measurements](memory-results.json.gz), including 64/128 Ki alternatives and separate context-only and traced peaks. 64/128 Ki can save a few more MiB on some inputs; 256 Ki keeps a simple moderate block size and generally better timing. No claim about total machine memory.

## Timing and exact developer workflows

816 randomized paired context/selected color/selected visual calls across 17 frozen public/licensed inputs and generated controls. The original 16-case profile accidentally omitted the swatch chart; its 48-call extra replay is stored separately, not folded into the earlier receipt. All JSON/text and direct context gray/RGB digests are identical. Shared AMD EPYC host, no CPU reservation, OpenCV 9 workers and OMP/BLAS vars 1. Warm extraction timings exclude rendering.

256 Ki median context load on CDC 61.86→49.78ms, W-9 116.31→113.83ms, market photo 115.94→113.25ms; selected color CDC 107.02→79.91ms, W-9 134.09→128.81ms, market photo 163.79→163.86ms. Selected visual W-9 253.64→234.42ms, photo 387.45→361.98ms; CDC 190.04→186.68ms. Some small/other cases are mixed (dither visual 68.79→76.32ms, small/tiny context sub-millisecond). The product retains the original operation for rasters fitting one block, including small dither and chart, rather than performing an unnecessary scratch copy. No broad speed claim. [Original profile](profile-results.json.gz), [swatch extra](swatches-extra-results.json.gz), [all timing ranges and memory summaries](summary.json).

Ten selector/pairwise workflows also match exactly with the actual proposed fast path: native/display EXIF, real crop, ICC, keyed alpha, later GIF, classic TIFF page, real UI patch mapped, altered UI compared and isolated negative abstain. [Actual raw receipt](selector-pairwise-results.json.gz) retains source labels with only the local workspace path neutralized; both original local hash and sanitized-result hash are recorded. Pairwise single-worker/seed is a scratch determinism control, not a shipped setting. No new alignment or accuracy claim.

Four realistic full default/OCR cases (chart, CDC, market photo, Bootstrap), two fresh processes per variant/case, also return identical JSON and text with the single-worker scratch setting. The full parent peaks were unchanged (chart and Bootstrap ~168 MiB, CDC ~292 MiB, photo ~278 MiB); later OCR/other operations dominate. Child max RSS is measured separately and not additive to parent max; no whole-default memory or speed improvement claim, traced times are mixed and not compared to uninstrumented timing. [All full-default receipts](default-results.json.gz).

## Replay

The in-memory study clones the exact installed 0.41.4 `load_context` and replaces only the gray expression, with the same arguments, decoder state and output fields. Use the exact prior installed base/OCR wheels and the 4.8/NumPy1.26 environment to reproduce exhaustive precision. Source inputs and attribution are the frozen [color-grid manifest and licensed replay guide](../color-grid-performance/README.md#reproduce). Copy the scripts into a writable scratch root `gray-context-study` directory with the prior `performance-next` input/manifest layout, then run `python -I gray-context-study/exhaustive.py <result.json>`, `profile.py` (add argument `swatches` for the extra replay), `memory.py`, and in the OCR environment `workflows.py`. The work uses local public/licensed and deterministic generated inputs; no private data, external fetching or model changes.

## Installed confirmation (0.41.4 vs 0.41.5)

![Controlled comparison of installed color extraction peak memory](installed-memory-proof.png)

This second experiment installs both exact wheels into separate target directories, uses the **same interpreter and dependency files**, and verifies the 49 runtime files against their wheel bytes. All 112 fresh-process context/color visits are balanced AB/BA, four pairs for each input and mode. Prior to extraction the median Linux /proc VmHWM is 64.24 MiB for 0.41.4 and 64.23 MiB for 0.41.5. Current RSS is also matched. Whole selected-color process high-water medians:

| Image | Prior MiB | Candidate MiB |
|---|---:|---:|
| CDC | 145.67 | 96.13 |
| W-9 | 153.26 | 98.95 |
| Market photo | 148.49 | 108.65 |
| Bootstrap | 101.12 | 86.09 |
| Pico | 101.18 | 86.15 |
| Random | 177.66 | 105.48 |
| Solid | 177.69 | 105.86 |

All context/descriptor digests agree. These are process high-water marks, not incremental allocation bytes or total machine memory. The [raw controlled measurements](common-memory-results.json.gz) include current RSS, peak, separately traced allocation and PSS.

The initial 96-process independently installed venv comparison also returned exact outputs and smaller absolute peaks on the three large real inputs, but was confounded by a pre-call peak difference (roughly 61.6 vs 83.6 MiB). Import probes before extraction found differing file-backed residency despite matching native binary hashes and nearly identical anonymous PSS (initial 21,876 vs 21,872 KiB; file PSS 37,371 vs 59,755 KiB). Fresh streaming-hash repeats still showed differing file PSS after imports (about 36,915 vs 53,607 KiB). The underlying cause was not established. An earlier full-binary-hashing parent also inflated inherited child ru_maxrss; that trace is retained but not used for inference. The [separate-env and both diagnostic receipts](installed-separate-memory.json.gz) keep these observations, not a clean causal comparison. The common-dependency test avoids that initial imbalance and uses /proc VmHWM, not inherited ru_maxrss.

The 204 warm separate-environment visits and 288 balanced same-dependency stage-timed visits all give identical JSON and text. Timing is mixed; there is **no general speed or throughput claim**. The same-dependency medians and ranges include actual adverse cases:

| Selected workflow | Prior ms | Candidate ms | Context load prior → candidate ms |
|---|---:|---:|---:|
| W-9 visual | 280.35 | 285.89 | 112.90 → 103.79 |
| Random visual | 917.49 | 907.13 | 94.08 → 88.77 |
| Small visual | 4.35 | 4.85 | 0.250 → 0.233 |
| GNOME color | 22.01 | 24.99 | 10.55 → 13.09 |
| Market photo visual | 357.27 | 386.78 | 134.66 → 133.34 |

W-9 range about 246–430 vs 240–384 ms, GNOME 19.27–69.98 vs 20.86–32.73 ms, market photo 311–500 vs 320–590 ms. On the photo the unchanged color and structure stages also vary (47.55→54.00 and 61.21→73.60 ms). We retain the real 3 ms GNOME and 0.5 ms small median adverse results, and the photo's slower total; no adaptive threshold is tuned to these noisy timings. All stage timings and raw samples are in [controlled timing](common-timing-results.json.gz), with the separate timings in [installed validation](installed-validation.json.gz).

The actual installed helper independently matches the exhaustive 16,777,216 RGB8 triples plus 36 shape/stride controls on each of three dependency environments. [Exact native gray receipts](installed-exhaustive.json). Across both installed releases: all 17 color images agree on Python, CLI and three MCP modes; 14 selector/pairwise/default-workflow results agree; eight previous adoption plans in each base and OCR environments and existing failure controls agree. All 17 MCP tool schemas (normal and strict) and requirement metadata are unchanged. The full default/OCR checks use a scratch single-worker control, not a new shipped setting. No default extraction peak improvement is claimed.

Replay the installed work with the paired wheel environments and input layout described above. The [common crossover](common-crossover.py) accepts the base environment interpreter and `memory` or `timing`; install each exact wheel with `pip install --no-deps --target gray-common/old` and `gray-common/new` respectively. [Import diagnostics](import-residency.py), [installed precision](installed-exhaustive.py), [timing](installed-pair.py), [transports](installed-transport.py), [separate memory](installed-memory.py), and [workflows](installed-workflows.py) are retained alongside the raw receipts. The [release checks](release-checks.json) record package hashes, coverage and tests. Evidence is excluded from wheel and sdist.
