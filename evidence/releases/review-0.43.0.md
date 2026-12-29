# Blindsight 0.43.0: review and test

**Candidate, not a publication.** Supply a language you know is present in the source instead of always using English. Only literal known-text queries accept this opt-in. The public PyPI name `blindsight` belongs to an unrelated project; install from this checkout or its local wheel, not that registry name. No new distribution name has been authorized.

![Actual observed labels by language](../../benchmark/known-text-languages/proof.png)

[Frozen source study and installed receipts](../../benchmark/known-text-languages/README.md) · [Release checks](../../benchmark/known-text-languages/release-checks.json) · [Version decisions](README.md). Exact counts improved from 13/48 (English) to 29/48 (selected single), 35/48 (native + English) and 36/48 (English + native). One Arabic source still missed all six labels. These are literal observed-count checks on eight pages/crops, not general OCR accuracy.

## Install and try

```sh
git clone https://github.com/sathvikc/blindsight.git blindsight-review
cd blindsight-review
git checkout review/blindsight-known-text-language-20261229
git rev-parse HEAD
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install '.[ocr]'
python -m pip check
blindsight --version
```

Verify the final immutable commit in the handoff. Expected 0.43.0. Install system Tesseract and your chosen language packs outside BlindSight; verify the engine's own `tesseract --list-langs`. BlindSight never downloads them. [OpenCV/Linux troubleshooting](../../docs/guides/installation.md#linux-system-libraries).

```sh
blindsight examples/ocr-engine-order/staggered-columns.png --locate-text 'PART ONE' --ocr-language eng -f json
blindsight examples/ocr-engine-order/staggered-columns.png --locate-texts '["PART ONE","Missing label"]' -f json
# On your own Telugu/English image with both packs installed:
blindsight notice.png --locate-text 'మీకు లేదా ఎవరైనా' --ocr-language tel+eng -f json
```

The first example observes one instance; the second gives the existing default shape. The third reports the requested language order and actual literal observed results. A missing/corrupt pack returns actionable unavailable, not zero; no automatic detection or generic OCR/table changes. English remains default. See the [exact measurement walkthrough](review-0.41.2.md#2-try-actual-measurements) for palette/runs/connectivity/pixel change and [known-text batch](review-0.42.0.md) for shared OCR.

## Full validation (optional)

```sh
python -m pip install -c tools/coverage-py312.txt '.[dev,ocr,codes]' coverage
python -m pip install build
python -m coverage run -m pytest tests -q -ra --junitxml=junit.xml
python -m coverage json -o coverage.json
python tools/check_coverage.py coverage.json --junit junit.xml --base 851e799b457bd7eebffb41ba48e736eb274c336a
python -m unittest discover -s tools/tests
SOURCE_DATE_EPOCH=1798574400 python -m build
repo=$(pwd)
python -m venv /tmp/blindsight-0430-wheel-review
/tmp/blindsight-0430-wheel-review/bin/python -m pip install "$repo"/dist/*.whl
(cd /tmp && /tmp/blindsight-0430-wheel-review/bin/python -I "$repo/tools/check_distribution.py" "$repo/dist")
```

Pinned Linux Python 3.12.16/Tesseract: 2,430 tests passed, zero skips/failures/errors, 17 existing warnings; 6,501/6,885 statements and 2,609/2,924 branch exits, no exclusions. Strict changed-line gate passed. Wheel 188,252 bytes SHA-256 `f1d2ecf0c974c055f973b25eb2b4e1a599fb7ac5de8c296fd13d200334906803`; sdist 326,089 bytes SHA-256 `2c6a39e824c800bb65c8da9504791b8ebd130d7d52f74b4d48dbe716dd435539`. Final evidence-tree wheel byte-identical; sdist member names, contents and modes identical with generated timestamps varying. Second sdist 326,075 bytes SHA-256 `4da13f3adde1015c88bb64ca7cfeb609702b09458d089ec9d8a53ef4bcb2b463`. Evidence and language data remain out of shipped archives. No tag or publication.
