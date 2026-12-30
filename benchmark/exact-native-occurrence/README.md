# Exact raster occurrence counts

**Decision:** add an explicit exact mode, not a replacement for appearance matching. The original practical gate passed on multiple independent authored source families. The supplemental vector-anchor approach gives a complete count on every admitted primary plan and keeps an honest lower bound on harder inputs.

![Actual Gnometris matches and one-channel edit](proof.png)

## What was measured

We froze 45 cases before matching, then added three deterministic one-channel edits only after an independent all-offset oracle established non-overlapping authored exact positions. The [remote pre-engine freeze](https://github.com/sathvikc/blindsight/tree/4d38648a7eff587fa521c65fcc4ed4f4878d9392/benchmark/exact-native-occurrence) preserves the original protocol and sources. The cloud reset before capture did not change any of the six original public source hashes. Local browser captures used Chrome156 and documented source styles; no site assets are included. See [source credits and capture notes](README.freeze.md) and the raw manifests.

| Native crop | Existing appearance witnesses | Exact pixel windows |
|---|---:|---:|
| Spectre repeated icon group | 3 | 2 |
| UIkit unchecked radio group | 4 | 3 |
| Gnometris cyan tile | 4 | 2 |
| Spectre disabled control, one channel changed | 2 | 1 |
| UIkit radio, one channel changed | 4 | 2 |
| Gnometris tile, one channel changed | 4 | 1 |

The original Spectre disabled-control crop had two exact copies. The three prospective edits each change a single channel in an independently verified copy. The old method still finds its near-match witnesses, as designed. A small Spectre check fragment yields two exact offsets and a tiny scatter fragment yields 26; these are **not** counts of whole icons or marks. The full scatter marker has only one literal match despite 17 authored markers. KMines' nonopaque originals are refused; separate caller-chosen white-matte derivatives have their own measurements, not raw source equality. Its authored repeated numerals/flags need not be byte-identical.

All 48 installed old occurrence and locator payloads match between 0.47.0 (1b742b327fdb8a50671974cb5af393cb782a9be9) and 0.47.1 (d31132768c8fa7a802216f27af3c86135f56f49e). The private duplicate guard agrees on all 36 admitted replays; it stops after two and does not establish a full count. The transformed locator abstains on these small crops. The actual 0.47.1 local wheel was 117814db053879d1203008840e8986665d06d1ab4a10b8e5b2c6a190d96a9cf9 SHA-256. Both versions were built locally from exact checkouts; no registry package was selected.

## Why the design changed

The primary bounded row-anchor experiment agreed with the independent scalar oracle on 1,000 additional small masks and proved the real placement cases, but unnecessarily capped flat and periodic examples and a common-row negative. A strong direct exact OpenCV/NumPy recipe matches all 36 admitted primary/derivative counts and coordinate digests. The first direct recipe retained all coordinates, which made an 8M-flat case reach about 383 MiB; the fairer compact direct recipe avoids that allocation.

We froze a [separate supplemental protocol](supplemental-protocol.md) before testing the vector-anchor design, not to replace the primary results. Exact necessary anchors and full-window equality with bounded verification matched all 36 original admitted counts and first-128 lists, including 9,025 flat offsets, 3,431 periodic offsets and zero common-row negatives. Another 1,000 independent scalar controls agree. All 12 original native refusals match the frozen reason.

| Supplemental case | Bounded result | Independent answer |
|---|---:|---:|
| 8M random RGB, two exact copies and an edited third | Complete 2 | 2 |
| 8M constant RGB, 1×1 query | Complete 8,000,000 | 8,000,000 |
| 8M constant opaque RGBA, 8×8 query | Complete 7,958,049 | 7,958,049 |
| 8M common-row negative | Complete 0 | 0 |
| 8M periodic nonconstant | Incomplete ≥8,192 | 3,980,021 |
| Adversarial anchor collisions | Incomplete ≥0 (unknown) | 0 |
| One transparent pixel in an 8M image | Refused | Nonopaque |

The known periodic count follows directly from valid even x offsets and all valid y offsets. The negative collision has one unselected interior pixel changed to the other existing color; every stripe window differs. Work exhaustion cannot establish the total, even if zero windows have passed.

## Cost and alternatives

Actual fresh local process measurements used Python3.12, OpenCV4.14.0.94, NumPy2.5.5, Pillow13.0.0, common installed dependencies and separate local source wheels. The Linux process high-water mark measures parent resident memory, including process and decoding; it is not a universal allocation or host-memory guarantee. Original 60 paired resource visits, 18 near-limit visits, 45 compact direct visits and 69 prospectively separate vector visits are kept, with medians, ranges and pre-call HWM in [summary.json](summary.json). Timings across separate batches are context, not a controlled speed ranking.

| 8M case | Row scratch median | Compact direct median | Bounded vector median |
|---|---:|---:|---:|
| Random | 151.9 ms | 304.3 ms | 337.3 ms |
| Flat | 125.6 ms, incomplete | 159.0 ms, complete | 316.0 ms, complete |
| Common-row negative | 144.2 ms, incomplete | 309.2 ms, complete | 403.8 ms, complete |

The bounded vector random/flat/periodic/opaque-RGBA peak medians were 173.4–173.8 MiB. The compact direct method is often faster and can finish cases where the bounded library deliberately stops. It is a useful caller recipe, and the benchmark does not establish algorithmic novelty, universal speed improvement, or recognition performance. The public feature adds exact native provenance, consistent source safety checks, count/preview/cap semantics and Python/CLI/MCP access. The old appearance API remains appropriate when minor sample differences are acceptable.

## Reproduce

Use the source URLs and hashes from the pre-engine checkpoint; obtain local sources according to their licenses. Run the capture scripts (Chrome headless 156), freeze_cases.py, oracle.py, oracle_cases.py, compare.py, resource_probe.py, resource_runs.py, stress_freeze.py, stress_runs.py, compact_runs.py, then the separately frozen supplemental_freeze.py and vector_runs.py. The scratch scripts are experiments, not package APIs. The compact recipe is direct_compact.py. Archived receipts include actual full payloads and coordinates; no unclear-license source image or crop is distributed. The proof uses the explicitly public-domain Gnometris source (Mintz l, Wikimedia Commons) and measured boxes only.

## Independent review and release checks

The initial source review (6088ab20) found a real one-frame APNG preflight defect. Pillow reports one frame and no animation for this valid container; the first candidate eventually refused it but unnecessarily decoded the query and/or reference. The [corrected source](https://github.com/sathvikc/blindsight/commit/ab8f2b4e26f35755a9811d1c905e1973508be775) refuses this known APNG container before either decode. The raw fixture has explicit acTL/fcTL and ordinary IDAT. Installed traces on both pinned Pillow versions show old query/reference order 1/2 decoded sources, corrected 0/0; the valid static control still decodes both and returns exactly one window. All five transports agree. The first candidate was not promoted; the prior receipts are retained separately.

Reference tests after correction: 2,565 passed, 18 warnings; pinned older stack: 2,545 passed, 20 existing AVIF capability skips, 14 warnings. Exact changed-code coverage and checker tests passed. Earlier in-process CLI coverage was incomplete when tests only launched subprocesses; added actual CLI contract tests (the previous gate is preserved). The final source and final documentation-only archive have 49 byte-identical runtime source members. See release-checks.json for exact artifacts and final installed replay.
