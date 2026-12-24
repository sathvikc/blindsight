# Photographed page outline — 0.13.0

Estimate one marked, brighter quadrilateral against a contrasting background. The new opt-in `page_outline` module emits four normalized image points and pixel witnesses, or abstains. It is not a paper classifier, handwriting reader, scanner replacement or an automatic OCR change.

## Frozen evidence

- [Protocol](PROTOCOL.md), [source/license manifest](sources.json), [106 fixture hashes and truth](manifest.json), [generator](prepare.py), [scorer](score.py).
- Local freeze commits `fb78ffad7b7719afb7dc96f6c3310ee3a28dc9a7` (tree `3c0d072838622ccd3ae9b6608370bc651c06f046`) and `af875d6695175ac2d6e4935d336e1b473f76a9b8` (tree `1fc36964f9381815e6e13e7aab32075ab6421fbd`) preceded the candidate. Development initially missed a sparse page (four compact marks) and a table (dark mark fraction .263); the minimum compact component count changed five to four and the maximum dark-mark fraction .24 to .30. [Initial development](dev-initial.json) and [revised development](dev.json) are preserved; there was no new accepted negative. Freeze detector `d1e52eb364d3038176b8a4e41ed1587673af0788`, tree `b5faa021c19ff2aeeb2a5d748688b5a9fac17a71`, before confirmation. Chronology is local, then exact trees are replayed in the authorized remote branch.
- The real positive families are **one** CC BY 4.0 SmartDoc technical datasheet video (11 selected frames, original independent corner XML) and **one** handwritten sheet photographed from two angles (CC BY-SA 4.0, Alan McCleary, manual corners at 255×340 preview). Frames and views are correlated; 13 inputs are not 13 independent pages. The original [SmartDoc 2015 dataset](https://zenodo.org/records/1230218) is attributed to Jean-Christophe Burie, Joseph Chazalon, Mickaël Coustaty, Sébastien Eskenazi, Muhammad Muzzamil Luqman, Maroua Mehri, Nibal Nayef, Jean-Marc OGIER, Sophea Prum and Marçal Rusinol, “ICDAR2015 Competition on Smartphone Document Capture and OCR (SmartDoc)”, ICDAR 2015, doi:10.1109/ICDAR.2015.7333943. Only the technical datasheet sample and its XML were opened; no letter/tax examples or private data. No source images are redistributed. Ordinary images are resized to at most 1400 pixels in the frozen fixtures; video frames are 1920×1080.
- The comparison baseline is a generic largest convex Canny contour (Gaussian blur, close, approximate four points, area gate), **not** an old Blindsight page detector. Old Blindsight has no page localization API; its skew retry rotates OCR input, not projective page corners.

## Results

The predeclared gate passed. A correct quad meets IoU ≥ .90 and maximum cyclic corner error ≤ 2.5% of image diagonal. Each eligible positive either emits a correct polygon or abstains; an incorrect polygon counts as a wrong map. Negatives must abstain.

| Confirmation | Baseline correct/false accepts | Candidate correct/false accepts |
|---|---:|---:|
| 24 synthetic supported positives | 24/24 | 24/24 |
| 11 SmartDoc datasheet frames | 9/11 | 11/11 |
| Two actual oblique handwritten-sheet views | 2/2 | 2/2 |
| 25 negative and unsupported inputs (12 synthetic, 13 actual) | 15 false accepts | 0 false accepts |
| 8 challenges (separate from gate) | 4 correct, 1 wrong | 4 correct, 4 abstained |

All 37 supported positives were correct with no wrong candidate maps. The 25 negatives include a blank sheet, cropped math notebook, multiple notes, real photographs and full-frame plots; synthetic controls include blank, frame, texture, partial, two distinct pages and an obstructed corner. All four shadow challenges found; all four weak-contrast challenges abstained. This is not a general false-positive rate or document recognition benchmark.

| Positive source family | Median/min IoU | Median/worst maximum corner error (px) |
|---|---:|---:|
| Synthetic | .9970/.9699 | 1.13/5.48 |
| SmartDoc (11 correlated frames) | .9853/.9800 | 5.79/8.37 |
| Wikimedia (two correlated views, approximate labels) | .9841/.9809 | 7.56/8.19 |

The actual rotated sheet emits corners `[[.4606142,.1321321],[.965287,.2272272],[.7222964,.7247247],[.0534045,.4944945]]` on the fixture (manual-boundary IoU .980893). All 48 samples per edge support an inward bright step of at least 12 luma units in that image. [Full payloads](confirm.json), [pixel witness audit](audit.py): 62 emitted quads across both splits, all 248 edge records and 11,904 sampled step positions rechecked directly, and 44 abstentions. Timing medians ~4.1 ms baseline and ~22.1 ms candidate per confirmation input, excluding context loading, one shared-machine run; not a speedup claim or total memory bound.

## Follow-up adversarial observation (outside the frozen protocol)

An independent reviewer tried missing segments and clipped corners on a generated marked surface with a 400-pixel edge. Edge gaps of 10–60 pixels were accepted, while a 100-pixel gap was rejected. A 5-pixel corner cut produced a nearby estimated point; cuts of 12–60 pixels abstained. All four edges require sampled inward contrast, not uninterrupted visibility, and the corner points are geometric estimates. These are observations from the reviewer's controlled example, not guaranteed gap tolerances or a population-level claim. Detector thresholds and the frozen scores above are unchanged.

## Perspective preview and OCR

The quad is cyclic clockwise in stored-image orientation, not a reading-direction or physical-size inference. The size hint averages the projected opposing side lengths: a caller can rectify a view, but its aspect ratio is not necessarily the actual paper's. The ordinary extraction and OCR pipeline are unchanged.

A separately frozen post-geometry [OCR probe](ocr_probe.py) (local commit `62aca97`, before OCR output was seen) ran actual Tesseract 5.5.0, fixed PSM 6, on all 24 synthetic confirmation positives and their measured rectified views, no orientation sweep or score-driven selection. The independent source lines are generated text: raw 6/176 exact full lines, warped 38/176 exact full lines; whitespace folded only. See [all recognized lines, errors and expected targets](ocr.json). Even the plane-corrected result misses most lines; some text can be clipped or rotated by the fixture/warp and the proxy aspect is imperfect. This is a synthetic stress result, not measured real-document OCR improvement or a recommendation to auto-replace OCR input.

## Reproduce

Use Python 3.12.16, OpenCV 4.14.0, Pillow 13.0.0 and NumPy 2.3.5 (fixture generation, codec and resampling differences can change hashes). Optional OCR probe requires Tesseract 5.5.0 and pytesseract 0.3.13. Real-source transfer stays local. `--fetch` retrieves only named public license-listed files, including the 21 MB archive, and extracts only the technical datasheet video/XML; no archive code executed. The source manifest pins hashes.

```sh
export PYTHONPATH="$PWD"
D=$(mktemp -d)
B=benchmark/page_geometry
python "$B/prepare.py" "$D/sources" "$D/cases" --fetch > "$D/manifest.json"
cmp "$D/manifest.json" "$B/manifest.json"
python "$B/score.py" "$D/cases" dev --candidate > "$D/dev.json"
python "$B/score.py" "$D/cases" confirm --candidate > "$D/confirm.json"
python "$B/audit.py" "$D/cases" "$D/dev.json" "$D/confirm.json"
OMP_THREAD_LIMIT=1 python "$B/ocr_probe.py" "$D/cases" "$D/confirm.json" > "$D/ocr.json"
```

The generator and scorer preserve only hashes, geometry and synthetic text. No hidden verification data or source images are bundled. Compare all payload/geometry score results except timing. A light marked sign, screen or other visually similar planar quadrilateral can be indistinguishable from a page; this module cannot distinguish physical material. Low contrast, shadows, page curl, clipped corners, overlapping sheets and extreme perspective remain difficult. A status other than located means the narrow evidence contract was not met, not that no document exists.

## Integration verification

All 423 tests passed (including eight new opt-in/negative/cap/large-image/API/CLI/MCP tests) in the above environment. The integrated confirmation replay reproduced all 70 candidate and scoring payloads exactly, excluding timing; the detector change after freezing was only the optional import guard, with no changed thresholds. An actual built and isolated installed wheel was exercised on 13 frozen positive, ambiguous and negative cases; Python, CLI and actual MCP stdio JSON and text matched source results in all 13. A representative 10-raster same-path comparison across default, diagram, containment and scoped diagram requests returned 40/40 identical paired text/JSON hashes against exact 0.12.0. [Hashes](prior-outputs.json) include source path in the serialized descriptor and are host-path-dependent. Both previous pairwise implementation files and the existing default module algorithms are unchanged; full tests cover both pairwise APIs. No new dependency or model download.

A fresh-checkout follow-up after independent review changed wording only. The implementation AST, except its module docstring, is identical to 0.13.0 at `8a8ac806`. Two fail-fast suite reruns each passed all 423 tests (one pytest-plugin deprecation warning, no skips or failures), with and without `OMP_THREAD_LIMIT=1`. An interrupted independent suite did not produce a completed test report and is not counted as a full pass.
