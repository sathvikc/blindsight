# Blindsight 0.41.4: review and test

**Candidate, not a release.** The grid now does less local work while preserving the same RGB buckets, tie order and mean. No dependency/API changes. The public PyPI name `blindsight` belongs to an unrelated project; do not install by that registry name or publish until an authorized distribution name is chosen. Python import and CLI names remain unchanged.

![Measured color-only performance proof](../../benchmark/color-grid-performance/color-grid-timing.png)

[Actual before/after evidence and adverse cases](../../benchmark/color-grid-performance/README.md) · [Exact release checks](../../benchmark/color-grid-performance/release-checks.json) · [Version decisions](README.md). No overall default OCR speed or total extraction memory claim.

## Install the candidate

```sh
git clone https://github.com/sathvikc/blindsight.git blindsight-review
cd blindsight-review
git checkout review/blindsight-color-grid-speed-0414
git rev-parse HEAD
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install .
python -m pip check
blindsight --version
```

Verify the final immutable review commit in the handoff. Expected 0.41.4. Use a fresh environment. [Linux/OpenCV troubleshooting](../../docs/guides/installation.md#linux-system-libraries).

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
python tools/check_coverage.py coverage.json --junit junit.xml --base bc781ad3f213e3c0bf9014145fe7a3d6a352199c
python -m unittest discover -s tools/tests
SOURCE_DATE_EPOCH=1798560000 python -m build
repo=$(pwd)
python -m venv /tmp/blindsight-0414-wheel-review
/tmp/blindsight-0414-wheel-review/bin/python -m pip install "$repo"/dist/*.whl
(cd /tmp && /tmp/blindsight-0414-wheel-review/bin/python -I "$repo/tools/check_distribution.py" "$repo/dist")
```

Pinned Linux Python 3.12.16/Tesseract/DejaVu run: 2,351 tests, zero skips/failures/errors, 17 existing warnings, 6,343/6,727 statements and 2,559/2,874 branch exits, no exclusions. All 49 shipped runtime files checked, only grid and version changed. Installed Python/CLI/MCP and exact prior workflows verified; all 17 selected test images have identical results with both releases across five transports. Wheel 184,447 bytes SHA-256 `f5abb7b04f02fd3e129f3dac50e08e62b0f987c4efac11e20891ad1364be2cf6`, sdist 312,895 bytes SHA-256 `b9f294aeb256194b577dfdfced4e8d866a25f02d01bef120b4aa354963488a7d`. Archives may vary with build environment. Proof, raw timings and internal notes remain out of the package. No release/tag/publication or main change.
