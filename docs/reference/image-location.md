# Locate an image inside another

Use this opt-in operation when you have a cropped or re-encoded image and want to find the region of a reference image that it corresponds to. It compares two local image files; normal single-image extraction does not run it.

```python
from blindsight import locate_image

result = locate_image("crop.jpg", "original.jpg")
if result["status"] == "mapped":
    print(result["reference_quad"])
else:
    print(result["reason"])
```

```bash
blindsight crop.jpg --locate-in original.jpg --format json
```

The MCP tool `locate_image` accepts `{"query": "/path/crop.jpg", "reference": "/path/original.jpg", "format": "json"}`. This pairwise tool only accepts existing local files, unlike the single-image MCP tools which also accept remote or inline sources. Default text shows the resulting quadrilateral and a compact evidence summary. JSON includes the full affine transform and bounded observed correspondences.

After a supported location, [map a smaller measured rectangle](region-mapping.md) into the reference with ready-to-use enclosing native crop coordinates. No new image decoding is needed for that arithmetic; the estimated polygon is not the enclosing rectangle.

## What the result means

- `status: mapped`: a single uniform-scale rotation and translation in working pixel space passed the feature, spatial-support and broad color-agreement checks. The query is almost entirely within the reference. Rotation and JPEG recompression are supported within the measured conditions.
- `status: abstain`: insufficient evidence to locate the whole query. The reason describes which check rejected it; this is not proof that the images have no shared content.
- `query_size`, `reference_size` are the original encoded widths and heights. `query_working_size`, `reference_working_size` are the capped analysis raster sizes, each at most 1200 pixels on its longest side. Coordinates are normalized to encoded image extents, with EXIF orientation not applied.
- `query_to_reference` is a 2×3 affine matrix acting on normalized query coordinates: `[rx, ry] = A @ [qx, qy] + t`. A query pixel center x has coordinate `(x+0.5)/query_width`. The respective axes may have different normalization factors; the estimated working-pixel transformation is a similarity, not arbitrary affine deformation.
- `reference_quad` lists the four mapped query edge corners, in order top-left, top-right, bottom-right, bottom-left. Small fit/interpolation errors can place a boundary a few working pixels outside [0,1]; these values are estimates and deliberately not clipped.
- `evidence` includes distinct reciprocal matches, consistent inlier count, median and maximum geometric residual in reference working pixels, query inlier-hull fraction and occupied 4×4 grid cells. The observed correspondence list contains at most one actual inlier per query grid cell, not invented points or all feature descriptors.
- Pixel evidence compares the warped reference and query after fixed local smoothing. Coverage is the fraction of the two-pixel-trimmed query interior actually sampled, mean RGB error averages per-pixel mean absolute channel differences, and a grid check plus edge-pixel error check restrict localized or sparse agreements. A passing result does not prove every pixel is unchanged.

If a query passes the existing match checks but two distinct exact copies are found in the native RGB reference, the result abstains with `reason: exact_duplicate_placement` and `exact_duplicate_boxes` (two half-open original-reference pixel rectangles). This additional check also applies to comparison. It runs only when both decoded rasters are at native working size; it does not resample, search rotated/scaled alternatives, or compare against a white alpha canvas. Exact full RGB equality is required, not a local color similarity guess. It stops at two witnesses or bounded row/full-pixel work limits; if the limits are reached without two witnesses, the earlier bounded matching result is retained. Lack of duplicate evidence still does not establish uniqueness.

## Limits

This is an experimental local appearance locator using the existing OpenCV SIFT and constrained robust-fit primitives, not semantic recognition or proof of origin. It may miss small, heavily compressed, lightly textured, sparse, periodic or near-duplicate crops. Competing plausible placements are checked only among a bounded set of descriptor candidates, not by exhaustive search. Crops with perspective distortion, reflections, substantial edits, pasted borders or partly unmatched query content are outside the supported contract. A mapping can still survive small edits. Never use it to infer identity or provenance; a returned placement does not prove uniqueness.

In a source-disjoint confirmation split of controlled transformations of publicly licensed originals and generated interface illustrations, it located 48/54 positive pairs and abstained on all 17 negative controls. Photos were 23/23; charts were 9/14, diagrams 9/10 and synthetic interfaces 7/7. This measures a constrained transformation task, not general image understanding or a population false-positive rate. The [full experiment](../../benchmark/image_relation/README.md) gives exact sources, failed cases, a simpler whole-image hash control and reproducible scores.

Nonidentity EXIF-oriented TIFF is rejected before pairwise encoded-coordinate measurement, because the decoder applies its transform. Supply an explicit raster with the intended orientation first; ordinary TIFF and the former JPEG/PNG encoded-coordinate behavior are unchanged.

For animated GIF, APNG and WebP, this legacy pairwise operation continues to use decoder frame zero only. JSON and text identify the selected source frame (or uncertain GIF animation status); no whole-animation comparison is implied. For later frames, explicitly extract or provide a still raster.
