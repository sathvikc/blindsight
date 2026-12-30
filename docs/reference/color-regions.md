# Find pixels of a color

You know the color of a chart bar, map legend or UI marker. Where does that color actually appear? This opt-in query measures the original decoded raster, rather than the downscaled ten-color regions summary.

```python
from blindsight import measure_color_regions

result = measure_color_regions("chart.png", "#002b5c", min_pixels=16)
print(result["matched_pixels"], result["eligible_components"])
for region in result["regions"]:
    print(region["box_pixels"], region["pixels"])
```

```sh
blindsight chart.png --measure-color '#002b5c' --color-min-pixels 16 -f json
```

MCP: call `measure_color_regions` with `{"source":"chart.png","color":"#002b5c","min_pixels":16,"format":"json"}`. Existing local files only; color query does not invoke OCR or change `extract()`.

## An actual chart

[CDC Data Brief 562 Figure 2](https://www.cdc.gov/nchs/images/databriefs/561-570/db562-fig2.png) is a 975 × 675 PNG with three dark navy bars and a navy legend swatch. The exact query above returned **37,620 matching pixels across four components**. The four half-open boxes were `[276,86,300,98]`, `[116,217,167,481]`, `[404,220,456,481]` and `[693,283,745,481]`. The small first component is the legend! This is why a color component count is not a count of bars or objects. It cannot infer the data values.

## Measure only part of the image

Use normalized native source edges (left, top, right, bottom):

```python
plot = measure_color_regions("chart.png", "#002b5c",
                             crop=(90/975, 130/675, 940/975, 484/675))
```

```sh
blindsight chart.png --measure-color '#002b5c' --crop 0.092308 0.192593 0.964103 0.717037 -f json
```

Give MCP the same four numbers as a `crop` array. On the CDC chart above, this measures 37,332 navy pixels in the plot, excluding the legend. The original image is not changed or exported.

The edges round to integer pixels (nearest, ties to even); the rounded box must be at least one pixel wide and high. `image_size` and `matched_fraction` use the cropped rectangle, and all component boxes are local to it. The result's `coordinate_frame` is `crop-local-decoded-image-pixel-edges`, and `region` contains the original width, original height and actual half-open pixel box. Add its left/top offsets to map a local pixel box back to the source. Cropping can split one connected component into several. Original source limits and format restrictions still apply; abstentions are unchanged.

## Measure several colors from one source

For several independent questions about the same image, decode it once with a batch:

```python
from blindsight import measure_color_regions_batch

result = measure_color_regions_batch("chart.png", [
    {"color": "#002b5c"},
    {"color": "#ffffff", "crop": [0.1, 0.2, 0.9, 0.7]},
])
print(result["results"])  # same result dictionaries, in query order
```

```sh
blindsight chart.png --measure-colors '[{"color":"#002b5c"},{"color":"#ffffff","crop":[0.1,0.2,0.9,0.7]}]' -f json
```

MCP: call `measure_color_regions_batch` with `source`, the same `queries` array and `format: "json"`. Omit optional fields to use their normal defaults. The batch accepts 1–8 queries and at most 8,000,000 total measured pixels, counting overlapping or repeated rectangles each time. Original source limits apply. Every source abstention is returned per query; malformed queries or processing errors return no partial batch. Nothing is cached between calls.

## What the result means

- `color`: supplied six-digit RGB hex. `tolerance` (default 0, integer 0–255) matches pixels whose **each** decoded RGB channel differs by no more than that number. This is not perceptual color distance.
- `matched_pixels`, `matched_fraction`: exact matching pixel count and its share of the measured image or crop. `components` counts all eight-neighbor connected sets, including diagonal contacts. `eligible_components` counts those with at least `min_pixels` (default 1). Changing the minimum only filters the region list, never raw counts.
- `regions`: each has half-open `box_pixels` [left, top, right, bottom], normalized `bbox` and exact matching `pixels` count. A box can contain nonmatching pixels, other components or holes. The list is sorted by top, left, bottom, right and pixel count.
- `status`: `measured` when pixels match (even if the list is filtered to empty), `no_match` when none match, `component_cap` when over 128 eligible components (exact counts still provided, **no boxes and `regions_complete:false`**), or `abstain` when the input cannot be measured (counts null, no regions). No semantic absence is inferred.

Still PNG, JPEG, GIF and WebP only. Colors are decoded 8-bit RGB, without ICC/profile conversion, resampling or EXIF display transformation; axes refer to native decoded pixels. Ordinary opaque still unsigned grayscale PNG16 uses the same exact full-range nearest-code reduction as extraction/crops: 0→0, 32768→128, 65535→255. This is an 8-bit sample proxy, not physical brightness or the original scientific value; no other high-depth formats are reinterpreted. [Measured correction](../../benchmark/gray16-color-query/README.md). Alpha is composited onto a declared white canvas using the visual measurement policy. Narrow transparency precision errors (e.g. 16-bit keyed PNG) raise as in normal extraction. No animation or unknown GIF animation status. Limits: 32 MiB source bytes, 4,096 pixels per side and 4,000,000 decoded pixels by default.

**Larger explicit crops:** for example, a 4K screenshot. A standard native RGB8 still PNG/JPEG original can have up to 9,000,000 pixels when a caller selects a crop of at most 4,000,000 pixels. A larger-source batch requires an explicit crop in every query, each within that limit. The existing 8,000,000 total measured-pixel cap counts repeats too. Actual crop sizes are checked before decoding. The original fully decodes and is validated; only the requested native crops are retained for measurement. Returned geometry is still crop-local, with original dimensions and rounded pixel edges in `region`.

Full queries, runs, connectivity, larger high-depth or CMYK sources, and larger GIF/WebP retain their prior source restrictions. Transparency uses the same white canvas, including keys and partial alpha. `crop_cap` means the rounded crop exceeds 4 million pixels; choose a smaller crop. Invalid or excessive batch work returns no partial result. Some malformed, oversized-header or unsupported decoder inputs can raise instead of returning abstention. These limits bound the measured raster and list, not every decoder/header parsing or memory cost.

Same-colored chart series can touch, labels or decorations can share a color, and one shape may fragment across compression, antialiasing, borders or text. Map pixel area is not geographic area. The query does not detect semantic entities or reconstruct numeric plots. [Frozen real and controlled results](../../benchmark/color-region-query/README.md).

The optional descriptor `color_mode="icc-srgb"` does not change this exact decoded-pixel query. Convert the source to an opaque sRGB raster explicitly if that is the intended measured image.
