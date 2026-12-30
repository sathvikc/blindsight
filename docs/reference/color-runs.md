# Measure color runs

Check where a known color crosses particular rows or columns of an image. Unlike a connected region's bounding box, a run contains only matching pixels.

```python
from blindsight import measure_color_runs

result = measure_color_runs("chart.png", "#dd4444", axis="columns",
                            positions=[120, 160, 200], span=(50, 500))
for strip in result["strips"]:
    print(strip["index"], strip["runs"])
```

```sh
blindsight chart.png --measure-color-runs '{"color":"#dd4444","axis":"columns","positions":[120,160,200],"span":[50,500]}' -f json
```

MCP: call `measure_color_runs` with the same JSON fields, plus `source: "chart.png"` and `format: "json"`.

## Coordinates and results

- `axis: "columns"` scans y coordinates at the supplied x indices. `"rows"` scans x at the supplied y indices.
- `positions`: 1–32 integer indices, starting at zero. Order and duplicates are preserved.
- Optional `span`: two native pixel edges, start inclusive and end exclusive. Omit it to scan the whole row or column. Neither positions nor span are normalized or crop-local. No `crop` option.
- Optional `tolerance`: inclusive maximum difference per RGB channel, integer 0–255. Default 0 is exact equality.

A measured strip such as

```json
{"index":120,"matched_pixels":7,"run_count":2,"runs_complete":true,"runs":[[81,84],[100,104]]}
```

contains three matching pixels at 81–83 and four at 100–103. A strip with no matches has zero counts and an empty list. If there are more than 128 runs on a strip, its counts are still exact, but all intervals are withheld and `runs_complete` is false. At most 4,096 intervals can be returned in one call.

The result includes the native image size, resolved span, requested positions, color and coordinate convention. If the source cannot be measured, `status: "abstain"` includes a reason, known dimensions (otherwise null), requested span (otherwise null), and no strips. Invalid geometry or decoding errors can raise instead; no partial result is returned.

Same [decoded RGB8 color policy and ordinary source limits](color-regions.md#what-the-result-means) as color regions: local still PNG/JPEG/GIF/WebP, at most 32 MiB, 4,096 pixels per side and 4 million pixels in the full original raster even with a narrow span. The larger explicit-crop allowance does not apply to runs. Transparency is composited on white. Opaque grayscale PNG16 is reduced to RGB8, not measured at 16-bit precision. No EXIF rotation, ICC conversion or resampling.

These are measured intervals only. They may cross labels, decorations, unrelated objects or multiple series of the same color. No interpolation between strips, chart-axis calibration, path tracking or semantic counts. A direct pixel-mask script can answer the same question; this helper avoids repeated crops and verbose connected-component results for callers using the CLI or MCP. See [measured evidence](../../benchmark/color-runs/README.md).
