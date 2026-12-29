# Blindsight 0.42.0: review and test

**Candidate, not a publication.** Locate several known strings from one OCR extraction; no new recognition algorithm. The public PyPI distribution name `blindsight` belongs to an unrelated project. Install this source checkout or its local wheel, not that registry name. A different authorized distribution name is needed before publication; Python import and CLI names are unchanged.

![Actual repeated-query comparison](../../benchmark/text-query-batch/feasibility-proof.png)

[Measurements, limitations and reproducible inputs](../../benchmark/text-query-batch/README.md) · [Version decisions](README.md) · [Exact release checks](../../benchmark/text-query-batch/release-checks.json).

## Install and try

```sh
git clone https://github.com/sathvikc/blindsight.git blindsight-review
cd blindsight-review
git checkout review/blindsight-text-query-batch-20261229
git rev-parse HEAD
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install '.[ocr]'
python -m pip check
blindsight --version
```

Verify the final immutable review commit in the handoff. Expected 0.42.0. Install system Tesseract for OCR; [Linux/OpenCV troubleshooting](../../docs/guides/installation.md#linux-system-libraries). The base package works without OCR and reports it unavailable instead of making up a zero match count.

```sh
blindsight examples/ocr-engine-order/staggered-columns.png --locate-texts '["PART ONE","Start here","Second section follows.","Missing label"]' -f json
```

The first three observed strings match once each; the last is not observed. This is not proof of physical absence. One to eight queries share the existing OCR options; total requested returned word slots are limited to 1,024. Direct Python and MCP usage: [text location reference](../../docs/reference/text-locations.md). See the existing [exact measurement walkthrough](review-0.41.2.md#2-try-actual-measurements) for colors, runs, connectivity, and native pixel changes.

## Full validation (optional)

```sh
python -m pip install -c tools/coverage-py312.txt '.[dev,ocr,codes]' coverage
python -m pip install build
python -m coverage run -m pytest tests -q -ra --junitxml=junit.xml
python -m coverage json -o coverage.json
python tools/check_coverage.py coverage.json --junit junit.xml --base 27fe4c94b45d1fbc0b2e0603a731b1fd54b90193
python -m unittest discover -s tools/tests
SOURCE_DATE_EPOCH=1798567200 python -m build
repo=$(pwd)
python -m venv /tmp/blindsight-042-wheel-review
/tmp/blindsight-042-wheel-review/bin/python -m pip install "$repo"/dist/*.whl
(cd /tmp && /tmp/blindsight-042-wheel-review/bin/python -I "$repo/tools/check_distribution.py" "$repo/dist")
```

Local pinned Linux Python 3.12.16/Tesseract/DejaVu: 2,387 tests, zero skips/failures/errors, 17 existing warnings, 6,403/6,787 statements, 2,577/2,892 branch exits, no exclusions. Strict changed-line coverage gate passed. Wheel 185,914 bytes SHA-256 `3f9279c58001c4e95cbf33e46986aceb4172f7795c1881c2752c1b88bec96924`, sdist 317,881 bytes SHA-256 `4befac96fa84b6e75753316e480d3af1e36ca002905d3856d671c9dc44e24dd7`. A final evidence-tree rebuild produced a byte-identical wheel and identical sdist member names and file contents; generated tar/gzip timestamps changed the sdist to 317,887 bytes SHA-256 `14641c3285ae46b78a0679021625461d04d9dbc339a88b9f8c875080ea9d9e5c`. No merge, release tag or publication.
