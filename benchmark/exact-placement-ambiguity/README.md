# Exact native duplicate placement correction

Two visually identical copies can produce a nearly perfect geometric fit at one of them. That does not identify which placement is intended. The 0.24.0 strict locator and comparison accepted two known repeated-panel cases and one newly generated independent repeated-panel case. The added bounded native RGB witness rejects all three with two actual exact reference boxes.

[Protocol](PROTOCOL.md) · [frozen cases](manifest.json) · [baseline](baseline.json.gz) · [installed candidate](installed-candidate.json.gz) · [independent exact-match scorer](measure.py).

## What changed

After all existing SIFT, similarity, broad pixel and competing-placement checks pass, the shared location function checks for two distinct exact translations only if the decoded RGB working rasters still have their native dimensions. A complete matching RGB row is necessary for any exact pixel translation. Search it in eligible reference rows at pixel-aligned byte offsets, check a second row, then verify the entire query against the candidate region. Stop at two exact copies. The row and full-pixel search are bounded (8,192 row proposals, 128 full checks and 16 million full checked pixels); no correlation matrix, decoded image reload, changed feature count, threshold or global thread setting.

Refuse with reason `exact_duplicate_placement` and `exact_duplicate_boxes` (two distinct native reference half-open pixel boxes). The comparison returns an unsupported location, not an appearance comparison. No result is emitted for a hypothetical match or approximate row similarity. If the capped search cannot establish two, the earlier bounded result is retained. Resized images are outside this exact check (resampling can erase differences); orientation, frame and raw decoded RGB semantics remain those of existing pairwise operations. This does not establish exhaustive uniqueness, identity or origin, or detect arbitrary rotated/scaled/edited duplicates.

## Frozen fresh controls and prior regression

