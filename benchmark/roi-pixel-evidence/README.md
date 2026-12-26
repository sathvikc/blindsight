# Required-region appearance evidence: tested recipe, no new API

A publishing team needs to check a particular part of an image after cropping or resizing. `measure_region_retention` reports estimated geometric coverage; `compare_images` looks for conspicuous differences across the whole derivative. Neither says that a small, geometrically retained region is unchanged.

A local working-raster check detected 12 of 12 controlled 12×12 edits where the existing global comparison emitted an intersecting box in only 2 cases. It also detected all six 4×4 edits that the global comparison omitted. However, a correct manual OpenCV composition of the existing measured transform returned **all 54 measured ROI payloads exactly**, and an independently registered OpenCV baseline made the same alarm decisions. The useful result is a reusable research recipe and a caution about global thresholds, not a new detector. The runtime remains 0.27.0.

## What the caller does

1. Compare a known derivative with its reference: `compare_images(derivative, master)`.
2. Ask whether the required master rectangle is fully retained using the result and `measure_region_retention`. Refuse uncertain or incomplete coverage; success says nothing about pixel agreement.
3. For a pixel-level follow-up, use the actual retained local images, the fitted transform and explicit half-open sample membership. The master rectangle's rotated inverse is not its outward-rounded enclosing crop. Work in the same sampled coordinate frame; apply the same interpolation and filter support. Do not claim coverage of omitted boundary samples.

The [experimental implementation](measure.py) uses private working-raster helpers solely to make the study reproducible. It is not a public BlindSight API. It uses no new runtime dependency or learned component.

