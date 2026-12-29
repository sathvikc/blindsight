# Should model-facing pixel evidence be more verbose?

Not on this evidence. A larger typed JSON presentation did not improve the smaller model in this trial. A deterministic caller can check the requested measurement directly, without asking the library to predict what a model will do.

This follows the [first text-only study](../text-only-exact-evidence/README.md), where one model sometimes confused distinct/omitted pixel counts and the third seed group, despite exact evidence. We froze 14 new measurement questions on seven known public raster artifacts used in earlier visual benchmarks, none used in the first model trial. No new runtime or version.

## First-pass results

| Model, Low | Format | Correct exact answers /11 | Correct negatives /3 | Wrong answer | Missing ID | Unnecessary abstention | Invalid response |
|---|---|---:|---:|---:|---:|---:|---:|
| Luna | Terse | 9 | 3 | 1 | 1 | 0 | 0 |
| Luna | Typed | 5 | 1 | 0 | 0 | 6 | 2 |
| Terra | Terse | 11 | 3 | 0 | 0 | 0 | 0 |
| Terra | Typed* | 11 | 3 | 0 | 0 | 0 | 0 |

*Terra typed was transmitted with one malformed bracket in H07's component box, preserved in [packet-typed-terra-transmitted.txt](packet-typed-terra-transmitted.txt). The trial is not a strictly comparable causal format test. No replacement or retry was made. Both Luna invalid responses had an affirmative semantic payload under an abstain status: neither is a legitimate abstention nor a supported answer. There were no valid-status unsupported confident answers.

Four independent native helper sessions, explicitly selected `gpt-6-luna` and `gpt-6.1-terra`, Low effort, fresh context, no image or answer key supplied. Instructed no tools/web and no observed tool calls. Each format had the same relevant facts, identical task wording, case order and maximum 8 KiB evidence per case. The typed packet was 6,658 reconstructed UTF-8 bytes versus 3,378 terse (97.1% larger; not token counts). The manually transmitted Terra typed packet was one byte shorter due to the transcription deviation. [Raw responses](responses.json) are transcribed JSON with insignificant whitespace normalized. The prompt files reproduce the manually supplied content, not provider request logs.

The cohort has four palette, two scanline, five seed-pair and three negative queries. All first-two seed pairs happen to match the same group; third seeds are different or nonmatching. It targets the observed trailing-seed reading problem, not a balanced general connectivity classifier. Different/nonmatching first pairs were covered by the earlier trial. The follow-up is a small set with reused earlier public artifacts; source-disjoint from the previous model cohort, not from all prior BlindSight experiments. Do not infer model/format performance from one trial.

## A better boundary

Use the exact result for known deterministic questions. The library already returns explicit measurements and input order. If an agent needs to render a decision to a caller, its output can be checked against those fields.

For example, H06's first two matching seeds both have group 1, while the third has group 2. Luna's terse response incorrectly reported different, presumably reading the third seed. This does not make the measured geometry wrong. The caller checks just the first two requested seeds, rejects the inconsistent response and can separately derive the factual answer directly from the trusted result.

[validate.py](validate.py) demonstrates a bounded caller recipe for this fixed request schema. It is not a general AI answer verifier or semantic classifier. It verifies model-provided exact fields against the actual product result for the known crop, strip or seed request, including ordered seed indices. It rejects wrong values, bool/int confusion, missing IDs, contradictory status/payload and semantic claims for unsupported questions. It flags avoidable abstentions without replacing them. Deriving the deterministic answer is separate from accepting the model's answer. This recipe assumes trusted product output and a known task type; it does not verify arbitrary untrusted result JSON.

- All 14 product query results match independent raw ImageMagick/OpenCV agreement, scalar histogram, interval scan and eight-connected BFS in [measure.py](measure.py). The deterministic caller recipe derives all 11 answerable facts and abstains on the three predeclared unsupported conclusions, matching the independent oracle.
- In follow-up model runs, every correctly given answer was retained; one confidently wrong relation and two contradictory semantic payloads were rejected, one missing ID and six avoidable abstentions were flagged. No known correct answer was rejected. This is not a claim that a rejected/withheld answer became correct.
- Validation on the first study's *exact evidence* and equivalent direct-recipe sessions retained all valid answers, rejected Luna's five incorrect values and flagged its one unnecessary abstention. It is not applied to the question-only or approximate-descriptor sessions using hidden exact facts.
- Negative recipe controls in the script include wrong count, bool masquerading as an integer, missing response, unavailable product measurement, semantic confident answer and contradictory abstention. All rejected or flagged as expected. Local scoring timing in scores.json includes evaluation, oracle comparison and grading; no model latency or universal runtime claim.

## Reproduce

The frozen [protocol.json](protocol.json), SHA-256 `52799a9ecdef79711f4870db82ee1eb94128ef8247799b7b7417d924c49e134b`, was written before the independent oracle and model calls. All result and model packets are separate. No new runtime edits.

The seven exact source rasters can be reconstructed using the earlier [native palette](../native-color-palette/README.md) and [seed connectivity](../color-seed-connectivity/README.md) public-source replay instructions. Copy the following artifacts into this benchmark's local `rasters/` directory (do not redistribute captures without respecting their source licenses):

- Native palette: bootstrap-solid.png, pico-outline.png, stacked.png, swatches.png, photo.png.
- Seed connectivity: maze.png, trace.png.

Their source URLs, authors, and licenses are in the two earlier manifests and READMEs; the raster SHA-256, size and new question geometry are pinned here. Use the exact earlier browser, Python, dependency and renderer versions. A different raster hash is a different cohort. No original image bytes or captures are included here.

Using BlindSight 0.41.0 (source `88fc1933fb807e70d9019221ee9bafaf1e1082d5`, evidence `0b902587e494c2254e770a833aff816b2262cf78`):
 
1. `python measure.py` validates original source raster hashes and independently checks each result, writing receipts.json. The original [receipts.json.gz](receipts.json.gz) preserves the first-pass oracle and actual API data.
2. `python validate.py` grades the recorded 4 sessions and runs deterministic caller controls. [scores.json](scores.json) contains actual recorded scores; [prior-validation.json](prior-validation.json) contains the previous exact/direct output comparison.
3. `python packets.py` reconstructs the previous manually sent packet text. Keep the malformed Terra row as observed. It is not a recommended schema. For a new controlled trial, generate and hash exact packets *before delivery* and verify the transmission, then record all responses without rerunning failures.

## Decision

No new API and no automatic verbose representation. Existing exact JSON is enough for this deterministic use case; use small, clear presentation and check critical factual claims programmatically. Models remain useful for requests that need interpretation, but a known measured field does not need a second inference step. This trial does not justify reducing or extending the general descriptor.
