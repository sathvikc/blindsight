# Table geometry without cell reading

**The grid detector was not improved.** This study tested whether callers who only want grid geometry can avoid running a table's local OCR reader, even when OCR is installed. It also tested how often existing geometry agrees with an authored table.

## What was measured

Pinned 0.45.0 source `230022187be954b71f151d85fd8b3e0708e3c13d`, installed wheel with NumPy 2.6.0, Pillow 13.0.0, OpenCV 4.14.0.94. Separate fresh base-only and OCR-extra environments used the identical wheel; optional pytesseract 0.3.13 / system Tesseract 5.5.0. Primary Chrome headless 156.0.8078.4, 1600×1400, 1× scale, external network blocked during rendering. The source files, raster hashes and DOM grid/box oracle were frozen before any BlindSight calls. The only synthetic image was a negative blank-text control.

The primary criterion requires exactly one detected grid, correct row and column counts and box IoU ≥ .90, from at least **two independently authored families**. Merged, nested, open, styled and borderless grids are scored separately. The criterion was **not met**: the three passing NLM variations all depict the same table. A later exploratory PDF crop is not part of the primary cohort.

Each image ran three times in randomized fresh processes, for three conditions: base only, installed OCR normally, installed OCR with only the table cell-reader call skipped by a scratch wrapper. That wrapper returned null; it is not a product implementation and produced the old missing/failed label. The benchmark tracked actual Tesseract launches and geometry, text and compact JSON bytes. The simple direct comparator independently thresholds the raster (Otsu) and groups adjacent row/column ink spans covering ≥60% of the whole crop. It has no component or crossing validation and is not a replacement for general table detection.

## Primary results

| Source | Authored rows × cols | Existing geometry | Direct projection | Result |
| --- | ---: | ---: | ---: | --- |
| NASA planetary data, separated | 22×11 | none | 24×11 | miss, wrong direct count |
| NLM unruled | 3×4 | none | none | negative |
| NLM bordered 1 | 3×4 | 3×4 (.966) | 3×4 (.990) | qualifies |
| NLM bordered 2 | 3×4 | 3×4 (.974) | 3×4 (.998) | qualifies, same data |
| NLM bordered 3 | 3×4 | 3×4 (.966) | 3×4 (.991) | qualifies, same data |
| MDN spending, merged | 6×5 | 6×5 (.968) | none | coarse count only |
| MDN sold items, merged | 7×7 | 7×7 (.976) | none | coarse count only |
| MDN nested | 3×3 | 3×3 (.953) | none | outer count only |
| MDN borderless | 4×3 | none | none | negative |
| MDN styled punk-bands | 10×4 | none | 4×39 | negative / false direct grid |
| NOAA climate section, merged | 5×16 | 5×15 (.904) | 5×15 (.991) | wrong column count |
| Blank text control | no grid | none | none | negative |

Parentheses are outside-box IoU, not cell-level correctness. There were 108 primary process visits. All seven detected existing grids had one actual Tesseract read in each normal visit. No base or scratch visit had a reader launch. Their `rows`, `cols`, `bbox` and position were exactly identical in all three conditions. Median normal NLM extraction was 188–197 ms; scratch skipping was 12–20 ms. This is one host and three visits per case, not a universal performance result. No-grid cases do not avoid OCR work because the existing detector already skips it. Eight separate mixed calls on NASA, NLM1, MDN spending and borderless verified identical general OCR digest and table geometry; only table reads disappeared where a grid existed.

## Exploratory PDF workload

After the primary criterion failed, an independent authored BLS sample table and its caller-known three-row body crop were frozen before scoring. BLS is an example with made-up survey data, not a real census. The full merged header plus caption is 6×4 and returned 5×4 (.979). Its body ROI is 3×4 and returned 3×4 (.933); direct projection also returned 3×4 with better box IoU .984. It ran in 175.1ms normally versus 19.7ms without table OCR. A published blank IRS Form 8949 entry block has 11 logical row groups and eight input fields per row; the open outer edges and partial rule structure produced 11×6 in both methods. The three cases had 27 fresh visits, independent of the primary cohort. No positive case was inserted into the earlier score.

## Decision

Add a narrow explicit reader control to existing extraction APIs, not a new recognition method. `table_text=False`/`--no-table-text` skips only the built-in table-cell reader and labels `cells:null` as `not_requested`, even if no grid was detected. General OCR remains separate and can run with other selected modules. No change to geometry, default outputs, cell assignment, detection or accuracy. Direct projection was equal or better on all four eligible positive crops; the value is avoiding unwanted work inside an existing module and preserving the same response API. The primary failure and exploratory limitations are reason to avoid a broader table claim or redesign. The existing base-only deployment remains an alternative.

## Reproduce

The archived `.json.gz` files are gzip-compressed raw records; extract them to a scratch copy before running scripts. `source_receipts.py` checks exact public source bytes and refuses changed upstream files. No external source pages, PDFs or source raster copies are redistributed here; their hashes and reproducible view selection are retained. For Chrome, place the pinned Chrome headless shell at the path used in `capture.py` (or set that path to your exact browser executable). Use Playwright and the same browser version; `capture.py` reads authored DOM geometry before raster extraction, blocks unmatched resources and writes a fresh freeze. Compare exact hashes to the archived frozen files, not just dimensions. The PDF `supplement/freeze.py` uses the recorded PyMuPDF 1.26.6 version and source vector boxes/widget coordinates. The public source examples are not modified.

Run `measure.py BASE_PYTHON OCR_PYTHON` with the two exact installed wheel environments. Run the same `supplement/measure.py` separately for PDF cases. The first instrumented run attempted `list(ndarray.size)` and failed inside the existing optional reader's catch, making OCR output null; it is archived under `failed-instrumentation/`, excluded from every result. The corrected witness records NumPy shape or Pillow size and a real Tesseract process. The source capture similarly switched to an actual viewport raster crop before the initial prefreeze after an offscreen clip failed; no algorithm ran before the freeze.

Sources and rights (no endorsement): [NASA planetary factsheet](https://nssdc.gsfc.nasa.gov/planetary/factsheet/) ([official media policy](https://www.nasa.gov/nasa-brand-center/images-and-media/)); [NLM table documentation](https://www.nlm.nih.gov/web/documentation/TemplateDocumentation/table_scenarios.html) (Courtesy of the National Library of Medicine, [web policy](https://www.nlm.nih.gov/web_policies.html)); [MDN learning-area pinned source](https://github.com/mdn/learning-area/tree/21973263ba859ff3477919087b488157f9d618a6), CC0 license file included; [NOAA climate page](https://www.weather.gov/fwd/dallasloveclimatology) ([disclaimer](https://www.weather.gov/disclaimer)); [BLS accessibility table techniques](https://www.bls.gov/osmr/research-papers/2004/pdf/st040250.pdf), example on PDF page 10; [IRS blank form](https://www.irs.gov/pub/irs-pdf/f8949.pdf), [IRS publications policy](https://www.irs.gov/irm/part21/irm_21-003-006). Official IHS table examples returned HTTP 503 and were not included. No populated tax form or private inputs were used.
