# Exact differences between two animation frames

**Decision: no new API.** If two explicitly selected frames already share a known pixel canvas, the caller can compare their decoded pixels directly. That answers a different question from [compare_images](../../docs/reference/image-changes.md), which first estimates positioning and then measures salient, smoothed differences. It is not a pixel-equality test.

## Recipe

Select two trustworthy local decoded RGBA8 frame proxies, using the same decoder build and native canvas, and export them as metadata-free PNGs. For strict APNG, use a decoder known to reconstruct the selected prefix correctly; ordinary Pillow's APNG compositor is not always equivalent (see below). Preserve frame indices, source hashes and decoder version outside the proxies. Use [frame selection](../../docs/reference/reading-images.md#animated-raster-frames) for the library's descriptor and coordinate scope. Its public API does not export selected raster pixels; this study uses the internal measured context only to check the selected raster, not as a new public interface.

```python
from PIL import Image, ImageChops
import numpy as np
import cv2

with Image.open("frame-0.png") as a, Image.open("frame-1.png") as b:
    if a.size != b.size:
        raise ValueError("different canvases")
    a, b = a.convert("RGBA"), b.convert("RGBA")
    # White-matte view: choose this only if that is the intended background.
    def white(im):
        out = Image.new("RGB", im.size, "white")
        out.paste(im, mask=im.getchannel("A"))
        return out
    delta = np.asarray(ImageChops.difference(white(a), white(b)))
    mask = np.any(delta != 0, axis=2).astype("uint8")
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    print("changed pixels:", int(mask.sum()))
    print("regions:", n - 1)
    # Each foreground stat: x, y, width, height, changed pixel count.
```

For alpha changes, compare the two A channels instead; for decoded RGBA changes, OR all four channels. Do not use an RGBA difference's default bounding-box behavior as an all-channel equality test. See the [Pillow channel operations](https://pillow.readthedocs.io/en/stable/reference/ImageChops.html), [getbbox](https://pillow.readthedocs.io/en/stable/reference/Image.html#PIL.Image.Image.getbbox), and [OpenCV component statistics](https://docs.opencv.org/4.13.0/d3/dc0/group__imgproc__shape.html) contracts. A region is an 8-connected group of changed pixels, not an object or evidence of motion. Bounds are half-open native pixels. Same-size rasters alone do not establish shared coordinates. Do not align, resize, rotate, apply ICC, or infer playback timing implicitly.

## Evidence

Before measurement, the [protocol](PROTOCOL.md) and [source list](sources.json) fixed files, hashes, requested pairs and exact comparison rules. There are five newly measured published files from five distinct authors plus two prior published AVIF decoder-test sources reused (not new AVIF holdout evidence). Some authors also appear in older decoder studies; this is not an author-disjoint generalization test. No images are redistributed. Seven additional pairs are authored APNG SOURCE/poster and GIF disposal controls, for **28 pairs total**. The comparison stays in native decoded 8-bit space, no viewer-coordinate or original bit-depth claim.

| Source | Pair | Changed white-matte pixels | 8-connected regions |
|---|---:|---:|---:|
| [Loading indicator](https://commons.wikimedia.org/wiki/File:Loading-3-box.gif) | 0 → 1 | 338 | 2 |
| [Software rendering](https://commons.wikimedia.org/wiki/File:Software_renderer_embedded.gif) | 4 → 9 | 8,514 | 6 |
| [Gear diagram](https://commons.wikimedia.org/wiki/File:Gear_pump_animation.gif) | 3 → 8 | 62,849 | 324 |
| [Depth-first search](https://commons.wikimedia.org/wiki/File:DepthFirstSearch_tree_cities_de.png) | 3 → 6 | 53,389 | 10 |
| [Transparent illustration](https://commons.wikimedia.org/wiki/File:Blueball.png) | 4 → 8 | 1,872 | 2 |
| AVIF test star | 0 → 1 | 7,709 | 2 |
| Authored SOURCE APNG | 0 → 1 | 8 | 2 |

ImageChops + OpenCV matched independent NumPy channel inequality and SciPy component counts, boxes, all-component digest and mask digest on all 84 selected raster views (28 × RGBA, alpha, white). The integer white-matte formula agreed with the existing matte on the independent decoder comparisons except for the Blueball decoding discrepancy. All eight same-index controls had zero changes in all views. There were 19 pairs with nonzero matte differences; the legacy registered/smoothed comparison abstained on 22/28, compared six, and returned one nonempty salient result. This is **not** a failure rate: the APIs answer different questions.

The authored SOURCE APNG changes 40 decoded RGBA pixels, 16 alpha pixels and eight white-matte pixels: hidden RGB and changes in white opacity do not affect a white matte. The GIF disposal control has 36 alpha differences and zero white-matte differences. These numbers describe the selected decoder output, not the original encoded hidden colors.

Sequential Pillow 13.0 differs from BlindSight's strict APNG selection for Blueball on later frames 1, 4 and 8. The post-measurement [independent FFmpeg check](blue-reference.json) matched BlindSight exactly for RGBA and white-matte pixels at indices 0, 1, 4, 8; ordinary Pillow's later matte differs from FFmpeg on 2,127, 1,825 and 1,516 pixels respectively. This is one source, not general cross-decoder equality. For the other 18 published and seven authored pairs, both selected raw and matte rasters matched sequential Pillow. Same-matte difference evidence matched sequential Pillow for 26/28 pairs, including the Blueball equal-index pair. Keep strict APNG support/refusals unchanged.

The study refused still/non-animation, truncated APNG, absent or invalid index, display and ICC attempts at later indices, and unequal canvases (nine controls). It does not validate every frame, media container, resource bound, color profile or codec. Same-canvas readback should use bounded trusted sources; no automatic whole-sequence scanning. AVIF counts are decoded-sample equality for this same build, not visual motion or cross-decoder fidelity.

Per two-frame selection median 10.46 ms (0.63–164.89); after selection, white mask + CCL + complete component sorting/digest median 1.22 ms (0.12–27.93). This excludes file export and registration, and is not a general performance ranking. Actual compact research evidence per view at most 299 bytes (count, box, mask/component hashes, component count and up to three largest boxes), excluding frame metadata. Full region lists can be much larger. CCL needs a full native mask and label raster; budget accordingly. No model or token measurement.

## Reproduce

Use Python 3.12, Pillow 13.0, NumPy 2.5.5, OpenCV headless 4.14.0.94, SciPy 1.18.1. Download the exact source URLs listed in sources.json to a local folder using their listed filenames, then run:

```sh
python benchmark/frame-diff-recipe/run.py /tmp/frame-input > /tmp/result.json
python benchmark/frame-diff-recipe/blue_reference.py /tmp/frame-input/blue.png
```

The script verifies source hashes and generates only temporary authored controls and still proxies. [Archived results](results.json.gz) retain native mask/component evidence, frame scope and timings; compare non-timing fields. FFmpeg 7.1.6 is only needed for the supplemental Blueball reference. SciPy is a research oracle, not an added dependency. Source-only; no package version, public API, default or pairwise behavior change.
