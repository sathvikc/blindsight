# Blindsight 0.41.3: review and test

**Candidate, not a release.** This patch changes installation and release guidance, not measurement algorithms. The current distribution name `blindsight` is occupied on PyPI by an unrelated project. Do not install by that registry name or publish until the owner chooses and verifies a different distribution name. Python imports and the command names are unchanged.

## 1. Get the exact candidate

```sh
git clone https://github.com/sathvikc/blindsight.git blindsight-review
cd blindsight-review
git checkout review/blindsight-install-readiness-0413
git rev-parse HEAD
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install .
python -m pip check
python -c "import cv2; print(cv2.__version__)"
blindsight --version
```

Use the final immutable commit reported in the review handoff. Expected version 0.41.3. This installs the checked-out source locally. Keep the environment fresh, especially if another project uses OpenCV or the unrelated PyPI name. On minimal Linux see [installation troubleshooting](../../docs/guides/installation.md#linux-system-libraries); the currently declared GUI-capable OpenCV wheel may need libGL. Do not add a second OpenCV variant.

## 2. Try the actual measurements

![Actual measured examples](../../benchmark/adoption-readiness/workflow-proof.png)

The [0.41.2 measured-example walkthrough](review-0.41.2.md#2-try-actual-measurements) applies unchanged once 0.41.3 is installed: exact color palette, color runs, seed connectivity, native pixel changes, grayscale PNG16 comparison, and optional text localization. Do not re-checkout an earlier version when trying those examples. See [the version index](README.md) for what changed and the directly measured proofs.

## 3. Full validation (optional)

```sh
python -m pip install -c tools/coverage-py312.txt '.[dev,ocr,codes]' coverage
python -m pip install build
python -m coverage run -m pytest tests -q -ra --junitxml=junit.xml
python -m coverage json -o coverage.json
python tools/check_coverage.py coverage.json --junit junit.xml --base da6ae324d78cdb4d75bf677b28a0e7e6b583cda9
python -m unittest discover -s tools/tests
SOURCE_DATE_EPOCH=1798556400 python -m build
repo=$(pwd)
python -m venv /tmp/blindsight-0413-wheel-review
/tmp/blindsight-0413-wheel-review/bin/python -m pip install "$repo"/dist/*.whl
(cd /tmp && /tmp/blindsight-0413-wheel-review/bin/python -I "$repo/tools/check_distribution.py" "$repo/dist")
```

On Linux with Python 3.12.16, system Tesseract and DejaVu fonts, the pinned full suite passed 2,341 tests with zero skips/failures/errors, 17 existing warnings, 6,339/6,723 statements and 2,559/2,874 branch exits. No exclusions. All 49 shipped runtime files checked; only the version string changed. Full installed and exact prior-measurement parity passed. Local wheel SHA-256 `5f0dbf4bfb7f9a80ab7341de12b62b40123f97badbd577032eac98c4bf37f3e4`, sdist `070bf4e9f890f6b94ac36c697b259dbadf168b6e10e5af447801324a3db193d6`; archive bytes may vary with build environment. Use empty venv and dist paths. [Exact receipts](../../benchmark/install-readiness/release-checks.json).

The headless study found a smaller Linux download and correct results, but pip can silently install both variants against existing GUI dependencies. The package remains unchanged to avoid that migration risk. [Separate reviewed study](https://github.com/sathvikc/blindsight/blob/07c5db09d18cbb63ea74ade6ed9a3d15b0617232/benchmark/headless-adoption/README.md). No PyPI publication, tag or main-branch change.
