# Review a release candidate

A passing suite is not a release. Use this list to review a candidate on its development branch. None of these steps publishes anything.

1. Read the user-facing change in the changelog. Check that the runtime version in `blindsight/__init__.py` agrees with `pyproject.toml`. Docs, tests and CI alone do not need a new version.
2. Run source tests on the supported CI versions. For the optional paths, install Tesseract, DejaVu fonts and the OCR and codes extras. Record skips separately; a skipped decoder is not a tested decoder.
3. Measure the whole Python package, including modules not imported by tests. Report covered and total statements and branch exits separately. A line hit by a test is not proof of correct output. Inspect missing behavior rather than excluding it to raise the score.
4. Build the artifacts and check a freshly installed wheel from outside the source directory. The check below compares Python, CLI and real MCP stdio against each other and against known pixel values. The checkout contains examples, test fixtures and evidence; the wheel does not.
5. Read the [version evidence](../../evidence/releases/README.md). For behavior changes, link the before/after result, an independent expected answer, a negative or ambiguous case, costs and remaining limits. Test the affected interfaces, not just the one that found the bug. Get an independent review.
6. Check the source branch and commit again. A review does not authorize a merge, tag, upload or release.

## Reproduce the checks

From the checkout, in a clean virtual environment with Python 3.10 or 3.12:

```sh
python -m pip install '.[dev,ocr,codes]' build coverage
python -m coverage run --branch --source=blindsight -m pytest tests -q -ra
python -m coverage report
python -m coverage json -o coverage.json
python tools/check_coverage.py coverage.json  # Python 3.12 baseline
python -m build
```

For the installation check use a second clean virtual environment, without editable installs. Leave the original checkout intact. Replace the paths with your checkout and an empty directory for the environment:

```sh
repo=$(pwd)
python -m venv /tmp/blindsight-wheel-check
/tmp/blindsight-wheel-check/bin/python -m pip install "$repo"/dist/*.whl
(cd /tmp && /tmp/blindsight-wheel-check/bin/python -I "$repo/tools/check_distribution.py" "$repo/dist")
```

Build into a clean `dist/` so there is exactly one wheel and one source archive. On Python 3.12, each coverage ratio must stay at or above its recorded 0.32.7 baseline: 5,258/5,739 statements and 2,056/2,424 branch exits. The check uses exact fractions, not rounded percentages. A passing comparison is not release approval. Nothing in the package is excluded, including optional-dependency guards. The coverage command measures the pytest interpreter, not separately launched subprocesses. Keep coverage reports and generated artifacts outside the distributed package. On Ubuntu install `tesseract-ocr` and `fonts-dejavu-core` before the full suite.
