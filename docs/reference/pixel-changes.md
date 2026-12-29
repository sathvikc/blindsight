# Compare exact pixels at the same coordinates

Use this when you already have two screenshots or rasters of the same size and know that corresponding pixel positions should be compared. It counts every decoded RGB8 pixel whose red, green or blue value differs. It does **not** discover alignment.

```python
from blindsight import compare_pixel_changes

result = compare_pixel_changes("before.png", "after.png")
print(result["changed_pixels"], result["regions"])
```

```sh
blindsight before.png --compare-pixels-to after.png -f json
```

MCP: call `compare_pixel_changes` with `{"first":"before.png","second":"after.png","format":"json"}`. Both paths must be existing local files.

For a specific known region, supply the same normalized source edges to both rasters: Python `crop=(0.1, 0.2, 0.9, 0.7)`, CLI `--crop 0.1 0.2 0.9 0.7`, or an MCP `crop` array. Edges round to native integer pixels; at least one pixel each side is required. Original source limits and equal dimensions still apply. The result gives the actual original half-open box and crop-local geometry.

## Which comparison should I use?

- If the two images may be cropped, rotated, or resized, use [salient image comparison](image-changes.md) to attempt alignment. It intentionally ignores some small differences; zero returned regions is not equality.
- If you know the native coordinates correspond, use this exact comparison. In a public text-input example, a one-character edit changed 135 pixels and a one-pixel accent line changed 936. The salient method abstained because it could not establish alignment. [Measured examples](../../benchmark/fixed-coordinate-diff/README.md).
- Use [viewport overlap](viewport-overlap.md) for same-size vertical navigation, not an exact stationary-pixel comparison.

## Interpret results

`status: compared` reports exact `changed_pixels`, `changed_fraction` and eight-connected component count of the measured raster, plus half-open `box_pixels`, normalized `bbox`, and `pixels` for each component. A box can include unchanged pixels or holes. Zero means all measured decoded RGB8 pixels are equal, not identical files. If more than 128 components occur, `status: component_cap` keeps exact counts but returns no boxes (`regions_complete:false`).

`first_size` and `second_size` describe the original opened dimensions, or null if unavailable. `image_size` describes the measured region, `region` (if cropped) records original width, height and actual box. No change geometry or counts are returned for `status: abstain`; the reason identifies unsupported sources or incompatible dimensions. Bad paths, invalid crop options or decoder failures can raise instead. No automatic fallback.

Only opaque still PNG, JPEG, GIF and WebP with supported decoded RGB8 samples; fully opaque RGBA and lossless expansion of lower-bit grayscale/palette colors are allowed. Nonopaque or ambiguous alpha, high-depth sources and unsupported modes (including CMYK) are rejected rather than converted silently. ICC profiles and EXIF display orientation are not applied. No resampling, smoothing or tolerance. Both original images must satisfy 32 MiB source bytes, 4,096 pixels per side and 4,000,000 pixels per original raster. Limits bound measured pixels, not all decoder work or memory.

Unrelated equal-size images can differ at their coordinates too: the result is not proof of common origin, geometric alignment, intent or semantic change. If the caller does not know the coordinate relationship, do not interpret this as aligned visual regression evidence.
