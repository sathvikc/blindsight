# Blindsight 0.47.0: review and test

**Candidate, not a publication.** Exact native color regions, palette and all-explicit crop batches can now measure eligible larger PNG/JPEG originals, for example a 4K screenshot. Original source and measured region coordinates remain visible. No new setting, tool, recognition algorithm, or full-image cap change. The public PyPI name `blindsight` belongs to an unrelated project; install this checkout or its wheel instead.

![Actual 4K color selection and fair exact workflow evidence](../../benchmark/native-color-4k-roi/proof.png)

[Actual sources, comparisons and measured limits](../../benchmark/native-color-4k-roi/README.md) · [Independent legacy close correction](../../benchmark/native-color-4k-roi/legacy-close-review.md) · [Exact archive checks](../../benchmark/native-color-4k-roi/release-checks.json) · [Version decisions](README.md). Direct export once was faster on four of five tested palette-to-region workflows; native crop preserves original edges without a separate file. Near-cap measured memory and adverse batch peaks are documented honestly.

## Install and try

```sh
git clone https://github.com/sathvikc/blindsight.git blindsight-review
cd blindsight-review
git checkout review/blindsight-native-color-4k-roi-20261229
git rev-parse HEAD
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install .
python -m pip check
blindsight --version
```

Verify the exact final SHA in the handoff; expected `0.47.0`. [Linux/OpenCV troubleshooting](../../docs/guides/installation.md#linux-system-libraries). This color measurement does not need OCR or extra recognition models.

Select a native crop from an ordinary 4K RGB8 PNG/JPEG:

```sh
blindsight screenshot.png --measure-color-palette --crop 0.2 0.2 0.5 0.5 -f json
blindsight screenshot.png --measure-color '#0d6efd' --crop 0.2 0.2 0.5 0.5 -f json
```

```python
from blindsight import measure_color_regions_batch

region = (0.2, 0.2, 0.5, 0.5)
result = measure_color_regions_batch("screenshot.png", [
    {"color": "#0d6efd", "crop": region},
    {"color": "#ffffff", "crop": region},
])
print(result["results"][0]["region"])
```

Each larger original may have at most 9M pixels; each crop at most 4M pixels and the ordered batch at most 8M total requested measured pixels. Every query needs an explicit crop on a larger source. Existing format, side, byte, and metadata checks remain; original fully decodes, crop arrays use native RGB8 samples with white matte. Full raster queries, runs, connectivity and larger high-depth/other formats keep the prior cap. `crop_cap` means choose a smaller crop. No result establishes object/chart semantics.

## Full validation (optional)

```sh
python -m pip install -c tools/coverage-py312.txt '.[dev,ocr,codes]' coverage build
python -m coverage run -m pytest tests -q -ra --junitxml=junit.xml
python -m coverage json -o coverage.json
python tools/check_coverage.py coverage.json --junit junit.xml
python -m build
```

Reference environment: 2,535 tests passed, 17 known warnings, no failures/errors/skips; strict changed-line gate passed. Corrected older Pillow actual package compatibility tested. [Installation naming warning](review-0.41.3.md). [Release checklist](../../docs/guides/release-checklist.md) is not authorization to publish. Main unchanged.
