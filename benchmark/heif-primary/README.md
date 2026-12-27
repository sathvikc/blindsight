# HEIF/HEIC: choose a primary before measuring

BlindSight does not install or register an HEIF decoder. In 0.31.2, manually registering one could make a HEIC file open through the generic Pillow path, but its descriptor could mislabel transformed decoder pixels as stored-image coordinates. **0.31.3 refuses direct HEIF/HEIC even if a third-party decoder has been registered.** This is a compatibility correction for those callers, not new decoder support. Regular installations already refused to open these images.

A useful alternative is to choose a primary on your own computer and save a static decoded PNG. No extra BlindSight dependency is required.

## Local recipe

Install the optional decoder yourself in a separate virtual environment, if you want it. The tested version was pillow-heif 1.9.0 (libheif 1.23.7, libde265 1.1.3) with Pillow 13.0.0 on Linux x86-64.

```sh
python -m pip install pillow-heif==1.9.0
python benchmark/heif-primary/primary_proxy.py camera.heic camera-proxy.png
blindsight camera-proxy.png -m stats,colors -f json
```

[The small script](primary_proxy.py) checks the decoder-selected primary, caps local files at 64 MiB and rasters at 32 megapixels, retains 8-bit RGB or RGBA pixels, and writes a new PNG without copying metadata. It refuses a decoder-reported collection/sequence by default. Use `--allow-collection-primary-only` only if you intend to convert the selected primary or cover, not the full collection or sequence. It never overwrites an output file. You can also call `convert(source, destination)` in Python. CLI and MCP then use the ordinary PNG, not the original HEIF.

The returned receipt includes the decoder-selected top-level index, reported count and actual decoded dimensions. The count is not every container item; hidden auxiliary images and sequence tracks may not be exposed. The proxy's coordinates belong to the transformed raster. No second EXIF rotation is applied. Original bit depth, ICC profile, HDR, depth maps, thumbnails, auxiliary images and metadata are not preserved. The 8-bit result is not color-managed sRGB or an HDR tone-mapped display. This recipe is for trusted local files, not a full format validator or decoder security sandbox. The source remains intact.

## Why direct registration is not a trustworthy geometry contract

