# When does Blindsight refuse an oriented TIFF?

Blindsight has to know which way a TIFF has already been turned before it can label a crop or a pixel coordinate. If the decoder leaves the old orientation tag in place, or the resulting dimensions disagree, it refuses instead of guessing. This check matters even for a mirror: the width and height alone cannot tell you whether a mirror was applied.

We passed the **same 32 files** to four installed Pillow builds: an asymmetric RGB8 image and a gray16 image, raw and Deflate-compressed, with all eight TIFF orientation codes. We checked the exact stored strip samples, all oriented pixels and the stats/colors/indexed-color descriptors against a known raster. ImageMagick independently matched all 32 oriented arrays at their original precision.

| Pillow / libtiff | Python | Exact | Explicit refusal | Wrong result returned |
| --- | --- | ---: | ---: | ---: |
| 10.0.0 / 4.5.1 | 3.10.22 | 4 | 28 | 0 |
| 10.4.0 / 4.6.0 | 3.10.22 | 32 | 0 | 0 |
| 11.3.0 / 4.7.0 | 3.10.22 | 28 | 4 | 0 |
| 13.0.0 / 4.7.2 | 3.12.16 | 28 | 4 | 0 |

In each row both native and display modes produced the same counts. The older 10.0 build actually rotated these samples correctly but kept the tag, so all 28 nonidentity cases were refused. On 11.3 and 13.0 four uncompressed, rectangular gray16 files had **incorrect decoded pixels** after a transpose; BlindSight refused all four. Deflate versions of the same patterns worked. These are four Linux wheel combinations, not a version ranking or a guarantee for every TIFF, OS or Pillow build.

![Stored 16×11 pixels, expected 11×16 portrait orientation, and the incorrect 16×11 decoder output Blindsight refused](orientation.png)

**Decision:** Keep the orientation guard. If a trusted viewer shows the intended result but BlindSight refuses the TIFF, export an explicitly oriented raster and measure the exported file. Its coordinates belong to that export.

**Separate test issue:** Older Pillow could not *encode* the low-depth palette APNG fixtures. That did not mean it could not read them. We froze the 250- and 286-byte files produced by Pillow 13. All four builds read the same expected pixel; all four BlindSight installs refused 2- and 4-bit selected frames with the depth diagnostic. The TIFF regression now checks a precise refusal from overview and crop if the decoder retains a nonidentity tag; it does not skip the test. No runtime, dependency, API, or version change.

[Every TIFF file and host](tiff-results.csv) · [APNG hashes and results](palette-results.json).

## Reproduce

Use an actual 0.32.9 wheel install per host. From this evidence directory:

```sh
python generate.py /tmp/tiff-compat
python oracle.py /tmp/tiff-compat  # ImageMagick 7.1.1-43 Q16 in this run
python picture.py /tmp/tiff-compat /tmp/tiff-orientation.png  # Pillow 13.0.0, DejaVu Sans
/path/to/host-a/bin/python measure.py /tmp/tiff-compat > /tmp/host-a.json
/path/to/host-b/bin/python measure.py /tmp/tiff-compat > /tmp/host-b.json
python summarize.py /tmp/host-a.json /tmp/host-b.json
```

Generate once with Pillow 13.0.0; do not regenerate the dataset between readers. The three Python 3.10 runs used NumPy 1.24.0 and OpenCV 4.8.0.76; the current reference used NumPy 2.5.5 and OpenCV 4.14.0.94. The same 75 focused ICC/TIFF/APNG cases went from 66 passed and 9 failed to 75 passed on 10.0. Four additional square-transpose tests check actual pixels and off-diagonal crop values when the decoder proves orientation, and require a refusal when it retains a nonidentity tag. All 79 passed on each of the four Pillow versions. The smoke test on the clean base-only 10.0 environment checked Python, CLI and MCP, not every supported feature.

**Whole-suite limits:** A separate Python 3.10.22 / Pillow 10.0 run with OCR and ZXing installed (before adding the four square cases) had 1,754 passes, 27 failures and 20 skips. All 27 were existing tests that expected measurements where this host returned the explicit TIFF-orientation refusal: 7 in `test_display_coordinates.py`, 5 in `test_display_ifd0.py`, and 15 in `test_orientation_view.py`. The 20 skips needed an AVIF decoder unavailable in that wheel. These results are not a green minimum-dependency matrix.

The pinned Python 3.12 / Pillow 13.0 run passed all 1,805 tests without skips. With no exclusions it covered 5,312/5,742 statements and 2,077/2,420 branch exits, unchanged. The wheel matched the previous 0.32.9 wheel byte for byte at a fixed build timestamp; the source archive changed because it includes test code. Use a Git checkout for the fixture images, not the installed wheel.

### Follow-up: test the refusal instead of expecting pixels

The earlier 27 failures were test expectations, not missing rotations to implement. For these asymmetric RGB fixtures the test now compares Pillow’s pixels with the independently rotated source *before* checking its post-load tag. If the original nonidentity tag remains, both overview and crop must refuse the measurement. With the tag cleared, the original pixel, metadata and crop assertions still run. A real CLI call and MCP overview, inline crop and text request check the same boundary. No errors count as successful measurements.

| Full run | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| Python 3.10.22, Pillow 10.0.0 | 1,786 | 0 | 20 |
| Python 3.12.16, Pillow 13.0.0 | 1,806 | 0 | 0 |

Both used Tesseract 5.5.0, pytesseract 0.3.13 and zxing-cpp 3.2.2. The older host used pytest 8.4.2 and jsonschema 4.25.1. The reference used the [pinned toolchain](../../../../tools/coverage-py312.txt) and kept the same strict coverage. The 150 affected tests passed on all four Pillow builds. [Compare individual outcomes](host-expectations.csv), including the 27 corrections, all 20 unchanged skips and five new tests since the first old-host run.

The old wheel has no AVIF reader. Its 20 AVIF success cases still skip; a separate test **runs on both hosts** using a real five-frame file. Without the reader, Python reports an unidentified image, the CLI exits 1 without writing a descriptor, and MCP returns a tool error without structured results. With the reader, the Python/CLI/MCP descriptors agree on frame 0 of 5. Nothing was installed automatically. This verifies these two Linux configurations, not every dependency combination.

To repeat, run `python -m pytest tests -q -ra --junitxml=junit.xml` in each environment. To isolate the changed behavior, run `python -m pytest tests/test_display_coordinates.py tests/test_display_ifd0.py tests/test_orientation_view.py tests/test_avif_host.py -q`.

**What ships:** The wheel remained exactly 156,735 bytes. The source archive grew from 248,693 to 250,567 bytes at the same build timestamp: it now includes the shared pytest helper and the two tiny synthetic palette files needed by the previously self-contained tests. From a fresh unpacked archive, all 155 tests in `test_display_coordinates`, `test_display_ifd0`, `test_orientation_view` and `test_apng_sample_modes` passed on both the 10.0 and 13.0 hosts. The wheel built from this sdist passed installed Python, CLI and MCP checks. Use the checkout for the full suite: licensed AVIF inputs, generated example images/results, and benchmark inputs used by other suites (for example `test_avif_later`, `test_example_fixtures` and `test_viewport_overlap`) are not in the archive.
