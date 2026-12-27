# Animated AVIF frame scope

From the repository root with BlindSight installed:

```sh
blindsight tests/fixtures/avif/colors-animated-8bpc.avif -m stats
```

```text
source frame: AVIF decoder index 0 (animation frame 0); only this decoded frame was analyzed; decoder-reported count 5; decoder delay 33 ms
```

On 0.31.1 at `8ea735b34bb12d50c950f43f0f522a64c409b6df`, the installed Python API, CLI and MCP described the first frame without identifying it as such. Pillow had already reported five frames. The fix uses that count and the delay Pillow supplies when it loads frame zero. The black first frame of the sample above is materially different from the blue second frame. Reading the decoder's metadata avoids a second decode or a separate container parser. The count describes the decoder's sequence metadata and does not certify that all reported frames decode. The extra scope appears in text and the existing JSON `source_frame` object, including for crops and legacy locate/compare. Still-only searches continue to refuse animated inputs.

## Sample files

The [upstream inventory](https://github.com/AOMediaCodec/libavif/blob/1aadfad932c98c069a1204261b1856f81f3bc199/tests/data/README.md) identifies these synthetic libavif fixtures and their license. The original files total 11,313 bytes and are bundled for tests under [the upstream BSD-2-Clause terms](../../tests/fixtures/avif/LICENSE).

| File in `tests/fixtures/avif` | SHA-256 | Independent FFmpeg 7.1.5 observation |
| --- | --- | --- |
| `white_1x1.avif` | `ea4e43d1f07e4c00de16c13afa32376111bb306e51f08212cf4c1b6064df3667` | Single 1×1 8-bit frame |
| `colors-animated-8bpc.avif` | `2f8683d21725261f37f86e115f0c212cc52d0fefd3a2ddfcc4fa648c1859906d` | Five 150×150 8-bit sequence frames, starting with black and blue |
| `colors-animated-8bpc-alpha-exif-xmp.avif` | `c2e38681057c15009c4b76ea08cea68cdde80806abd41d42a646f697bf5aabb2` | Five 150×150 8-bit color frames and five matching alpha frames, all alpha samples 128 |
| `colors-animated-12bpc-keyframes-0-2-3.avif` | `3bf9f91da471749e7df639ba7945d4d94c1c3e3968c26f3619fbbcfc92790576` | Five 64×64 12-bit YUV 4:2:2 sequence frames and five 12-bit alpha frames |

The malformed control is the first 64 bytes of `colors-animated-8bpc.avif` (SHA-256 `c03b61b903b63201eceb11d0ede04f874585d14eb0782b6fcf2c42a61be170b9`). FFmpeg rejects it with a missing movie box and Pillow refuses to identify it.

## Reproduce

Run the installed entry point above and the file-backed tests with `python -m pytest -q tests/test_avif_scope.py`. The tests use the same files without network access. To inspect the sequence independently of Pillow/libavif, use FFmpeg with its libaom decoder. FFprobe exposes the separate still image and sequence streams, so explicitly map sequence stream 1 for the opaque sample and tracks 2 and 3 for the alpha sample.

```sh
cd tests/fixtures/avif
sha256sum *.avif
for image in *.avif; do
  ffprobe -v error -count_frames \
    -show_entries stream=index,width,height,pix_fmt,nb_read_frames \
    -of compact "$image"
done
ffmpeg -v error -c:v libaom-av1 -i colors-animated-8bpc.avif \
  -map 0:1 -pix_fmt rgb24 -f framehash -
ffmpeg -v error -c:v libaom-av1 -i colors-animated-8bpc-alpha-exif-xmp.avif \
  -map 0:3 -pix_fmt gray -f rawvideo - | python -c 'import sys; data = sys.stdin.buffer.read(); print(len(data), sorted(set(data)))'
```

The alpha command reports `112500 [128]`. BlindSight measures the first black frame on its existing white matte at RGB `(127, 127, 127)`. The 12-bit source exercises Pillow's decoded 8-bit RGBA path. FFmpeg and Pillow can differ in their RGB conversion. The checks cover frame scope, count, decoded mode and the controlled black/alpha pixels.

## Compatibility and cost

Installed 0.31.1 and 0.31.2 wheels produced identical default text and JSON for all 12 repository example images and the AVIF still. For the three sequences, the default descriptor changes were the text notice and JSON scope. An inline crop retained the same box, alpha counts and statistics. The wheels had the same 49 members, dependency declarations and console entry points.

The disclosure adds 140–142 characters to the tested text descriptors, including the newline. In sequential single-process runs on CPython 3.12 with Pillow 13.0.0, the median of 100 warm `stats` calls per file ranged from 0.52–3.70 ms in 0.31.1 and 0.48–2.03 ms in 0.31.2. The process peak was about 248 MiB in both runs and includes extracting the full descriptors for the example set. These short runs do not establish a speedup or a resource bound. The code reads metadata Pillow already computes and issues no additional frame loads.

## Limits

The Pillow 11.3.0 and 13.0.0 wheels on CPython 3.12/Linux x86-64 passed the AVIF tests. The Pillow 10.4.0 wheel on the same machine lacks AVIF support. Installed Python, CLI and MCP returned the usual image-open error for AVIF, and the 23 existing animation tests passed. [Pillow 11.3.0 added AVIF to most wheels](https://pillow.readthedocs.io/en/stable/releasenotes/11.3.0.html#avif-support-in-wheels). The [Pillow AVIF documentation](https://pillow.readthedocs.io/en/stable/handbook/image-file-formats.html#avif) describes its 8-bit RGB(A) decode.

The change covers decoder-reported sequences and their native, decoded first-frame view. The tests do not establish later-frame selection, playback or loop behavior, HDR or original sample precision, display transforms, clean-aperture handling, ICC conversion, HEIC decoding or cross-platform codec coverage. In this environment the existing OCR path reported an unsupported image format for the opaque sequence. MCP `read_text` still disclosed the measured frame.
