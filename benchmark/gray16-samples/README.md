# Fix: grayscale PNG16 no longer clips to white

A normal 16-bit grayscale PNG can have samples from 0 to 65,535. Pillow's generic integer-to-RGB conversion clips values over 255. Earlier BlindSight versions therefore described several actual grayscale images as bright, almost entirely white, even though their decoded data contained substantial variation.

**0.31.1 fixes this for opaque still grayscale PNG16.** The existing default decoded mode now maps the full stored range to 8 bits using `(sample + 128) // 257`: 0 becomes 0, 32,768 becomes 128, 65,535 becomes 255. The same mapping is used for the full raster, native crops, and explicitly oriented crops. A native crop maps only its decoded rectangle. No option or dependency is needed.

```sh
blindsight displacement.png -m stats,colors -f json
```

This is an encoded-sample proxy, not a measurement of physical height, luminance, HDR tone mapping, gamma correction or color-managed display. Original decoded samples remain available in the source image for plugins. The full image is still decoded under the existing pixel cap; the usual working-side resize remains. 16-bit PNG transparency keys and explicit ICC conversion on PNG16 remain refused. Other high-depth inputs (RGB/alpha PNG, APNG, TIFF) and pairwise decoding keep their previous behavior.

## Evidence

The [protocol](PROTOCOL.md) and [frozen source sample hashes](frozen.json) were fixed before comparing application output. Four new source assets: three CC0 photographed material displacement maps from Poly Haven (separate artists), plus a CC0 20.6 MP film scanner original. A previously tested public-domain Linotype graphic is a regression, not new independent evidence. Two other published raster files were unchanged-format controls. Five literal positive cases include all 65,536 samples, Adam7, asymmetric EXIF orientation, gamma/sBIT metadata and one pixel. Nine unchanged-format and five refusal controls include RGB and alpha PNG16, gray8, both TIFF byte orders, single-frame APNG, 16-bit keys, a late key, bad IHDR CRC and the existing oversized-image refusal.

| Published actual input | Old white pixels | Fixed white pixels | Old → fixed distinct gray codes |
|---|---:|---:|---:|
| Dirt (Poly Haven) | 100% | 0% | 1 → 244 |
| Rock Path (Poly Haven) | 100% | 0% | 1 → 248 |
| Rock Face (Poly Haven) | 99.999905% | 0% | 2 → 253 |
| Tri-X film grain scan | 99.999859% | 0% | 30 → 202 |
| Linotype graphic (prior regression) | 99.989731% | 10.80479% | 46 → 256 |

The new source cases each had more than 99.5% of pixels wrong by at least 32 gray codes before correction. The film scan's encoded-sample descriptor changed from bright to dark; the three displacement maps changed from bright to mid. These are properties of the numeric proxy, not claims about the real objects or color-managed image appearance.

All ten positive cases matched the exact independent 16-bit reference followed by the declared nearest-code rounding. OpenCV unchanged-depth pixels matched the frozen ImageMagick Q16/libpng original-sample hash in all ten; both libraries' direct 8-bit export differed from the selected rounding rule by no more than one code. Neither was required to implement the same rounding. The old clipping error reached 254 codes.

The corrected working RGB raster and all four selected module objects (stats, colors, structure, indexed color) matched an independent mapped RGB8 copy on 10/10 cases; 9 native crops plus the rotated display crop matched all four modules and exact crop boxes. One pixel is too small for the existing crop minimum. All nine unchanged-format controls matched their previous full/working RGB and module hashes, all five refusals matched their prior error type and message, and all 19 accepted cases retained the old pairwise working RGB hash. Explicit ICC still refused all ten positives. The output is not claimed to resolve unrelated decoding limitations.

[Base measurements](base.json) and [candidate measurements](candidate.json) retain per-case comparisons and descriptor sizes (four selected modules; e.g. dirt 1,781 → 2,471 compact JSON bytes; film 1,775 → 2,530). The newly visible detail costs extra evidence bytes.

Fresh-process context-only medians, three local runs each ([raw receipt](cost.json)):

