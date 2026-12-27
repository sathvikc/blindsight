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
| `abstain` | Low variation, nonopaque or animated input, overlapping candidates, or a detected search limit; no partial match list. |
| Exception | Missing/nonregular paths, malformed or unsupported image data, unavailable decoder, or a decoder safety limit may raise instead of returning a result. |

Each match includes the half-open `box_pixels` [left, top, right, bottom] in
the original encoded reference, normalized `reference_bbox`, correlation,
mean absolute RGB error (0–255), fraction of pixels with any channel error
over 35, and worst mean RGB error among sixteen tiles. These are measured
quantities, not probabilities. No EXIF rotation, resizing or alpha
compositing. The search checks local peaks after correlation; it does not
certify every visually similar location or object in the image.

Only opaque still images, query sides 8–256 pixels, reference sides <=4096
pixels and <=8 million pixels. The library checks readable image dimensions
before allocating the RGB arrays for search. Pillow can raise a protective
`DecompressionBombError` while opening a very large image header, before
the library can return `input_cap`. These pixel and candidate limits bound
the search and its decoded working arrays, not compressed input bytes,
decoder work, or the time needed to parse image and frame headers. They are
not a guarantee of safety for arbitrary untrusted image files.

Over 1024 proposals or 128 distinct placements abstains. Near-duplicate local maxima within two pixels are
collapsed; other overlapping placements abstain. Different backgrounds,
scale, rotation, occlusion and changed interiors can be rejected. This is
not semantic object counting, OCR, identity, or provenance. Use the
[separate strict locator](image-location.md) for a transformed single crop.

In the [frozen evaluation](../../benchmark/local-occurrences/README.md),
46/54 non-anchor real patches were found, with zero false matches on
those particular images; exact pixel equality alone recovered 43/54.
Eight missed patches remain, especially on an old scanned questionnaire.

After the operation's own size gate, a stricter Python caller-configured
Pillow `Image.MAX_IMAGE_PIXELS` also rejects the warning range with
ValueError before BlindSight requests raster decoding. It does not change
the operation's own caps or bound work already performed by the decoder.

Nonidentity EXIF-oriented TIFF is rejected before pairwise encoded-coordinate measurement, because the decoder applies its transform. Supply an explicit raster with the intended orientation first; ordinary TIFF and the former JPEG/PNG encoded-coordinate behavior are unchanged.

GIF is checked using a bounded header-prefix probe instead of enumerating all frames. A source that cannot be established as single-frame raises an `animation_status_unknown` abstention; actual multiple-frame headers produce the existing `animated_image` abstention.

For a screenshot with several **known** rendered asset sizes, render a separate opaque template at each size and run this same-scale operation for each one. Do not merge overlapping results or turn an abstention into a complete list. In a [controlled browser study](../../benchmark/explicit-scale-occurrences/README.md), this composition recovered all 30 complete placements of six independently authored visual assets; a single resized query recovered only 18. JPEG compression caused six misses even with calibrated templates. This is a recipe using the existing API, not arbitrary multiscale recognition.
