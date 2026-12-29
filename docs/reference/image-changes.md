# Compare localized appearance changes

Use this opt-in operation when you already have a reference image and a cropped, resized or rotated version, and want to locate **salient observed local differences**. It is separate from the strict [image locator](image-location.md) and does not run during ordinary extraction.

```python
from blindsight import compare_images

result = compare_images("query.jpg", "reference.jpg")
if result["status"] == "compared":
    for region in result["regions"]:
        print(region["query_bbox"], region["reference_quad"])
else:
    print(result["reason"])  # no supported comparison
```

```bash
blindsight query.jpg --compare-to reference.jpg --format json
```

MCP tool `compare_images` accepts `{"query":"/local/query.jpg","reference":"/local/reference.jpg","format":"json"}`. Both files must exist locally. The text result lists checked and excluded area, region count, normalized query boxes and corresponding reference quadrilaterals. Use the JSON for exact residual data.

Already know both images share the same native coordinates? Use [exact pixel changes](pixel-changes.md) to count every changed decoded RGB8 pixel without attempting alignment.

A successful comparison and one of its emitted query boxes can be passed directly to [map_region](region-mapping.md) to prepare a conservative follow-up crop in the reference.

## Read the result

- `status: compared` means the comparison found supported positioning and checked an interior portion of the query. It does not certify matching or changed content everywhere.
- `status: abstain` means insufficient evidence to compare. No change regions are emitted; the nested `location` result explains a rejected alignment. `location.method` identifies this distinct alignment contract.
- `location.query_to_reference` maps normalized encoded-image coordinates as in [image location](image-location.md). The comparison uses the same similarity fit and alternative-placement checks. It may permit locally disagreeing pixels that the strict locator refuses: `location.evidence.pixels.excluded_fraction` and `excluded_regions` state what was excluded while checking the alignment. At most 7.5% of working area may be omitted; remaining pixels must pass broad, edge and grid agreement. The subsequent residual measurement includes those observed regions.
- `checked_query_fraction` is the fraction of query working pixels for which the residual could be checked, excluding border neighborhoods. It is separate from alignment's excluded fraction. The 1200-pixel analysis side limit means all pixels and effects may not be inspected at full original resolution.
- `regions` lists connected, salient residual regions ordered by sampled area (largest first), at most 32. `region_count` counts all qualifying components and `regions_truncated` states whether some were omitted. A query box uses normalized half-open image edges `[x0,y0,x1,y1]`. The reference quad is top-left, top-right, bottom-right, bottom-left; values are estimates. A box encloses sampled residual evidence, not a pixel-exact mask or detected object.
- `sampled_pixels`, `core_pixels`, mean and maximum local RGB residual describe the actual smoothed working raster. A witness includes a normalized query pixel center, its smoothed query and aligned reference RGB values and measured local residual. The symmetric one-pixel neighborhood residual is not simply the difference of the two displayed center colors.

Comparison uses the same additional bounded exact native RGB duplicate check as [the locator](image-location.md). If it witnesses two distinct exact translations, the location abstains with both native pixel boxes, and no change comparison is returned. No exhaustive uniqueness test or unchanged-content proof is implied.

## Limits

The comparison is experimental and tuned to conspicuous local differences. Ordinary resizing, rotation, and compression can change appearance; the algorithm suppresses many such discrepancies, and intentionally misses small, faint or thin differences. Partial content, unsupported transforms, ambiguous placement, substantial differences, poor texture, and insufficient coverage can cause abstention. It cannot infer semantic changes, whether an image was intentionally edited, authenticity, fraud, identity, or provenance. A zero-region result does **not** prove equality. Inspect the actual source pixels for critical decisions. It only accepts locally authorized files and is not designed as an untrusted remote service; the working raster cap is not a whole-request memory/time bound.

In the [frozen controlled study](../../benchmark/aligned_changes/README.md), 28/32 strongly edited pairs were localized end-to-end; 14/14 photos, 10/14 chart/diagram pairs and 4/4 generated interfaces. All nine negative controls abstained and no false region appeared on the 29 mapped benign transformations. Three benign inputs abstained. All 16 mild tints were missed even when alignment passed. These bounds describe this small controlled dataset, not a real-world forensic rate.

Nonidentity EXIF-oriented TIFF is rejected before pairwise encoded-coordinate measurement, because the decoder applies its transform. Supply an explicit raster with the intended orientation first; ordinary TIFF and the former JPEG/PNG encoded-coordinate behavior are unchanged.

For animated GIF, APNG, WebP and AVIF that the installed Pillow can decode, this legacy pairwise operation uses decoder frame zero only. JSON and text identify the selected source frame (or uncertain GIF animation status). For later frames, provide a still raster.
