# Measure vertical overlap between two viewports

For long-page evidence or screenshot navigation, compare two same-size
local screenshots without stitching them.

```python
from blindsight import measure_viewport_overlap

result = measure_viewport_overlap("first.png", "second.png")
if result["status"] == "aligned":
    print(result["offset"], result["first_overlap"], result["second_overlap"])
```

```sh
blindsight first.png --overlap-with second.png -f json
```

MCP: `measure_viewport_overlap` with local `first`, `second`, and optional
`format` ("text" or "json"). No extraction options or remote URLs.

| Status | Meaning |
|---|---|
| `aligned` | Moving pixels support a signed integer vertical displacement. |
| `identical_raster` | Decoded RGB rasters match exactly; no displacement is claimed. |
| `abstain` | Insufficient/ambiguous evidence, incompatible dimensions or a detected limit. |
| Exception | Invalid local paths, malformed/unsupported images or decoder safety limits can raise. |

Positive `offset` means matching content lies that many pixels higher
in the second screenshot. The two half-open overlap boxes use original
encoded-image pixel edges [left, top, right, bottom]. They are geometric
overlap regions for the estimated offset, **not** an assertion that every
pixel inside matches.

The result reports matched and eligible informative tiles, excluded
screen-fixed tiles, matched area and up to 24 sampled corresponding
pixel rectangles, their mean absolute RGB error and fraction with any
channel error over 24. Fixed-looking pixels at equal screen coordinates
can be excluded; this does not identify a sticky header semantically.

Equal-size opaque still images only. For 1/2/4-bit grayscale PNG, the original transparency key is validated and expanded before checking opacity; malformed late keys are rejected. Minimum 160×200 pixels, maximum
side 1600 and 2 million pixels, overlap at least 128 rows or 28% of
height (whichever is larger). At most 32 candidate offsets are verified.
No rotation, horizontal shift, resize, animation tracking, page identity
or actual scroll event is inferred. Decoder/path exceptions, including
Pillow's protective decompression-bomb error, may occur before the
size gate; search caps do not bound compressed input bytes/decoder
header parsing or make untrusted-file decoding universally safe.

[Actual screenshot example](../../examples/viewport-overlap/README.md):
+240 pixels on a public table page with a fixed navigation bar.
[Real benchmark](../../benchmark/viewport-overlap/README.md) supports
34/36 browser offsets; two Python sidebar-transition cases abstain.

After the operation's own size gate, a stricter Python caller-configured
Pillow `Image.MAX_IMAGE_PIXELS` also rejects the warning range with
ValueError before BlindSight requests raster decoding. It does not change
the operation's own caps or bound work already performed by the decoder.

Nonidentity EXIF-oriented TIFF is rejected before pairwise encoded-coordinate measurement, because the decoder applies its transform. Supply an explicit raster with the intended orientation first; ordinary TIFF and the former JPEG/PNG encoded-coordinate behavior are unchanged.

GIF is checked using a bounded header-prefix probe instead of enumerating all frames. A source that cannot be established as single-frame raises an `animation_status_unknown` abstention; actual multiple-frame headers produce the existing `animated_image` abstention.
