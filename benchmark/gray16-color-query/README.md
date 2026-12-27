# A grayscale PNG16 color query must not clip to white

**Fixed in 0.32.1:** the exact native color-region query now uses the same opaque grayscale PNG16 sample reduction as full extraction and crops. The earlier 0.31.1 correction fixed descriptors, but this separate single-image query still used Pillow's ordinary integer-to-RGB conversion, which clips values above 255.

On an actual 1024×1024 CC0 [Worn Brick Wall displacement map](https://polyhaven.com/a/worn_brick_wall), the white query used to report every pixel white. The corrected result is zero.

```sh
blindsight worn_brick_wall.png --measure-color '#ffffff' -f json
```

```json
{"status":"no_match","matched_pixels":0,"components":0,"eligible_components":0,"regions_complete":true,"regions":[]}
```

That is a shortened actual result: **zero matching RGB8 proxy pixels**, not proof of absent white objects, physical height or actual displayed whiteness. The same original sample maps to the same code everywhere: 0→0, 32768→128, 65535→255. No gamma, ICC or observed-range normalization is applied. A known color and measured component geometry remain separate from semantic meaning.

## Actual results

The [frozen protocol](PROTOCOL.md) selected 28 inputs and 357 requests before modifying code. Two new licensed Poly Haven assets (Amal Kumar's Worn Brick Wall opaque PNG16 and Dimitrios Savva/Rob Tuytel's Brick Wall 001 grayscale-alpha PNG16) and five exact prior actual regressions cover photographed displacement maps, untagged archival Linotype graphics and unaffected gray8/alpha. The published Rock Path source has sRGB/gAMA/cHRM tags, Dirt and Worn Brick Wall have eXIf but no color-profile tags, and Linotype is untagged. See the source URLs, credits, rights, metadata and hashes in the [frozen manifest](frozen.json.gz). All five prior originals matched their earlier hashes. No third-party source raster or system profile is redistributed.

For every scoped positive, independent ImageMagick Q16 raw unsigned samples matched OpenCV unchanged-depth uint16 exactly. The independent oracle maps samples with integer `(sample + 128) // 257`, then calculates the actual per-channel mask, SciPy 8-neighbor components and half-open boxes. A measured-raster witness records the mask consumed by the existing query. Exact counts, eligible components, list cap, fraction, normalized boxes and status are all checked, not just a palette resemblance.

| Scope | Exact 0.32.0 | Exact 0.32.1 |
|---|---:|---:|
| Four actual opaque grayscale PNG16 files (six queries each) | 8/24 | 24/24 |
| Exhaustive ramp, boundary/Adam7/EXIF/gAMA-sBIT/ICC/one-pixel controls | 12/289 | 289/289 |
| **All scoped positive requests** | **20/313** | **313/313** |
| Unchanged / refusal controls | 44/44 same-build baseline | 44/44 unchanged |

The authored ramp contains all 65,536 original samples and requests each of the 256 exact output codes, plus three tolerance/all-pixel cases. Other literal controls exercise asymmetric EXIF6 (native dimensions unchanged), Adam7, tagged gamma/sBIT and a valid local Gray.icc profile (stored profile SHA256 in manifest; no conversion), and nearest-code boundaries. Four key/CRC malformed requests keep their exact errors; high-depth RGB/alpha PNG, actual grayscale-alpha, low-depth/native JPEG/GIF/WebP and unsupported TIFF/BMP, one-frame APNG and existing image cap remain unchanged. Pillow 13.0.0 and Pillow 10.4.0 both reproduce all 313 exact results and all 44 same-build unchanged/refused records. Pillow 10.4 may expose PNG16 in signed I mode; the existing validated mapper handles that without wrapping unexpected samples.

Actual white-query counts:

| Published original | Before | After (independent truth) |
|---|---:|---:|
| Worn Brick Wall | 1,048,576 | 0 |
| Dirt | 1,048,576 | 0 |
| Rock Path | 1,048,576 | 0 |
| Linotype mold disk | 574,501 | 62,080 |

Nothing changes for explicit decoder-native orientation, alpha-white matte, existing 16-bit key refusal, unsupported animation, color query resource caps or display/ICC option refusal. The helper is called only in the existing nonalpha still branch after the original load and validation checks. Legacy pairwise decoding is deliberately unchanged. This is a fidelity correction to the selected sample representation, not an expansion to high-bit-depth RGB/alpha or scientific measurements.

## Costs and compatibility

Five repeats per query, one machine, one OpenCV thread, full native file load + conversion + CCL:

| Input / query | Before ms (median) | After ms (median) | Before → after compact JSON bytes |
|---|---:|---:|---:|
| Worn Brick Wall / white | 394.11 | 59.12 | 428 → 350 |
| Worn Brick Wall / gray128 | 51.47 | 60.66 | 350 → 4,822 |
| Rock Path / white | 375.71 | 52.00 | 428 → 350 |
| Rock Path / gray128 | 42.65 | 51.90 | 350 → 421 |
| Linotype / white | 192.57 | 30.22 | 437 → 420 |
| Linotype / gray128 | 22.40 | 30.09 | 348 → 421 |

The white case is faster because it no longer processes a giant incorrect white component; gray queries can take more time and return more data because they now measure actual matches. These are different masks/CCL workloads, **not a universal speed improvement or equivalent-computation benchmark**. Process peak RSS in these six samples is 159,432 KiB before and 160,488 KiB after; no universal memory guarantee. Complete timings and gzip sizes: [base](cost-base.json), [candidate](cost-candidate.json).

Full suite **1,638 passed, 14 warnings**. Actual installed base fails the two new accuracy tests and passes the keyed refusal; candidate focused 47/47. Installed Python/CLI/MCP verification: 24 exact CLI JSON/text and six refusals; four actual MCP modes each give 12 exact JSON replies and six refusals (ordinary text 12 exact, strict explicit text 12 refused), using the original schemas. Older Pillow10.4 installed CLI10 and MCP10 exact, two tRNS refusals. All 14 prior full/crop-source CLI descriptors, four selected native crops, two pairwise results, 236 historical geometry and eight historical descriptor payloads exact.

The earlier native-color study has 32 frozen query records. We reacquired all ten originals, but the Census source changed from SHA256 `8cd7d0bee8ca2bc8763a946de3e9f4d1b4a7795059e3bb0e60ede388b92e2cbd` to `3df3e863dc566cf4e6d255a417d7984472592800c283f2a97f7c74407602b4e5`. Its two poverty chart requests are excluded, not re-scored. The remaining 30 exact source/raster/record cases rebuilt and replayed byte-equivalent archived data. [Verification](verification.json) and [older Pillow](verification10.json). Both wheels have 49 entries, only version, color query, METADATA and RECORD differ. Pre-pin compressed wheel 158,752→158,848 bytes, no dependency additions.

## Why not add automatic margin detection?

Prior [padding bounds](../padding-bounds/README.md) and [canvas color](../canvas-color-evidence/README.md) studies already showed that inferred border masks can remove one-pixel marks and valid same-colored artwork; even identical raster bytes cannot establish intended trim versus intentional framing. For a caller-defined safety band, `inspect_region` already returns local alpha evidence for a known 4×4-or-larger crop (fully opaque images do not have an alpha field). Explicit Pillow alpha or exact color masks handle thinner strips. No new content/blank-margin detector is warranted; this separate fix makes the existing exact color query consistent with the grayscale sample contract.

## Reproduce

Use CPython 3.12, Pillow 13.0.0, OpenCV4.14.0, NumPy2.3.5, ImageMagick7.1.1-43 Q16 and SciPy for the research-only independent oracle. The local Gray.icc at `/usr/share/color/icc/Gray.icc` must match the manifest. Changed originals, profiles or reproduction environment require explicit review.

```sh
D=benchmark/gray16-color-query
python "$D/acquire.py" /tmp/raw
python "$D/freeze.py" /tmp/raw /tmp/frozen
gzip -dc "$D/frozen.json.gz" | cmp - /tmp/frozen/frozen.json
/base/bin/python "$D/measure.py" /tmp/frozen /tmp/base.json
/candidate/bin/python "$D/measure.py" /tmp/frozen /tmp/candidate.json
python "$D/compare.py" /tmp/frozen /tmp/base.json /tmp/candidate.json
```

The old color-corpus originals are listed in [its manifest](../color-region-query/manifest.json); regenerate using its `prepare.py` script, then run `verify.py /tmp/frozen /base /candidate /tmp/old-color-cases /tmp/old-color-replay.json /tmp/frozen/verification.json` with the candidate Python. Put the candidate measurement in `/tmp/frozen/candidate.json`; the separate Pillow10 environment replay creates `candidate10.json` and `base10.json`. Use `verify_old.py` with the isolated Pillow10.4 path and `cost.py` on each installed wheel. The exact raw receipts are [base13](base.json.gz), [candidate13](candidate.json.gz), [base10](base10.json.gz), [candidate10](candidate10.json.gz). Frozen manifest SHA256 `2d4c78c1f971705f4b9c2c4fb6674d0e72dab898fda6880076ce9dbae0294a36`; protocol `0c1bbb7d3a286ee8e4ace461e38cc0f1f6f9d2ecb34a4fdd8a2ad9d6983798b2`. No new runtime dependency or network operation.
