# Blindsight 0.42.1: review and test

**Candidate, not a publication.** Built-in OCR-only extraction now skips unused working RGB and grayscale arrays. Results and full source metadata are unchanged. The public PyPI distribution named `blindsight` belongs to an unrelated project; install from this source checkout or its local wheel, not that registry name. No authorized new distribution name has been chosen.

![Actual installed memory comparison](../../benchmark/ocr-context-memory/installed-proof.png)

[Actual measurements and limitations](../../benchmark/ocr-context-memory/README.md) · [Exact release checks](../../benchmark/ocr-context-memory/release-checks.json) · [Version decisions](README.md). Measured lower Python parent peak, not a universal speedup or Tesseract/system memory claim.

## Install and try

```sh
git clone https://github.com/sathvikc/blindsight.git blindsight-review
cd blindsight-review
git checkout review/blindsight-ocr-context-memory-0421
git rev-parse HEAD
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install '.[ocr]'
python -m pip check
blindsight --version
```

Verify the final immutable commit in the handoff. Expected 0.42.1. Install system Tesseract for actual OCR; [OpenCV/Linux troubleshooting](../../docs/guides/installation.md#linux-system-libraries).

```sh
blindsight examples/ocr-engine-order/staggered-columns.png --locate-texts '["PART ONE","Start here","Second section follows.","Missing label"]' -f json
blindsight examples/ocr-engine-order/staggered-columns.png -m ocr -f json
```

The first three known strings are observed once each, the last not observed. This is not proof of absence. Mixed selections, `read_text`, and plugin contexts still keep complete working views. See the [text location guide](review-0.42.0.md) and the [exact measurement walkthrough](review-0.41.2.md#2-try-actual-measurements) for the other APIs.

## Full validation (optional)

```sh
python -m pip install -c tools/coverage-py312.txt '.[dev,ocr,codes]' coverage
python -m pip install build
python -m coverage run -m pytest tests -q -ra --junitxml=junit.xml
python -m coverage json -o coverage.json
python tools/check_coverage.py coverage.json --junit junit.xml --base 8a7963bc01a824eea99d7a3f207c382322771f0a
python -m unittest discover -s tools/tests
SOURCE_DATE_EPOCH=1798570800 python -m build
repo=$(pwd)
python -m venv /tmp/blindsight-0421-wheel-review
/tmp/blindsight-0421-wheel-review/bin/python -m pip install "$repo"/dist/*.whl
(cd /tmp && /tmp/blindsight-0421-wheel-review/bin/python -I "$repo/tools/check_distribution.py" "$repo/dist")
```

Pinned Linux Python 3.12.16/Tesseract/DejaVu: 2,396 tests passed, zero skips/failures/errors, 17 existing warnings, 6,433/6,817 statements, 2,581/2,896 branch exits, no exclusions. Strict changed-line gate passed. Wheel 186,412 bytes SHA-256 `728c6d64417aca5b2269af2ef100013370607833b9854476385fcd03cdef9199`, sdist 321,139 bytes SHA-256 `4d946ea257e40ceebcfc9f91b349c35e3204085a560c97fd91ebb44032ee18c8`. Final evidence-tree rebuild: byte-identical wheel and exact sdist member names/file contents, with generated timestamp variation; second sdist 321,161 bytes SHA-256 `8199dad46502cfb728aad663f2935d70424adf0d29210bc4bead8752bd03fda6`. Proof and internal notes remain out of shipped archives. No tag or publication.
