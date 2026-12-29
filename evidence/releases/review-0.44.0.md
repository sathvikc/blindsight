# Blindsight 0.44.0: review and test

**Candidate, not a publication.** Exact native pixel comparison remains the default. This version lets you choose an RGB8 channel tolerance when a known same-coordinate comparison allows small differences. A positive tolerance can hide real edits. The public PyPI name `blindsight` belongs to an unrelated project; install from this checkout or its local wheel, not that registry name.

![Actual screenshot: which pixels a threshold hides](../../benchmark/native-channel-tolerance/proof.png)

[Frozen research, exact installed receipts and limitations](../../benchmark/native-channel-tolerance/README.md) · [Release checks](../../benchmark/native-channel-tolerance/release-checks.json) · [Version decisions](README.md). The example is a controlled local raster comparison. There is no universal threshold or semantic/perceptual equality guarantee.

## Install and try

```sh
git clone https://github.com/sathvikc/blindsight.git blindsight-review
cd blindsight-review
git checkout review/blindsight-pixel-tolerance-20261229
git rev-parse HEAD
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install .
python -m pip check
blindsight --version
```

Verify the final immutable commit in the handoff. Expected 0.44.0. [Linux/OpenCV troubleshooting](../../docs/guides/installation.md#linux-system-libraries).

A small runnable control, with all source coordinates known:

```sh
python - <<'PY'
from PIL import Image
a = Image.new('RGB', (4, 4), (0, 0, 0))
b = a.copy()
b.putpixel((0, 0), (2, 0, 0))
b.putpixel((3, 3), (0, 20, 0))
a.save('/tmp/blindsight-before.png')
b.save('/tmp/blindsight-after.png')
PY
blindsight /tmp/blindsight-before.png --compare-pixels-to /tmp/blindsight-after.png -f json
blindsight /tmp/blindsight-before.png --compare-pixels-to /tmp/blindsight-after.png --pixel-channel-tolerance 2 -f json
```

The default counts two changed pixels; tolerance2 counts one. In Python/MCP use `channel_tolerance=2` (JSON field in MCP). Explicit0 measures exact with provenance, positive tolerance has distinct method, gray16 refuses the option. Only matching native opaque RGB8 coordinates, still local source and existing limits. See [exact measurement walkthrough](review-0.41.2.md#2-try-actual-measurements) and [known OCR language options](review-0.43.0.md).

## Full validation (optional)

```sh
python -m pip install -c tools/coverage-py312.txt '.[dev,ocr,codes]' coverage
python -m pip install build
python -m coverage run -m pytest tests -q -ra --junitxml=junit.xml
python -m coverage json -o coverage.json
python tools/check_coverage.py coverage.json --junit junit.xml --base da8ef4401fecf97ad5dda24c89e9091817b21e39
python -m unittest discover -s tools/tests
SOURCE_DATE_EPOCH=1798575600 python -m build
repo=$(pwd)
python -m venv /tmp/blindsight-0440-wheel-review
/tmp/blindsight-0440-wheel-review/bin/python -m pip install "$repo"/dist/*.whl
(cd /tmp && /tmp/blindsight-0440-wheel-review/bin/python -I "$repo/tools/check_distribution.py" "$repo/dist")
```

Pinned Linux Python3.12.16: 2,443 tests passed, zero skips/failures/errors, 17 existing warnings; 6,537/6,921 statements and 2,639/2,954 branch exits, no exclusions. Strict changed-line gate passed. Wheel 189,279 bytes SHA-256 `e7e48b3e0b65587ef03047aec60f77331415f03611ff873788e28cff8adade4e`; sdist 328,798 bytes SHA-256 `0fa5bdb02d9e77c405824904a4009fa2380861d90da55da6ce3dc7620b4e8cf1`. Final evidence-tree wheel byte-identical; sdist member names, contents and modes identical with generated timestamp variation. Second sdist 328,811 bytes SHA-256 `dfa5ba25eb9a05df02306bc36ad5446e4f81eaecdca816f1026e0451b4142e6b`. Evidence remains outside shipped archives. No tag or publication.
