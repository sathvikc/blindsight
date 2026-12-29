# Blindsight 0.46.0: review and test

**Candidate, not a publication.** Keep the existing rough table-grid estimates without running their cell reader, even when the optional OCR extra is installed. This does not change table detection or accuracy. The public PyPI name `blindsight` belongs to an unrelated project; install this checkout or its wheel, not the registry name.

![Measured table geometry from actual public examples, including mistakes](../../benchmark/table-text-control/table-proof.png)

[Frozen study, actual installed proof and limitations](../../benchmark/table-text-control/README.md) · [Exact package checks](../../benchmark/table-text-control/release-checks.json) · [Version decisions](README.md). The primary two-independent-family geometry criterion failed. The convenience avoids unwanted table OCR without changing its geometry; it does not make merged or faint tables correctly detected.

## Install and try

```sh
git clone https://github.com/sathvikc/blindsight.git blindsight-review
cd blindsight-review
git checkout review/blindsight-table-text-control-20261229
git rev-parse HEAD
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install .
python -m pip check
blindsight --version
```

Verify the exact final commit from the handoff. Expected `0.46.0`. [Linux/OpenCV troubleshooting](../../docs/guides/installation.md#linux-system-libraries).

```sh
blindsight examples/images/price_table.png -m tables --no-table-text -f json
```

This example returns one estimated 5×3 grid with `cells: null` and module-data `cell_text_status: "not_requested"`. With the optional OCR extra and system Tesseract installed, omit `--no-table-text` to read cells as before. The explicit option works with `extract("examples/images/price_table.png", modules=["tables"], table_text=False)` and MCP `describe_image`/`inspect_region`. General `ocr` can still run whenever selected. [Module reference](../../docs/reference/modules.md#grid-geometry-without-ocr). [4K crop comparison](review-0.45.0.md), [channel tolerance](review-0.44.0.md), [known OCR language options](review-0.43.0.md).

## Full validation (optional)

```sh
python -m pip install -c tools/coverage-py312.txt '.[dev,ocr,codes]' coverage
python -m pip install build
python -m coverage run -m pytest tests -q -ra --junitxml=junit.xml
python -m coverage json -o coverage.json
python tools/check_coverage.py coverage.json --junit junit.xml --base 230022187be954b71f151d85fd8b3e0708e3c13d
python -m unittest discover -s tools/tests
SOURCE_DATE_EPOCH=1798531200 python -m build
repo=$(pwd)
python -m venv /tmp/blindsight-0460-wheel-review
/tmp/blindsight-0460-wheel-review/bin/python -m pip install "$repo"/dist/*.whl
(cd /tmp && /tmp/blindsight-0460-wheel-review/bin/python -I "$repo/tools/check_distribution.py" "$repo/dist")
```

Pinned Linux Python 3.12: 2,485 tests passed, zero skipped/failed/errors, 17 existing warnings; 6,581/6,963 statements and 2,673/2,986 branch exits, no exclusions. Strict changed-line gate and 11 build/coverage helper tests passed. Wheel/sdist checks and fresh installed Python, CLI and MCP checks passed; optional OCR environment and existing default behavior separately verified. Evidence remains outside the shipped archives. See the exact package hashes in the release checks. No tag, release or publication.