Seven new exact public-source images from four agencies: USGS Yellowstone and Appalachian waterfalls, NPS grizzly and Chasm Lake, NASA temperature and sea-ice visualizations, and CDC PHIL virtual campus. Individual source URL/file hashes were checked against the prior benchmark files and none matched. The agency images provide genuine public visual motifs; each repeated placement was deliberately composited locally, not independently captured real-world duplication. The NASA visualizations are reusable under [SVS media terms](https://svs.gsfc.nasa.gov/help/); source pages credit the contributing image/data teams. CDC imagery is credited under [PHIL terms](https://wwwn.cdc.gov/phil/FAQ.aspx). No downloaded pixels are committed. Twelve independent motifs (seven public, three new synthetic UI, two random textures) each give exact duplicate, unique, near-but-not-equal distractor, rotated and JPEG cases. One periodic overlapping pattern, one cap diagnostic, one resized duplicate, and two prior UI regressions complete 65 pairs.

The independent oracle uses a different necessary-pixel mask and verifies every proposed exact full RGB patch, not the candidate row scan. All 65 fixture hash and expected exact boxes were confirmed. Fifteen native exact-duplicate cases (13 fresh, two prior) were correctly witnessed by the bounded private probe; the cap diagnostic exhausted 128 full checks, returned no false exact matches, and was already abstained by the old locator. The resized case is intentionally outside the native check. The other 48 probe cases found fewer than two exact copies, including unique nonidentical distractors and rotated/reencoded inputs. The probe cap did not occur on a true duplicate or mapped positive in this set.

| Native exact duplicates | Strict baseline accepted | Candidate accepted |
|---|---:|---:|
| Fresh public motifs (7) | 0 | 0 |
| Fresh generated panels/textures/periodic (6) | 1 | 0 |
| Original regressions (2) | 2 | 0 |
| All 15 | 3 | 0 |

Both public operations have these same abstention counts. All other 62 matched-or-abstained payloads remained exactly identical; 13 unique exact/near-distractor cases and 12 transformed cases mapped on the baseline and retain their exact mappings. The remaining cases already abstained. The new false acceptance was synthetic panel 1043; prior UI441/875 are regression examples rather than fresh holdout successes. Reproduction includes actual native RGB source hashes and all measured output fields. The independently verified native witness boxes for each correction are in the archived installed result. This small controlled sample is not a general false-positive rate.

## Resource checks

Five fresh alternating baseline/candidate processes for each operation and case (140 process runs; same nine OpenCV threads). All fourteen median resource gates passed. Peak RSS is whole-process measured high-water, not a hard input/resource bound. Values below are KiB and seconds.

| Case | Operation | Old peak | New peak | Old time | New time |
|---|---|---:|---:|---:|---:|
| stress-square | locate | 433,832 | 438,808 | 0.390 | 0.388 |
| stress-square | compare | 437,264 | 427,428 | 0.904 | 0.897 |
| stress-wide | locate | 243,396 | 246,832 | 0.239 | 0.244 |
| stress-wide | compare | 249,832 | 247,128 | 0.517 | 0.499 |
| stress-native-crop | locate | 419,332 | 410,012 | 0.235 | 0.230 |
| stress-native-crop | compare | 413,212 | 405,352 | 0.373 | 0.410 |
| yellowstone-unique | locate | 245,060 | 245,588 | 0.132 | 0.141 |
| yellowstone-unique | compare | 245,940 | 246,032 | 0.150 | 0.159 |
| synthetic-panel-1043-duplicate | locate | 247,376 | 246,988 | 0.117 | 0.126 |
| synthetic-panel-1043-duplicate | compare | 246,768 | 247,104 | 0.150 | 0.124 |
| anchor-cap | locate | 394,892 | 394,768 | 0.129 | 0.129 |
| anchor-cap | compare | 394,856 | 394,820 | 0.131 | 0.126 |
| periodic-overlap | locate | 128,180 | 128,180 | 0.045 | 0.055 |
| periodic-overlap | compare | 128,180 | 128,180 | 0.051 | 0.036 |

A/A variation is retained in [all raw profile results](profile.json.gz), not hidden by averages. The same-size square stress skips the exact search because there is at most one placement. The 1200-side native crop exercises the new check after successful geometry, and the fresh public unique motif tests unchanged acceptance. The cap diagnostic and periodic pattern already abstain on earlier geometry, while the private probe independently shows bounded cap behavior. Direct tests exercise both proposal/full-pixel caps and 240 small randomized exact-oracle cases. No universal memory reduction or speed claim.

## Compatibility and limits

The [historical replay](historical.py) regenerated the exact frozen 101 image-location, 148 aligned-change, 96 photometric, 78 prior compact and 79 compact600 cases from pinned source hashes. All 677 selected legacy operation/pair payloads were compared through the actual installed old and new wheels. 673 were identical; only the two known UI duplicate cases changed for both locate and compare, each proved by two native exact RGB boxes. [Raw changes and per-operation hashes](historical.json.gz).

The [supplemental checks](supplemental.py) add all 23 older same-scale occurrence-study legacy location diagnostics, seven prior memory fixture pairs through both operations, four example pairwise calls and four full default single-image descriptors (45 checks, all identical). The older transformed-occurrence study's 17 additional legacy locator diagnostic inputs could not be regenerated: Wikimedia returned HTTP 429 on 10/12 originals and its public photo background, and a delayed check returned Retry-After 600 seconds. They are not counted as tested. Viewport-study legacy location comparator calls were same-shape pairs only (or rejected before location), so the exact check has at most one possible placement; viewport's released implementation itself is unchanged. No broad historical coverage claim beyond the executed pairs.

The current runtime passed 1,347 tests (13 pre-existing warnings). All 65 independent fresh result payloads matched the installed wheel; eight cases across both locate and compare passed actual installed Python, CLI, MCP text and JSON (16 operation/pairs). [Installed checker and wheel-byte receipt](entrypoints.json): all 42 normalized member paths retained, only the three intended runtime code files and version/README package metadata/RECORD changed. No new dependencies. The precise source coordinates and old/new payloads are archived; no photometric or compact profile was introduced.
