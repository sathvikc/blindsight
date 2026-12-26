# Required-region retention: a frozen pilot

A crop QA caller wants to know whether a required region of a master image is still framed by a derivative. The old reverse `map_region` operation refuses partial and exterior rectangles. The new pure query reports estimated polygon coverage, distinguishes a failed or ambiguous fit from no overlap, and includes a boundary sensitivity guard. It does **not** check whether pixels or content stayed unchanged.

## Frozen inputs

[The manifest](manifest.json) fixes SHA-256 and decoded size for five public original rasters and 11 image pairs (24 required rectangles). The source families are disjoint from the immediately preceding region-composition pilot. The USGS and NASA rasters were previously attributed in [the exact-placement study](../exact-placement-ambiguity/manifest.json); this is not a new source-disjoint holdout relative to all older experiments. No external rasters are distributed. The separate [freeze script](freeze.py) generated the exact controlled derivatives and labeled intersections before any registration was run (manifest SHA-256 `b6a63534ecf73e129bbf4a535c4fc05dadecf72f297ae4aa2655aa30fc978bd5`).

The genuine published derivative is [Colton's 1883 railroad map crop](https://tile.loc.gov/image-services/iiif/service:gmd:gmd370:g3701:g3701p:rr000950/16374,5055,1342,732/532,/0/default.jpg), explicitly described in the [Library of Congress IIIF article](https://blogs.loc.gov/thesignal/2018/05/iiif-at-the-library-of-congress/). Credit: G.W. & C.B. Colton & Co., Library of Congress Geography and Map Division. The [collection rights statement](https://www.loc.gov/item/2006577701/) allows reuse subject to item-specific advisories; the historical map predates 1929, but the specific item rights page could not be reopened in this run, so we retain only URLs and hashes rather than redistributing rasters. The [bounded reference window](https://tile.loc.gov/image-services/iiif/service:gmd:gmd370:g3701:g3701p:rr000950/15800,4700,2200,1450/1100,/0/default.jpg) avoids downloading the full large scan. Both JPEGs matched the independently noted hashes and actual 532×290 and 1100×725 dimensions. Its derivative footprint in reference pixel-edge coordinates is [287, 177.5, 958, 543.5], derived from literal IIIF region/scale parameters, not a fitted transform.

Other derivatives are controlled translates/rotations/scales of hash-checked USGS waterfall photos and a NASA scientific graphic. The affine sampling recipe logs literal pixel-edge coordinates separately from OpenCV pixel-center sampling. Controls include an opaque edit, unapplied JPEG EXIF6, a reflected query, exact duplicate placements, unrelated photographs and another unrelated source, and a blank raster. Matching receives only neutral filenames and pixels; the label file is separate. The known geometry is independent of matching; the controlled rotated-area labeler uses OpenCV convex intersection of the literal transform. No fitting or threshold adjustment was made.

## Published crop result

Reference required rectangle in pixel-edge coordinates (divide x by 1100 and y by 725 for the normalized API):

| Required region | Literal visible fraction | Estimated fraction / decision |
| --- | ---: | --- |
| [400,250,550,360] | 100% | 100%, fully retained |
| [900,350,1000,450] | 58% | 57.9789%, partial |
| [25,150,125,250] | 0% | 0%, outside |
| [958,350,1000,450] | 0% (edge contact only) | 0%, indeterminate near the fitted boundary |

The edge-contact refusal is desirable caution, not a claim that the actual image is missing. The raw fraction is from the fitted geometry. The guard shrinks and expands each estimated edge by the larger of one reference working pixel and the maximum observed feature residual. These are sensitivity calculations, not bounds on actual registration error.

The controlled edited query also retains geometry, but an independently created replacement patch changes actual query pixels. The supplied successful comparison reports one residual region, while retention always returns `region_pixel_agreement: not_measured`. A fully retained geometric rectangle is **not** a pass for pixel or content preservation.

## Results and decision

See the complete [frozen registrations](registrations.json) and [installed verification](verification.json) (per-ROI truth, outputs and baselines). Five of six related image pairs obtained a supported location or comparison. The Appalachian photo crop was refused because existing feature matches were too concentrated; no detector change is proposed. All five negative/unsupported pairs were indeterminate. Conditional on supported alignment, 15 of 16 geometric labels were decisive and correct; the one edge-contact label remains indeterminate. End to end that is 15/19 true geometry cases, with four indeterminate and no wrong decisive answers.

| Approach | Correct of 24 (including 5 expected negative refusals) | False decisive negative |
| --- | ---: | ---: |
| Existing locator/comparison + new supplied-evidence retention | 20 | 0 |
| Independent SIFT + RANSAC + guarded OpenCV clipping | 22 | 1 |
| Independent SIFT + RANSAC + guarded clipping + exact duplicate witness | 23 | 0 |

The stronger duplicate-aware independent pipeline is **better on this set**. We do not claim detector accuracy or superiority over a complete OpenCV workflow. This pilot is not the larger 300-task independent adoption/accuracy study; the end-to-end results do not meet its proposed positive-recall gate. The new utility is narrowly useful when a caller already has validated BlindSight alignment evidence: the existing reverse mapper classified five full interior cases with a target crop, but refused ten correctly classified partial/outside cases. Correct manual clipping on the same fitted transform matched all supported status decisions and fractions within 10⁻⁶, so the gain is an explicit reusable coordinate/validation contract, not improved registration. The maximum observed fraction error against literal ground truth for supported fits was 0.000399 (0.0399 percentage points).

The opaque edited query differed from the unedited query at 1,584 native pixels and the existing comparison reported one localized residual region. The geometry helper still reported that the chosen interior region was fully retained. This is intentional: no evidence of region pixel agreement is inferred.

A local timing of the published partial case measured about 472 µs per guarded rational query versus 24 µs for manual guarded OpenCV clipping (five batches of 1,000). The existing registration/comparison median was 0.538 s versus 0.531 s for the independent baseline, with different caps and checks; these small machine-local timings do not establish a speedup. No user/developer effort study was run. The exact rational helper is slower than manual clipping and its benefit is explicit reusable evidence without new decoding.

## Transport and compatibility

The full suite passed **1,430 tests** (including 31 new retention tests), no skips, 13 warnings from the existing malformed-EXIF/plugin checks. Fresh installed Python/CLI and four MCP modes (two older negotiated revisions, modern JSON, modern strict) returned exact equivalent results for every one of the 24 frozen cases. The official MCP Python SDK 1.29.0 validated all 24 strict calls, and rejected malformed input. Compact text (536 bytes for the first case) matched CLI and all three ordinary protocol revisions; strict explicit text was rejected.

The 24 JSON replies totaled 19,411 framed bytes for either older protocol and 32,580 for modern native/strict JSON. Discovery definitions for all ten previous tools were unchanged. All 70 old reply objects across seven text/JSON/protocol-mode combinations matched after replacing only the server version in capabilities text. All 11 actual alignment results matched exact baseline and previously run registration outputs, the 35 previously archived composed results remained exact, and all eight older archived descriptor payloads matched. No existing fitted geometry, output defaults or dependencies changed. Graphify is not installed in this test environment; no graph update is claimed.

## Reproduction

Use Python 3.12, Pillow 13.0.0, NumPy 2.3.5, OpenCV headless 4.14.0.94, Tesseract/pytesseract 0.3.13, optional ZXing 3.2.2, jsonschema and MCP SDK 1.29.0. Download only the five exact source URLs in the manifest to an inputs directory using `<id>.jpg` names; the scripts do not download images or send them elsewhere.

```sh
python benchmark/region-retention/freeze.py /path/to/inputs /path/to/frozen
PYTHONPATH=/path/to/baseline python benchmark/region-retention/register.py \
  /path/to/frozen /path/to/registrations.json
# Run outside the checkout; install the 0.26.0 and 0.27.0 wheels in separate
# pip --target directories containing their bin/blindsight and bin/blindsight-mcp scripts.
PYTHONPATH=/path/to/candidate python /checkout/benchmark/region-retention/verify.py \
  --assets /path/to/frozen --registrations /path/to/registrations.json \
  --baseline /path/to/baseline --candidate /path/to/candidate --out /path/to/verification.json
```

The independent registration baseline uses native SIFT (3,000 features, Lowe ratio 0.75, distinct train matches, constrained similarity RANSAC with a three-native-pixel threshold, at least eight inliers, spatial span/hull gate), then independent polygon intersection. A supplementary duplicate-aware baseline also tests actual exact RGB copies via bounded OpenCV template matching. This baseline has different resource/acceptance constraints from the library. A strong same-fit baseline independently clips the existing validated alignment and applies the same guard with OpenCV float32 polygons. It is a mathematical comparator, not an artificial weaker mapper.

