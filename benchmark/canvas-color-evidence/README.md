# Small color marks on large canvases

A tiny icon on a large white page may have important colored pixels that do not reach the global palette threshold. BlindSight already reports chromatic accents, a color grid and colored regions. We tested whether taking a border-connected, near-uniform color out of the palette improves this evidence.

**Decision:** do not infer and remove a canvas automatically. It helps palette coverage but deletes real colored content. When the caller knows the content bounds, the existing crop API performs better on this study.

## Results

We rendered licensed vector art and diagrams, and placed actual authored photo cutouts on white and dark canvases, keeping the original alpha masks as independent placement truth. The [frozen protocol](PROTOCOL.md) fixed the mask, palette witness definition, negative controls and acceptance gates before scoring.

There are 44 cases from 16 new sources and literal controls: 28 opaque composites of actual artwork/diagrams/photos, two transparent-source controls, two full-frame photographs, and 12 literal controls. These are **controlled placements of real assets**, not a corpus of unmodified opaque photos with semantic segmentation labels. All 16 original source files are pinned in [the source manifest](sources.json); none matched source hashes, URLs or page links listed in earlier benchmark manifests. Before measurement, one strawberry source previously listed and attempted was replaced (its earlier download returned HTTP 429, so it was not benchmarked), and one Sankey SVG was excluded because CairoSVG produced an entirely transparent raster on four render attempts. No third-party source or derivative image is redistributed.

Palette witness recall on all 28 actual solid-canvas compositions, including abstentions:

| Method | Matched target swatches |
|---|---:|
| Existing global dominant + accent | 28/49 (57%) |
| Existing colors + nonbackground regions | 30/49 (61%) |
| Existing colors + regions + grid (supplementary) | 31/49 (63%) |
| Inferred border-connected mask + conditional palette | 43/49 (88%) |
| Caller-known exact-color flood fill + conditional palette | 44/49 (90%) |
| Caller-known original-alpha mask + conditional palette | 44/49 (90%) |
| **Caller-known content envelope + existing crop** | **47/49 (96%)** |

The grid union was evaluated as an extra stronger baseline after the original test; no candidate, threshold or frozen result was changed. Each target is a separated, actual opaque-core RGB histogram witness whose channels match within 32 codes, not a human rating or semantic color label. The crop and original-alpha baselines have caller-supplied layout/alpha information that an arbitrary flattened image does not have. They do not prove automatic object localization.

### Why the inferred mask failed

The fixed tolerance-8 candidate accepted 27 of 28 actual compositions, but just 17 of those 27 met both the >=99% precision and >=99.5% opaque-core retention thresholds (one accepted sparse diagram has no fully opaque core). More important:

- Dark bicycle: **8,884 opaque-core pixels removed**, about 43% of its core.
- Sparse PCB diagram: **2,306 opaque-core pixels removed**, about 45% of its core.
- Four of ten negative cases accepted and omitted declared content: the same-color touch, near-color touch, near-color detached mark and opaque frame. The full-frame frame control lost 8,700 content pixels even though it had no declared removable canvas.

Even caller-known exact-color flood-fill removed 2,055 core pixels from the PCB image. No pixel-only flood-fill can tell whether a same-colored connected pixel was an intentional mark or the surrounding canvas. The original alpha layer can distinguish them. The candidate's accepted masks agreed exactly with the independently implemented fixed-color flood-fill given the same color/tolerance; the improvement is not a new segmentation algorithm. On the 28 actual compositions the candidate's median outer-mask F1 was 0.9973 among accepted masks, which does not reveal the important deletion failures by itself.

The method therefore failed the frozen mask-safety and negative-control gates despite a palette improvement. The two fully opaque photographs with texture and landscape borders both abstained. These results do not imply accurate foreground extraction, identity, semantic absence, or complete palette recovery on arbitrary graphics/photos.

[OpenCV flood-fill reference](https://docs.opencv.org/4.13.0/d7/d1b/group__imgproc__misc.html). Original masks, swatch labels, and raw per-case results are retained as compressed JSON, with method-specific precision, recall, core deletion and swatch outputs.

## Use the existing crop instead

If your application already knows a chart's plot bounds, an icon's placement rectangle, or an image's alpha extent, use `inspect_region` on that explicit rectangle with the ordinary color modules. Do not remove guessed background pixels. When the trusted still source is RGBA PNG8, Pillow can supply the nonzero-alpha bounding box:

```python
from PIL import Image

with Image.open("icon.png") as im:
    # Use only after verifying that this is your intended still RGBA source.
    assert im.mode == "RGBA"
    bounds = im.getchannel("A").getbbox()
    if bounds is None:
        raise ValueError("no nonzero alpha samples")
    l, t, r, b = bounds
    w, h = im.size
    # MCP inspect_region: normalized half-open crop to this actual envelope.
    region = {"source": "icon.png", "x0": l/w, "y0": t/h,
              "x1": r/w, "y1": b/h, "modules": ["colors", "regions"]}
```

This is an explicit caller-owned axis-aligned crop, not a mask or an inferred background detector. It retains everything inside the box (including holes, whitespace and antialiasing). BlindSight keeps its normal white-matte and color-coordinate policies for the crop. The existing crop minimum is 4×4 original pixels. For an opaque image with no trustworthy layout/alpha bounds, keep the full palette, use the grid/regions, or ask a caller for the intended rectangle. Exact matching of a known RGB color remains available through `measure_color_regions`.

## Reproduce

Install the usual test dependencies and optional CairoSVG 2.9.1 for source rendering. The study ran Pillow 13.0.0, OpenCV 4.14.0 and NumPy 2.3.5. No new production dependency.

```sh
study=benchmark/canvas-color-evidence
python "$study/download.py" /tmp/canvas-originals
python "$study/freeze.py" /tmp/canvas-originals /tmp/canvas-fixtures "$study/sources.json"
gzip -dc "$study/freeze.json.gz" | cmp - "$study/freeze.json"
PYTHONPATH=. python "$study/measure.py" /tmp/canvas-fixtures /tmp/canvas-results.json
PYTHONPATH=. python "$study/check_grid_baseline.py" /tmp/canvas-fixtures /tmp/canvas-grid.json
```

The final fixture manifest is exactly reproducible in the measured rendering environment; source rendering can differ by implementation or font availability. The recorded candidate mask timing is descriptive only (median 6.6 ms across 44 small inputs, not end-to-end extraction). No production speed or accuracy claim. No version bump; all existing descriptor behavior remains unchanged.

The fresh final package's 47 wheel records matched the approved prior package byte for byte. All 1,479 tests passed. Installed Python/CLI agreed on all 44 overviews; 30 caller-known crops agreed with the independently cropped white RGB modules, including both transparent-source alpha envelopes. Normal and strict MCP returned 148 matching results, including 74 strict schema validations. Historical replay matched 236 geometry and eight descriptor records and retained the earlier 74 alpha receipts. [Verification receipt](verification.json).
