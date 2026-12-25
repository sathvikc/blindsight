# Lower-memory SIFT alignment (no release)

An explicit 800-pixel analysis cap reduced the measured stress peak by 41% and mapped every held-out positive correctly. However, the smaller 600-side baseline was almost as accurate and more memory-efficient. The 800 candidate did not clear its frozen superiority gate against 600. **No option was released; BlindSight remains 0.24.0.** The default 1200-side strict locator is unchanged.

[Protocol](PROTOCOL.md) · [frozen inputs](manifest.json) · [development selection](SELECTION.md) · [dev results](dev.json.gz) · [holdout results](holdout.json.gz) · [resource profiles](profile.json.gz).

## Method

Twelve exact source rasters from USGS (four photographs), NPS (four photographs) and NASA (four scientific graphics, including one low-resolution map), with individual source URLs and hashes in the manifest. None matched a source URL/hash in prior benchmark files. NASA SVS publishes its visualization imagery under its [public-domain usage terms](https://svs.gsfc.nasa.gov/help/); the hurricane visualization shares event lineage with prior Hurricane Ian material but not the raster/source file. There are no downloaded source pixels committed. The moon webpage's actual image URL differs in dataset ID from the landing page; the downloaded URL/hash is the frozen asset. The first original in each agency family was reserved for development, with the remaining nine for holdout; positive images are controlled transformations of actual public originals, not independent camera captures. Genuine unrelated images and controlled repeated/partial/flat cases are negative controls. The four USGS water scenes are correlated in subject, the NPS architecture/nature scenes are not a population sample, and this is not generalized identity or provenance evidence.

The candidate changes only the working raster cap in the existing context loader, preserving SIFT feature count, reciprocal matching, robust similarity fit, strict RGB evidence and bounded alternative placement checks. All geometric thresholds retain their original working-pixel units, so their original-pixel tolerance changes with resolution. Original normalized corner coordinates use actual working dimensions. No process-global thread changes.

Dev candidates 800 and 900 both mapped 14/15, all six dev negatives abstained; strict 1200 and baseline 600 also mapped 14/15. Both candidate caps passed preliminary memory gate, so the predefined lower-memory tiebreak selected 800. Selection was committed before untouched holdout scoring. The 600 cap was a baseline, not an alternate candidate chosen in hindsight.

## Holdout results

| Family | 1200 default | 800 candidate | 600 strong baseline |
|---|---:|---:|---:|
| USGS | 15/15 | 15/15 | 15/15 |
| NPS | 15/15 | 15/15 | 14/15 |
| NASA | 15/15 | 15/15 | 15/15 |
| Total | 45/45 | 45/45 | 44/45 |

All 12 negative pairs abstained at every cap. No wrong accepted placement. Across accepted cases, median/max original-reference corner error: default 0.225/0.657 px; candidate 0.270/0.836 px; baseline 0.383/1.278 px. All were under the frozen per-image <=max(4,0.005×reference long side) threshold. The single 600 miss was the NPS rebar scene's small rotated crop (insufficient distinct matches). No need to loosen checks. The 800 candidate retained all strict baseline positives and therefore passed all recall/family/leave-out gates, but recovered just one additional positive over 600 and only in one family. The predeclared superiority threshold was at least three additional correct and improvement in at least two families. It failed. These correlated cases do not establish perfect recall on other images or exhaustive uniqueness.

## Resource comparison

Three separate fresh runs per cap and case, rotating cap execution order, same nine OpenCV threads. Median peak KiB and elapsed seconds (actual runtime code invoked with experimental cap; no new public mode):

| Pair | 1200 KiB / s | 800 KiB / s | 600 KiB / s |
|---|---:|---:|---:|
| 1200² textured | 468,364 / .441 | 275,156 / .269 | 196,084 / .183 |
| 1200×600 textured | 291,188 / .252 | 184,276 / .147 | 146,704 / .122 |
| Pictured Rocks rotated crop | 368,604 / .261 | 231,012 / .205 | 178,856 / .183 |
| NPS rebar rotated crop | 287,968 / .154 | 224,652 / .152 | 173,568 / .140 |
| NASA Moon rotated crop | 247,828 / .117 | 193,180 / .115 | 157,572 / .101 |

The 800 stress peak was 268.7 MiB, 41.3% below default; 600 was 191.5 MiB, 58.1% lower. These are process measurements on one host; decoded sizes, allocator, image texture and OpenCV version affect costs. The old default intentionally retains 1200 and no hidden fallback. An independently scoped, explicitly named low-memory profile could reasonably study 600 as the *preselected* candidate on new source-disjoint real and genuinely ambiguous adverse cases, with an honest separate accuracy contract and memory/latency gate. Do not switch to 600 after inspecting this holdout, rerun this holdout to rescue, or revive prior rejected photometric feature.

Reproduce pinned sources and cases with `prepare.py /scratch/fixtures`, then `measure.py /scratch/fixtures --split dev --caps 1200 600 800 900` and `--split holdout --caps 1200 600 800`; `profile.py /scratch/fixtures` repeats isolated resource measurements. These scripts are research-only, not a new supported API.

## Compatibility

All 78 fixture records regenerated exactly. The unchanged runtime passed 1,340 tests (13 existing warnings). Baseline/archived wheels have all 42 member paths and bytes identical ([receipt](wheel-parity.json)). Six actual held-out pairs, both legacy operations, were checked via installed Python/CLI/MCP in text and JSON, all outputs exact across wheels ([checker](check_wheel.py), [receipt](entrypoints.json)). No runtime feature or version increment.
