# Avoid unused working arrays when only OCR runs

![Measured peak memory on actual single and batch text queries](proof.png)

The built-in OCR module reads the full visual PIL image. It does not use the separately resized working RGB, gray or BGR arrays. Recovery also computes its own grayscale from the full visual image. Skipping that unused preparation is a narrow memory optimization, not a recognition change.

## Frozen feasibility (installed 0.42.0)

The exact 0.42.0 wheel (`3f9279c58001c4e95cbf33e46986aceb4172f7795c1881c2752c1b88bec96924`) and common Python/dependencies were used for both alternatives. The prototype temporarily omits only the unused final working-array prep, using unavailable sentinels in the internal experiment, not a proposed public API. No installed files were modified. [Protocol](protocol.md) and [source freeze](frozen.json) SHA-256 `4618bb412bc07db7cce579ff72dff45c6648de8a731586e3f2473c8d0d84886e`.

Every 52 fresh process visit (12 source/selector plans) preserved exact public OCR JSON/text, recognition pass, engine calls and load count. Some cases are real source files already used in other performance studies. A separate 56-process balanced AB/BA repeat preserves the original trials and measures adverse or noisy selector cases, including an actual 1×1 image. [All original results](results.json.gz) · [Repeat freeze](frozen-repeat.json) · [All repeats](repeat-results.json.gz).

| Source | Context median ms, old → skip | Public OCR median ms | Parent peak MiB |
| --- | ---: | ---: | ---: |
| GNOME | 35 → 10 | 399 → 296 | 95.3 → 85.0 |
| CDC | 88 → 35 | 726 → 553 | 113.3 → 90.9 |
| FDA | 89 → 37 | 1,471 → 1,497 | 113.3 → 91.5 |
| VA | 89 → 36 | 1,017 → 985 | 113.3 → 91.3 |
| Photo, two engine passes | 138 → 30 | 1,253 → 1,199 | 143.7 → 133.9 |
| Staggered text example | 41 → 15 | 487 → 404 | 101.2 → 86.8 |
| Display JPEG, recovery | 14 → 8 | 449 → 334 | 97.3 → 95.8 |
| Later GIF | 10 → 7 | 284 → 310 | 92.9 → 92.5 |
| TIFF page | 27 → 48 | 258 → 268 | 93.7 → 93.7 |
| ICC source | 11 → 105 | 314 → 455 | 90.3 → 90.1 |
| Alpha | 24 → 17 | 272 → 276 | 95.3 → 86.7 |
| Crop | 26 → 8 | 469 → 389 | 112.7 → 100.9 |

Seven repeated plans, three randomized AB/BA pairs each; five extra selector cases, one pair each. The balanced repeat still shows FDA public OCR latency 1,572 → 1,643ms despite context 119 → 40ms and parent 113.2 → 91.7MiB. TIFF page 259 → 300ms (adverse) and nearly unchanged parent peak. ICC single-pair anomaly disappears in repeats (353 → 303ms, context 15 → 11ms); true 1×1 has no material memory advantage. Full recorded ranges, not selected best runs, are in the raw receipts.

## Actual known-text user operations

A predeclared [six-plan freeze](known-text-freeze.json), four balanced AB/BA pairs per plan, 48 more fresh processes. Compare public single and batch on the same known strings used in the original text-query study; every returned JSON digest and one-load count is identical.

| Source / operation | Parent peak MiB, old → skip | Context median ms | Whole call median ms |
| --- | ---: | ---: | ---: |
| GNOME single | 95.28 → 84.88 | 35.5 → 9.6 | 330 → 306 |
| GNOME batch | 95.03 → 84.84 | 22.5 → 10.2 | 276 → 302 |
| CDC single | 113.25 → 90.85 | 87.4 → 32.7 | 686 → 569 |
| CDC batch | 113.22 → 90.92 | 78.9 → 31.3 | 622 → 547 |
| FDA single | 113.11 → 91.49 | 92.9 → 41.0 | 1,584 → 1,525 |
| FDA batch | 113.21 → 91.50 | 91.3 → 40.0 | 1,580 → 1,456 |

[All fresh-process results and exact digests](known-text-results.json.gz). The useful result is a lower Python process peak on these larger calls, not a universal speed improvement. Initial high-water difference within each paired comparison is small and actual recorded. On Linux, child `ru_maxrss` may inherit pre-exec parent high-water (often mirrors the parent here); it cannot establish Tesseract-specific allocation or combined process memory. Parent and child values are kept separately, not added. Pre-call and peak are absolute high-water, not incremental allocations. No overall system memory or generic OCR accuracy claim.

Six additional real negative-control pairs retained the same missing-reader output and error: missing file, corrupt file, invalid display/later frame, unsupported ICC GIF and invalid TIFF page. [Results](negative-results.json).

## Decision

Use a private OCR-only context for exactly the built-in OCR module selected alone. No working arrays in that private type. The public `load_context` retains the same signature and returns the same complete `ImageContext`. Mixed selections, standard descriptor, `read_text` (OCR plus tables), and third-party plugins still receive working RGB and gray. The source validation, decode, alpha/ICC/orientation and page/frame handling are shared, not duplicated.