The [pillow-heif plugin implementation](https://pillow-heif.readthedocs.io/en/stable/_modules/pillow_heif/as_plugin.html) opens the primary item, which need not be index zero, and uses libheif's transformed pixels. Its [orientation notes](https://pillow-heif.readthedocs.io/en/stable/workaround-orientation.html) describe EXIF normalization. The existing BlindSight geometry interface promises encoded coordinates for direct pairwise operations; claiming an identity transform after a decoder has rotated or mirrored a HEIF is wrong.

The [frozen protocol](PROTOCOL.md) selected 29 files: five original public camera photographs from three contributors; 23 published CC0 chart controls; and one local three-color collection with the second image primary. [Exact source and reference hashes](frozen.json). No camera images, raw metadata, GPS locations or profile bytes are redistributed.

- All five original camera images decoded pixel-exactly against ImageMagick's HEIC wrapper (ImageMagick 7.1.1-43 Q16/libheif 1.23.6). This is a different wrapper/build in the same libheif family, not a fully independent HEVC codec.
- On all seven nonidentity orientation controls, the independent declared stored transform and upright reference disagree with the old BlindSight label `encoded-image-normalized`/identity; orientation 5–8 stored 800×1200, decoded 1200×800. The decoder's `original_orientation` was 2–8, then normalized EXIF was 1. Actual rotated camera images showed the same pattern. This is a coordinate-label bug, not evidence that the decoded image itself was upside down.
- Published burst: four top-level images, selected index 2. Literal collection: three images, selected index 1, decoded green exactly (10,240,10). The old descriptor has no primary/frame scope in either. ImageMagick's primary-only flag did not produce a single named output for these two files; the frozen `reference_refused` means primary-reference unavailable in that case, not decoder failure (zero exit, no diagnostic). The declared published primary index and literal color are separate evidence.
- Published sequence: 24-frame track, but Pillow-heif exposed one top-level cover, MIME `image/heif-sequence`. Default recipe rejects it; explicit primary-only conversion preserves the cover, not the track.
- Direct OCR on the public basic chart was unavailable, whereas the proxy's OCR was available. This is not a recognition accuracy score.

Thus the runtime correction fails closed for recognized HEIF/HEIC decoder formats before pixel loading in the shared extraction/crop and encoded-pairwise paths. The existing color-region query still abstains on unsupported format. A real JPEG with a .heic suffix remains a JPEG; a HEIF with a .jpg suffix refuses. No filename guess, new source schema or parser. Explicit display, ICC and later-frame options remain unsupported.

## Proxy measurements

26/29 inputs produced exact decoded RGBA proxies. Both malformed files and the JPEG with a HEIC filename were refused by the recipe. The two multi-image collections and sequence cover required explicit collection-primary opt-in. 24 of the 26 had single-image independent reference output; 22 matched it exactly, and all 24 matched alpha exactly. The two 10-bit P3/PQ controls had respectively 0.323/0.269 RGB mean absolute channel error (maximum 3/2 codes) against the Q16 wrapper's 8-bit export, not a colorimetric comparison. The explicit alpha chart preserved 786,936 transparent, 230,970 partial and 422,094 opaque pixels.

All 26 accepted proxies reproduced their exact decoder RGBA bytes, working RGB, and the four measured module objects (stats, colors, structure, indexed color); 26 corresponding native crop boxes and module sets matched the old direct **pixel** evidence. That agreement does not validate the old encoded-coordinate label. This baseline comparison used the unchanged 0.31.2 runtime. [Full per-file results](results.json).

| Original public camera image | HEIF bytes | Decoded PNG proxy bytes |
|---|---:|---:|
| Sewing threads (Samsung A32) | 1,595,244 | 10,375,317 |
| Soundboard (Samsung A32) | 1,220,221 | 9,522,476 |
| Classic car (iPhone 12 Pro) | 1,960,764 | 10,564,077 |
| Old safe wall (iPhone 12 Pro) | 2,832,865 | 15,655,222 |
| Flower (iPhone 11 family) | 833,284 | 7,777,972 |

Median of three local fresh-process runs in [cost.json](cost.json), using 0.31.2 for the old direct comparison: 12 MP Sewing threads direct stats 1.206s, PNG conversion 3.737s then PNG stats 0.671s; 8.5 MP flower direct 0.725s, conversion 3.140s then PNG stats 0.537s. Peak process RSS included import/decoder allocations (about 235–243 MiB in these runs). Conversion adds file bytes and time. These are small machine-specific measurements, not a resource bound or speed guarantee.

## Reproduce

- [HEIC Digital original sample permissions](https://heic.digital/samples/) explicitly allow development/testing, including commercial software: Samsung samples by HEIC Digital, iPhone samples by Marc/Brottdog. No originals copied into this repo.
- [Exif Samples](https://github.com/ianare/exif-samples/tree/5332a9cf0220e9c6c93f88a187daa90808051e10), CC BY-SA 4.0 user contributions; Tom R Baker's iPhone flower sample [PR](https://github.com/ianare/exif-samples/pull/6).
- [heic.fyi charts](https://heic.fyi/heic-sample-files), CC0, upstream [manifest](https://heic.fyi/samples/manifest.json) and hashes.
- [ImageMagick HEIC defines](https://imagemagick.org/defines/), independent wrapper for primary reference, exact source manifest records comparison limits.

Run with the optional decoder installed locally, and ImageMagick. Source inputs have exact pinned hashes and must not be substituted. The literal encoder output requires the pinned version for byte identity.

```sh
study=benchmark/heif-primary
python "$study/download.py" /tmp/heif-primary
python "$study/freeze.py" /tmp/heif-primary /tmp/heif-primary/frozen.json
cmp "$study/frozen.json" /tmp/heif-primary/frozen.json
# Run the baseline measurement against the exact 0.31.2 parent,
# not the fixed direct-refusal runtime.
OMP_THREAD_LIMIT=1 python "$study/measure.py" /tmp/heif-primary/images /tmp/results.json
```

Frozen protocol SHA256 `4165f2a97f43e4162c311e239890cba18c87999dc423d3cd2c6ae19a7dfe7252`; source manifest SHA256 `f20dccc7649a28396b140dcfc7d6ce065de0c0bbb45634c40c6bc79f51cbf631`; primary recipe SHA256 `c7ffa5396c0248b27582a8de2a4daab55bf6c7a25e6f9e2f2123a4983afe6009`.

## Verification

- Full final suite: 1,580 passed (14 warnings); Pillow 10.4 focused run 62 passed, 7 AVIF-dependent skips and 4 warnings. The 21 new unit cases use a fake registered-decoder format so no mandatory HEIF package is needed.
- Separately regenerated literal HEIF bytes and all 29 frozen reference records matched the original exactly.
- [Installed parent receipt](base-installed.json) proves the old direct pixel comparison and unchanged parent wheel; [installed candidate receipt](candidate-installed.json) proves 26 exact proxy pixel hashes, 52 registered Python overview/crop refusals before the decoder's pixel-load method, 16 bidirectional pairwise refusals, 10 registered CLI refusals, 92 actual normal/strict registered MCP refusals and 4 registered MCP proxy successes.
- 10 converted proxies were independently checked via normal installed Python/CLI in both revisions, including 10 crops, 40 normal/strict MCP proxy successes, 40 unchanged unregistered HEIF errors, 20 strict schemas, 3 text results, 4 legacy default JSON/text examples and exact historical 236 geometry and 8 descriptor receipts.
- 49 wheel entries, 43 identical, six changed: version, shared context, the two encoded-pairwise call sites, package metadata and RECORD. The wheel-entry count field was corrected by a fresh ZIP-member comparison after a local variable was shadowed in the reporting script; all wire and pixel receipts are from the completed run. No new dependency or public API/schema.
