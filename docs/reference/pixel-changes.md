# Compare pixels at the same coordinates

Use this when you already have two screenshots or rasters of the same size and know that corresponding pixel positions should be compared. By default it counts every decoded RGB8 pixel whose red, green or blue value differs. It does **not** discover alignment.

```python
from blindsight import compare_pixel_changes

result = compare_pixel_changes("before.png", "after.png")
print(result["changed_pixels"], result["regions"])
```

```sh
blindsight before.png --compare-pixels-to after.png -f json
```

MCP: call `compare_pixel_changes` with `{"first":"before.png","second":"after.png","format":"json"}`. Both paths must be existing local files.

For a specific known region, supply the same normalized source edges to both rasters: Python `crop=(0.1, 0.2, 0.9, 0.7)`, CLI `--crop 0.1 0.2 0.9 0.7`, or an MCP `crop` array. Edges round to native integer pixels; at least one pixel each side is required. Equal original dimensions and the explicit source limits below still apply. The result gives the actual original half-open box and crop-local geometry.

### Compare a small region in a 4K screenshot

For example, two 3840×2160 opaque PNG screenshots can be compared over a known region without exporting two separate crops:

```sh
blindsight before.png --compare-pixels-to after.png --crop 0.1 0.1 0.4 0.4 -f json
```

Only matching native RGB8 PNG/JPEG pairs with an explicit crop admit larger originals: at most 9,000,000 pixels each, with the actual rounded crop at most 4,000,000 pixels. The 4,096-per-side and 32 MiB-per-source limits remain. Both originals are fully decoded and verified, including opacity outside the crop. No partial-decoding or small-process-memory guarantee. A crop that exceeds the measured limit returns `crop_cap`; choose a smaller region. Without a crop, or for gray16, GIF or WebP, the original 4,000,000-pixel cap remains.

## Ignore small channel differences (optional)

If you know a small decoded color difference is acceptable for your task, choose an integer tolerance from 0 to 254. The default is exact. For example, to count pixels where **any** red, green or blue value differs by more than 16:

```python
result = compare_pixel_changes("before.png", "after.jpg", channel_tolerance=16)
```

```sh
blindsight before.png --compare-pixels-to after.jpg --pixel-channel-tolerance 16 -f json
```

MCP: add `"channel_tolerance":16` to the same arguments. When explicitly supplied, the result records the tolerance, including on refusal. Zero still measures exact changes; a positive value reports `method: same_coordinate_decoded_rgb8_threshold`. The same coordinate, crop, source and component limits apply. This is only for RGB8, not `gray16`.

A lossy image may introduce differences even if nothing was edited. A higher tolerance can suppress some of those, but it can also hide real edits and split components. For example, a deliberate two-code-value line disappeared at tolerance 8. Zero reported changes at a positive tolerance does **not** establish pixel equality. Do not use a tolerance as automatic screenshot pass/fail, or as a perceptual distance. Keep exact comparison for changes where every pixel code matters.

## Compare full 16-bit grayscale samples

For two same-size unsigned grayscale PNG16 heightmaps or other data rasters, opt in explicitly:

```python
result = compare_pixel_changes("master.png", "edited.png", sample_mode="gray16")
print(result["changed_pixels"], result["regions"])
```

```sh
blindsight master.png --compare-pixels-to edited.png --pixel-sample-mode gray16 -f json
```

MCP accepts `"sample_mode":"gray16"` with the same local-file arguments. The default remains `rgb8`. Both files must contain still opaque PNG color type 0 and sample depth 16. Mixed bit depths, keyed transparency, alpha, color PNG16, animation, TIFF and other formats are outside this mode. The original 4,000,000-pixel source cap applies even to a crop in this mode. The explicit mode also validates the bounded PNG chunk lengths, CRCs, critical chunk order and terminal IEND, the complete zlib pixel stream, exact scanline sizes and filter codes for ordinary or Adam7-interlaced images. It does not validate the semantics of every ancillary metadata chunk. Malformed sources can raise rather than produce a comparison.

In this mode `method` is `same_coordinate_decoded_gray16` and `color_space` is `decoded-gray16`, including on refusal. Counts and boxes measure changed unsigned sample codes, not physical intensity, elevation, color-managed appearance or file byte equality. No normalization, reduction, alpha matte or fallback.

A one-code change can be invisible after reduction to eight bits. [Real displacement-map evidence](../../benchmark/native-gray16-diff/README.md) shows a 16×16 change producing 256 changed samples but an identical 8-bit proxy; a lossless rewrite produces zero.

## Which comparison should I use?

- If the two images may be cropped, rotated, or resized, use [salient image comparison](image-changes.md) to attempt alignment. It intentionally ignores some small differences; zero returned regions is not equality.
- If you know the native coordinates correspond, use this comparison, exact by default. In a public text-input example, a one-character edit changed 135 pixels and a one-pixel accent line changed 936. The salient method abstained because it could not establish alignment. [Measured examples](../../benchmark/fixed-coordinate-diff/README.md).
- Use [viewport overlap](viewport-overlap.md) for same-size vertical navigation, not an exact stationary-pixel comparison.

## Interpret results

`status: compared` reports exact `changed_pixels`, `changed_fraction` and eight-connected component count of the measured raster, plus half-open `box_pixels`, normalized `bbox`, and `pixels` for each component. A box can include unchanged pixels or holes. In default exact mode, zero means all measured samples are equal, not identical files. At positive channel tolerance, zero means no measured channel difference exceeded that tolerance. If more than 128 components occur, `status: component_cap` keeps exact counts but returns no boxes (`regions_complete:false`).

`first_size` and `second_size` describe the original opened dimensions, or null if unavailable. `image_size` describes the measured region, `region` (if cropped) records original width, height and actual box. No change geometry or counts are returned for `status: abstain`; the reason identifies unsupported sources or incompatible dimensions. Bad paths, invalid crop options or decoder failures can raise instead. No automatic fallback.

In default RGB8 mode, only opaque still PNG, JPEG, GIF and WebP with supported decoded RGB8 samples; fully opaque RGBA and lossless expansion of lower-bit grayscale/palette colors are allowed. Nonopaque or ambiguous alpha, high-depth sources and unsupported modes (including CMYK) are rejected rather than converted silently. ICC profiles and EXIF display orientation are not applied. No resampling or smoothing. Channel tolerance is never implicit. Both original images must satisfy 32 MiB source bytes and 4,096 pixels per side. The usual original-raster cap is 4,000,000 pixels; only the explicitly cropped matching native RGB8 PNG/JPEG pair above may use the larger 9,000,000-pixel original cap, with a 4,000,000-pixel measured crop. Limits bound admitted pixels, not all decoder work or memory.

If the source is transparent, decide which canvas the comparison should represent. For an explicitly chosen white background, composite **both** images onto white and save opaque RGB PNGs, then compare those exported rasters. For source-alpha or hidden-color equality, that conversion answers a different question; do not use it as a substitute. The tool does not choose a canvas automatically. [Worked example](../guides/exact-measurements.md#compare-a-screenshot-with-transparency).

Unrelated equal-size images can differ at their coordinates too: the result is not proof of common origin, geometric alignment, intent or semantic change. If the caller does not know the coordinate relationship, do not interpret this as aligned visual regression evidence.
