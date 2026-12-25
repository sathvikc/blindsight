# Find repeated local raster patches

Use an image crop as a query to find distinct, same-scale appearances in
another local image. For example, look for repeated file icons, diagram
symbols or a printed marker. The entire crop (including its background)
must look nearly the same.

```python
from blindsight import find_occurrences

result = find_occurrences("icon.png", "window.png")
if result["status"] == "matches":
    print([m["box_pixels"] for m in result["matches"]])
```

```sh
blindsight icon.png --find-occurrences-in window.png -f json
```

MCP: call `find_occurrences` with local `query`, `reference`, and optional
`format` ("text" or "json"). No extraction options or remote URLs.

| Result | Meaning |
|---|---|
| `matches` | These non-overlapping local candidates passed the full RGB pixel checks. |
| `no_match` | No candidate passed the fixed search. An altered or missed patch may still be present. |
| `abstain` | Low variation, unsupported input, overlapping candidates or a resource cap; no partial match list. |

Each match includes the half-open `box_pixels` [left, top, right, bottom] in
the original encoded reference, normalized `reference_bbox`, correlation,
mean absolute RGB error (0–255), fraction of pixels with any channel error
over 35, and worst mean RGB error among sixteen tiles. These are measured
quantities, not probabilities. No EXIF rotation, resizing or alpha
compositing. The search checks local peaks after correlation; it does not
certify every visually similar location or object in the image.

Only opaque still images, query sides 8–256 pixels, reference sides <=4096
pixels and <=8 million pixels. Over 1024 proposals or 128 distinct
placements abstains. Near-duplicate local maxima within two pixels are
collapsed; other overlapping placements abstain. Different backgrounds,
scale, rotation, occlusion and changed interiors can be rejected. This is
not semantic object counting, OCR, identity, or provenance. Use the
[separate strict locator](image-location.md) for a transformed single crop.

In the [frozen evaluation](../../benchmark/local-occurrences/README.md),
46/54 non-anchor real patches were found, with zero false matches on
those particular images; exact pixel equality alone recovered 43/54.
Eight missed patches remain, especially on an old scanned questionnaire.
