# Reading numbers from a selected part of a scan

**Decision: do not change OCR or add a numeric-inspection API based on this experiment.** Cropping and using a different Tesseract segmentation mode can recover some numbers, but can also damage correct readings and give false reassurance.

The [earlier page benchmark](../real_documents/README.md) reported a printed `30` read as `80` without a warning despite a 93.3% page-level mean confidence. Current OCR only attempts alternate image passes when the average is below 75 or no words are found. When it does, numeric conflicts are based on overlapping words from the original and alternate passes (bounded to the first 500 words per pass and 20 warnings). Confidence is an OCR heuristic, not a calibrated probability that a digit is correct. Returning more word locations in 0.7.0 does not change recognition.

## Method and limits

We manually selected and visually transcribed 35 printed numeric targets and four blank controls from four historical, public-domain U.S. Census scans. The development set includes the previously exposed prose page and statistical table crop. The confirmation set uses two distinct physical pages from the same two editions, previously rendered/visually considered but never run through the earlier OCR benchmarks. These are not representative of all documents, fonts, languages, receipts or financial data. No random sampling, no PDF text extraction, no private images, no remote inference. Labels and crop boundaries were fixed before running OCR; an independent reviewer should check visually ambiguous glyphs against the source scans before treating any exact counts as authoritative. Source PDFs and rendered pixel files have SHA-256 hashes in [manifest.json](manifest.json); source render reproduction was verified.

The baseline invokes Blindsight 0.7.0 OCR on the same precisely chosen source-pixel crop. This is not whole-page recognition; operator selection is a substantial prerequisite and the results are not an automatic number detection benchmark. The alternatives use a 3× bicubic grayscale crop and 10-pixel white border. No digit whitelist. PSM 7 is the candidate primary and PSM 8 its comparison; PSM 13 was examined only on development. The candidate and gates were recorded in [protocol.md](protocol.md) before the confirmation run. All raw readings, including garbage, are included in the JSON records. Numeric answers are strictly ASCII integers with optional correctly grouped commas and dollar sign; only whitespace adjacent to commas is normalized. Invalid strings are abstentions, including malformed numeric-looking strings. Blank controls are separate.

## Observed results

| Split | OCR method | Exact / targets | Wrong numeric | Abstain |
| --- | --- | ---: | ---: | ---: |
| Development | Existing crop OCR | 5/16 | 0 | 11 |
| Development | PSM 7 | 12/16 | 1 | 3 |
| Development | PSM 8 | 9/16 | 2 | 5 |
| Confirmation | Existing crop OCR | 8/19 | 3 | 8 |
| Confirmation | PSM 7 | 9/19 | 6 | 4 |
| Confirmation | PSM 8 | 3/19 | 7 | 9 |

On confirmation the candidate lost three correct baseline values (`353,011`, `28`, and `$211`). The pair produced one true warning out of six wrong primary numeric answers (17%), and four false warnings among nine correct primary answers (44%). Both modes agreed on the wrong `05` for printed `95`. In development both modes agreed on `108,549` instead of `198,549`, which baseline had read correctly. For the original problematic printed `30`, baseline crop OCR abstained, PSM 7 read `30` correctly, and PSM 8 hallucinated `380`: the resulting conflict tells the operator to check but cannot identify the correct answer. The four blank controls yielded no valid numeric answer in any tested mode, although both retries produced raw nonnumeric garbage on every blank.

On this host, Tesseract 5.5.0 with OMP_THREAD_LIMIT=1, the retry pair cost median 378.2 ms CPU and 378.6 ms wall per development target, and 429.2 ms CPU and 426.7 ms wall per confirmation target. Existing crop baseline medians were 353.3/358.2 ms CPU/wall and 394.6/395.0 ms respectively. These timings include subprocess work, not network or whole-page OCR, and do not imply equivalent performance on another host. The candidate failed correctness preservation, true-warning coverage and false-warning gates; no numeric blank and CPU gates passed. No further tuning was done against confirmation. See [summary.json](summary.json).

## What to do instead

Keep default recognition unchanged. Existing region inspection is useful for seeing what OCR reads from a particular region, but even when different readings agree, someone must verify important figures against pixels or another independently trusted source. Don't infer exact financial accuracy, silently replace digits or scan all numeric words with more retries. A future study should freeze a much larger independently reviewed corpus across document categories, including low-quality receipts, printed forms, tables, punctuation, decimals and plausible near-miss digits, subject to accessible licensing and no personal data.

## Reproduce

With the existing optional OCR environment, Poppler and Tesseract installed, from the repository root:

```sh
python benchmark/numeric_evidence/probe.py prepare /tmp/numeric-scans
OMP_THREAD_LIMIT=1 PYTHONPATH=. python benchmark/numeric_evidence/probe.py development /tmp/numeric-scans /tmp/development.json
OMP_THREAD_LIMIT=1 PYTHONPATH=. python benchmark/numeric_evidence/probe.py confirmation /tmp/numeric-scans /tmp/confirmation.json --modes psm7 psm8
python benchmark/numeric_evidence/score.py
```

The final command scores the checked-in results; to score a new run, use the same `summarize()` function with the new JSON. Scan rendering must match the pinned PNG hashes. Exact tool versions matter. This study only adds benchmark artifacts; the package remains 0.7.0, with no runtime files or dependencies changed.
