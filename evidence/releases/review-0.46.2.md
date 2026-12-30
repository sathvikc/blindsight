# Blindsight 0.46.2: review and test

**Candidate, not a publication.** The existing table cell reader copies only a fresh full-resolution ROI from an already-RGB native JPEG or PNG, instead of making a full duplicate first. No new detector, API, cap or improved OCR recognition claim. All measured reader input and result bytes agree. The public PyPI name `blindsight` belongs to an unrelated project; install this checkout or its wheel instead.

![Actual installed table resource measurement](../../benchmark/table-rgb-crop/installed-proof.png)

Primary full-grid qualification failed and remains recorded. The candidate was held until a **separate, prospectively frozen fresh cohort** independently qualified W3C and MediaWiki source families. [Original proof and limits](../../benchmark/table-rgb-crop/README.md) · [Supplementary qualification and visuals](../../benchmark/table-rgb-crop/supplement/README.md) · [Exact package checks](../../benchmark/table-rgb-crop/release-checks.json) · [Version decisions](README.md).

## Install and try

```sh
git clone https://github.com/sathvikc/blindsight.git blindsight-review
cd blindsight-review
git checkout review/blindsight-table-rgb-crop-20261229
git rev-parse HEAD
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install '.[ocr]'
python -m pip check
blindsight --version
```

Verify the exact final SHA in the handoff; expected version `0.46.2`. OCR uses a separate installed Tesseract executable, not a model downloaded by Blindsight. [Install troubleshooting](../../docs/guides/installation.md).

Use any supported high-resolution RGB JPEG/PNG with a detectable ruled table. No new option is needed:

```sh
blindsight table.png -m tables -f json
blindsight table.png -m tables --no-table-text -f json
```

The first still invokes the optional cell reader. The second still returns the same detected grid geometry without asking for cell text (`cells: null`, `cell_text_status: "not_requested"`). Borderless/complex tables can be missed. Actual parent-process peaks were lower on selected high-resolution table-only workflows; mixed OCR gains were smaller and latency varied. Not a system-memory or general speed promise.

## Full validation (optional)

```sh
python -m pip install -c tools/coverage-py312.txt '.[dev,ocr,codes]' coverage build
python -m coverage run -m pytest tests -q -ra --junitxml=junit.xml
python -m coverage json -o coverage.json
python tools/check_coverage.py coverage.json --junit junit.xml
python -m build
```

Reference environment: 2,511 passed, 17 known warnings and no failures/errors/skips. Strict changed-line proof passed. Clean base archive/Python/CLI/MCP validation passed. [Release checklist](../../docs/guides/release-checklist.md) is only a checklist: no tag or distribution publication here. [Installation naming warning and headless research](review-0.41.3.md). [Exact color/known-text and previous capability guides](README.md). Main is untouched.
