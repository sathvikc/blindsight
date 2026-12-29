# Can a small text model use exact image measurements?

Yes, for the narrow tasks tested here. In a single blinded pass, both Luna Low and Terra Low answered all 17 answerable questions from BlindSight's exact pixel measurements and correctly abstained on three unsupported conclusions. No evaluator saw the image or ran a tool.

The direct pixel recipe produced the **same evidence**. It is a useful comparison, not something BlindSight beat. Luna made six mistakes in a second independent session receiving identical text; Terra did not. Validate model answers before using them for an automated decision.

## Results

| Model (Low) | Evidence | Correct measured answers /17 | Correct abstentions /3 | Wrong answers | Missed answers |
|---|---|---:|---:|---:|---:|
| Luna | Questions only | 0 | 3 | 0 | 17 |
| Luna | Approximate descriptor | 0 | 3 | 0 | 17 |
| Luna | BlindSight exact measurements | 17 | 3 | 0 | 0 |
| Luna | Independent direct pixels | 11 | 3 | 5 | 1 |
| Terra | Questions only | 0 | 3 | 0 | 17 |
| Terra | Approximate descriptor | 0 | 3 | 0 | 17 |
| Terra | BlindSight exact measurements | 17 | 3 | 0 | 0 |
| Terra | Independent direct pixels | 17 | 3 | 0 | 0 |

Eight fresh native helper sessions with explicitly selected model IDs `gpt-6-luna` and `gpt-6.1-terra`, reasoning effort Low, no inherited context, answer key or image supplied; each was instructed to use no tools or web, and no tool calls were observed. Each condition ran once per model. All eight responses parsed and contained exactly 20 IDs. No retries or discarded responses. The exact and direct packets used identical text. They are effectively two independent draws with the same evidence, not evidence of performance differences.

Approximate descriptors are doing a different job; this is deliberately a test of **exact sample counts, runs and eight-connected group membership**. Correctly abstaining from insufficient measurements is desirable. It is not a recognition or perception benchmark, proof of semantic understanding, or a representative estimate of all developer tasks. Six source families and 20 deliberately selected queries are a small correlated cohort.

## An example

In the remotely published horizontal bar-chart fixture, a selected crop contains only exact blue `#0072b2`. Querying row 150 in the half-open interval [100,1750) returns one exact run, [101,492), containing 391 matching pixels. The approximate descriptor reports blue coverage and coarse regions, not that exact scanline count. A downstream checking agent can use the measurement rather than infer a number from a compressed grid.

Another query on a vector graph returns two matching seeds in the same exact black eight-connected pixel component. That does not prove a logical route or that the seeds belong to a particular real-world object. Both models abstained on that conclusion.

A real photo has 348,760 distinct decoded sample colors; its leading exact color occurs merely 177 times. The top-four list omits 809,334 pixels. One Luna result mistakenly reported the distinct count as the leading count. The other incorrect results confused omitted-pixel count with leading-color count or misread seed groups. This is a concrete reason to consider clearer task-specific presentation and deterministic response checking, not to add a new image feature based on this small trial.

## What was measured

