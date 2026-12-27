# Inspect a later AVIF frame

**Decision: allow a later AVIF decoder index using the existing bounded frame selector on compatible Pillow builds.** This avoids a manual intermediate PNG and preserves the selected frame's decoder index, count and delay. It is not a new decoder, a display-color conversion or a whole-animation measurement.

```sh
blindsight tests/fixtures/avif/colors-animated-8bpc.avif --frame-index 1 -m stats
```

The original default index zero is black; the selected second frame is blue. Output explicitly says AVIF decoder index 1 (animation frame 1), count 5 and decoder delay 33 ms. Use the same index for a follow-up crop. There is no fallback to another frame if the request is unavailable or the selected compressed frame fails.

This is the native **decoder-returned 8-bit raster**; not viewer coordinates, HDR, original sample precision or a complete validation of the container, track transformations, delay or earlier/later compressed frames. The existing display/ICC and pairwise later-frame restrictions remain. AVIF loop information is not supplied.

## Frozen inputs

[Protocol](PROTOCOL.md), [source and generated input hashes](input-manifest.json), [independent sequence-track oracle](oracle.json). Two newly acquired public AVIF source families: Ryo Hirafuji's CC BY 4.0 [Twinkle Star](https://github.com/link-u/avif-sample-images/blob/c666a368b73006246694919b5dbcc078317af6cc/README.md#twinkle-star---image-sequence-test) authored pixel art, and [SampleFiles CC0 animation](https://samplefiles.com/image/avif/) (a published generated 24-frame test). Additional source-disjoint public motion examples are Drummyfish's CC0 [Rigid soft cloth physics](https://commons.wikimedia.org/wiki/File:Rigid_soft_cloth_physics.gif) and Ingvald Straume's CC0 [Water molecule](https://commons.wikimedia.org/wiki/File:Water_molecule_simple_gif_animation.gif); their first twelve frames were explicitly converted to AVIF using FFmpeg, not downloaded as AVIF. Earlier libavif fixtures provide controlled 8-bit color, alpha, and 12-bit alpha/keyframe sequences; a new synthetic alpha+variable delay file and a 90° track-rotation derivative of the cloth clip round out the nine supported files. Two additional published Twinkle variants use limited-range auxiliary alpha, a compatibility negative. No third-party files are redistributed. These are correlated sample frames and known authored/test animations, not a random deployment or real-world accuracy sample.

The [AOM AVIF specification](https://aomediacodec.github.io/av1-avif/#image-sequences) distinguishes primary items, sequence tracks and auxiliary alpha tracks; it requires full-range monochrome alpha. [Pillow's documentation](https://pillow.readthedocs.io/en/stable/handbook/image-file-formats.html#avif) identifies the selected delay/timestamp and decoded 8-bit nature. Its [actual 13.0.0 C decoder](https://github.com/python-pillow/Pillow/blob/13.0.0/src/_avif.c) uses libavif's requested Nth image and reports conversion or decode errors. The wrapper uses that existing public seek/load route, no private decoder API, new parser, codec registration or dependency.

## Results

| Source | Selected later frames | Exact same-build raw/matte + proxy module/crop parity |
|---|---:|---:|
| Twinkle Star opaque | 4 | 4 |
| CC0 published test animation | 5 | 5 |
| Cloth and water converted from public GIFs | 8 | 8 |
| Prior libavif opaque, 8-bit alpha and 12-bit alpha controls | 12 | 12 |
| New changing-alpha and track-rotation controls | 6 | 6 |
| **Total** | **35** | **35** |

Both Pillow 13.0.0/libavif 1.4.2 and Pillow 11.3.0/libavif 1.3.0 passed all 35 selected frames, including exact same-build sequential decoded pixels and white matte, the complete stats/colors module payloads from a caller-owned lossless PNG proxy and equivalent exact crop. The separate FFmpeg 7.1.6/libaom sequence/alpha streams establish independent frame order, dimensions and observed delays; choose the actual sequence tracks, not the primary still. All 35 selected frames had the correct nearest FFmpeg white-matte image (one tie: Twinkle frame 4 actually repeats frame 0). The rounded selected delays agreed in all 35, within the frozen 1ms bound. All selected maximum mean absolute RGB errors after white matte were <=1.915 code values; the largest per-frame 99th percentile was 14 and a single channel differed by as much as 66 on the water animation. Cross-decoder conversion/upsampling differs, so this is **not byte-exact FFmpeg color agreement**. The 8-bit supported alpha tracks matched FFmpeg alpha exactly and the 12-bit proxy differed by at most one code. The exact same-build comparisons, not nearest-frame matching, establish selected-versus-sequential pixel parity.

Explicit selection refused all eight later requests across the two limited-range alpha files on both Pillow builds; FFmpeg independently decodes them. They are not supported positives. For a selected packet deliberately corrupted at its FFprobe-reported position, both codecs fail frame 3, while Pillow/BlindSight still decode the original frame zero. Both builds also refuse all twelve other requests in the negative suite (including corrupt-selected/header, still, unavailable index, index type/range, compressed byte/work limits, display and ICC). This does not certify arbitrary malformed containers.

**Track orientation:** a valid 90-degree FFmpeg track display matrix is present in the source. Pillow exposes no corresponding EXIF orientation and returns 384×128 decoded pixels. Independent `-noautorotate` FFmpeg raw frames agree in dimensions/index and closely in RGB (max mean delta 0.093 over its frames); a display-oriented rendering would differ. BlindSight therefore reports native decoded raster evidence only and refuses explicit display and ICC selection. Before case freeze, attempts to *encode* an EXIF orientation 6 AVIF sequence in Pillow13 crashed with SIGSEGV for RGB and RGBA; those unproduced fixtures are not scored decode failures, and no encode behavior is being added. We used FFmpeg's actual track matrix control instead. A separate attempted upstream malformed alpha fixture returned HTTP 404 and is not scored.

## Cost and compatibility

Five local paired 10-run median samples for the same stats/colors extraction, including explicit external PNG creation and subsequent extraction in the proxy path (no OCR or full animation iteration):

| Input / index | Direct ms | Proxy ms | AVIF bytes | Proxy PNG bytes |
|---|---:|---:|---:|---:|
| Twinkle / 2 | 10.45 | 11.18 | 15,679 | 5,392 |
| CC0 test / 17 | 39.30 | 45.86 | 5,521 | 14,519 |
| Cloth / 7 | 49.43 | 66.14 | 329,522 | 92,408 |
| Variable alpha / 3 | 9.07 | 8.24 | 5,004 | 215 |
| 12-bit alpha / 3 | 9.02 | 9.47 | 2,267 | 3,879 |

Direct selection avoids the extra file in a normal caller. It is not uniformly faster: the small alpha control was slightly slower, and the combined measurement process peaked at 151,248 KiB including both paths and imports. No general time/memory guarantee or compression claim. Text outputs 550–836 bytes, compact JSON 1,116–1,464 bytes for these five selected descriptors (raw/gzip sizes in the receipt).

[Installed transport](transport.json): 12 actual positive CLI JSON/text results and eight refusals. Four real MCP modes (2024-11-05, 2025-03-26, 2025-06-18 ordinary and modern strict) each returned 12 exact overview/crop payloads and eight expected refusals; ordinary modes each returned six exact text replies, strict rejected all six explicit text choices, and `read_text` retained its normal text-only scope in every mode. A successful Pillow11.3 CLI and two strict MCP calls matched that build's exact reference. Pillow10.4 (no AVIF decoder on this tested wheel) retained ordinary open failures in actual Python, CLI and MCP, both default and later requests checked where applicable; no automatic codec installation. Full suite **1,635 passed, 14 warnings**, Pillow11.3 focused suite 43 passed and Pillow10.4 existing animation suite 23 passed. 46 baseline default CLI JSON/text payloads exact (repository examples full default; other AVIF samples stats/colors), two baseline pairwise results exact, 236 archived geometry and eight earlier descriptor payloads exact. The 49-member package changes only animation selection, help/schema description, version, METADATA and RECORD. Pre-pin candidate wheel 158,754 bytes vs base 158,709; no dependency declarations changed.

## Reproduce

Inputs, predeclared [protocol](PROTOCOL.md) SHA256 `2e45dcb58f003e4bd970a3d9c5a1d348f27d59930fcd3d8f9bc72da978be6c20`, input manifest `2ba81aa4faf2d64da89aa57c671c7dc84931ad0c307e6250de331166e34b4a42`, independent oracle receipt `b6d4b2d3786e02ecbef02da182362882e4219dd0f273dfe06d840e882fd5ec9d` (contains actual FFmpeg error diagnostics with process-specific addresses), pre-candidate Pillow13 reference `e702d797b5c22ac16ead7e9a84bf6116ab76f0b20a686a2f64b21a672d48a378`. The reference and candidate archive files contain actual raw pixel hashes, scoped outputs and diagnostics; no raster assets or generic inference. No tuning to these frozen cases.

Run with CPython 3.12, Pillow 13.0.0, FFmpeg 7.1.6 and installed package dependencies. Use an independently installed 0.31.5 base and candidate 0.32.0; separately acquire Pillow11.3 and Pillow10.4 in isolated paths for the compatibility check.

```sh
D=benchmark/avif-later-selection
python "$D/acquire.py" /tmp/raw
python "$D/prepare.py" /tmp/raw /tmp/frozen
cmp "$D/input-manifest.json" /tmp/frozen/input-manifest.json
python "$D/oracle.py" /tmp/frozen /tmp/oracle
python "$D/reference.py" /tmp/frozen /tmp/oracle /tmp/oracle/pillow13.json
/candidate/bin/python "$D/verify.py" /tmp/frozen /tmp/oracle /tmp/oracle/pillow13.json /tmp/oracle/candidate13.json
OMP_THREAD_LIMIT=1 /candidate/bin/python "$D/cost.py" /tmp/frozen /tmp/oracle/cost.json
```

The same reference/verification with the older compatible Pillow path creates `pillow11.json` and `candidate11.json`. Run `transport.py /tmp/frozen /base /candidate /tmp/oracle /path/to/pillow11 /path/to/pillow10 /tmp/oracle/transport.json` using the candidate Python. Source changes and codec/environment differences require explicit review, not silent substitutions. Frozen results: [Pillow13](pillow13.json), [Pillow11](pillow11.json), [candidate13](candidate13.json.gz), [candidate11](candidate11.json.gz), [local cost](cost.json). No runtime network or new dependency.
