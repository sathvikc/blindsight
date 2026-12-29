# Blindsight 0.45.0: review and test

**Candidate, not a publication.** Compare an explicitly chosen region of two matching native opaque RGB8 4K PNG/JPEG screenshots without manually exporting separate crops. The whole-image cap is unchanged. Both original sources still decode and are checked, including opacity outside the region. The public PyPI name `blindsight` belongs to an unrelated project; install from this local checkout or its wheel, not the registry name.

![Actual 4K source crops and exact comparisons](../../benchmark/large-native-crop/proof.png)

[Frozen source study, actual installed results and memory caveats](../../benchmark/large-native-crop/README.md) · [Exact package checks](../../benchmark/large-native-crop/release-checks.json) · [Version decisions](README.md). All21 actual 4K ROI comparisons that previously refused now match independent exact pixel counts and boxes, with no implied alignment. The ordinary path and matched memory reference remain unchanged; observed process peaks vary with environment.

## Install and try

```sh
git clone https://github.com/sathvikc/blindsight.git blindsight-review
cd blindsight-review
git checkout review/blindsight-4k-native-crop-20261229
git rev-parse HEAD
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install .
python -m pip check
blindsight --version
```

Verify the final immutable commit in the handoff. Expected 0.45.0. [Linux/OpenCV troubleshooting](../../docs/guides/installation.md#linux-system-libraries).

A small runnable 4K example with known native coordinates:

```sh
work=$(mktemp -d)
python - "$work" <<'PY'
from pathlib import Path
import sys
from PIL import Image
p = Path(sys.argv[1])
a = Image.new('RGB', (3840, 2160), 'black')
b = a.copy()
b.putpixel((10, 10), (255, 0, 0))
a.save(p / 'before.png')
b.save(p / 'after.png')
PY
blindsight "$work/before.png" --compare-pixels-to "$work/after.png" -f json
blindsight "$work/before.png" --compare-pixels-to "$work/after.png" --crop 0 0 0.1 0.1 -f json
```

The first refuses the original cap; the second measures one changed pixel in a 384×216 crop. The result retains original3840×2160 dimensions and the actual crop pixel box. Up to9M original pixels only for an explicit matching native RGB8 PNG/JPEG crop, actual measured region≤4M, 4096 side/32MiB file bounds. Full/gray16/GIF/WebP/other native tools keep the old cap. See [pixel comparison guide](../../docs/reference/pixel-changes.md), [optional tolerance](review-0.44.0.md) and [known OCR language options](review-0.43.0.md).

## Full validation (optional)

```sh
python -m pip install -c tools/coverage-py312.txt '.[dev,ocr,codes]' coverage
python -m pip install build
python -m coverage run -m pytest tests -q -ra --junitxml=junit.xml
python -m coverage json -o coverage.json
python tools/check_coverage.py coverage.json --junit junit.xml --base b96bab7160e862ecb3364d3a3b77c14f4514360c
python -m unittest discover -s tools/tests
SOURCE_DATE_EPOCH=1798578000 python -m build
repo=$(pwd)
python -m venv /tmp/blindsight-0450-wheel-review
/tmp/blindsight-0450-wheel-review/bin/python -m pip install "$repo"/dist/*.whl
(cd /tmp && /tmp/blindsight-0450-wheel-review/bin/python -I "$repo/tools/check_distribution.py" "$repo/dist")
```

Pinned Linux Python3.12.16: 2,453 tests passed, zero skips/failures/errors, 17 existing warnings; 6,557/6,941 statements and 2,655/2,970 branch exits, no exclusions. Strict changed-line gate passed. Wheel 189,906 bytes SHA-256 `bc39263bf889d8fa760f3aa7c16bbf3b75f09e055da471a5a419bf31cbc338cf`; sdist 331,225 bytes SHA-256 `76fef474814b9bb62cec547973b70733a09030416039434097c9e1814b5d9100`. Final evidence-tree wheel byte-identical; sdist member names, contents and modes identical with generated timestamp variation. Second sdist 331,228 bytes SHA-256 `b872360522ea68fbcbd745eb7ed8076beb85b53c1f5788b4ed94714b91b82b8c`. Evidence remains outside shipped archives. No tag or publication.
