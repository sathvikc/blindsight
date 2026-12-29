# Explicit perspective correction: useful recipe, not a new API

**Decision: no runtime change.** A caller-supplied, planar perspective transform can improve some literal OCR results. It adds no OCR technology over OpenCV, and the gains did not generalize to the genuine camera cases here. Existing `locate_text` plus a small local OpenCV recipe returns the same measured source geometry. Do not automatically replace OCR input or infer a document from four corners.

![Actual Whale Rock sign, two located labels after explicitly supplied warp](sign-proof.jpg)

Photograph: [G. Edward Johnson, Sign for Whale Rock Canyonlands](https://commons.wikimedia.org/wiki/File:Sign_for_Whale_Rock_Canyonlands_UT_2025-05-19_15-11-11_1.jpg), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The analytical figure crops, transforms and annotates the source; green boxes on the native view are mapped back from the corrected raster. The native crop itself found none of the three requested strings. No agency or photographer endorsement implied. No raw source is included.

## What was tested

Exact installed 0.41.5, promoted source `27fe4c94b45d1fbc0b2e0603a731b1fd54b90193`. The original [protocol](protocol.md) and [freeze](frozen.json) (SHA-256 `fdcc7053e27460581a859ce6aa6882d6c6dd88272c3c7c1c7a1b9862dd97762c`) predate OCR results: 17 inputs, 61 short literal queries, four primary alternatives. Neither cases nor labels changed after seeing outputs.

- Nine generated projective views of three real government-authored PDFs: FDA, NASA and VA. Independent authored text and Poppler word rectangles provide exact geometric ground truth before transformation. These are **not actual camera photos**.
- Two actual photos (a nearly front-on letter page and a Texas bronze marker, resized to max 1,800px), manually annotated approximate text boxes. Four different frames from a single previously studied SmartDoc technical datasheet video, independent XML corners but only manual short text labels. The video frames are correlated and low resolution; they are not four independently authored documents.
- Two actual partial photographs, without complete page corners, as detector negatives.

Separately, after observing the first results, we added a [supplemental freeze](supplement.json) (SHA-256 `8329cfcae43be09f5c15ee0699df332695c4257ce37333957cd070280d5e8fcc`) **before reading any OCR on these two new independent sign photos**. The originals retain full camera pixel dimensions. Six literal labels and approximate manual boxes. This is exploratory follow-up, not a replacement or merged confirmation score. Detailed [sources, authors, hashes and licenses](sources.json). No source screenshots from NASA or other agency materials are redistributed.

Same OCR on raw, enclosing crop, enclosing crop resized to the explicit target's long side, and direct OpenCV supplied-quadrilateral warp. Existing optional page-outline preview is checked separately only where it locates. All use the same actual winning OCR selection and engine order. No guess of page ratio, corners or orientation for explicit transform: caller provides point order and target size. The outer rectangle resize is a real strong control for enlargement rather than a weaker unscaled raw comparison.

## Results

Each row counts the projected text queries observed literally (case and punctuation included). None is a document classification or generic OCR score.

| Source cohort | Raw | Crop | Same-long-side crop | Explicit warp |
| --- | ---: | ---: | ---: | ---: |
| Nine real-authored PDF simulated views | 15/45 | 17/45 | 20/45 | **33/45** |
| Two actual photos | 2/4 | 2/4 | 2/4 | 2/4 |
| One correlated SmartDoc video, four frames | 0/12 | 0/12 | 0/12 | 0/12 |
| Two supplemental actual signs | 3/6 | 3/6 | 3/6 | **5/6** |

In the known-projective authored PDFs, all located candidate word centers lie within the independently projected authored bounds; counts with every word's convex IoU ≥ .35 are 14, 17, 19, 32 respectively (PDF font boxes and OCR ink boxes differ). The ordinary existing page-outline detector locates only 6/9 simulated views (none for NASA); these six estimated warps read 23/30. Not directly comparable to the explicit mode's 45 denominator. NASA near-front **loses** one target after rectification, several severe views still miss labels, and the photographed embossed marker is unreadable for the two frozen queries. The lower-resolution video yields zero of its 12 queries in every mode. Enlarging or warping blurred text does not create missing detail.

Both original partial photos report `not_found` from current page_outline. Across all 81 measured original/supplemental image-mode runs, the frozen nonexistent query has zero observed matches. This one negative string per run is a small control, not an OCR false-positive estimate.

On the letter, crop enlargement and both warp modes return a second legitimate occurrence of the same printed phrase in the small running header, while the manual oracle marked the large title; each still has a correctly located target. Do not mistake the extra genuine occurrence for a wrong OCR read. On the supplemental Wheeler sign, all modes read 3/3, yet one center misses a narrow approximate manually drawn word box consistently (same position across all modes). That oracle was not amended after seeing the result. On Whale Rock, direct warp reads 2/3 (both recovered labels' centers within approximate manual boxes; their all-word IoU≥.35 gate does not pass). The main visible title is still missed. The existing outline detector abstains on Whale Rock. One real improvement does not justify another API.

[All original measurements](results.json.gz), [supplemental measurements](supplement-results.json.gz), [recomputed summary](summary.json) retain every query, observed count, geometry, per-word IoU, source transform, view digest, descriptor bytes and actual elapsed reading time. Timing is a single shared-host run, not a performance benchmark. No unrelated recognized text transcript is bundled.

## Existing public recipe suffices

[Direct OpenCV + public locate_text](public-recipe.py) is a small illustrative local recipe with validation for a trusted RGB PNG, explicit clockwise source pixel-center corners and bounded 2–2048px output. It performs the same homography and maps measured normalized word-quad edges back to original pixel edges; the half-pixel offset is required because OpenCV's matrix refers to pixel centers. It writes a temporary view, calls the existing public API and keeps each polygon, rather than pretending the original region is axis aligned. In Python it gives equivalent mapped evidence; CLI/MCP callers would need an external preparation/coordinate step, which is a genuine limitation but not, on this cohort, enough to justify new runtime surface.

[Public recipe receipts](public-recipe-results.json): five actual representative paths agree with batched projection, including a repeated genuine heading and an unreadable frame; existing public crop output agrees with the independently extracted native crop. Nine illustrative malformed/bounded controls (duplicate, crossed, reverse, concave, nonfinite, boolean, huge and zero output, out-of-bounds) reject without OCR. This recipe is not a hardened general input validator and does not support arbitrary formats, frames or EXIF transforms. A first scratch call passed NumPy scalar crop coords, which the existing API rejected; built-in floats corrected that. An initially too-small illustrative 1600px output guard was increased to 2048px to cover the already frozen 1680px source target; no OCR cohort or dimensions changed.

The [independent homogeneous-coordinate oracle](geometry-check.py) tests 250 seeded quadrilaterals × 32 points; maximum direct OpenCV vs separately solved eight-equation mapping discrepancy 0.0000189px on this host, maximum roundtrip ~3e-12px. Initial 1e-7px threshold exceeded OpenCV's float32 corner precision; the tested 0.001px threshold is explicit. [Results](geometry-oracle.json). This validates coordinate math, not the OCR detector or actual page shape. A [synthetic nonlinear negative](nonplanar-control.json) has the exact same outer corners as a flat page yet 35px interior displacement. A four-corner transform cannot infer planarity, restore a curved page, or decide if the supplied crop includes an entire document.

OpenCV itself implements [the transform](https://docs.opencv.org/4.13.0/da/d54/group__imgproc__transform.html). Tesseract [documents input quality, skew and cropping effects](https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html); PaddleOCR [offers model-based document unwarping/orientation](https://www.paddleocr.ai/latest/en/version3.x/pipeline_usage/PP-StructureV3.html), a broader approach not evaluated or introduced here. No competitor accuracy or novelty claim. We did not fetch larger datasets with unclear or restricted commercial use or any model weights.

## Replay

Python 3.12.16, installed BlindSight 0.41.5, NumPy 2.6.0, OpenCV 4.14.0, Pillow 13.0.0, Tesseract 5.5.0 and Poppler 26.05.0. Copy this evidence folder into a scratch writable directory. Fetch only the named public sources, no package code executed from downloads. Exact original and supplemental freeze SHA checks in `measure.py` detect rendering or codec differences (the two freezes were reproduced a second time on this environment). Decompress receipts as needed. The script emits new local results, not bundled source files.

```sh
python -I fetch.py
python -I freeze.py
python -I freeze-supplement.py
OMP_THREAD_LIMIT=1 python -I measure.py
OMP_THREAD_LIMIT=1 python -I measure.py --supplement
OMP_THREAD_LIMIT=1 python -I public-recipe.py
python -I geometry-check.py
python -I score.py
python -I make-proof.py
```

Internal research only: no library package, version, main, release, tag or publication change. A broader real-source perspective workflow or an actual MCP adopter with reliably supplied source corners would warrant revisiting.
