# Blindsight 0.47.1: review and test

Candidate, no publication. Fix actual native large-PNG comparison failures on Pillow10.4 and exact selected-pixel connectivity geometry on older/current supported dependencies. No API, source cap, dependency or recognition change.

![Actual 4K pixel edit, legacy edge and singleton corrections](../../benchmark/legacy-compatibility-0471/proof.png)

[Actual diagnosis and proof](../../benchmark/legacy-compatibility-0471/README.md) · [Version decisions](README.md).

```sh
git clone https://github.com/sathvikc/blindsight.git blindsight-review
cd blindsight-review
git checkout review/blindsight-legacy-compatibility-20261230
git rev-parse HEAD
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install .
python -m pip check
blindsight --version
```

Expected version 0.47.1; use the exact reviewed SHA from handoff. The PyPI distribution named `blindsight` belongs to an unrelated project; install from this checkout or its verified wheel. No publish, tag, release or main merge authorized. The current reference and older compatibility commands are in [release checklist](../../docs/guides/release-checklist.md).

## Quick native geometry check

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image
from blindsight import measure_color_connectivity

with TemporaryDirectory() as folder:
    file = Path(folder) / "one.png"
    Image.new("RGB", (1, 1), (17, 34, 51)).save(file)
    result = measure_color_connectivity(file, "#112233", points=[[0, 0]])
    print(result["groups"])
# [{"group": 1, "matched_pixels": 1, "box_pixels": [0, 0, 1, 1]}]
```

Current reference: 2,543 tests passed, 17 known warnings, no failures/skips. Pinned older stack: 2,523 passed, 20 existing unavailable-AVIF skips, 13 warnings, zero failures. Before the correction the same older stack had nine failing checkout tests. Strict changed-code reference coverage passes. All22 actual installed plans checked in both dependency environments and all five entrypoints. [Package and exact evidence receipts](../../benchmark/legacy-compatibility-0471/release-checks.json).