The retained master rectangle is represented by half-open normalized edges. Map the center of each derivative working pixel to the master; include only centers inside those edges. Exact represented-float comparisons resolve borderline ties. Warp reference samples using [OpenCV's inverse affine sampling](https://docs.opencv.org/4.13.0/da/d54/group__imgproc__transform.html), then compare smoothed RGB residuals in both directions with a one-pixel local positional tolerance, as the existing global comparator does. Omit a conservative internal support band: explicit 9×9 Gaussian, one-pixel neighborhood and bilinear reference interpolation support. This avoids including an adjacent edit in the filtered evidence, but loses boundary samples. Report the number of ROI and checked interior centers, robust residual summary, a maximum-residual sampled witness, and raw RGB residual separately. No raw exact identity is inferred under a fitted transform or interpolation.

## Frozen experiment

[Source manifest](sources.json), [literal intervention and coverage labels](manifest.json), [generator](freeze.py), [predeclared gates](PROTOCOL.md) and [runner](run.py). Six separate USGS public-domain publications: three real photographs and three geologic graphics. Their source hashes and URLs do not overlap earlier benchmark manifests; the institution overlaps, and one raster yields multiple correlated derivatives. This is not a random or institution-independent holdout. Original images are not redistributed; exact rightsholder pages, URLs, hashes, sizes and available institutional credits are retained. Every original was composited on white after EXIF display normalization into the new reference PNG, and downscaled to at most 1000 pixels before creating derivatives.

The freeze fixes 59 pairs and 77 required rectangles, with independently constructed exact, rotated, resampled, edited, outside-ROI and negative cases. Every transformed counterpart is generated from actual public-source images, not a separately observed real-world manipulation. The truth describes literal sampling and intentional interventions, not whether an image is authentic. All six outside-ROI patches change 64 actual decoded query pixels but zero literal required-region centers. A separate [decoded diagnostic](diagnostic.json) confirms this against the unedited raster. The manifest SHA-256 is `394721d9e0fb23b5a6e407a93eec9e7546a09d4685e281402feec95a823e484b`. The pre-measurement protocol and unchanged candidate hashes were `991557ca5e9839fa7a34540d48c94f29e56c1c641d22ee1b83a8d1fed8f0079b` and `4f7370cfc20629405e46cdf5b7c7df45bf02619b68a810dd6d7ca4fe11ad541f`. The second run invokes the manual comparator independently of the recipe outcome whenever the original comparison is supported; it adds 12 explicit tiny-ROI refusal payloads, with unchanged alarm counts and all 54 measured payloads preserved.

The fixed study rule flags a connected component of robust residual ≥19 RGB code values, with at least 16 centers and 0.2% of the checked interior. The threshold is exploratory, not a production decision rule. The existing comparison instead filters global weak/strong residual components by whole-query area, at least 64 samples and core support. A shadow and JPEG artifacts can cause residuals; the rule identifies sampled appearance, not an intentional edit.

## Results and decision

| Case | N | Existing global intersecting box | ROI recipe alarm | Manual polygon alarm | Independent OpenCV alarm |
|---|---:|---:|---:|---:|---:|
| 12×12 opaque edits | 12 | 2 | 12 | 12 | 12 |
| 4×4 high-contrast edits (challenge) | 6 | 0 | 6 | 6 | 6 |
| Exact crop, rotated JPEG80, resampled JPEG88 | 18 | 0 | 0 | 0 | 0 |
| Outside-ROI edits | 6 | 0 | 0 | 0 | 0 |
| Severe JPEG30 (challenge) | 6 | 0 | 0 | 0 | 0 |
| Controlled local dimming (challenge) | 6 | 4 | 5 | 5 | 5 |
| Partial/outside/tiny/unsupported | 23 | Not a coverage test | 23 refused | 23 refused | 23 refused |

All measured interior cases had supported geometry on this corpus. The independent baseline uses native SIFT reciprocal ratio matches, RANSAC similarity, spread and broad pixel checks, bounded exact duplicate-template witness, and the same local residual recipe to isolate registration effects. No fitted truth labels are supplied to either matcher. Maximum measured corner errors were 0.380 pixels with the existing fit and 0.341 pixels independently. The reflected, unrelated, blank and duplicate cases abstained from existing comparison. The animated input was compared by legacy frame-zero behavior but the ROI recipe correctly refused it as unsupported. This is not exhaustive ambiguity rejection. The actual raw pixel values differ on benign resampling/compression, even when the study alarm is absent. Severe JPEG cases had raw mean residual between 4.33 and 15.16 and robust maxima up to 27.33; local dimming alarmed in five of six. The method cannot tell why those pixels look different.

For the six rotated outside-ROI interventions, the manual enclosing box included about 58–60% more query centers than the actual fitted ROI (16,129–16,384 versus 10,210–10,213), and it counted additional raw residuals. Its separately eroded alarm agreed with the polygon recipe in all six; **we did not observe a higher alarm false-positive rate for the box**. Manual polygon payloads matched all 54 measured cases exactly. Thus correct manual geometry is sufficient and the predeclared accuracy gates passed without demonstrating a distinct library feature. No automatic changed/unchanged verdict, additional export, CLI option or MCP tool is warranted.

All 54 successful estimates describe checked interior only: alignment residuals are not error bounds, center membership is not area coverage or a native pixel mask, and one-pixel tolerance and blur may obscure small changes. The study does not measure actual image-edit detection rates, physical light or color equivalence, provenance, object preservation, or an adopter's development time. The recipe reopens known immutable benchmark files after the existing public comparison; it does not bind measured geometry to arbitrary replacement files. A reusable production operation would need a separate resource and trust contract, justified adopter demand, and far broader validation including edge-region edits and larger native rasters.

See [summary](summary.json), [full per-ROI outputs](results.json.gz), [decoded diagnostic](diagnostic.json), and [local timings](timings.json). Median public comparison took 0.42–0.52 s over two runs; independent registration took 0.33–0.41 s. These are different checks, not an apples-to-apples speed claim. ROI-only aggregation was milliseconds **after** alignment and residual creation; timings do not include the second decode or residual computation. The manual timing includes both the polygon and enclosing rectangle. No runtime performance claim.

## Compatibility

No production file, version, dependency, default or prior archive was changed. All 1,430 package tests passed (13 existing warnings), plus seven focused research tests. Fresh baseline and study-branch wheels had identical content for all 45 archive members. Installed MCP replay matched every archived case: 35 previous mapping and 24 retention results in four modes (236 result objects), eight historical image payloads, and every existing tool across seven text/JSON/strict protocol modes (77 reply pairs). Installed CLI/Python retention example matched exactly. See the [parity receipt](parity.json) and [reproducer](parity.py). Previous external-source registrations are archived, not re-downloaded for this study; no claim of remeasured old image alignments.

## Reproduce

Use Python 3.12, Pillow 13.0, NumPy 2.5.5, OpenCV headless 4.14.0.94. Download the six exact source URLs in `sources.json` to `/tmp/raw/<id>.src` and verify their declared hashes; no script fetches network data. Run from repository root:

```sh
study=benchmark/roi-pixel-evidence
python "$study/freeze.py" /tmp/raw /tmp/frozen
PYTHONPATH=. python "$study/run.py" /tmp/frozen /tmp/result
python "$study/analyze.py" /tmp/frozen /tmp/result/results.json /tmp/diagnostic.json
PYTHONPATH=. python -m pytest "$study/test_recipe.py" -q
python -m pytest tests/ -q
```
