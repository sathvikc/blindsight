# 16-bit PNG transparency keys: keep the refusal

A transparent 16-bit PNG pixel must match the entire stored sample, not just its top byte. Otherwise nearby opaque pixels can become invisible. The [PNG specification](https://www.w3.org/TR/png-3/#11tRNS) explicitly requires checking the key before reducing sample depth. That is why BlindSight has refused these images since 0.19.1.

**Decision:** keep this refusal. A caller-owned, trusted-file conversion already preserves the required mask, and the selected actual-image survey found no original keyed 16-bit example. A second decoder and more input-validation complexity are not justified by this evidence. No new runtime dependency, API, or version.

## What we tested

The [frozen protocol](PROTOCOL.md) required exact alpha and high-byte RGB on all valid keyed cases, plus real adopter evidence before changing the library. There are 37 frozen cases:

- 19 keyed: 15 literal controls and four published decoder fixtures. The latter are all one PNGSuite family (including GDAL's copy), not four independent adoption stories.
- 6 unkeyed or explicit-alpha 16-bit fixtures and 5 actual published image candidates.
- 6 malformed inputs and one oversized header, rejected by the recipe before allocation.

The actual images were selected for reported high-depth use or transparency. Their original encoded headers, not filenames/descriptions, decide the classification:

| Actual input | Source sample depth | Type | Key |
|---|---:|---|---|
| Prime Tower night photo, archived original (Clock) | 16 | RGB | None |
| Linotype mold disk filtered graphic | 16 | Grayscale | None |
| Jurassic climate visualization (Merikanto) | 8 | RGBA | None |
| Kiwiana grayscale graphic (AugurNZ) | 8 | Gray + alpha | None |
| TI-99/4 transparent photo (Tocchet22) | 8 | RGBA | None |

This is a small, selected convenience sample, not an estimate of how often keyed PNG16 occurs. The scientific visualization's source description refers to a 16-bit intermediate, not its actual exported PNG. [GDAL’s PNG driver](https://github.com/OSGeo/gdal/blob/87e38c78a33ffb8f4895aa2031b42deb0829c584/frmts/png/pngdataset.cpp) supports grayscale no-data values through tRNS, so the use case is possible; no actual non-test keyed source was established in this search. [Pinned original sources, licenses and hashes](sources.json). No image originals or third-party profiles are redistributed.

## Exact decoder results

Before testing, we froze raw 16-bit sample hashes, independent PyPNG decoding, literal truth and an explicit 8-bit proxy: take each original RGB sample's high byte (repeat grayscale into RGB), and replace zero-alpha pixels with white for the matte. This is not color management, scientific intensity normalization, or a change to BlindSight's existing unkeyed grayscale behavior.

| Method on 19 valid keyed images | Exact binary alpha | Exact white RGB proxy |
|---|---:|---:|
| Pillow naive RGBA | 7/19 | Not the tested reduction contract |
| OpenCV unchanged native alpha | 10/19 | See detailed results |
| OpenCV original samples + explicit key equality | 19/19 | 19/19 |
| ImageMagick Q16/libpng original RGBA + high-byte reduction | 19/19 | 19/19 |

OpenCV recovered all original raw sample hashes, but grayscale decoding lost the implicit alpha where the key appeared. Its manually compared mask worked, requiring separate key validation. ImageMagick decoded all opaque original samples exactly. The controls include zero/max keys, same-high-byte opaque neighbors, unused key, separate RGB channels, Adam7 interlacing, and a tagged sRGB 16-bit example. Direct BlindSight extraction and crop refused all 19 as intended; explicit ICC mode also refused all 19.

**Malformed data matters:** OpenCV and ImageMagick returned pixels for all four invalid tRNS mutations (duplicate, late, short, bad CRC). ImageMagick emitted warnings despite exiting zero. The older refusal avoids an unsupported interpretation; decoder success alone is not proof of valid input.

Detailed measurements: `freeze.json.gz` and `results.json.gz`. The separate recipe was assembled after observing decoder behavior; its replay is an engineering check on the same frozen cases, not a second independent holdout. It uses a small bounded metadata preflight and treats every decoder warning as failure. All 19 valid cases produced the exact alpha and white-matte samples; all other 18 cases refused. The 32-by-32 and smaller keyed samples took about 5–13 ms per ImageMagick decode in this run, including process launch; no performance claim for full-size images.

## Convert a trusted still PNG yourself

For a verified source where the intended output is a reduced display proxy, keep the original and write a new RGBA copy. The optional benchmark script requires ImageMagick Q16, NumPy and Pillow:

```sh
python benchmark/png16-key/convert_trusted.py original.png converted.png
blindsight converted.png -m stats,colors -f json
```

It accepts only still gray/RGB PNG16 with a single key before IDAT, caps source bytes and raster dimensions, refuses animation, partial-alpha input and malformed tested metadata, and checks exact expected output length. It removes color profiles, gamma metadata and EXIF; the resulting coordinate frame is the raw raster. **Do not use this when original scientific sample values, color-managed appearance or physical precision matter.** The script is not a full PNG validator, security sandbox, or shipped API. Use it only on trusted files you intend to convert. Decoder resource limits and rejection of diagnostics are not a security guarantee.

## Reproduce

Install the usual BlindSight test dependencies, PyPNG 0.20220715.0 and ImageMagick 7 Q16 (measured 7.1.1-43 with libpng 1.6.48). The experiment ran Pillow 13.0.0 and OpenCV 4.14.0.

```sh
study=benchmark/png16-key
python "$study/download.py" /tmp/png16-originals
python "$study/freeze.py" /tmp/png16-originals /tmp/png16-controls "$study/freeze.json"
gzip -dc "$study/freeze.json.gz" | cmp - "$study/freeze.json"
PYTHONPATH=. python "$study/measure.py" /tmp/png16-originals /tmp/png16-controls /tmp/png16-results.json
python "$study/verify_recipe.py" /tmp/png16-originals /tmp/png16-controls /tmp/png16-recipe.json
```

The frozen manifest is deterministic in the tested environment; decoder timing and diagnostic text can differ. [Recipe results](recipe-results.json) retain exact accept/refuse outcomes. Production behavior remains unchanged.

The fresh package's 47 wheel records matched the prior 0.29.0 package byte for byte. All 1,479 tests passed. Installed Python/CLI overviews matched for all 19 converted inputs; 18 crop results matched independent white-pixel crops (the three-pixel-wide unused-key input is below the existing 4×4 crop minimum). Normal and strict MCP returned 74 converted results and 76 direct-original refusals. Historical replay matched 236 geometry and eight descriptor objects; the 74 earlier alpha archive receipts also remain consistent. [Verification receipt](verification.json).
