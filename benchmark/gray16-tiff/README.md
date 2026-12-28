# Fix: an opaque unsigned grayscale TIFF16 no longer clips to white

BlindSight 0.32.2 uses the same full-range sample mapping as PNG16 for a supported single-image TIFF with one unsigned 16-bit grayscale sample per pixel, where zero is black (MINISBLACK). Earlier versions clipped samples above 255. The original decoded samples remain available to plugins; ordinary overview and crop descriptors now use the nearest RGB8 code, `(sample + 128) // 257`.

```sh
blindsight ldem_4_uint.tif -m stats,colors -f json
```

On NASA's actual unsigned TIFF lunar displacement map, 1,036,800 white pixels became zero white pixels; the measured proxy has 150 distinct gray values instead of one. Original unsigned samples 2,243–41,008 map to codes 9–160. This is a description of the numeric **RGB8 proxy**, not the Moon's appearance, physical elevation, lighting, calibrated scientific intensity, gamma or ICC rendering. For a specific tone curve or scientific visualization, provide your own RGB8 proxy.

**What if an oriented TIFF is refused?** Some Pillow builds keep the original orientation tag after rotating the pixels; others return an unexpected raster for specific rectangular raw files. BlindSight refuses when it cannot establish the coordinate frame. The [same-file comparison on four decoder builds](../../evidence/maintenance/0.32.9/decoder-compatibility/README.md) shows both outcomes and the limits of a simple version recommendation.

## Scope

The existing Pillow decoder must retain an unsigned 16-bit mode, with matching one-sample, 16-bit MINISBLACK metadata (unsigned SampleFormat or its standard default), no extra samples/alpha or transparency, and no reported second image. This is not TIFF validation or a new decoder. Existing decoder orientation is retained exactly; no second rotation. Native BigTIFF decoding that already works may use this sample mapping, but the explicit display mode still refuses BigTIFF.

Explicit main-directory page selection still refuses TIFF16, including page zero, and the exact color-region query continues to exclude TIFF. The legacy pairwise decoder is unchanged. MINISWHITE, signed, float, RGB16, alpha layouts and multi-page default-first behavior keep their previous conversion or refusal. Explicit ICC conversion is still unsupported for TIFF, even when an embedded profile is present; default decoded mode does not use it. There is no scientific interpretation or automatic contrast adjustment.

## Frozen evidence

[Protocol](PROTOCOL.md), [sources and rights](sources.json), [frozen input and independent expected hashes](frozen.json). Before implementation, tifffile decoded the published originals and independently written literal controls; exact NumPy orientation and full-range rounding establish RGB8 truth. The real NASA unsigned array also exactly matched OpenCV's unchanged-depth decoding (raw little-endian uint16 SHA256 `d1f607e938a4a38ca06fe4b81be98ba9cda410f1598b1a1177bf096a163a6a1b`). The tested real positive is one source, not an adoption sample across all TIFF families.

| Cases | Prior exact native / working RGB | Corrected exact native / working RGB |
|---|---:|---:|
| Published NASA unsigned map | 0/1 | 1/1 |
| Endian/compression full-code ramps | 0/8 | 8/8 |
| Asymmetric orientations 1–8 | 0/8 | 8/8 |
| Native ICC-tagged, one-pixel, BigTIFF | 0/3 | 3/3 |

On **both Pillow 13.0 and 10.4**, all 20 positives had exact retained sample arrays in the decoder coordinate frame, full RGB8 and working RGB pixels, and the four selected module objects (stats, colors, structure, indexed color) matched a separately generated RGB8 PNG. All 37 supported native/display crops had exact pixel boxes and matching module objects. The BigTIFF display crop/overview refusal was unchanged. Some raw rectangular TIFF orientation 5–8 cases differ by Pillow build; the focused tests preserve existing refusal if decoder geometry is unverifiable and test the separately verified compressed path. No new orientation behavior is inferred.

Fourteen untouched/refusal controls include five published others (NASA float map; LOC archival gray8; plant workshop gray8, RGB8 and float stack), and authored MINISWHITE (raw/Deflate), signed, float, RGB16, alpha16, gray8, multi-page and truncated. Every context, descriptor, explicit page/ICC and color-query outcome matches its baseline. All 34 legacy pairwise decoded working outputs or errors match. The two TIFF16 controls in the earlier PNG16 study now intentionally change; the frozen earlier study remains historical. The literal ramp covers all 65,536 codes. ICC tag data is from local system Gray.icc (SHA256 `4704d77882a57dc9631d300a75c33951293cb938984abef6077f0b5bef8dfb1e`, not redistributed); the source profile's presence does not alter the rule.

Additional independent plant x-ray microtomography originals described as uint16 in [Suuronen et al. (CC BY 2.0)](https://doi.org/10.1186/1746-4811-9-11) were attempted but publisher/BioStudies returned HTTP503 and PMC returned HTML, not TIFF. They were excluded, not silently replaced. The retrieved Zenodo workshop samples are actual different formats confirmed by tifffile, not additional positive evidence. No source image or profile bytes are distributed.

### Cost

The NASA four-module compact JSON evidence increased from 1,687 to 2,472 bytes as useful variation reappeared. The mapping needs an additional full-resolution RGB8 proxy and lookup, not more source decoding. [Cold-process cost](cost.json) includes context preparation only; runs occurred while other verification processes were active, so timing is noisy and not a speed claim. Peak RSS medians were 96,028 → 98,960 KiB. No model/token measurement or general memory guarantee.

## Reproduce

Python 3.12, NumPy 2.5.5, tifffile 2026.12.12 and imagecodecs (benchmark-only), Pillow 13.0 or 10.4, configured OpenCV. Obtain exact sources using the listed URLs and verify hashes (no script downloads anything); install the same local Gray.icc used in previous benchmark. For historical truth use the exact prior commit 3ad67d3af58c81788e914fa71b4edd1503d53651.

```sh
p=benchmark/gray16-tiff
python "$p/freeze.py" /tmp/originals /tmp/controls > /tmp/frozen.json
cmp "$p/frozen.json" /tmp/frozen.json
python "$p/measure.py" /tmp/originals /tmp/controls > /tmp/candidate.json
# Run measure.py separately with the prior installed runtime for /tmp/base.json.
python "$p/verify.py" /tmp/base.json /tmp/candidate.json
```

[Base13](base13.json.gz), [candidate13](candidate13.json.gz), [base10.4](base104.json.gz), [candidate10.4](candidate104.json.gz). Timing fields are observational only; `verify.py` checks the measured image and output contracts. Frozen manifest SHA256 `063e29e6ad7088743e9b6762bcb07eccaa6e1eaec09fafff84896636d29c4d9d`; protocol `94ab047af36abea9cbec136ca07176f320b2d293ecabeeee8495d6aa8df4a04a`.


## Installed verification

[Installed current wheel](installed.json): 20 exact Python/CLI overviews, 37 exact crops, 228 successful MCP objects across two older revisions and modern normal/strict modes, 57 strict schema validations, 164 explicit error responses, three text responses, 12 unchanged CLI controls, three previous default JSON/text examples, 236 archived geometry and eight archived descriptors unchanged. [Pillow 10.4 installed wheel](installed104.json): eight overviews and 16 actual MCP responses. The broader older-decoder focused suite passed 743 tests. Both fresh wheels have 49 members; 44 byte-identical, with changes only to context, crop handling, version, METADATA and RECORD. Pre-pin-refresh wheel size 158,874 → 159,198 bytes; no dependency change.
