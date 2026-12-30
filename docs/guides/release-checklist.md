# Review a release candidate

A passing suite is not a release. Use this list to review a candidate on its development branch. None of these steps publishes anything.

1. Before preparing a public release, verify that the exact package distribution name is authorized on the target index. The public PyPI name [blindsight](https://pypi.org/project/blindsight/) is occupied by an unrelated project. Do not publish that name or advertise a PyPI install command. The owner must choose a distribution name and verify ownership first. Source checkout installs and local builds remain valid.
2. Read the user-facing change in the changelog. Check that the runtime version in `blindsight/__init__.py` agrees with `pyproject.toml`. Docs, tests and CI alone do not need a new version.
3. Run source tests on the supported CI versions. For the optional paths, install Tesseract, DejaVu fonts and the OCR and codes extras. Record skips separately; a skipped decoder is not a tested decoder.
4. Measure the whole Python package, including modules not imported by tests. Report covered and total statements and branch exits separately. A line hit by a test is not proof of correct output. Inspect missing behavior rather than excluding it to raise the score.
5. Build the artifacts and check a freshly installed wheel from outside the source directory. The check below compares Python, CLI and real MCP stdio against each other and against known pixel values. It also checks that missing OCR and ZXing readers report unavailable, not an empty successful detection. The checkout contains examples, test fixtures and evidence; the wheel does not.
6. Read the [version evidence](../../evidence/releases/README.md). For behavior changes, link the before/after result, an independent expected answer, a negative or ambiguous case, costs and remaining limits. Test the affected interfaces, not just the one that found the bug. Get an independent review.
7. Check the source branch and commit again. A review does not authorize a merge, tag, upload or release.

## Reproduce the checks

For the reference run, use a clean Python 3.12.16 environment on Linux with the OCR system dependencies below. The compatibility jobs test Python 3.10 and 3.12 with current dependencies. The pinned older dependency job runs the same full suite separately:

```sh
python -m pip install -c tools/coverage-py312.txt '.[dev,ocr,codes]' coverage
python -m pip install build
python -m coverage run -m pytest tests -q -ra --junitxml=junit.xml
python -m coverage report
python -m coverage json -o coverage.json
python tools/check_coverage.py coverage.json --junit junit.xml  # add --base <previous commit>
python -m build
```

For the installation check use a second clean virtual environment, without editable installs. Leave the original checkout intact. Replace the paths with your checkout and an empty directory for the environment:

```sh
repo=$(pwd)
python -m venv /tmp/blindsight-wheel-check
/tmp/blindsight-wheel-check/bin/python -m pip install "$repo"/dist/*.whl
(cd /tmp && /tmp/blindsight-wheel-check/bin/python -I "$repo/tools/check_distribution.py" "$repo/dist")
```

Build into a clean `dist/` containing one wheel and one source archive. On Ubuntu install `libgl1` for the current OpenCV wheel, plus `tesseract-ocr` and `fonts-dejavu-core` before the full suite. See [installation troubleshooting](installation.md#linux-system-libraries) for missing shared-library errors. The clean installed wheel check uses the declared GUI-capable OpenCV distribution, not a headless substitution.

## What blocks the reference job?

- A test fails, errors, or skips. The floating-version jobs report skips separately.
- Statement or branch coverage falls below its exact reference ratio. See the [current exact reference counts](../../tools/coverage-baseline.json).
- A module exceeds its missed-statement or missed-branch cap, even if another module improved. New files start with no allowed gaps.
- A changed line or branch exit is missed when compared to the previous Git commit. On a first push with no predecessor, only the package and file rules apply.

Investigate an unexpected gap before adjusting the checked-in baseline. Nothing in the package is excluded, including optional-reader guards. Coverage measures the pytest interpreter; the additional installed-binary checks do not inflate its count. These are regression checks, not proof of release readiness.

To run the older dependency check, use a fresh Python 3.12 environment:

```sh
python -m pip install -c tools/compat-legacy-py312.txt '.[dev,ocr,codes]'
python -m pytest tests -q -ra
```

Pillow 10.4 does not include the AVIF decoder, so the existing decoder-dependent tests report skips there. The current reference must still run without skips. A pinned older combination is not every possible supported dependency version. When changing image loading, use the [same-file decoder comparison](../../evidence/maintenance/0.32.9/decoder-compatibility/README.md) or test the relevant older decoder directly. Report precise refusals and incorrect outputs separately.

**License metadata:** The wheel and source archive must identify the project as MIT with `License-Expression: MIT` and `License-File: LICENSE`. Check that both contain the exact repository license text. Building from source requires setuptools 77.0.3 or newer; supply it yourself for offline builds without isolation. The runtime still supports Python 3.10 and does not depend on setuptools.
