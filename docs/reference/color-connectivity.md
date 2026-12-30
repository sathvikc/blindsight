# Check color connectivity at known points

Check whether selected pixels belong to the same connected set of a known color. Component bounding boxes can overlap or contain holes: a point inside a box is not necessarily part of that component.

```python
from blindsight import measure_color_connectivity

result = measure_color_connectivity("mask.png", "#112233",
                                    points=[(16, 24), (90, 40), (18, 30)])
print(result["seeds"])
print(result["groups"])
```

```sh
blindsight mask.png --measure-color-connectivity '{"color":"#112233","points":[[16,24],[90,40],[18,30]]}' -f json
```

MCP: call `measure_color_connectivity` with the same JSON fields, plus `source: "mask.png"` and `format: "json"`.

## How to read the result

- Supply 1–32 native `[x,y]` **pixel indices**, starting at zero. Order and duplicates are preserved. The entire raster is used for connectivity; there is no crop option.
- `color` is a six-digit RGB hex string. Optional `tolerance` (integer 0–255, default 0) is inclusive per-channel difference from this color, not from the previous pixel on a path.
- Each `seed` states whether that pixel matches the requested color. Matching seeds have a numeric `group`; compare those IDs to determine if they belong to the same eight-neighbor connected pixel set. A nonmatching seed has `group: null`: it does not provide a connectivity answer. Two nulls are **not** the same group.
- IDs begin at 1 in first matching seed order, and are local to the result. They are not persistent object IDs or comparable across separate queries.
- `groups` reports exact matching-pixel count and native half-open `box_pixels` [left, top, right, bottom] for each touched group, once. Groups not touched by any matching seed are not listed. A component's box may contain nonmatching pixels, holes and other components.

For example, two points with groups 1 and 1 are connected by some path of matching pixels on this raster, allowing diagonal contact. Groups 1 and 2 are not connected through this particular color mask. Neither establishes real-world connection, an electrical net, route, semantic identity or authorization. A nonmatching point is simply a different decoded color. No path coordinates, inferred graph, source-vector association, physical length or complete component list is provided.

`status: "measured"` with no matching seeds has an empty groups list. `status: "abstain"` includes a reason, original dimensions when known and no seeds or groups. Malformed point options raise before source I/O. For an admitted source, any point outside the actual native raster raises before decoding rather than returning partial results. Unsupported or over-cap sources abstain before this geometry check. A malformed decoder input can raise as well.

## Source and work limits

Same [native RGB8 policy and ordinary source limits as color regions](color-regions.md#what-the-result-means): local still PNG/JPEG/GIF/WebP, 32 MiB, 4,096 pixels per side, 4 million pixels in the full original raster. The larger explicit-crop allowance does not apply to connectivity; a derivative crop cannot establish connectivity across its original source. Alpha is composited on white, opaque grayscale PNG16 uses the established RGB8 reduction; no ICC conversion, EXIF rotation or resampling. This does not measure native 16-bit sample equality.

The query labels the matching mask once, then measures at most 32 touched groups with a reused one-byte-per-pixel scratch mask. The label map is four bytes per pixel. Those account for the explicit arrays, not total decoder memory or execution time. No whole-image label map is returned.

Use [color regions](color-regions.md) when their complete boxes already answer your task. Use this query when boxes overlap or unrelated components exceed the region-list cap. A local OpenCV connected-component label script can answer the same exact question. [Frozen real and controlled results](../../benchmark/color-seed-connectivity/README.md).
