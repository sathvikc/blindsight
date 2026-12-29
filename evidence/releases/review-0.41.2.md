# Blindsight 0.41.2: review and test

**Candidate, not a release.** The independently reviewed runtime is [ee0e04d8](https://github.com/sathvikc/blindsight/tree/ee0e04d87942ff4bec3a7f38a915e2b032a7aba5); use the final review-branch commit identified in the handoff to reproduce the metadata-pinned package. Main is unchanged at `b1d77c8`. No release, tag, publication or deployment. The review guide itself does not change package contents.

## What to look at first

![Actual measured examples](../../benchmark/adoption-readiness/workflow-proof.png)

| Version | What changed |
|---|---|
| [0.37.0](0.37.0.md) | Exact 16-bit grayscale PNG sample comparison, including one-code edits that an 8-bit proxy erases. |
| [0.38.0](0.38.0.md) | Locate known observed OCR words with measured bounds, repeated candidates and optional gap evidence. |
| [0.39.0](0.39.0.md) | Find exact matching color runs on selected native rows or columns. |
| [0.40.0](0.40.0.md) | Test whether selected native pixels belong to the same matching-color connected group. |
| [0.41.0](0.41.0.md) | Discover exact RGB8 samples and counts, including omitted tail, before querying them. |
| [0.41.1](0.41.1.md) | Choose the correct dedicated MCP tool rather than always extracting a full descriptor. Three real end-to-end workflows passed unchanged. |
| [0.41.2](0.41.2.md) | Reject malformed HTTP headers, incomplete/ambiguous declared bodies and malformed base64 URI metadata. Existing measured results unchanged. |

[Working guide](../../docs/guides/exact-measurements.md) · [All version evidence](README.md) · [Three actual workflows](../../benchmark/adoption-readiness/README.md)

## 1. Quick install and check

Use Python 3.10 or later (3.12 recommended). These commands install a local candidate; they never publish.

```sh
git clone https://github.com/sathvikc/blindsight.git blindsight-review
cd blindsight-review
git checkout review/blindsight-source-framing-0412
git rev-parse HEAD
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install .
blindsight --version
```

Expected version 0.41.2. Verify the reported final commit before running build commands. Three base dependencies: NumPy, Pillow, OpenCV. No hosted model or OCR dependency for exact color/diff tasks.

## 2. Try actual measurements

Run the following from the repository root. The demo chart is a public-domain image; the counts are literal pixels, not plot values.

```python
from blindsight import measure_color_palette, measure_color_runs, measure_color_connectivity, compare_pixel_changes

src = "examples/native-measurements/chart.png"
p = measure_color_palette(src, limit=4, crop=(.30, .16, .61, .20))
print(p["status"], p["colors"][0]) # measured {'color': '#9999ff', 'pixels': 1749}
col = p["colors"][0]["color"]
r = measure_color_runs(src, col, axis="rows", positions=[60, 93, 126], span=(148, 494))
print([s["matched_pixels"] for s in r["strips"]])  # [172, 34, 310]
c = measure_color_connectivity(src, col, points=[(160,60),(310,60),(160,126),(160,70)])
print([s["group"] for s in c["seeds"]])  # [1, 1, 2, None]

d = compare_pixel_changes("examples/scoped-diagram/whole.png",
                          "examples/scoped-diagram/cut.png")
print(d["changed_pixels"],d["components"])  # 33 1
```

The first two seed points are connected through matching color; the third is separate, and the fourth does not match. No semantic object or chart-axis value is inferred.

16-bit exact comparison (a tiny synthetic control; requires Pillow/NumPy already installed):

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image
import numpy as np
from blindsight import compare_pixel_changes

with TemporaryDirectory() as tmp:
    a, b = Path(tmp)/"a.png", Path(tmp)/"b.png"
    x = np.array([[0,12],[30000,65535]], dtype=np.uint16)
    y = x.copy()
    y[1,0] += 1
    Image.fromarray(x).save(a)
    Image.fromarray(y).save(b)
    result = compare_pixel_changes(a,b,sample_mode="gray16")
    print(result["status"],result["changed_pixels"],result["regions"][0]["box_pixels"])
    # compared 1 [0, 1, 1, 2]
```

For OCR, install the optional Python wrapper and system Tesseract. The example receipt is synthetic, not a personal transaction.

```sh
python -m pip install '.[ocr]'
# If Tesseract is absent: brew install tesseract (macOS); apt install tesseract-ocr (Linux)
blindsight examples/images/receipt.png --locate-text 'BLUE CART MARKET' -f json
```

The tested host found one located candidate. OCR results can vary by Tesseract/fonts/platform; without the reader you should get actionable unavailable status. Optional ZXing: `python -m pip install '.[codes]'`, then explicitly select `--codes-backend zxing`.

For the CLI/MCP equivalents and actual screenshot/PDF sources, see [the walkthrough](../../docs/guides/exact-measurements.md) and [source replay](../../benchmark/adoption-readiness/README.md). MCP runs `blindsight-mcp` locally; the new initialization and capabilities messages name the dedicated tools. Check error/status before using evidence.

## 3. Full validation and packages (optional)

On Linux with Python 3.12.16, Tesseract and DejaVu fonts, reproduce the pinned reference checks:

```sh
python -m pip install -c tools/coverage-py312.txt '.[dev,ocr,codes]' coverage
python -m pip install build
python -m coverage run -m pytest tests -q -ra --junitxml=junit.xml
python -m coverage json -o coverage.json
python tools/check_coverage.py coverage.json --junit junit.xml --base 93eccf0f398cd513cba47a967cdd31aa2b497e54
python -m unittest discover -s tools/tests
SOURCE_DATE_EPOCH=1798552800 python -m build
repo=$(pwd)
python -m venv /tmp/blindsight-review-wheel
/tmp/blindsight-review-wheel/bin/python -m pip install "$repo"/dist/*.whl
(cd /tmp && /tmp/blindsight-review-wheel/bin/python -I "$repo/tools/check_distribution.py" "$repo/dist")
```

Use an empty virtualenv path and clean dist folder. The local validated archives were wheel 184,015 bytes, SHA-256 `9d299f259e63ba17633550a6cff54ca0d5ac43118493037c1abf25bd37f090a3`; sdist 311,250 bytes, SHA-256 `7d6785af97908aeebb51432ea08a78d84863fe06761b46cf1c9ae41f0827d181`. Local build used isolated setuptools 84.2.1; archive bytes can vary with build environment. Neither archive includes research, demos or evidence. [Exact artifact and parity receipts](../../benchmark/mcp-source-framing/release-checks.json).

**Verified status:** 2,341 reference tests pass; 0 skips/failures/errors, 17 pre-existing decoder warnings. 6,339/6,723 statements; 2,559/2,874 branch exits, no exclusions. Not 100% overall coverage. Exact changed-line gate and installed archive validation passed. The previous 0.41.1 review/evolution CI passed; current candidate CI is checked against the final immutable review SHA before promotion. All 49 runtime files checked. Eight real measurement/refusal plans across both base and optional OCR installs match the previous version and five installed transport paths. The URL/base64 audit corrected 19 false accepts across two cohorts. Python accepts some malformed chunk wire forms; the library checks recognized framing and declared length, not every wire byte. See [controlled loopback evidence](../../benchmark/mcp-source-framing/README.md).

## What not to infer

Exact native samples are not semantic objects, display-managed colors, chart values or physical routes. An omitted/unavailable/empty result is not proof of absence. Use an explicitly chosen background when comparing transparent appearance. Exact pixel comparison does not establish alignment, and the older salient method can return zero regions despite real changes. OCR is fallible. The separate low-model study shows precise evidence can support text-only agents on these exact tasks, but identical direct pixel evidence can produce the same result and model mistakes remain possible ([first-pass study](https://github.com/sathvikc/blindsight/blob/c2299e05211f393c205d381faa35d621146a791b/benchmark/text-only-exact-evidence/README.md), [validation study](https://github.com/sathvikc/blindsight/blob/c2299e05211f393c205d381faa35d621146a791b/benchmark/text-only-evidence-validation/README.md)).

**Release decision remains yours.** PyPI project ownership/credentials and any publication workflow have not been verified. Tests/builds do not publish. Do not merge/publish merely because this guide passes.
