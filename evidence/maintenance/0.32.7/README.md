# Maintenance baseline for 0.32.7

**Verdict: keep testing.** All 1,736 source tests passed (no skips, 13 warnings). They do not exercise the whole package. This change adds checks and rewrites the README; it does not change a single runtime file or publish a version.

## Coverage

| Python 3.12.16, Linux | Statements | Branch exits |
|---|---:|---:|
| Previous runner defaults | 5,258/5,703 (92.20%) | 2,056/2,422 (84.89%) |
| No excluded lines | 5,258/5,739 (91.62%) | 2,056/2,424 (84.82%) |

Both reports use the same execution data from commit `f7c2113`. The new configuration counts all 43 shipped Python files. It does not count independently launched subprocesses; a separate wheel test exercises those entry points. [Per-file counts and exact previously excluded line numbers](baseline.json).

**Where the 36 older exclusions came from:** 22 lines were the OpenCV import guards in image_occurrences, viewport_overlap, codes, containment, control_marks, diagram, faces, regions, shapes, structure and tables. OpenCV is a declared base dependency, but these guards still handle a failed import. Six were the optional Tesseract import fallbacks in OCR and tables. Two continue to another OCR candidate when one fails. Six handle an unexpected MCP message failure (four) or Ctrl-C (two). Keep those behaviors; count their code. No new excludes or removed guards.

**Next tests:** verify real write failures at CLI output destinations; check installed-wheel behavior when optional readers are absent; cover public image parsing and documented refusal paths in APNG, TIFF and color management. Do not invent image-recognition claims from code coverage.

## What shipped

Built a wheel from the sdist. All 43 runtime files match the source and the previous wheel byte for byte. Both wheels contain 49 members; only package metadata (the README) and its RECORD changed. The wheel was 159,996 bytes before and 156,445 after on this run. This saves distribution bytes, not image-processing time. Neither the wheel nor the sdist includes evidence, example images or benchmarks. The sdist includes test source files but not all their fixtures: run the full developer suite from the checkout.

Installed the candidate in a separate base-only environment. A generated 12×8 pixel PNG with known RGB (100, 120, 140) returned the same JSON in Python, the installed CLI and native MCP stdio. In a source checkout, the README drawing returned frames [0, 1] and links [0, 1]; the cut control returned no path. These tests show packaging and interface parity, not real-world accuracy.

## Reproduce

Follow the [checklist](../../../docs/guides/release-checklist.md). Versions on this run: Python 3.12.16, pytest 9.2.0, coverage.py 7.18.1, OpenCV 4.14.0.94, NumPy 2.5.5, Pillow 13.0.0, zxing-cpp 3.2.2, pytesseract 0.3.13 and Tesseract 5.5.0. Python 3.10 is in the CI matrix; this local measurement is not a 3.10 result.
