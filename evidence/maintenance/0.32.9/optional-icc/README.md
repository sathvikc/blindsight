# What happens if Pillow has no color management?

**Ordinary PNG measurements still work.** We checked the same 24×16 RGB pattern twice: once with a known sRGB profile and once without it. For each accepted request we compared all 384 pixels in the analysis raster with the literal pattern, then checked the reported crop box and the means of its 96 pixels. A refused operation had to return an error instead of a measurement.

| Request | Stock Pillow 13.0.0 | Pillow 13.0.0 built without LittleCMS |
| --- | --- | --- |
| Default decoded RGB, tagged or untagged | Exact overview and crop | Exact overview and crop |
| Opt in to ICC sRGB, tagged | Exact overview and crop | Refused: requires Pillow ImageCms with LittleCMS |
| Opt in to ICC sRGB, untagged | Refused: requires an embedded ICC profile | Same refusal |

[Stock outcomes](stock.json) · [Without LittleCMS](without-lcms.json). Both installed wheels exposed the same result through Python and MCP; the CLI checked full-image requests only, because it has no standalone crop option. MCP tested the crop from inline PNG bytes. Error requests had no CLI descriptor or MCP structured result. Only 0.32.9 and this synthetic sRGB pattern were tested; no blanket support or color-accuracy claim follows.

**Decision:** No runtime fix or version bump. The missing-feature message was already right. Keep one regression that also runs when LittleCMS is actually unavailable; previous ICC fixtures generated their profiles with LittleCMS and could not test that host.

## Reproduce

Use Python 3.12.16 on Linux x86-64 with NumPy 2.5.5 and OpenCV 4.14.0.94. Both environments used the same Blindsight wheel. The stock Pillow wheel reported LittleCMS 2.19. For the other environment we built the official Pillow 13.0.0 source with GCC, enabling PNG via the system zlib. JPEG development headers were absent, so JPEG was also disabled; this is a PNG test, not a general comparison of both builds.

```sh
python -m pip download --no-deps --no-binary=Pillow Pillow==13.0.0 -d build-input
CC=gcc CXX=g++ LDSHARED='gcc -shared' AR=ar python -m pip wheel --no-deps \
  build-input/pillow-13.0.0.tar.gz -C lcms=disable -C jpeg=disable -C parallel=3 -w build-output
# In each fresh environment, install its Pillow wheel and the same Blindsight wheel.
python -I evidence/maintenance/0.32.9/optional-icc/verify-installed.py
```

The source archive SHA-256 was `cdcd1ba258178f7356d74170c9a81ba4eab6a5d55748bc402a5a2a6fe6be3510`. Only build/setup fetched packages. The measured commands take local paths or inline bytes; they do not ask for a network source or install a decoder. We did not use a network-isolation sandbox.

The 516-byte synthetic [tagged fixture](../../../../tests/fixtures/icc/tagged-rgb.png) has SHA-256 `f5fc454c3a43ccad8953474a2f20bab46c1cdcb921c7c665800c4199bcda719b`. To rebuild it with the stock wheel, run `python prepare.py /tmp/tagged-rgb.png` from this directory. The generated profile uses a fixed creation timestamp. Compare the result before substituting a fixture from another build.

**Package check:** The wheel stayed byte-identical to its parent. The source archive grew by 1,355 bytes (250,536 → 251,891 at a fixed build timestamp) to include the test and its synthetic PNG. Research notes stay outside both distributions. The four test cases also passed from the unpacked source archive on both builds.

The full pinned stock suite passed 1,810 tests with zero skips and no coverage exclusions (5,312/5,742 statements, 2,077/2,420 branch exits). Only the four relevant regression cases and the installed PNG checks ran on the minimal custom build. Its results are not part of the stock coverage total.
