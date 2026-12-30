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

Only opaque still images. For 1/2/4-bit grayscale PNG, the original transparency key is validated and expanded before checking opacity; malformed late keys are rejected. Other appearance inputs keep their prior decoder behavior. Query sides 8–256 pixels, reference sides <=4096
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


## Literal pixel matches

Choose exact mode when one channel value matters, for example verifying a known icon crop in a native screenshot. Appearance mode is still the default.

```python
result = find_occurrences("icon.png", "window.png", match_mode="exact")
if result["status"] == "complete":
    print(result["count"])  # all equal decoded pixel windows
    print([m["box_pixels"] for m in result["matches"]])
```

```sh
blindsight icon.png --find-occurrences-in window.png --occurrence-match-mode exact -f json
```

MCP: add `"match_mode": "exact"` to the same tool. Exact mode accepts only local opaque still PNG/JPEG whose decoded samples expand losslessly to RGB8. No EXIF rotation, color-profile conversion, resizing, alpha matte, or higher-depth conversion. The query sides can be 1–256 pixels; the reference sides can be at most 4096 pixels with at most 8 million pixels. Each source file is at most 32 MiB. The entire reference is checked for opacity. As in other native measurements, decoder errors may raise and these are not universal memory or decoding-time guarantees.

| Result | Meaning |
|---|---|
| `complete` | `count` is the exact number of equal-sized native pixel windows, including overlaps. Zero means no equal window in these decoded pixels. |
| `incomplete` | `verified_count_lower_bound` is the number proved so far. The total is unknown; zero does not mean absence. |
| `abstain` | The source was not measured; reason and source are reported, with no count. |

The `matches` preview lists the first 128 verified positions in row-major order (top to bottom, then left to right). Each `box_pixels` uses half-open native reference edges. `preview_truncated` means verified positions were omitted from the list, not that the count is incomplete. Counts of exact pixel windows are not counts of objects. Distinct-looking tiles may share pixels and two visually identical controls may differ by one channel value.

Exact anchor colors filter windows, then full decoded pixel equality verifies each survivor. At most 8,192 full-window checks and 16 million checked query pixels; constant-color queries use exact rectangular counts instead. `full_checks` and `checked_pixels` describe full-window verification only, not anchor or decoder work. Incomplete results keep only proved positions and never claim an exact total. See the [frozen real workflow study](../../benchmark/exact-native-occurrence/README.md) for actual screenshot matches, altered copies and adverse cases.
