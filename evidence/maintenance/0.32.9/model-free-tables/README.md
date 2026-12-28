# Does selecting tables keep OCR off?

**Only in the tested base-only setup.** Select `tables` with plugins off in a fresh environment without `pytesseract` to measure rough grid geometry. Installing the OCR wrapper changes what the same request does: if a grid passes the detector, it tries to read its words. A null `cells` field alone does not prove that OCR never ran; a failed reader can return null too.

| Same nine images, three interfaces | Without the OCR wrapper | With the wrapper and Tesseract |
| --- | ---: | ---: |
| Requests | 27 | 27 |
| Installed OCR wrapper calls | 0 | 15 |
| Tesseract launches to read pixels | 0 | 15 |
| Tesseract version probes | 0 | 15 |
| Observed OpenCV classifier or DNN loads; plugin discoveries | 0 | 0 |

Each interface ran in a fresh process for each image. A long-running process can cache the version probe. The three interfaces agreed on the full results within each installation; the two installations agreed on grid counts, positions and outside boxes on all nine images. Only five images contained accepted grids. No learned text, face, or semantic model was evaluated for accuracy.

## What the grid tells you

![Two synthetic grids, one missing a divider, still produce the same four rows and four columns](comparison.svg)

| Image | BlindSight | Simple full-image ink projection |
| --- | --- | --- |
| Generated 4×4, intact or top-left divider missing | 4×4 for both; outer-box IoU 0.949 | 4×4 for both; IoU 1.000 |
| VisualEditor, merged or split | 3×4 for both. Outer-box IoU 0.872 **missed** the fixed 0.90 target; it included the margins | Counted UI below the table: 5×4, IoU 0.618 |
| Cropped spreadsheet with row/column headers | 13×5, box covers the whole image | 13×5. The visible next row/column is clipped; we didn't score a whole-table truth here |
| Blank, horizontal rules, separate CSS boxes, text-drawn truth table | No ruled table in all four | No ruled table in all four |

IoU is overlap divided by the union area of the measured and expected boxes. No result supplies measured bounds for each cell. A reported 4×4 layout is not proof of 16 separate cells. The criteria were written locally before extracting the results, not publicly preregistered. The five real images are existing licensed fixtures, not a new holdout. The two VisualEditor screenshots are related. There is no performance ranking or general document-accuracy score.

## Decision

Use the existing clean base-only setup when rough grid geometry is the job. There is no per-request guarantee that `tables` won't call OCR on a machine where the wrapper is installed. Avoid a general “no AI” switch: it would imply guarantees about other modules, plugins and third-party code that this experiment didn't test. The existing word-limit, ordering and bounding-box options affect OCR output, not whether the reader runs. If a real mixed-install caller needs this guarantee, prefer a **table-specific, opt-in** choice: keep defaults, start no reader and distinguish “not requested” from “unavailable or failed.” This study proves the surprise, not how many people need another option. No runtime, dependency, schema or version changed. Measured December 28, 2026, on 0.32.9.

## Reproduce

1. Use fresh base-only and OCR-enabled environments with the [recorded versions](environment.json). Keep plugins off. Install the five Wikimedia originals named `spreadsheet.png`, `merge.png`, `split.png`, `truth.png` and `cssgrid.png` in one local directory, using the exact links, licenses and hashes in the [original manifest](../../../../benchmark/table-cell-evidence/freeze.json). No source screenshots are redistributed here. Four synthetic PNGs are built locally.
2. From this evidence directory, run the command below with absolute paths. The driver checks the original hashes, sends real local requests and writes its [per-interface result and call receipts](results.json). It makes no network requests of its own. The probe records Python subprocess, socket, OCR wrapper, classifier/DNN loads and plugin-discovery boundaries; it is not a system-wide guarantee. A separate opted-in faces/discovery control recorded two cascade loads and one discovery per interface; the OCR-enabled positives validate the reader probe.
3. The committed harness reproduced the raw results byte-for-byte on a second run in the recorded environments. Use `python overview.py my-results.json my-comparison.svg` to redraw the synthetic grid evidence. The dashed rectangles use the returned outer boxes. See the [frozen criteria](PROTOCOL.md) for the independent projection and pass/fail rules.

```sh
/path/to/ocr/bin/python measure.py \
  --base /path/to/base/bin/python --full /path/to/ocr/bin/python \
  --fixtures /absolute/path/to/five-images \
  --frozen ../../../../benchmark/table-cell-evidence/freeze.json \
  --out my-results.json
```

**Package check.** This study is outside the distribution. With the same Python 3.12 and setuptools 84.2.1 build, updating the packaged README's guide link changed the wheel from 156,877 to 156,913 bytes (METADATA and RECORD only). All 43 runtime files matched. The source archive went from 252,151 to 252,186 bytes in this run; its only changed file contents were the README and its two metadata copies. Fresh base-only wheel Python/CLI/MCP checks passed. The full pinned suite still passes all 1,810 cases; its separate tooling suite passes all 11 tests.
