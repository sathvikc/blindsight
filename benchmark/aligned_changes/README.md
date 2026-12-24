# Local appearance changes after image alignment

**Decision: ship the bounded, opt-in comparison as 0.12.0.** It passed the original acceptance gate without changing any fixture, gate or scoring tolerance after confirmation. This is not a general-purpose edit, tamper, fraud, identity or authenticity detector. A supported placement and a residual box are observations, not proof of cause or global uniqueness. A missing region is not proof of equality.

## One result

On a controlled rotation and localized opaque patch of the actual public-domain USGS [Balanced Rock photograph](https://www.usgs.gov/media/images/balanced-rock-arches-national-park), the original locator abstained because of localized pixel disagreement. The comparison localized one region at query bounds `[0.5729443, 0.54328358, 0.74801061, 0.69751244]`, mapped into the reference quadrilateral, using 20,059 sampled working pixels. The independent edit extent was pixels `[434, 548, 562, 699]` of the 754×1005 transformed query; bounding-box IoU was 0.94467 and maximum corner mapping error 0.21704 original reference pixels. The excluded padded region represented 3.011% of the query working area; all retained checked pixels had to pass the underlying agreement check.

This was an artificial edit of an actual photograph with known transform and location, not a real-world accusation or forensic experiment. The probe can be reproduced from the original hash and script. The controlled Shannon diagram intervention also localized a region (IoU 0.86484, maximum corner error 0.10885 px). No third-party image pixels are committed.

## What was frozen

[Protocol](PROTOCOL.md), [generator](prepare.py), [manifest](manifest.json) and [scorer](score.py). Use all 20 already licensed public photographs, charts and diagrams from the preceding location benchmark, with exact source URLs, license, credit and raster hashes in the manifest. Previous studies saw those originals; this is new transformation and edit truth, not an unseen-image evaluation across all of Blindsight. Three synthetic interface illustrations are fresh fixed seeds, not real screenshots. The source split is disjoint within this trial. The benchmark has 45 development and 103 confirmation pairs, including 46 opaque changes, 46 unchanged transforms, 23 mild tints, 12 two-patch pairs, eight arrow strokes and 13 negative controls. Every edit and transform is specified before measurement.

The original strict method failed on development: 0/14 opaque changes accepted alignment, primarily blocked by its intended localized pixel-disagreement check. [Strict development payloads](strict-dev.json) and [patch](strict-dev.patch) preserve the failure. [Method revision](METHOD_REVISION.md) records the development-only separate comparison predicate and final pre-confirmation freeze. The exact candidate was frozen before any confirmation outputs were opened. The original location API continues to use its unmodified strict predicate. The previous locator and naive registered absolute RGB difference are controls; neither has this residual policy.

## Confirmation

| Input family | Cases | Compared with correct map | Complete comparison | Naive complete |
|---|---:|---:|---:|---:|
| Opaque local change | 32 | 28 | 28 | 10 |
| Unchanged rotation / JPEG | 32 | 29 | 29 (no regions) | 10 |
| Subtle tint (challenge) | 16 | 16 | 0 | 8 |
| Two separate patches (challenge) | 8 | 7 | 7 | 1 |
| Thin drawn arrow (challenge) | 6 | 5 | 5 | 3 |
| Unmatched / duplicate / partial (negative) | 9 | 0 | All abstained | — |

The 28/32 end-to-end opaque results exceed the preregistered 70% target: 14/14 photos, 10/14 public chart/diagram combined, 4/4 mock interfaces; rotation 16/16, JPEG 12/16. All correct positive opaque maps had exactly one matched region and no extra box; four abstentions count as failures. No wrong mapped locations, no compared unmatched controls and no reported benign-change regions. The naive control uses the same accepted maps and a fixed registered mean-absolute RGB threshold 12, with a size floor: 19/29 mapped benign inputs produced alarms (300 extra regions in total), while the proposed check produced zero. This is only a simple control; not a claim of superiority over specialized image-comparison software.

Primary opaque region matching is defined by a query-box IoU of at least 0.35 without any extra region. Observed median/minimum IoU on the 28 correct opaque regions was 0.90310/0.81773. Median and worst maximum-corner error across all 85 correct mapped confirmation pairs was 0.15361/0.37838 original reference pixels. Across all 48 intended opaque-plus-two-patch regions, 42 were localized with no additional box. The challenging thin strokes recovered 5/6 pairs, but **all 16 mild tint cases were omitted** even with accepted maps; this is a deliberately conservative mode that misses subtle differences. In total across edit types, 47/70 intended regions were matched, 23 missed and zero extra on the confirmation set. These are controlled-region metrics, not population precision/recall.

Four opaque JPEG failures: US population chart lacked distinct matches, sales chart had insufficient consistent matches, Shannon diagram matches were too concentrated and ABasicComputer diagram required a local exclusion larger than allowed. The result does not imply that a failed image lacked a change. Development final: 11/14 opaque complete (8/8 photo, 1/4 chart/diagram, 2/2 synthetic interface), 12/14 benign checked with no false alarm, 4/4 unmatched abstained, two extra findings on changed cases (one opaque, one two-patch). [Full dev](dev.json) and [full confirmation](confirm.json) include every outcome and both baselines. The development-intermediate summary predates a group-label deduplication in the scorer; per-case counts and all primary gate groups were unaffected.

## Method and bounds

Use the existing capped OpenCV SIFT reciprocal feature match/partial-affine fit, geometric support and coverage checks. The separate comparison checks strict broad pixel agreement first. When only the pixel-disagreement checks reject it, compute observed local residual boxes: smoothed RGB (Gaussian sigma 1.2) compared bidirectionally within one working pixel, require a residual core of 19 and connected support of 11 on the mean channel intensity scale, at least 64 and 0.15% of working area sampled pixels (the larger), with at least 30% core support. At most 32 regions are returned. Border neighborhoods not fully checked are suppressed. This filters aligned interpolation and compression noise, but also filters small, irregular or faint changes.

Only one to eight actual region boxes can explain a rejected strict placement. Expand the candidate boxes by four working pixels, exclude at most 7.5% of the working area during alignment validation, retain at least 20% of geometric-valid pixels in *each* 4×4 grid cell, then apply the same broad and edge mean agreement thresholds on retained pixels. Recheck alternative placements with the same predicate. This is a bounded competing-placement search, not exhaustive uniqueness. The measurement itself includes the observed regions, not just the retained pixels. Exclusion is evidence-driven; no arbitrary caller mask. Each result records excluded fraction and count, checked fraction, actual residual witness and normalized query bounds / reference quadrilateral. Raster working cap 1200, feature cap 1800, region extraction cap 32, not a total request memory/time bound. Originals decode under the existing Pillow size check; the pairwise path releases each original after its working views exist.

Observed median candidate time for 103 confirmation pairs: 494.836 ms on this shared host, Python 3.12, OpenCV 4.14.0, NumPy 2.5.5, Pillow 13.0.0. Timing varies by source and host; no general speed claim. Existing default extraction is unchanged and the previous 101 pairwise location payloads reproduced exactly. No new dependencies or trained models.

## Reproduce

From the checkout, install the existing dev requirements. The benchmark generator explicitly fetches only its public licensed originals unless an existing hash-verified cache is supplied; Inkscape is used for SVG rasterization, not by the runtime.

```bash
python benchmark/aligned_changes/prepare.py /tmp/blindsight-aligned-changes
PYTHONPATH=. python benchmark/aligned_changes/score.py /tmp/blindsight-aligned-changes dev /tmp/dev.json
PYTHONPATH=. python benchmark/aligned_changes/score.py /tmp/blindsight-aligned-changes confirm /tmp/confirm.json
PYTHONPATH=. python benchmark/aligned_changes/verify_compat.py /path/to/prior-image-relation-fixtures
```

Use `python benchmark/image_relation/prepare.py /path/to/prior-image-relation-fixtures` to reproduce the prior location inputs. Regeneration verifies the full frozen manifest and hashes; do not use `--freeze` when reproducing an existing study. The emitted payloads and scores are deterministic on the tested software stack, but timing and OpenCV version may vary. Neither frozen experiment proves general image understanding.

## Verification

The core experiment passed all 407 previous tests. The integrated package passed all 415 tests (including eight fresh tests). The first integration-test draft incorrectly required an exact edit rectangle within eight pixels and strict rejection of every modified query; actual noisy synthetic JPEG residual halo covered a larger box (about 0.66 IoU) and the strict locator can accept a small local change. The test now asserts bounded region overlap and exact legacy mapping when the strict API maps, without changing the detector or any frozen score. A separate 49-component raster verifies the 32-region work/output cap. Additional independent audit verifies all 23 raster and 148 pair hashes, 121 supported mappings across splits, 13 unmatched abstentions and 71 displayed actual pixel witnesses plus mapped quadrilaterals. Run `python benchmark/aligned_changes/audit.py /tmp/blindsight-aligned-changes`.

All 101 previous locator result payloads match their exact 0.11.0 archive. Rechecked 116 prior same-path complete extraction text/JSON hash pairs: 115/116 matched the 0.11 archive exactly. The one difference, `rocks.png` default, equals the already documented alternate baseline face-order hash; previous study reproduced both orders on old code. [Exact hashes](descriptor-parity.json) retain both results, not an assertion of fully stable face ordering. No extraction or face code changed.

Actual installed wheel API and `blindsight --compare-to` / `blindsight-mcp` JSON and text matched all 13 selected archive cases, including benign, localized changes, mild tint, failed mapping, ambiguous duplicate, unrelated and partial inputs. [Installed checker](check_wheel.py) can reproduce the checks with a separately installed wheel's scripts directory and interpreter. The build emits the pre-existing setuptools license-table deprecation warning.
