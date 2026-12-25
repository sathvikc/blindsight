# Independent 600-side alignment study (rejected)

The preselected 600-pixel analysis cap reduced measured stress memory by 58%, while recovering 46/51 correct strict baseline placements. It failed the frozen per-family and negative-control gates. **No compact mode was released.** BlindSight remains 0.24.0. The new repeated-panel controls also exposed a separate accuracy gap in the pre-existing strict locator.

[Protocol](PROTOCOL.md) · [frozen sources and cases](manifest.json) · [all grades and raw results](holdout.json.gz) · [resource receipts](profile.json.gz) · [exact duplicate witnesses](ambiguity.json).

## Fresh independent evidence

Twelve new exact source rasters from four agency families: USGS photographs (equipment, weather station, panoramic Alaska landscape), NPS photographs (bear, historic cabin, historic forest), NASA scientific graphics (satellites, Lucy trajectory, PACE), CDC PHIL (poster, environmental-services diagram, historic data tape room). All exact source URLs and SHA-256 hashes were checked against earlier benchmark files; none matched. The public sources are indexed individually with credits in the manifest. NASA scientific visualizations are publicly reusable under [SVS help](https://svs.gsfc.nasa.gov/help/), and the CDC [PHIL terms](https://wwwn.cdc.gov/phil/FAQ.aspx) require CDC credit. No public source pixels are committed.

Fixed 60 controlled transformations (five per source, known source-to-query mapping) and 19 negative controls (eight genuine unrelated pairs, nine controlled repeated/partial/flat pairs, two controlled exact repeated text panels). Positives are actual published rasters transformed locally, not independent photographs of the same physical scene. Cases sharing one original are correlated, not a population sample. The previous 800 study motivated this fixed 600 hypothesis, but no earlier holdout case counts as confirmation; this time 600 was preselected before scoring these new cases and 800 is descriptive only. The only experimental change is working raster cap. SIFT, matching, fit, pixel witness, alternative placement, thresholds and default API remain unchanged.

| Source family | Strict 1200 | 800 (descriptive) | Candidate 600 |
|---|---:|---:|---:|
| USGS | 15/15 | 15/15 | 14/15 |
| NPS | 15/15 | 15/15 | 15/15 |
| NASA | 9/15 | 6/15 | 5/15 |
| CDC | 12/15 | 12/15 | 12/15 |
| Total | 51/60 | 48/60 | 46/60 |
| Negative abstentions | 17/19 | 19/19 | 18/19 |

The 600 recovered 46/51 exact strict-correct IDs (90.2%, all a subset of strict, no newly recovered positives): it lost one USGS small panorama crop and four NASA satellite visualization transforms. NASA alone retained 5/9 (55.6%, below 80% gate). Sparse Lucy graphic failed all five variants at every cap; the CDC poster lost three, at every cap. The satellite image lost all five at 600 (matches too concentrated); strict recovered four. Among correctly mapped positives, median/max corner error in original reference pixels was 0.208/0.731 for strict, 0.249/0.890 for 800 and 0.367/1.262 for 600. No wrong-transform accepted positive at any cap, but ambiguous duplicates are separate false acceptance failures.

## Exact duplicated pixels, not a wrong geometric fit

The controlled repeated patterns provide two byte-identical visual placements of each query. The [witness verification](ambiguity.py) decodes the exact frozen inputs, independently asserts pixel equality for both native reference rectangles, hashes their full RGB bytes, and compares the reported quadrilateral to both known placements.

| Case | Accepted despite two exact placements | Half-open original reference boxes | Reported placement error from first exact copy |
|---|---|---|---:|
| duplicate-12982 | 600 only | [55,38,335,258], [585,435,865,655] | 0.277 px |
| ui-duplicate-441 | existing strict 1200 only | [32,40,392,280], [675,430,1035,670] | 0.00072 px |
| ui-duplicate-875 | existing strict 1200 only | [32,40,392,280], [675,430,1035,670] | 0.00077 px |

The exact query RGB SHA-256 values begin 8296bcc74263, 50141aac3bd4, 4228b65de8ff respectively and equal both reference crop hashes per case; full file/raster hashes and maps are preserved in [the receipt](ambiguity.json). All three accepted maps select the first exact copy. The existing strict locator's alternative-placement search is bounded rather than exhaustive, and these cases objectively show a remaining ambiguity gap: identical pixels do not establish which of two locations is intended. The 800 comparator abstained on all 19 negatives, but is not a substitute candidate selected after scoring. The strict issues precede this research and are not new regressions in a released feature. These cases are now exposed discovery/regression examples, not a new holdout; future correction needs different independent duplicate geometries and real source motifs.

## Memory gate

Three fresh processes per cap/pair, rotating order, same nine OpenCV threads. Medians (peak KiB / wall seconds):

| Pair | Strict 1200 | 800 | 600 |
|---|---:|---:|---:|
| 1200² stress | 473,172 / .360 | 266,096 / .270 | 199,384 / .179 |
| 1200×600 stress | 285,364 / .236 | 191,400 / .161 | 147,024 / .119 |
| USGS equipment rotation | 371,072 / .243 | 225,288 / .201 | 176,804 / .171 |
| NPS bear rotation | 268,948 / .160 | 212,180 / .157 | 167,404 / .157 |
| NASA PACE rotation | 250,056 / .143 | 194,004 / .120 | 157,964 / .116 |
| CDC environment diagram rotation | 224,092 / .129 | 224,512 / .127 | 193,632 / .124 |

Candidate stress RSS 199,384, 191,240, 204,748 KiB, all below 250 MiB and median 57.9% below strict; resource gate passed. This is machine-specific, not a whole-input bound or a guaranteed memory budget. Small original images can have little reduction. No global thread changes or feature-count reduction. The fixed quality gate failed at NASA and duplicate false acceptance, so there is no release regardless of memory improvement. Further investigation should first address the strict ambiguity defect separately on new held-out data. No photometric feature was revived.

Reproduce pinned data with `prepare.py /scratch/fixtures`, evaluate `measure.py /scratch/fixtures --split holdout --caps 1200 800 600`, separately run `profile.py /scratch/fixtures` and `ambiguity.py /scratch/fixtures`. No new supported API or dependency.

The installed default `compare_images` operation also returned `compared`, mapped to the first copy, with zero local regions on both UI duplicate cases. It shares the same bounded placement evidence; zero local regions does not establish uniqueness or equality. Full comparison payloads are in the duplicate receipt.

## Compatibility

All 79 frozen case records regenerated exactly. The unchanged runtime passed all 1,340 tests (13 existing warnings); all 42 wheel members and paths match byte-for-byte. Seven actual representative pairs, including both strict UI duplicate cases and the compact duplicate failure, checked actual installed Python/CLI/MCP text and JSON for both legacy operations (14 operation/pairs), with identical output between wheels ([checker](check_wheel.py), [wheel receipt](wheel-parity.json), [entrypoint receipt](entrypoints.json)). No runtime files, dependency or version changed.
