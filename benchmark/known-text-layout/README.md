# OCR layout hints: do not add a new setting

**Decision: no runtime change.** For these published examples, changing Tesseract's page segmentation mode does not improve enough independent sources. A tighter caller-selected crop solves the strongest observed problem using the existing API.

![Actual source crops and measured located-query counts](proof.png)

## Frozen primary and controls

| Authored source / intended crop | Default | PSM7 single line | PSM11 sparse |
|---|---:|---:|---:|
| GOV.UK single-button and tight crops | 12/12 | 12/12 | 8/12 |
| GOV.UK two-button group | 2/2 | 2/2 | 1/2 |
| USWDS single-button crops | 3/12 | 6/12 | 0/12 |
| USWDS groups | 6/14 | 6/14 | 4/14 |
| IRS W4 new document isolated labels (supplement, previous agency family) | 7/8 | 7/8 | 7/8 |
| IRS W4 sparse row | 1/3 | 2/3 | 1/3 |
| IRS W4 multiline (wrong line-layout control) | 4/4 | 0/4 | 4/4 |

Counts require the predeclared authored label location criterion, not just returned word strings. GOV.UK variants and USWDS styles are correlated within their source family. PSM7 adds three qualified USWDS locations but four additional unqualified located candidates (observed strings with geometry outside the agreed criterion). Two existing group candidates also fail the geometry criterion. The primary gate required five additional qualified targets across at least two independent new families with no more than 10% loss. It **fails**; PSM11 loses real groups. IRS W4 is a new published document but IRS appeared in earlier OCR work, so it cannot supply the new-family criterion.

The full 159-plan freeze includes 12 missing-language plans, all unavailable before a reader call. All impossible or known-outside-ROI literal queries had no observed matches on available plans. This does not mean forced segmentation is safe: the blank W4 field yielded `ee`, the plain white synthetic control `oO`, and lines-only `SSS` under PSM7; default/sparse emit no words in those controls. The synthetic icon-only graphic yielded `VUE D` in all three modes. These are measured raw OCR hallucinations, not observed matches to our arbitrary negative query strings. Preserve uncertainty. For the prior CMS Hindi/English source, actual combined ordered `hin+eng` and `eng+hin` agree on all three query counts in the one-line crop; forced-line mode loses all three on the multiline crop, while default and sparse preserve all three. The English phrase boxes have split authored PDF search records and were deliberately marked lacking a single geometry oracle; their count evidence is still reported. Missing pack in either order stays unavailable, not zero.

## A simpler answer: crop closer to the known text

After the original results exposed border artifacts, we froze a separate, explicitly exploratory all-12 USWDS tight-text crop control, using authored DOM Range bounds plus 3px. No source or query replaced the primary cohort. **All 12/12 usefully located with the current default**, versus 3/12 with the whole-button ROI. PSM7 and PSM11 also get 12/12 on this tighter ROI. This is a controlled screenshot result using authored crop coordinates, not automatic detection or a universal 3px margin recommendation. Prefer caller-known text areas over thick image/control borders when available; verify returned geometry against the image. The existing `locate_text` and `locate_text_batch` already accept explicit normalized crops.

Example using the frozen USWDS `Hover` example (1000×800 source, actual authored tight bounds recorded in `tight-supplement-freeze.json`):

```python
from blindsight import locate_text
result = locate_text("uswds-0-1.png", "Hover", crop=[162/1000, 568/800, 217/1000, 594/800])
```

No recognition guarantee, semantic label claim, or proof of absence. This experiment is not a general OCR benchmark; it is a deliberately targeted caller-known UI/document crop comparison.

## Direct engine and reproducibility

The exact source checkout is `1b742b327fdb8a50671974cb5af393cb782a9be9` (0.47.0 review candidate). No package/runtime edits or public API changes. Scratch monkeypatch forwards only the fixed PSM value to every existing Tesseract pass; baseline actual `locate_text_batch` runs the same code/recovery with no config. The independent direct CLI runs the exact provider-prepared original-pass raster (`pytesseract.save`) using the same explicit language/PSM, TSV output. All **183/183** actual prepared original word text/confidence/box/line records exactly agree (147 initial, 36 supplemental); recovery passes are separate recorded library receipts. No better-than-Tesseract claim. Timings are individual reader-call wall times on one host; whole-call timing includes the extra direct comparison, so it is not a runtime speed benchmark.

