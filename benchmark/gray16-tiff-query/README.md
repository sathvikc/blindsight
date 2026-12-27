# Direct TIFF16 color queries: keep the refusal

**Decision (0.32.7, no product change):** an ordinary native grayscale TIFF16 overview already maps supported retained unsigned samples to RGB8. It would be useful to query that same image directly without a proxy. The minimal decoder-native query matched the valid images, but it also measured a deliberately corrupt strip that pointed into its directory table. Do not support direct TIFF queries on that evidence. Use an explicit verified local proxy for now.

## Real results

The [frozen protocol](PROTOCOL.md) and [source/answer manifest](frozen.json.gz) (SHA-256 `2b95aff06427ed75c74d7dbf1367959055e24db28083868d310866cad0ecd0f3`) cover 44 files and 487 requests. Three real positive sources are two newly tested, independently published Sentinel-2 subsets from the same mission (Thomas Burns Botchwey's [Easy-EO B04](https://zenodo.org/records/21917533), Apache Sedona's [Sentinel-2 tile](https://apache.googlesource.com/sedona-testing/+/e507cd5b594e2f2b8b4fda568b5ece478490c3dd/data/raster/README.md)) and the previously used NASA SVS [lunar displacement map](https://science.nasa.gov/svs/cgi-moon-kit/). Their dimensions, precise original bytes and credits are in the manifest. Two Sentinel scenes are not three independent missions or broad cross-domain evidence. The actual USGS Landsat tile in the same Sedona source is float32, not eligible. No original image is redistributed.

Independent tifffile samples equal OpenCV unchanged-depth samples on all three real positives. Map unsigned samples with nearest full-range integer reduction `(sample + 128) // 257` and measure with an independent SciPy eight-neighbor mask/component oracle. This is decoded native RGB8 evidence, not recovery of original values, reflectance, elevation, gamma/profile-managed appearance, geographic area or semantic content.

| Scope (each Pillow build) | Existing direct | Research prototype | Existing query on explicit PNG proxy |
|---|---:|---:|---:|
| 3 real positives, 21 fixed requests | all abstain | 21/21 exact | 21/21 exact |
| 10 authored positive inputs, 323 requests | all abstain | 323/323 exact | 323/323 exact |
| 125 negative requests | no measurements | 124 refused; **1 incorrect accepted** | not applicable |
| 3 resource-cap controls | no measurements | 3 abstain | not applicable |
| 15 prior-format controls | unchanged runner only | not attempted | not applicable |

These observations reproduce on Pillow 13.0.0 and 10.4.0. For the valid results the prototype matched every frozen per-pixel mask, count, region status, eligible-component count and normalized/native half-open box; the emitted proxy query fields matched the same exact oracle (including the cap with all boxes withheld). The prototype is not an installed API, and its partial internal result is not the same envelope as the public query.

An actual example: B04 `#080808`, tolerance 2, minimum 4 reports 424,997 matching RGB8 pixels, 1,612 components, 628 eligible; status `component_cap`, no boxes. The actual lunar map `#282828`, tolerance 4, minimum 16 reports 27,694 matching pixels, 525 components, 111 eligible, complete boxes. Neither says what those pixels mean.

## Why the tempting shortcut fails

A little-endian 16 × 9 literal control has IFD0 interval [8,182) and three 96-byte raw strips at 240, 336, 432. Replacing just the first strip offset with 8 overlaps [8,104) with the directory itself. The bounded classic IFD0 orientation check, terminal raw next pointer, unique tags and matching metadata do not catch it. Both Pillow versions and the prototype return a seemingly valid white query: 24 pixels in six components, versus the valid source's 36 in nine. The protocol demands a refusal for the altered file, not a corrected count. No claims about arbitrary corrupt inputs can be inferred from these controls.

Reusing the existing preflight for explicit TIFF page selection also does not solve this: it refuses all three real positives. The NASA file has an unsupported DocumentName tag; both Sentinel files have tiled rasters, GeoTIFF and GDAL tags. The strict parser also currently excludes 16-bit sample layouts. Supporting these real sources would require meaningful widening of the already safety-sensitive directory/interval/tiling contract, beyond this narrow convenience and the current evidence. No new parser, broadened format, version, package or public docs change is warranted.

## A practical recipe for an independently trusted source

Only use this for an explicitly chosen, independently verified, opaque unsigned 16-bit MINISBLACK, identity-oriented single raster. The example assumes those facts are established, not that a few decoder metadata fields make every TIFF safe. Do not use this as an untrusted-file validator. tifffile is an optional caller tool here, not a BlindSight dependency; a valid tagged source is treated as sample values, not an ICC/color-managed view.

```python
import numpy as np
import tifffile
from PIL import Image
from blindsight import measure_color_regions

# Trusted, previously verified native raster (not arbitrary TIFF input).
samples = tifffile.imread("moon.tif")
assert samples.dtype.kind == "u" and samples.dtype.itemsize == 2
assert samples.ndim == 2
gray = ((samples.astype(np.uint32) + 128) // 257).astype(np.uint8)
Image.fromarray(gray).save("moon-proxy.png")

r = measure_color_regions("moon-proxy.png", "#282828",
                          tolerance=4, min_pixels=16)
print(r["matched_pixels"], r["eligible_components"])
# 27694 111  (exact NASA source identified above)
```

```sh
blindsight moon-proxy.png --measure-color '#282828' --color-tolerance 4 --color-min-pixels 16 -f json
```

Use the proxy's local coordinates. For the exact identity-oriented input and pointwise mapping in this study, those coordinates match the corresponding source samples. No such guarantee is made for an arbitrarily converted image, other TIFF layouts, pages or transformations. Store/reuse the explicit proxy if measuring repeatedly. No automatic reads/downloads or additional installation are introduced by BlindSight.

## Cost and reproduction

One machine, five runs per real input, OpenCV single-thread, fixed `#080808` tolerance2 minimum4. Median prototype direct versus trusted one-off conversion (including local PNG encode) plus existing query, Pillow13: Easy-EO 23.72 versus 102.13 ms; Sedona 5.47 versus 19.67 ms; NASA 10.46 versus 145.24 ms. Cached proxy query medians were 15.25, 2.98 and 13.62 ms respectively. PNG proxies are 220,996, 39,786 and 416,905 bytes, compared to original TIFFs 1,553,010, 322,188 and 2,076,866 bytes. Combined measurement processes peaked at 148,912 KiB (Pillow13) and 150,140 KiB (10.4); those are process-wide measurements, not an isolated memory delta. No universal speed or size ranking; the prototype does less defensive work than a valid product would need. Raw receipts include a partial prototype JSON byte count, which is not comparable to the full public envelope; not used as a transport claim.

Use the exact source files/hash manifest in a temporary research directory, CPython3.12, numpy2.5.5, OpenCV4.14.0.94, tifffile2026.12.12, imagecodecs2026.11.11, SciPy1.18.1. Freeze with `freeze.py DIRECTORY` only when reproducing the original fixed inputs; compare the manifest hash, never silently replace it. Run `probe.py DIRECTORY OUTPUT.json.gz` from outside the repo with the approved installed 0.32.7 wheel; raw receipts [Pillow13](probe13.json.gz) and [Pillow10.4](probe104.json.gz). Clock timings vary; exact truth assertions are the gate. `verify_transport.py ENV DIRECTORY OUTPUT.json` replays the actual installed Python/CLI and old/modern MCP JSON calls (including native structured mode), not the rejected prototype.

[Installed receipts](transport13.json.gz) and [older Pillow](transport104.json.gz) are byte-equivalent after decompression: per build, 18 exact Python/CLI JSON checks and 72 exact MCP replies across four negotiated modes. The original TIFF request abstains, and the explicit proxy returns the frozen result. The unchanged full suite passed **1,736 tests, 13 warnings**. A fresh wheel has all 49 original member names and contents byte-identical, 159,996 bytes before and after (ZIP container timestamps differ). Research files are not packaged. [Verification](verification.json).
