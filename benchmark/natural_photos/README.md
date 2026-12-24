# Ordinary photographs and simple diagram shapes · 2026-12-24

This study adds two categories: actual photographs (produce, flowers, landscapes) and original rendered diagrams. Blindsight measures pixels and contours. It does **not** identify fruits, flowers, scenery, named places, objects, mood or counts of physical objects. No faces, identity inference, metadata module, OCR, model downloads or external inference were used for this benchmark.

## Fixtures and frozen checks

- Eleven different, individually designated public-domain photo renditions from [USDA ARS](https://www.ars.usda.gov/oc/images/copyright/) and USGS. [Sources](sources.json) lists individual official pages, exact URL, credits, encoded dimensions and SHA-256. The source files are not distributed in this repo. Local contact-sheet review confirmed they depict the intended categories. Their encoded raster is used directly; EXIF orientation is not applied and metadata is not inspected by the benchmark. One garden photograph is visibly rotated as encoded. This tests raster dimensions/orientation, not camera orientation.
- Twelve deterministic authored diagrams, [generator](fixtures.py) and [manifest](diagrams.json). Each half has three positive diagrams (three separate filled known shapes apiece), one flat control, one open-stroke control, one touching/ambiguous diagram. Positive shape labels are authored independently from the detector, requiring exact shape and center-grid cell, multiset matched. Unmatched reports count as extras only for the isolated or negative diagrams. The touching case has no ground-truth object count. Held-out geometry is similar in difficulty to development (same generator and narrow shape family); it is not a broad independent distribution.
- [Reference/gates](reference.json) and [measurement script](measure.py) were locally committed in 431651b before running any extraction (exact same tree in this repository at 845b048f63526fc67cf901371b224cb39216b04e); the public JSON API adapter was corrected in 94f3a68 (remote equivalent 81cabda55f549238708b2e6ed4c83429030b9664) before successful results. Reference hashes lock the original-raster 90×90 point lattice (each point sampled at a stratum center, 30×30 per image-third). Source and annotation choices were not selected using detector outputs.
- Main 0.3.0 (b1d77c8895b145d71b052fdd1d9476ca1639ae5b), current 0.7.0 (6b7ada86b6bc2e2515d20fd8edffc5887a0a3ad8), and candidate d78e5d5 (remote equivalent da5993b91e9ada6a59b3b510f13eaea20194fd62) run identical selected modules via the actual public Python extract/JSON entry point. No EXIF module. Development-only results were read first; candidate committed before held-out scores were inspected. Both prior-version measurements had been generated but confirmation values remained unread during development. Because normal Git push authentication was unavailable, the connector recreated these exact local trees in the same parent order. The connector commit timestamps do not independently establish the time of the original local freeze.

Grid support is a deliberately weak pixel proxy: for each reported RGB swatch, at least 10% of sampled pixels in that grid cell are within 32 RGB-channel root-mean-square distance. Palette coverage is the sampled fraction within the same distance of **any** dominant swatch (not accent). Equal per-photo weighting. These thresholds were fixed before the results. A grid supported by these criteria is not proof of the correct most prevalent color, human color-name accuracy, or a semantic description. A palette can omit important small details. On mixed photos, the best swatch itself may be ambiguous. Shape reports on natural photographs have no exhaustive reference labels.

## Results: same colors and regions, better stroke abstention

All three variants reported correct encoded dimensions and aspect orientation on all 23 inputs. Main/current had identical colors, region, structure and shape output for every input. The candidate changed **only** shapes (three images; the other 20 unchanged). Color support and dominant palette coverage are unchanged across all versions:

| Split | Category | Photos | Supported grid cells | Mean sampled palette coverage |
|---|---|---:|---:|---:|
| Development | Produce | 2 | 18/18 | 77.9% |
| Development | Flowers | 1 | 9/9 | 83.8% |
| Development | Landscapes | 1 | 9/9 | 80.8% |
| Confirmation | Produce | 3 | 27/27 | 74.6% |
| Confirmation | Flowers | 2 | 18/18 | 78.3% |
| Confirmation | Landscapes | 2 | 18/18 | 87.7% |

All 99 photo grid cells passed the lenient support check. Per-photo palette coverage spans 71.7–90.1%, median 80.4%. The remainder is not represented within the fixed threshold; these are not percentages of recognition accuracy. Regions and structure outputs are included as raw evidence but not scored for physical objects or composition. No claimed photo accuracy advancement from this patch.

| Split | Diagram fixture | Main | 0.7.0 | Candidate (0.7.1) |
|---|---|---:|---:|---:|
| Development | Correct isolated closed symbols | 9/9 | 9/9 | 9/9 |
| Development | Extra shapes on isolated diagrams | 0 | 0 | 0 |
| Development | Extra shapes on two negative controls | 3 | 3 | 0 |
| Confirmation | Correct isolated closed symbols | 9/9 | 9/9 | 9/9 |
| Confirmation | Extra shapes on isolated diagrams | 0 | 0 | 0 |
| Confirmation | Extra shapes on two negative controls | 3 | 3 | 0 |

The open-stroke fixture specifically produced three extra blob shape reports relative to the authored closed-symbol reference in each half of the original. The actual lines are valid structural evidence; they are not authored closed geometric symbols. Edge dilation gives thin strokes an area above the minimum contour size; the vertex approximation collapses them to two or fewer vertices. The candidate suppresses a blob whose minimum-area rectangle is at least 12:1 elongated. Named geometric classifications remain unchanged **when the approximation still produces that named class**. This is a precision-biased abstention, not a general line detector or guarantee that every discarded contour lacks useful information. The flat controls stayed quiet. The two touching-figure ambiguous controls each still emit one shape; no correctness score is assigned.

Ten of eleven natural-photo shape outputs are identical. On the held-out northern plains photo, two previously reported blobs are suppressed. After seeing the result, we inspected their actual contours locally: both trace nearly horizontal field boundaries, spanning approximately 1,000 pixels, and have measured minimum-rectangle aspect ratios 26.4 and 37.6. This is a post-measurement visual check, not independent pre-annotated object truth. Four other reports remain there, and shape counts across photographs are not physical-object-count claims. The patch can omit a genuinely elongated irregular contour or thin filled rectangle in other scenes.

Independent review exposed an important limit: on a 630 × 480 canvas, a black horizontal Pillow line from (50, 174) to (580, 174) with width 30 has exactly the same pixels as a filled rectangle (50, 160, 580, 189), inclusive. The same equivalence holds for widths 3, 7, 15, 24, 35 and 40. The prior version returned a blob for the equivalent 30-pixel pair; the new filter abstains on both. For widths 30, 35 and 40 the rectangle occupies approximately 5.3%, 6.1% and 7.0% of the canvas (its dilated contour areas are approximately 5.6%, 6.5% and 7.4%). Even at those sizes there is no raster evidence to distinguish a stroke from a closed filled bar. The focused regression checks the equal-pixel pairs at widths 3, 30, 40, and 55: the first three abstain while the wider 55-pixel named rectangle is retained for both rasters. These are deterministic post-review diagnostics, not a new held-out score. The intended behavior is fewer weak shape claims at the cost of potentially missing genuine narrow shapes. It is not an object-truth classifier or broad accuracy improvement.

All 218 pre-existing regression tests passed before the change; all 222 passed with the candidate (including horizontal, vertical, diagonal thin-stroke negatives and an elongated rectangle positive). No example descriptor drift was detected by the existing fixture checks. A CLI run on confirmation diagram 10 returned count zero, and diagram 7 returned all three expected shapes. No new dependencies, API or configuration. One patch version bump to 0.7.1 for the runtime change. The subsequent documentation and regression-only clarification leaves the unpublished version unchanged; all 226 tests (including the four equal-raster pairs) passed.

No performance ranking: the raw elapsed measurements are one serial invocation per image, including the selected extraction path, excluding subsequent JSON construction, not repeated samples and not a production latency claim. Shared CPU timings varied. Environment CPython 3.12.16, OpenCV 4.14.0.94 (runtime 4.14.0), NumPy 2.3.5, Pillow 13.0.0; OpenCV/OMP/OpenBLAS set to one thread. pytest 9.2.0, Tesseract installed for regression suite. The [main](main.json), [previous](current.json), and [candidate](candidate.json) raw output archives include all measured rows, not just successful ones.

## Reproduce

From this branch:

    work="$(mktemp -d)"
    python -m venv "$work/env"
    py="$work/env/bin/python"
    "$py" -m pip install numpy==2.3.5 pillow==13.0.0 opencv-python==4.14.0.94
    export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
    "$py" benchmark/natural_photos/fetch.py "$work/images"
    "$py" benchmark/natural_photos/fixtures.py "$work/images" > "$work/diagrams.json"
    cmp "$work/diagrams.json" benchmark/natural_photos/diagrams.json
    "$py" benchmark/natural_photos/measure.py "$work/images" --freeze > "$work/reference.json"
    cmp "$work/reference.json" benchmark/natural_photos/reference.json
    git worktree add --detach "$work/main" b1d77c8895b145d71b052fdd1d9476ca1639ae5b
    git worktree add --detach "$work/previous" 6b7ada86b6bc2e2515d20fd8edffc5887a0a3ad8
    "$py" benchmark/natural_photos/measure.py "$work/images" --checkout "$work/main" > "$work/main.json"
    "$py" benchmark/natural_photos/measure.py "$work/images" --checkout "$work/previous" > "$work/current.json"
    "$py" benchmark/natural_photos/measure.py "$work/images" --checkout . > "$work/candidate.json"

The photo URLs are agency-hosted renditions, not immutable storage. Hash mismatch stops the run instead of substituting a changed file. PNGs are generated in scratch and their byte hashes can depend on image-library versions. No photograph or fixture image is committed. Future studies should include more naturally varied photos, distinct diagram families (outlined and touching symbols, clutter, handwritten strokes), new negative controls and independently labeled image geometry. Do not tune these same confirmation images again and call the result independent.
