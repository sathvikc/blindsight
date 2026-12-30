# Measure actual pixel colors

Use this exact inventory when you know the image or region, but do not yet know the RGB codes to query. The ordinary `colors` and `indexed_color` modules give approximate color summaries. This helper counts actual decoded RGB8 values without quantization or clustering.

```python
from blindsight import measure_color_palette

result = measure_color_palette("chart.png", limit=16, crop=(0.7, 0.1, 0.96, 0.3))
for entry in result["colors"]:
    print(entry["color"], entry["pixels"])
print(result["listed_fraction"], result["omitted_pixels"])
```

```sh
blindsight chart.png --measure-color-palette --palette-limit 16 --crop 0.7 0.1 0.96 0.3 -f json
```

MCP: call `measure_color_palette` with `source: "chart.png"`, optional `limit`, optional `crop` (four normalized native edges), and `format: "json"`.

Once a color is known, use [color regions](color-regions.md), [color runs](color-runs.md) or [color connectivity](color-connectivity.md) to check where it occurs. For a larger source, only the explicit-crop color region, palette and all-explicit region batch methods have the wider source allowance. Its frequency alone does not establish ownership or foreground/background meaning.

## Read the result

- `colors`: up to 16 entries by default (choose integer 1–64). Each `color` is an actual six-digit decoded RGB8 code and `pixels` is its exact count in the measured image/region. Sort descending by count, then ascending RGB when counts tie.
- `measured_pixels` and `distinct_colors`: the exact number of measured pixels and distinct sample colors, including those not listed.
- `omitted_colors` and `omitted_pixels`: exact tail counts; `colors_complete` is true only when all distinct colors are listed. `listed_fraction` is the number of listed pixels divided by measured pixels (a floating-point ratio of exact counts).
- An omitted color is not necessarily absent from the raster. Equal-frequency colors at the cutoff are ordered by RGB, not by importance. Increasing the limit or selecting a more relevant crop can help. No background is automatically removed.
- With a crop, `image_size` is the actual rounded crop dimensions; `region` contains the original dimensions and half-open native pixel edges. A one-pixel crop is allowed. Use the actual recorded box when comparing evidence.

A photo can have hundreds of thousands of distinct RGB values. In a tested fruit-market photo, the 16 most frequent codes covered about 0.61% of the pixels. That is useful as literal sample evidence, not a visual summary; use the ordinary approximate color modules when a perceptual overview is needed. A real swatch chart with 25 distinct codes was complete at limit 32. At limit 16, nine colors were omitted. See [actual measured comparisons and examples](../../benchmark/native-color-palette/README.md).

## Scope

The same [native decoded-color policy and limits](color-regions.md#what-the-result-means) apply: local still PNG/JPEG/GIF/WebP, up to 32 MiB, 4,096 pixels per side, and 4 million raster pixels by default. An explicit crop of a supported native RGB8 PNG/JPEG admits an original up to 9 million pixels and a measured crop up to 4 million pixels (the original fully decodes); other source formats/high-depth and full queries keep the prior cap. Alpha is composited on white, including keyed/palette alpha. Opaque grayscale PNG16 is reduced to RGB8 using the existing policy; original 16-bit samples are not counted. No automatic EXIF rotation, ICC conversion, resampling or inferred canvas removal.

The palette examines bounded native raster samples. It keeps a packed four-byte-per-pixel array, exact frequency arrays bounded by the number of raster pixels, and a bounded result. The caps do not guarantee a total decoder memory or elapsed time. A direct local NumPy RGB histogram can answer the same question.

A measured result contains at least one color. Unsupported or over-cap sources return `status: "abstain"`, a reason, dimensions when known, no colors and null measured/distinct/coverage/tail counts. Invalid options fail before touching the source. A crop that rounds to an empty rectangle on an admitted source fails before raster decoding. Malformed decoder input can raise. Neither an abstention nor an omitted color proves semantic absence.
