# Measure whether a required region survives a crop

A publishing or screenshot QA check may ask whether a caller-selected part of a master image is still within its cropped derivative. `map_region` refuses rectangles that extend outside the target. `measure_region_retention` instead reports how much estimated geometric area is visible, including partial or zero coverage.

```python
from blindsight import locate_image, measure_region_retention

location = locate_image("derivative.jpg", "master.jpg")
retention = measure_region_retention(location, [0.2, 0.25, 0.6, 0.7])
print(retention["status"])
print(retention.get("estimated_visible_fraction"))
```

The query is the derivative; the reference is the master. Both the input and output use normalized **encoded-image pixel edges**. Pass existing location JSON or successful comparison JSON, optionally with native master `inspect_region` crop metadata (`crop=...`) if the rectangle is crop-local. The utility does not open either file, redo matching, apply EXIF display orientation, or establish that supplied evidence came from those files.

## Interpret the result

- `fully_retained`: the entire supplied region lies within the conservatively contracted estimated derivative footprint.
- `partial`: some positive area lies within the contracted footprint and some lies outside its expanded footprint.
- `outside`: no positive overlap even with the expanded footprint.
- `indeterminate`: the alignment/frame is unsupported, or coverage could change category near the fitted boundary. A failed or ambiguous registration does **not** mean cropped out.

An established transform gives `estimated_status`, the unguarded geometric category, and `estimated_visible_fraction`, clipped area divided by the required rectangle's area. `visible_query_polygon` is the estimated intersection in derivative coordinates; it can have up to eight vertices, with zero-area point or edge contacts emitted as an empty polygon. It is not a pixel mask, crop recommendation or localization of an object. The guard contracts and expands each fitted edge by the larger of one reference working pixel and the reported maximum feature-fit residual; `guarded_fraction_interval` reports the two sensitivity calculations. Neither those residuals nor this guard provide a confidence interval or bound actual alignment error. The fraction operates on represented rounded transform geometry, not counted pixels.

`region_pixel_agreement` is always `not_measured`: fully retained geometry says nothing about whether the pixels, text, logo, or subject remained unchanged. The locator's sampled whole-query fit and local comparison evidence have different scope; examine the actual relevant pixels or run a suitable follow-up. An edited but geometrically retained region can still be fully retained by this utility. No semantic, identity, unique-source or provenance claim is made.

Unsupported location methods, animated/uncertain frames and display-coordinate evidence produce indeterminate results without a fraction. Invalid or mutually inconsistent supplied geometry or crop metadata raises `ValueError` in Python, a tool error in MCP, or a nonzero CLI exit. This utility adds no image detector; registration still has the [existing limits](image-location.md).

## Command line and MCP

```sh
blindsight derivative.jpg --locate-in master.jpg -f json -o location.json
blindsight location.json --measure-retention 0.2 0.25 0.6 0.7 -f json
```

Use `--map-crop native-master-crop.json` for a rectangle measured in a native master crop. The saved JSON inputs have the same 8 MiB ceiling as region mapping. Direction is intentionally fixed (master to derivative).

In MCP call `measure_region_retention` with `{"location": <measurement>, "region": [0.2,0.25,0.6,0.7], "format": "json"}`. Modern JSON and strict JSON-only sessions return the native result in `structuredContent`; older sessions preserve the JSON text. See the [MCP guide](../guides/mcp.md).

The [frozen pilot](../../benchmark/region-retention/README.md) includes an actual published 1883 map crop, controlled photo/graphic derivatives and negative examples. It is a narrow workflow check, not a broad accuracy or performance claim.
