# Map a measured region into another image

If you have already located a query in its reference, you can map a smaller region without repeating detection or decoding either image. `map_region` accepts the measured JSON from `locate_image` or a successful `compare_images`, plus one normalized rectangle chosen by the caller.

```python
from blindsight import locate_image, map_region

location = locate_image("query.jpg", "reference.jpg")
mapped = map_region(location, [0.2, 0.25, 0.65, 0.75])
if mapped["status"] == "mapped":
    print(mapped["target_quad"])  # estimated polygon
    print(mapped["target_box_pixels"])  # enclosing native pixel edges
    print({"source": "reference.jpg", **mapped["inspect_region"]})
else:
    print(mapped["reason"])
```

The last dictionary is ready for the MCP `inspect_region` tool. Use the **same target image** as the original measurement. The mapper does not open files, prove that a supplied JSON object came from those files or inspect the target pixels. If you replace, rotate or re-encode either image, obtain a new measurement.

## Command line

```sh
blindsight query.jpg --locate-in reference.jpg -f json -o location.json
blindsight location.json --map-region 0.2 0.25 0.65 0.75 -f json
```

The first positional argument is saved JSON when `--map-region` is used. The CLI reads at most 8 MiB per mapping JSON file. Use `--map-direction reference_to_query` for the inverse, and `--map-crop crop.json` if your input coordinates are local to a previously inspected native crop. Extraction and color query options cannot be combined with mapping.

## MCP composition

Request JSON from the existing image tool, then use its decoded evidence as the `location` argument of `map_region`. In an initialized modern MCP client, for example:

```python
located = await session.call_tool("locate_image", {
    "query": "/path/query.jpg", "reference": "/path/reference.jpg", "format": "json",
})
if not located.isError:
    mapped = await session.call_tool("map_region", {
        "location": located.structuredContent, "region": [0.2, 0.25, 0.65, 0.75],
        "format": "json",
    })
    if not mapped.isError and mapped.structuredContent["status"] == "mapped":
        detail = await session.call_tool("inspect_region", {
            "source": "/path/reference.jpg", "modules": ["stats", "ocr"],
            **mapped.structuredContent["inspect_region"],
        })
```

For older negotiated revisions, parse the JSON text result instead of reading `structuredContent`. The default text output is compact; modern JSON-only mode advertises the same mapping result schema.

## Coordinates and limits

- Supply `region = [x0,y0,x1,y1]`, a nonempty rectangle in normalized encoded-image edge coordinates. The default direction maps query to reference; `direction="reference_to_query"` maps a reference rectangle back only if every estimated corner is inside the query.
- If the region came from a crop, pass `crop=descriptor_json` or its exact `region` metadata from native `inspect_region`. Its source dimensions and pixel box must agree with the measured source; for a full descriptor, its crop dimensions and frame/orientation metadata are also checked. A source orientation object, when present, must report encoded and decoded dimensions equal to the original native source, a consistent EXIF code, validity, transform and hypothetical display extent, and no display-only application metadata. Untagged native crops may omit source orientation entirely; an invalid tag may have null transform/display size without blocking native coordinates. The mapper converts crop-local coordinates to the full source normalized frame before applying the transform. Prefer the full descriptor when available; bare crop metadata cannot establish which file or frame was used.
- `source_bbox` is the full-source normalized rectangle after this conversion. `target_quad` contains the four estimated target corners corresponding to source top-left, top-right, bottom-right and bottom-left, not their order by target position. A rotated rectangle is still a polygon. `target_bbox` is its axis-aligned normalized envelope, and `target_box_pixels` encloses the represented estimated corners with outward-rounded half-open native pixel edges. Floating-point edge estimates can add a pixel to the enclosure. `inspect_region` coordinates round back to that exact box. A bounding crop may contain pixels outside the polygon; it is not an exact rotated crop or mask.
- The alignment's median and maximum feature residuals remain in **reference working pixels**, even on reverse mapping. These are observed fit indicators, not an error bound, probability of correctness or proof that every point has matching content. Check source pixels when accuracy matters.
- Animated or uncertain frame evidence, display coordinates, unsupported mapping methods and mapped corners outside the target are refused; there is no clipping or extrapolation. Still JPEG EXIF tags are not applied in this encoded frame. The existing locator refuses nonidentity decoder-oriented TIFF. White alpha compositing during extraction does not change coordinate geometry, but may change the appearance relative to the raw decoded RGB alignment evidence.
- A measured refusal or an enclosing crop smaller than 4×4 pixels returns `status: abstain` with a reason and no inspect arguments. Malformed or mutually inconsistent evidence (including transform/quad mismatch, invalid working-pixel similarity, contradictory refusal metadata or mismatched crop metadata) raises `ValueError` in Python, a tool error in MCP, or a nonzero CLI exit.
- For comparison, pass a successful comparison object and one of its emitted `query_bbox` rectangles, or another explicitly supplied rectangle. A truncated region list does not establish missing regions. Viewport overlap and unrelated detector payloads are not accepted as location transforms. This utility does not infer semantic correspondences, identity or unique origin.

See [real-source composition verification](../../benchmark/region-composition/README.md) for installed transport parity, independent arithmetic and observed limitations.

For estimated *partial* coverage of a master rectangle, use the separate [region-retention query](region-retention.md). It clips its own geometry explicitly rather than changing this mapper's outside refusal.
