# Review BlindSight 0.48.0

Development branch: review/blindsight-exact-occurrence-20261230. Reviewed source: [ab8f2b4e](https://github.com/sathvikc/blindsight/commit/ab8f2b4e26f35755a9811d1c905e1973508be775). The final evidence-only commit pins these docs and contains the archive and installed checks. No tag, publication or main merge is included. The public PyPI name remains occupied by an unrelated package; install from this source checkout or a locally built wheel.

## Validate

```sh
git clone https://github.com/sathvikc/blindsight.git
cd blindsight
git checkout review/blindsight-exact-occurrence-20261230
git rev-parse HEAD
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -c tools/coverage-py312.txt '.[dev,ocr,codes]' coverage build
python -m coverage run -m pytest tests -q -ra --junitxml=junit.xml
python -m coverage json -o coverage.json
python tools/check_coverage.py coverage.json --junit junit.xml --base d31132768c8fa7a802216f27af3c86135f56f49e
python -m build
```

Linux may need libGL and Tesseract; see [installation](../../docs/guides/installation.md). Optional OCR and ZXing retain their existing separate installation/selection behavior. The local corrected reference run passed 2,565 tests; pinned legacy passed 2,545 with 20 existing AVIF capability skips. The pinned legacy CI lane tests Pillow10.4/OpenCV4.8.1/NumPy1.26.4, with pre-existing AVIF capability skips.

## Try the new mode

```sh
python - <<'PY'
from PIL import Image
from blindsight import find_occurrences
source = "examples/images/app_ui.png"
with Image.open(source) as image:
    image.crop((30, 40, 240, 260)).save("review-query.png")
result = find_occurrences("review-query.png", source, match_mode="exact")
print(result["status"], result["count"], result["matches"])
PY
python -m blindsight review-query.png --find-occurrences-in examples/images/app_ui.png --occurrence-match-mode exact -f json
```

Expected: complete, one exact window at [30,40,240,260]. Omitting the option keeps appearance matching. Exact results count equal decoded pixel windows, not objects. An incomplete result supplies only a lower bound. Full-source opacity, precision and source-size checks apply.

[Why this was added and real example screenshots](../../benchmark/exact-native-occurrence/README.md). [API reference](../../docs/reference/image-occurrences.md). Archive hashes and actual installed tests are in the benchmark's release checks.