| File | Old → new seconds | Old → new peak RSS MiB |
|---|---:|---:|
| 1 MP Dirt | 0.059 → 0.062 | 144.5 → 146.7 |
| 20.6 MP film | 0.754 → 0.873 | 250.1 → 287.9 |

This measures the existing working context, not the whole descriptor pipeline. The conversion requires additional bounded source-sample memory and time on the large file. No speed or general memory guarantee.

## Sources and replay

- [Dirt](https://polyhaven.com/a/dirt), Charlotte Baglioni; [Rock Path](https://polyhaven.com/a/rock_path), Amal Kumar; [Rock Face](https://polyhaven.com/a/rock_face), Dario Barresi and Greg Zaal; [Ground Grey](https://polyhaven.com/a/ground_grey), Rob Tuytel. Poly Haven [CC0 license](https://polyhaven.com/license). Ground Grey is a grayscale-alpha negative control.
- [Tri-X film scan](https://commons.wikimedia.org/wiki/File:Tri-x_400_grain1.png), Wiley.andrew.r, CC0. Tagged source; default decoded sample mapping deliberately does not use the embedded profile.
- [Linotype distributor](https://commons.wikimedia.org/wiki/File:Linotype_distributor.png) (8-bit) and [mold disk](https://commons.wikimedia.org/wiki/File:Linotype_mold_disk_(halftone_FFT_filter_version).png) (16-bit; earlier regression), scanned/cleaned by Paul Koning, US public domain.
- [W3C PNG Third Edition §§12.4, 13.12](https://www.w3.org/TR/png-3/), sample-depth scaling guidance. This proxy is an explicit rounding choice, not a demand that every display decoder match it.

Exact original bytes and metadata are pinned; no source images or profile bytes are redistributed. Replay locally with ImageMagick 7 Q16/libpng, Pillow 13.0.0, NumPy 2.3.5 and OpenCV 4.14.0. A changed asset must fail verification, not be silently substituted.

```sh
study=benchmark/gray16-samples
python "$study/download.py" /tmp/gray16
python "$study/freeze.py" /tmp/gray16 /tmp/gray16/frozen.json
cmp "$study/frozen.json" /tmp/gray16/frozen.json
OMP_THREAD_LIMIT=1 python "$study/measure.py" /tmp/gray16/images /tmp/gray16/results.json candidate
```

Use the exact parent runtime 0.31.0 with phase `base` to reproduce the old results; time/RSS may vary. The original protocol SHA256 is `656d56f4b1655c25751f4524f213c58b828a859a06a9937d5a944f3413157a70`; frozen manifest SHA256 `898be6aa60811f3f7cefcd94f6edc605c21effce9446273c56955d3294db7b28`. No tuning after the holdout was required.

## Verification

The current Pillow 13.0.0 suite passed 1,552 tests (14 warnings). On Pillow 10.4.0, the focused grayscale, alpha-precision, alpha-view and ICC suites passed 680 tests (2 warnings). Exactly one older legacy-grayscale assertion was intentionally corrected to expect the new sample mapping, while retaining the original pairwise and opaque-RGB16 assertions. A separate regenerated frozen manifest was byte-identical. The earlier 74 stored alpha source/reference/mutant receipts remain byte-consistent with their prior archive (this archive check is not a fresh source-image replay).

[Installed wheel receipt](installed.json): 10 fixed Python/CLI overviews, 10 independently checked native/display crops and one display overview; 9 unchanged CLI outputs and 3 earlier default JSON/text examples exact. Normal and strict MCP returned 42 successful objects, 20 refusal responses and 3 text outputs; all 21 strict structured results passed their schemas. The 236 historical geometry and 8 historical descriptor receipts replayed exactly. The built candidate wheel retained 44/49 identical entries; the three changed Python entries are the version, shared context and MCP crop path, plus package metadata and RECORD. Before the README link-pin refresh, compressed wheel size was 156,718 → 157,445 bytes; only packaging metadata changes in the final pin refresh.
