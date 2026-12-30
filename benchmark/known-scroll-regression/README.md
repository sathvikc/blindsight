# Known-scroll screenshot regression: no new API

**Recommendation:** use the existing exact pixel comparison on two
caller-selected, lossless equal-sized crop exports. Do not treat visual
alignment as page identity or pixel differences as UI bugs. No runtime
changes proposed.

Tested installed BlindSight 0.48.0 at ef46364dfa6f6ed5bebda1f3c2d52072f56ebdc7,
Python 3.12.16, Pillow 13.0.0, OpenCV 4.14.0, NumPy 2.5.5, Chrome for
Testing headless-shell 156.0.8078.4, DPR 1. Two authored public CSS docs
were replayed with JS and external resources blocked. Picnic's static
assets were retrieved; Milligram's external framework CSS, fonts and
images were blocked, so its results describe the partial static replay,
not the intended live site. Browser launched in isolated research
executor with Chromium sandbox disabled; no live site scripts executed.
Do not treat these as live-page certification.

## actual proof

| Source | Scroll +16 full aligned pixels changed | Excluding known fixed top | One-channel edited body |
|---|---:|---:|---:|
| Picnic | 24,675 | 0 | 1 |
| Milligram partial replay | 8,444 | 1,958 | 1,959 |

[Picnic before](picnic-before.png) and [after](picnic-after.png) are
actual 1024×720 screenshots, scrollY 400 and 416 respectively. The
fixed nav ends at y52.796875; exclude its height rounded up plus 8px
(61px). Compare half-open native boxes A=[0,77,1024,720] and
B=[0,61,1024,704]. Both are 1024×643 pixels; actual changed count
0. [MIT notice](picnic-LICENSE).

- All 28 measurable frozen plans matched independent NumPy changed
  counts and scalar 8-neighbor component geometry. Four different-width
  plans were deliberately not compared (two pairs, each full/body).
- All ten same-size moving primary pairs got the correct signed offset,
  including ±180; the two deliberately edited pairs also aligned.
  Different heights abstain in the current estimator; known geometry
  still permits the exact crop recipe. Blank/periodic identical rasters
  returned `identical_raster` without an offset estimate; identical pixels
  do not establish zero scroll.
- Naïve unshifted Picnic count 29,253–341,442 for same-size moving pairs;
  full aligned overlap 8,138–44,445; six body crops zero. Milligram body
  variation was 882–1,958: not guaranteed repaint-free. The +16 edit
  increased both correct counts by one.
- Separate supplemental freeze: deliberately wrong 1px correspondence
  flagged 28,376 Picnic and 15,338 Milligram pixels. Geometry must be
  supplied correctly. Original transparent sample outside retained
  region abstains; an explicitly exported opaque crop compares zero
  in its own source domain, not proof of original equivalence. Synthetic
  grayscale16 one-sample edit: RGB8 refuses, gray16 detects one.
- No universal speed claim: on the +16 body pairs the direct NumPy
  crop/count took 34/25 ms, export + BlindSight 65/52 ms (single host,
  loop order, illustrative only). Direct NumPy is sufficient for count;
  existing library also provides bounded component evidence.

## Practical recipe

Browser scroll and viewport are known independently. Choose corresponding
rectangles; exclude screen-fixed content only when explicitly desired.
For equal width and caller-chosen body start per view:

```python
from PIL import Image
from tempfile import TemporaryDirectory
from pathlib import Path
from blindsight import compare_pixel_changes

# Known recorded scroll positions, screenshot viewport height and top
# exclusion; these are not estimated by BlindSight.
scroll_a, scroll_b = 400, 416
width, height_a, height_b = 1024, 720, 720
top_a = top_b = 61
start = max(scroll_a + top_a, scroll_b + top_b)
end = min(scroll_a + height_a, scroll_b + height_b)
assert start < end
boxes = [(0, start-scroll_a, width, end-scroll_a),
         (0, start-scroll_b, width, end-scroll_b)]
with TemporaryDirectory() as tmp:
    paths = [Path(tmp)/name for name in ("a.png", "b.png")]
    for source, crop, dest in zip(("before.png", "after.png"), boxes, paths):
        # Only already-verified native opaque RGB8 PNG screenshots.
        # Do not silently convert unknown-depth/alpha/other sources.
        with Image.open(source) as img:
            assert img.mode == "RGB"
            img.crop(crop).save(dest)
    result = compare_pixel_changes(*paths)
# Map each local box to both source coordinates by adding its crop x/y.
```

Material limits: this example assumes verified browser RGB8 captures and
same layout width, no responsive reflow, caller-owned coordinates and
lossless exports. It does not independently establish input precision or
source identity. Use the existing original-source comparison for that
validation where applicable. A fixed ROI may hide real changes elsewhere.

## Reproducibility

[Protocol](protocol.md), [capture manifest](captures.json), [pre-engine
freeze](freeze.json), [raw primary results](results.json.gz), and
[supplement](supplement-freeze.json) including every case. The two auto
wrong-offset plan candidates in primary freeze did not fit original
bounds and were not instantiated; supplemental plan explicitly shortens
the overlap instead. Original primary freeze remains unchanged.
`capture.py`, `freeze.py`, `measure.py`, `independent.py`,
`supplemental.py` and `supplemental_measure.py` reproduce the study from
public snapshots with the listed tool versions and expected hashes.
The capture script expects `raster/`, `sources/`, an extracted official
Chrome headless shell at its reported path and installed Playwright.
Source page bytes were not redistributed; only two Picnic screenshots
included. Public project links: [Picnic](https://picnicss.com/documentation)
and [associated MIT source](https://github.com/franciscop/picnic/blob/master/LICENSE);
[Milligram](https://milligram.io/) and [official organization's MIT
website repository](https://github.com/milligram/milligram.github.io),
no Milligram screenshots redistributed. Source bytes may change.
