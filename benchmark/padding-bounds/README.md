# Finding an image's outer bands

**Decision: no new detector.** Uniform borders are observable, but their intended role is not. The stronger simple baselines already handle exact flat padding and explicit alpha. Automatic trimming can delete valid image content. The tested line-based extension does not pass the safety or JPEG gates.

## Results

This is a controlled asset-QA pilot, not a sample of real publishing mistakes. Seven separately authored, licensed real images (five photographs, two actual desktop screenshots) were reused from earlier research, so they are not a new source-disjoint cross-study holdout. Their downloaded bytes matched the pinned [sources](sources.json) before generating 52 cases: 42 real-source variants and ten extra controls built on the fruit source. Source URLs and licenses are retained; no external image is redistributed. The [frozen protocol](PROTOCOL.md), [literal placements and hashes](frozen.json) and thresholds preceded measurement. Gold rectangles are half-open pixel edges from the actual paste operations, not fitted image content.

| Method | Exact PNG/alpha placement (28) | JPEG within 2px (7) | No-added-padding source exact (7) | Destructive authored full-frame crop (5; lower better) |
|---|---:|---:|---:|---:|
| Pillow exact difference / alpha extent | 28 | 0 | 7 | 5 |
| OpenCV corner-median tolerance 8 / alpha extent | 28 | 1 | 6 | 3 |
| Robust opposing uniform lines (candidate) | 28 | 3 | 7 | 3 |
| FFmpeg black cropdetect (black-only 7 PNG / 7 JPEG) | 0/7 (6/7 within 2px) | 5 | 5 | not run |

FFmpeg's round=2 results omit at least one literal content pixel on all seven PNG and seven JPEG black-padding cases; the large cloudy-photo JPEG miss omitted 86,400 rectangle pixels. The other three methods omitted zero declared rectangle pixels on the 35 ordinary constructed positives, but JPEG estimates often retained extra border. These are placement geometry results, not a visual-quality score. Unmodified source rows are simply no *added* padding, not verified absence of a pre-existing border. Timing median for an already-decoded image (five repeats per case; 52 cases) was roughly 0.135 ms for Pillow, 0.610 ms for OpenCV and 11.785 ms for the candidate. FFmpeg includes process launch/decode (median 126.715 ms across its 21 runs). The machine was also running regression checks; these descriptive timings do not establish a production speed ranking. None of the methods was tuned after freeze.

The hard controls explain why the gate matters:

- `fruit-black.png` and `control-identical-intent.png` are byte-identical (SHA-256 `eb962a64f1e367a0c5bb2ea8517d0deb55dcf0ee26a36855e81e7d482333d12d`). One is a known crop-to-content task; the other intentionally retains the full composition. All three pixel-based methods propose the same rectangle, deleting 34,560 intended pixels in the second interpretation. This is a constructed counterfactual, not two independently published assets, and proves that identical pixels cannot establish authorial intent.
- The robust line candidate removed a deliberately placed one-pixel red mark at the outside edge, since 99.5% of its row still matched the border. It also removed a near-black edge mark; the tolerance mask missed that mark too.
- Nested outer and inner black bands merge into a single observed band, so every pixel method cuts 15,360 pixels from the intended inner artwork. Heterogeneous bars do not fit the common-corner color assumption.
- An all-black image and an all-transparent image return no box. A lone alpha=1 pixel is measured exactly, but its 1×1 bounding box is below the existing 4×4 crop minimum. It is not an automatic crop instruction.

On the 35 normal controlled positives, candidate exact hits are 29 vs 28 for either simple baseline. It therefore misses both the frozen 90% JPEG tolerance gate and the ≥5 percentage-point exact improvement gate, as well as the zero destructive-negative gate. No runtime version, API, dependency or default changes.

## Use explicit geometry instead

For a trusted still PNG8 with a known valid RGBA representation, get the nonzero-alpha extent directly. It includes all partial alpha values and holes inside the enclosing rectangle; it does not identify a subject. This is the same supported recipe as the earlier [canvas-color study](../canvas-color-evidence/README.md).

```python
from PIL import Image
from blindsight import extract

with Image.open("asset.png") as image:
    assert image.mode == "RGBA"
    box = image.getchannel("A").getbbox()
    if box is None or box[2] - box[0] < 4 or box[3] - box[1] < 4:
        raise ValueError("empty or too small for the intended crop")
    image.crop(box).save("known-crop.png")

print(extract("known-crop.png", modules=["colors", "regions", "indexed_color"]).to_text())
```

For an RGB asset with a caller-specified exact padding color, use `ImageChops.difference(image, Image.new("RGB", image.size, color)).getbbox()` to get the enclosing extent of different pixels. It may exclude intended pixels of that same color, cannot distinguish content from padding and changes under JPEG noise. See [Pillow Image.getbbox](https://pillow.readthedocs.io/en/stable/reference/Image.html#PIL.Image.Image.getbbox) and [ImageChops.difference](https://pillow.readthedocs.io/en/stable/reference/ImageChops.html#PIL.ImageChops.difference). Use the actual author-provided rectangle instead when available. BlindSight's existing native [color-region query](../../docs/reference/color-regions.md) measures matching RGB pixels; the ordinary regions module reports downscaled colored bands. Neither certifies a removable border.

MCP `inspect_region` accepts a known rectangle normalized by the source width and height (for a verified still in the chosen coordinate frame). It measures that crop with the same alpha and color policies as the original. The known crop can also come from an existing validated alignment and region mapping. Do not silently remove inferred pixels. If you only have the raster, report an observed color band, not “content retained” or “safe crop.”

## Reproduce

Use Pillow 13.0.0, NumPy 2.3.5, OpenCV 4.14.0.94, and FFmpeg 7.1.6. Its [cropdetect documentation](https://ffmpeg.org/ffmpeg-filters.html#cropdetect) describes the black-level and rounding parameters: this comparison uses a still frame, black-level 24/255 and the supported even-dimension rounding option, not the motion-vector detector. Download only the seven exact URLs from sources.json, using their IDs as filenames; the freeze script checks the SHA-256 of every download. No runtime network or model use.

```sh
study=benchmark/padding-bounds
python "$study/freeze.py" /tmp/originals /tmp/padding "$study/frozen-replay.json"
cmp "$study/frozen-replay.json" "$study/frozen.json"
python "$study/measure.py" /tmp/padding /tmp/results.json
```

Raw method outputs and timing: [results.json](results.json). Frozen manifest SHA-256: `4760f2259734ca154cf7fb0ff3d0f949a39ba559c98a94d63cea1f813eb88c9b`. Repeated pixel measurements are deterministic within this decoding environment; timing is not.

## Package and replay verification

The exact 52 fixture records and all 177 method receipts reproduced (timing excluded), and the full suite passed 1,503 tests without skips. Fresh base and final wheels matched all 48 entry contents. Ten actual overview outputs matched installed base/candidate Python/CLI text and JSON. All 35 caller-known ordinary positive rectangles matched independently cropped static modules, with 90 normal/strict MCP JSON replies matching base/candidate, 45 strict schema validations, ten text replies, 236 historical geometry and eight descriptor results unchanged. The existing 74-receipt alpha archive comparator also passed without re-decoding those sources. [Verification receipt](verification.json). These checks validate the existing interfaces, not a new detector.