All inputs and source hashes are recorded in each freeze. The real published screenshots/PDFs/photo come from previously verified [adoption](../adoption-readiness/sources.json), [palette](../native-color-palette/sources.json), and [perspective](https://github.com/sathvikc/blindsight/tree/2d2337b55dfc5a4c68f8e82a79673035324e98cf/benchmark/explicit-perspective) source recipes, with licenses and original hashes there. TIFF test from [prior workflow](../context-gray-memory/workflows.py). No distributed third-party imagery added.

Replay using exact 0.42.0 OCR and base installs, Python 3.12.16, NumPy 2.6.0/Pillow 13.0.0/OpenCV 4.14.0.94/pytesseract 0.3.13/Tesseract 5.5.0, `OMP_THREAD_LIMIT=1`. Copy scripts and the frozen inputs to `ocr-context-study` beside the existing source replay folders, with `text-batch-study/frozen.json`. `negative.py` uses the base and OCR venv paths listed in its source. Run `measure.py run`, `additional.py`, `known-text.py run`, and `negative.py`. Use the installed 0.42.0 baseline, not the newer implementation, for this prototype replay.

## Installed 0.42.1 confirmation

![Installed wheel comparison under identical dependency files](installed-proof.png)

Two exact local wheels installed into separate import targets, with one interpreter and verified identical runtime dependency file paths. Every 96 fresh paired process visit across 18 plans preserves exact returned JSON (and text for public OCR extraction). The 48 actual single/batch visits and 48 public OCR-only/selector visits use AB/BA order and a single source load. Median pre-call high-water 61.24–61.33 MiB across these visits; measured absolute parent high-water differs from the prototype, which imported additional inspection and experiment code, so compare only within each run. [All raw measurements and digests](installed-common-results.json.gz).

| Actual operation | Parent peak MiB, old → new | Context medians ms | Whole call medians ms |
| --- | ---: | ---: | ---: |
| GNOME single | 74.53 → 64.15 | 25.5 → 8.6 | 283 → 268 |
| GNOME batch | 74.55 → 64.15 | 25.5 → 8.7 | 305 → 296 |
| CDC single | 92.36 → 70.17 | 81.3 → 32.8 | 645 → 654 |
| CDC batch | 92.34 → 70.14 | 88.5 → 34.2 | 632 → 591 |
| FDA single | 92.37 → 70.76 | 100.5 → 49.4 | 1,737 → 1,653 |
| FDA batch | 92.36 → 70.75 | 93.2 → 43.1 | 1,587 → 1,698 |

The installed whole OCR-only photo parent median is 119.82 → 110.30MiB, context 183 → 37ms; alpha 74.29 → 65.87 and crop 91.91 → 79.93. Actual whole public OCR-only latency remains mixed (GNOME 281→317ms, VA 1,051→1,105, display recovery353→456, FDA batch1,587→1,698). Smaller source selector cases have little peak benefit (TIFF page 70.03→69.88, ICC 67.13→67.04). All measured outputs and recovery are unchanged. No child memory or whole-process-tree/system peak assertion; `ru_maxrss` child values are recorded separately with the inheritance limitation above.

Fresh independent base and OCR wheel environments also confirmed 20 actual OCR and mixed source plans, five base-only missing-reader plans, and five unaffected default/pairwise/native palette plans, each through Python, CLI and modern/strict/legacy MCP against actual 0.42.0 Python output. This verifies 150 exact transport results; three actual `read_text` (OCR + tables) protocol outputs and all 18 old MCP tool definitions also agree. [OCR and mixed data](installed-entrypoint-results.json.gz) · [missing reader](installed-base-results.json.gz) · [unchanged default/pairwise/native](installed-unchanged-results.json.gz) · [read_text](installed-read-text-results.json.gz). Full suite 2,396 passed, zero skipped/errors/failures, strict changed-line gate passed. All 49 runtime modules compared; only version, context, extraction routing and OCR type annotation/comment differ. Package dependency metadata and MCP schemas unchanged. [Release checks and evidence hashes](release-checks.json).

Replay with two independently installed local wheels (not the unrelated PyPI name) and a single interpreter with pinned OCR dependencies. Install copies via `pip install --no-deps --target /tmp/blindsight-0420 /path/to/0.42.0.whl` and similarly for 0.42.1. Copy all `installed-*.py` scripts and frozen inputs to the same scratch layout as the earlier study.

```sh
OMP_THREAD_LIMIT=1 /path/to/shared-ocr/bin/python -I ocr-context-study/installed-common.py run /tmp/blindsight-0420 /tmp/blindsight-0421
OMP_THREAD_LIMIT=1 /path/to/ocr-0421/bin/python -I ocr-context-study/installed-entrypoints.py /path/to/ocr-0420/bin/python
OMP_THREAD_LIMIT=1 /path/to/base-0421/bin/python -I ocr-context-study/installed-entrypoints.py /path/to/base-0420/bin/python base
OMP_THREAD_LIMIT=1 /path/to/ocr-0421/bin/python -I ocr-context-study/installed-unchanged.py /path/to/ocr-0420/bin/python
```
