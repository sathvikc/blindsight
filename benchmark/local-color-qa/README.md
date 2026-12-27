# Did a known UI mark keep its color?

**Decision: use an explicit local crop and existing color measurement. Do not add a detector.** A developer checking a specific status tag in a screenshot does not want matching pixels from other tags to count. If the screenshot crop offset is known, use that exact integer rectangle directly. If it is not known, a unique, separately verified unchanged raster anchor can establish an integer translation. Fitted image geometry is only an estimate.

## Actual browser example

A published GOV.UK design-system table has several same-colored tags. In our offline render with neutral sample record labels, the second gray tag's exact master rectangle is `[552,130,635,160]`, CSS background `#cecece`. A known lossless screenshot crop starts at `(10,10)`.

```python
from PIL import Image
from blindsight import measure_color_regions

# Known integer crop origin; not an inferred offset.
with Image.open("derivative.png") as source:
    source.crop((542, 120, 625, 150)).save("local.png")
result = measure_color_regions("local.png", "#cecece")
print(result["matched_pixels"], result["components"])
# Original render: 1991 3
# Controlled recolor of this tag: 0 0
```

The recolored screenshot still contains **11,699** matching gray pixels elsewhere. A whole-image check would miss the local change. The result does not say whether the tag is recognizable, which text it contains, or what the application state is. The temporary PNG is its own local coordinate frame; delete it when done. Use a separately checked coordinate calculation rather than blindly copying this example rectangle.

With unknown crop offsets, the [experiment](measure.py) composes the current `compare_images`, `measure_region_retention`, `map_region`, and `measure_color_regions` APIs with an independently verified exact anchor. The source is an immutable, opaque RGB8 screenshot; all comparisons use the same files throughout. The caller chooses a left-half query anchor known unchanged. Search its entire exact raster, require a unique full anchor occurrence in the master, and confirm the resulting integer translation. If the selected master box is not fully inside the query, or the evidence disagrees, do not measure it. This is not a recipe for a general transformed or semantically matching screenshot.

## Frozen study

Two source families ([GOV.UK multiple tags](https://design-system.service.gov.uk/components/tag/multiple-tags/index.html), [NHS multiple tags](https://service-manual.nhs.uk/design-example/components/tag/multiple)); they are separately maintained UK public-sector design systems, not a broad independent population. The exact source-page URLs do not occur in prior repository benchmark manifests. GOV.UK code is [MIT licensed](https://design-system.service.gov.uk/components/), and NHS service-manual content is [OGL v3](https://service-manual.nhs.uk/terms-and-conditions). Only source URLs, hashes, component geometry, decoded counts and results are committed. No source HTML/CSS, screenshots, fonts or personal data are redistributed. The NSW example was attempted during acquisition but not obtained, and is excluded.

Actual authored HTML/CSS tables are rendered with scripts, external fonts and all other network requests blocked; local fallback fonts are deliberate, not a claim to match the live website exactly. The record labels are replaced with neutral sample identifiers. Two original browser renders plus ten controlled DOM variants (recolor, hide, narrow reflow) yield twelve independently measured DOM/capture records. A lossless crop, rescaling, duplicated reference, unrelated reference and mirrored local color-mask controls are prepared afterwards. The 44 requests cover four chosen target marks, with correlated controls per source. Cases and literal RGB8 pixel labels were frozen before matching. All twelve DOM/capture records and image hashes reproduced exactly on a second capture.

| Case | N | Existing composition exact count/CCL | Independent exact-anchor + native count/CCL |
|---|---:|---:|---:|
| Retained local crop | 4 | 4 | 4 |
| Target recolor | 4 | 4 | 4 |
| Target hidden | 4 | 4 | 4 |
| Other tag recolored | 4 | 4 | 4 |
| Equal-count mirrored local mask | 4 | 4 | 4 |
| Partial, outside, rescale, reflow, duplicate and unrelated | 24 | All refused | All refused |

For every recolor/hidden request the exact local count was zero while the entire query retained 2,766–11,699 matching pixels. Both methods returned the same exact component counts and boxes; neither has an accuracy advantage here. The four mirrored local masks deliberately differ from each original while preserving the count. No unchanged-content, object-presence, semantic-status or accessibility verdict is justified even when counts match.

The verified integer crop and the outward-rounded fitted enclosure differ in **all 20** successful mappings; the maximum observed fitted-corner difference from the independently verified integer translation is 0.0562 pixels. The public mapper correctly returns an enclosing box rather than an exact inverse pixel crop. A supplementary diagnostic remeasured both boxes: all 20 raw color counts and component counts happen to coincide (the added pixels did not match the chosen color). Thus we did not observe a local-count error from the enclosing box on this corpus. Still, use exact integer sampling if exact scope matters. The exact anchor already establishes the crop directly; adding SIFT and map/retention adds no measurable benefit. For non-integer transforms or changed anchors, no broader trust claim follows.

Local measured median/max across 44 requests: direct anchor + decode + native NumPy/OpenCV count 13.77/46.97ms; complete existing API composition 497.75/1082.80ms. The latter conservatively includes the baseline anchor/decoding and its small CCL as well as the comparison and public color measurement/temp crop. This is one machine, bounded screenshot size and one OpenCV thread, not an algorithm speed guarantee. Neither timing includes browser rendering. The direct baseline is simpler and faster on this set, so **no new API, output, dependency or version change**.

## Reproduce

[Protocol](PROTOCOL.md), [frozen source/capture/label manifest](frozen.json), [full actual results](results.json.gz), [transport and enclosure receipt](verification.json). Protocol SHA256 `6abd0bdc843d1864befa7683a4c966c4a41aeefdcd07a189d427216471e76cb4`; frozen manifest `1396b50e3031ae8a34cb3b63dfe1fae8a571a61cbeac77ae8026e66da065807c`; matcher `b75f5e059dcd7b5aa889b3a0f15d9d5ba37744cde587d76603104ea96c47b6a5`; raw result SHA256 `f88bf0f05c36c61c3b287f41d269bee1fd6e6df47dc6442dc032282ff7d51d7a`. Chrome for Testing 156.0.8078.4 executable SHA256 `4fa61f0ba0b4f89b7bec242c32ca16d3bccf69dbfef0651924a9ba8fede5f9d6`, Playwright 1.62.1, Python 3.12/Pillow13.0.0/NumPy2.5.5/OpenCV4.14.0. Existing project 0.31.5 wheel. Browser is a research dependency only.

```sh
D=benchmark/local-color-qa
python "$D/acquire.py" /tmp/raw
QA_CHROME=/path/to/chrome-headless-shell node "$D/capture.cjs" /tmp/raw /tmp/capture
python "$D/freeze.py" /tmp/capture /tmp/frozen
cmp "$D/frozen.json" /tmp/frozen/frozen.json
OMP_THREAD_LIMIT=1 python "$D/measure.py" /tmp/frozen /tmp/frozen/results.json
OMP_THREAD_LIMIT=1 python "$D/verify.py" /tmp/frozen /path/to/installed-env /path/to/base.whl /path/to/study.whl /tmp/verification.json
```

Changed source or rendering environment may invalidate the frozen hash. Do not silently substitute. The full unchanged suite passed 1,622 tests (13 existing warnings). All 49 wheel members are byte-identical to the approved 0.31.5 base. From representative positive, changed, partial and ambiguous cases, fourteen actual installed CLI results and 56 MCP stdio replies (two older revisions, modern normal and strict JSON) match the measured Python payloads. All 140 archived region mappings match. No prior result or runtime file modified.
