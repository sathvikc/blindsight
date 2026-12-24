# Small outlined mark evidence (0.14.0)

Measure the location of small repeated outlined squares or circles and local interior ink. This is not a semantic checkbox or radio state reader; no text, user intention, consent, form validity or selection is inferred.

**Historical measurements of 0.14.0.** An independent peer then found glyph and grid false positives; the [0.14.1 follow-up](geometry_followup/README.md) reports stricter geometry, fresh tests and the loss of three previous UI results. Reproduce this historical archive with its exact 0.14.0 implementation.

## Frozen results

| Confirmation source | Candidate correct supported states | Generic small contour baseline correct | Candidate wrong states | Candidate extra boxes |
|---|---:|---:|---:|---:|
| Synthetic separate seeds | 149/156 | 83/156 | 0 | 0 |
| Official NPS blank checklist crop | 54/54 | 54/54 | 0 | 0 |
| Same NPS crop, controlled added ink | 54/54 | 54/54 | 0 | 0 |
| Official NRCS blank checklist crop | 16/16 | 10/16 | 0 | 0 |
| Two public UI examples | 6/8 | 3/8 | 0 | 0 |
| Total | 279/288 | 204/288 | 0 | 0 |

Both disabled grey radio-like examples were located and reported ambiguous (not in the supported-state denominators). Two large crossing marks from the genuine checkbox screenshot were not detected; it found 3/5 on that screenshot. All 29 confirmation negative scenes (22 generated + 7 existing repo examples) emitted zero candidate boxes, vs 17 baseline scenes with at least one false proposal. The baseline emitted 520 total extras including negatives, versus zero for the candidate on this frozen set. The 54 blank boxes and their 54 controlled variants are the same NPS page with two correlated columns, not independent documents. The 16 circles are one blank form section, not a set of user records. The public screenshots are examples of controls, not broad UI diversity.

The small/dark challenge set found 3/15 geometries, 2/10 supported states and one ambiguous example; no additional outputs, but most cases were missed. Those four source examples are not a representative sample. The initial development candidate falsely extracted glyphs and ring pixels as marks; the final frozen development set scored 76/77 supported states, all 77 located, no wrong states or extra boxes, zero negatives. See the four development attempts in [development.json](development.json). The specified gate passed on the first confirmation; no tuning on it.

## Method

Small candidate contours and paired horizontal strips propose local bounds. A bounded expansion from a nested contour can propose a square despite a crossing stroke. Direct local contrast samples validate each square side or circular sector; proximity to normal text glyphs, quiet gaps and repeated vertically aligned size agreement with right-hand stroke evidence reduce false proposals. A bounded connected crossing stroke may explain nonquiet space to the right for some marked squares. All four sides or angular sectors require sampled support; small gaps can still pass, and the bounds are estimates. Dark interior measurements exclude boundary bands, comparing against local interior background. The method can return visually indistinguishable labeled circles, bullets or decorative icons; no semantic classification is made.

The predeclared [protocol](PROTOCOL.md), [manifest](manifest.json), [source credits and hashes](sources.json), [generator](prepare.py), and [scorer](score.py) were frozen before the candidate. NPS and NRCS are official US public blank forms; the latter is cropped to the checklist section, without identification fields or any filled state. NPS controlled strokes are image-space synthetic additions for testing only, not a completed form. No source rasters are committed. Six Wikimedia sources are separately credited and licensed, and only used for evaluation. Labels use printed glyph positions or PDF vector bounds plus approximate pixel coordinates, or manual screenshot boxes. Synthetic labels use generator coordinates. The generic small-contour baseline is a deliberately simple geometric measurement, not a specialized competitor or trained recognizer.

## Reproduce

Use Python 3 with the project's existing dependencies, Poppler pdftoppm 26.05.0 and PyMuPDF 1.26.6 for the independent PDF truth generator only (not runtime dependencies). Obtain each exact source file in a local scratch directory via its credited URL and verify SHA256. Do not commit the source images. The original test environment uses OpenCV 4.14.0, NumPy 2.3.5 and Pillow 13.0.

```sh
python benchmark/control_marks/prepare.py --sources /tmp/control-sources --out /tmp/control-cases --manifest /tmp/control-manifest.json
cmp /tmp/control-manifest.json benchmark/control_marks/manifest.json
python -m benchmark.control_marks.score --manifest benchmark/control_marks/manifest.json --cases /tmp/control-cases --split confirm --out /tmp/control-confirm.json
python -m benchmark.control_marks.score --manifest benchmark/control_marks/manifest.json --cases /tmp/control-cases --split challenge --out /tmp/control-challenge.json
```

Compare payloads and score fields with [confirmation archive](confirm.json), [development archive](dev.json) and [challenge archive](challenge.json), excluding wall-clock timing. None of these source results authorize any user's form action. Performance is machine- and image-dependent; no universal accuracy, precision or speed claim. See [API and limits](../../docs/reference/control-marks.md).

Source-record correction: the frozen metadata initially transcribed one challenge SHA256 (`wiki4.png`) with four hex characters missing; corrected to the original download's exact 64-character digest. The generated fixture hash, source raster, manual label and scores for that challenge are unchanged.

Direct independent-formula pixel audit of the confirmation archive recomputed 281 emitted boxes, 12,000 outline sample positions and 42,936 interior pixels, matching all counts and state labels. Run with `python -m benchmark.control_marks.audit --manifest benchmark/control_marks/manifest.json --archive benchmark/control_marks/confirm.json --cases /tmp/control-cases`. Check all eight downloads with `python benchmark/control_marks/verify_sources.py /tmp/control-sources`.

Integrated verification: full suite 431 tests passed; paired same-path text and JSON across 12 existing images and five prior module selections (60 descriptor pairs), plus one existing strict location and one local-change result were all exactly identical. See [prior outputs](prior-outputs.json). The actual separately installed wheel matched all 13 selected sources' frozen outputs through both formats of Python, CLI and real MCP stdio; no new runtime dependency. The generated [demo script](../../examples/control-marks/demo.py) prints observed states without indicating selection.
