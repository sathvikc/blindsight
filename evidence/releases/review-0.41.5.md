# Blindsight 0.41.5: review and test

**Candidate, not a release.** Grayscale conversion now uses bounded row blocks while preserving exact RGB-to-gray results. No dependency/API changes. The public PyPI name `blindsight` belongs to an unrelated project; do not install by that registry name or publish until an authorized distribution name is chosen. Python import and CLI names remain unchanged.

![Measured selected-color process peak memory proof](../../benchmark/context-gray-memory/installed-memory-proof.png)

[Actual before/after evidence and adverse cases](../../benchmark/context-gray-memory/README.md) · [Exact release checks](../../benchmark/context-gray-memory/release-checks.json) · [Version decisions](README.md). No overall default OCR speed or whole-default/system memory claim. Timing is mixed.

## Install the candidate

```sh
git clone https://github.com/sathvikc/blindsight.git blindsight-review
cd blindsight-review
git checkout review/blindsight-context-gray-memory-0415
git rev-parse HEAD
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install .
python -m pip check
blindsight --version
```

Verify the final immutable review commit in the handoff. Expected 0.41.5. Use a fresh environment. [Linux/OpenCV troubleshooting](../../docs/guides/installation.md#linux-system-libraries).

## Try existing examples

```sh
blindsight examples/native-measurements/chart.png -m colors -f json
```

Compare the existing representative RGB grid and exact measurement APIs in the [actual example walkthrough](review-0.41.2.md#2-try-actual-measurements), without switching the checkout. The selected color grid and all existing exact measurement outputs are unchanged.

## Full validation (optional)

```sh
python -m pip install -c tools/coverage-py312.txt '.[dev,ocr,codes]' coverage
python -m pip install build
python -m coverage run -m pytest tests -q -ra --junitxml=junit.xml
python -m coverage json -o coverage.json
python tools/check_coverage.py coverage.json --junit junit.xml --base e837947761261d2dffc9e5225254371b20d6eeea
python -m unittest discover -s tools/tests
SOURCE_DATE_EPOCH=1798563600 python -m build
repo=$(pwd)
python -m venv /tmp/blindsight-0415-wheel-review
/tmp/blindsight-0415-wheel-review/bin/python -m pip install "$repo"/dist/*.whl
(cd /tmp && /tmp/blindsight-0415-wheel-review/bin/python -I "$repo/tools/check_distribution.py" "$repo/dist")
```

Pinned Linux Python 3.12.16/Tesseract/DejaVu run: 2,361 tests, zero skips/failures/errors, 17 existing warnings, 6,354/6,738 statements and 2,563/2,878 branch exits, no exclusions. All 49 shipped runtime files checked, only context and version changed. Installed Python/CLI/MCP and exact prior workflows verified; all 17 selected test images have identical results with both releases across five transports. Wheel 184,677 bytes SHA-256 `47bbf8d0abfcc29ea04d60727413efd35e75f87369a25234b98e7112b1cd6f78`, sdist 314,100 bytes SHA-256 `19a06e3295c49276bea2c23eb8296838d2ca6f55d7a037081adad0b870204ed3`. Archives may vary with build environment. Proof, raw timings and internal notes remain out of the package. No release/tag/publication or main change.