Frozen [protocol](protocol.md), [UI](ui-freeze.json), [document](pdf-freeze.json), [negative](negative-freeze.json), [mixed](mixed-freeze.json), [queries](query-freeze.json), [tight supplement](tight-supplement-freeze.json), [tight queries](tight-supplement-queries.json), [summary](summary.json), [all first receipts](results-ui.json.gz), [all supplement receipts](results-tight-supplement.json.gz). Actual Chrome for Testing 156.0.8078.4, Tesseract5.5.0, Python3.12, NumPy2.3.5, Pillow13, OpenCV4.14.0.94, pytesseract0.3.13. The system English/osd data were copied unchanged to scratch alongside pinned licensed upstream Hindi/Spanish data; only Hindi is exercised here. No runtime/model download or host configuration change. The CMS source is the exact prior published PDF, not fresh held-out data. Source files/language packs are not redistributed. The original USGS and USCIS PDF public endpoints returned403, NARA redirected to HTML and linked PDF404, before OCR freeze; IRS blank W4 actual authored source recovered. Actual published web HTML/CSS/fonts were cached from the two official domains with JS disabled, no missing fetched resource; source hash map in UI freeze. All screenshots are generated local captures, not newly authored template layouts.

Sources: [GOV.UK button examples](https://design-system.service.gov.uk/components/button/) ([public MIT design-system code](https://design-system.service.gov.uk/components/), GOV.UK attribution); [USWDS button examples](https://designsystem.digital.gov/components/button/) ([USWDS CC0 project terms](https://designsystem.digital.gov/about/contribute/), third-party assets retain original licenses); [official blank IRS W4](https://www.irs.gov/pub/irs-pdf/fw4.pdf), federal authored publication; [CMS translated taglines](https://www.cms.gov/files/document/appendix-b-sample-translated-taglinespdf), federal authored source; [Tesseract segmentation guidance](https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html), [pinned Apache-2.0 data](https://github.com/tesseract-ocr/tessdata_fast/tree/87416418657359cb625c412a48b6e1d6d41c29bd). Use source manifest hashes on replay; if live documents/styles change, do not report the original scores as reproduced. The evidence image is a derived illustrative crop of the selected published controls and PDF labels, with actual recorded counts.

Replay in disposable scratch beside the exact checkout; capture scripts and frozen receipts are separate from shipped files. Place current official public source files only if exact hashes match. `capture_ui.py` caches browser requests, `freeze_pdf.py` extracts independent authored text using MuPDF and Poppler, `freeze_mixed.py` records known mixed-language crop. Use the frozen query JSON files, do not regenerate based on OCR outcomes. `measure.py ui-freeze.json pdf-freeze.json negative-freeze.json mixed-freeze.json` and `measure-tight-supplement.py tight-supplement-freeze.json` replay actual source output and direct reader records; `summarize.py` regenerates scored totals and figure. No new product feature is proposed.

## Promoted baseline equivalence

This evidence-only branch is based on the already promoted 0.46.2 commit `ef46a52169e37c15ccd3be0cc572af31241aa533`; initial research ran on the unpromoted-at-execution 0.47.0 candidate above. The source runtime diff contains five files: version in `__init__.py`, native color region/palette and pixel-comparison implementation, and MCP descriptions. The known-text query, descriptor/context, runner, module OCR and other source files remain byte-identical. To avoid relying on that static assessment, replayed **all195 plans on actual 0.46.2 source** with identical input/dependencies and exact same scratch fixed PSM forwarding: every complete returned payload and every recorded raw reader pass is equal to the first 0.47.0 execution, including unavailable and negative controls. [Per-plan exact replay](promoted-base-replay.json), [verification script](verify_promoted_base.py), [source closure hashes](source-closure.json). No promotion of 0.47 is implied by this study.