- Frozen questions and independent public source coordinates in [protocol.json](protocol.json), SHA-256 `d4e53ce81473d26ea4ac4b4e54a5686bb9428b5b51794dba68500075650db476`, before oracle or model calls. No source labels or answer keys supplied to models.
- Six distinct source images not used in prior checked-in BlindSight benchmarks: chart, swatch, vector graph, two-circuit labyrinth, gradient chart, fruit-market photograph. See [sources.json](sources.json) for authors, changes, licenses and exact fetch hashes. The excluded maze fixture was removed before question freeze. Four SVGs rasterized in Chrome; existing PNG and JPEG decoded as RGB PNG, no resize. All final raster hashes are frozen.
- Independent exact raster oracle: OpenCV and ImageMagick raw RGB byte agreement; Python Counter rank/ties, scalar half-open interval scan and independent eight-neighbor BFS count and box. All 20 product results agree with that oracle; 16 questions require a second native query (run or connectivity). The code uses the installed 0.41.0 wheel (source review commit `88fc1933fb807e70d9019221ee9bafaf1e1082d5`, evidence commit `0b902587e494c2254e770a833aff816b2262cf78`). Wheel sha256 `f9ce7138961b1fd5e3831621714e16edeba9666658d1dd28166990951bca4fc0`.
- The old descriptor projection includes approximate crop dominant/accent colors, first six whole-image region records and the actual whole-image indexed palette/grid. The fixed relevant projection avoids unrelated text or location names but is not a test of all descriptor features. Actual source-wise shared grids were listed once in the manually delivered compact prompt.
- Per-question projected JSON evidence (without questions): descriptor 19,535 bytes total; both exact native and direct 6,361 bytes total (67.4% less in this projection). Same 8 KiB per-question cap; all fit. These are bytes, not model tokens. Actual compact packet reconstruction: question-only 2,199 bytes; exact/direct 4,310 bytes; descriptor 7,686 bytes (different formatting, repeated source grid deduplicated). The prompt files below reconstruct the manually supplied packets from preserved projected data; whitespace and transcription details are not a provider request log.
- A standalone case uses one or two native operations: 36 total for 20 cases. A caller with raw pixels can decode once per case and independently calculate the same facts in one script (20 conceptual invocations), or cache by image; approximate descriptor requires crop and full-image projection on most cases (38 conceptual uncached invocations, only 24 extraction calls here after six whole-source results were shared). We do not claim a general speed, token, or operation-count win versus a direct script.

## Reproduce

These are removable research files, not a release or new API. No image assets are bundled; the licenses in the manifest apply to the public fixtures and their raster derivatives. Any redistribution of the Tomruen labyrinth adaptation must retain CC BY-SA 4.0 and attribution; the gradient adaptation must retain Camilo Sanchez's attribution and CC BY 3.0 license notice.

1. Install the exact 0.41.0 wheel/source, Python 3.12.16, Pillow 13.0.0, NumPy 2.5.5, OpenCV 4.14.0 and ImageMagick 7.1.1-43 Q16. Use Playwright 1.62.1 and Chrome for Testing headless shell 156.0.8078.4. Rendering can vary with fonts/platform, so a mismatch in the frozen raster hashes is a new cohort, not a reproduction.
2. In this directory run `python replay-sources.py` and `CHROME_BIN=/path/to/chrome-headless-shell node capture.js` (install Playwright in a separate environment). External network is blocked during SVG render. Then run `python evaluate.py`. It verifies the source raster SHA-256 and independent oracle agreement before writing receipts. The original compact full receipts are archived as [oracle-receipts.json.gz](oracle-receipts.json.gz).
3. Run `python score.py` to independently score the recorded first-pass [responses.json](responses.json) against the archived or freshly regenerated oracle. Response JSON is transcribed with insignificant whitespace normalized. [scores.json](scores.json) contains the result.
4. Optional fresh model trial: use [prompt-question.txt](prompt-question.txt), [prompt-descriptor.txt](prompt-descriptor.txt), [prompt-exact.txt](prompt-exact.txt) and [prompt-direct.txt](prompt-direct.txt) with freshly isolated instances of each model and Low effort. Do not supply this README, source files, code, images, results or answer key. Report all repetitions, even failures, without selecting the best output. These packets are reconstructed from the manually delivered content and preserved output; do not claim byte-identical provider requests.

## Decision

Keep the existing exact APIs. They are useful for precise, inspectable developer measurements. The direct recipe is equally capable when the caller writes the code. The next question is not whether to add a new color feature, but whether a narrower, clearly labeled evidence presentation plus deterministic validation can reduce observed model reading errors. Test that against a new predeclared holdout before adding an API.
