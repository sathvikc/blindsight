# Archival print scans: an evidence check

This small benchmark tests actual government publication scans, not text drawn by our own fixture generator. It is a targeted stress test, not a representative OCR dataset. It does **not** demonstrate improvement over main in this document category. The earlier [synthetic document benchmark](../documents/README.md) remains separate.

## Source and scope

All pages come from the US Bureau of the Census, US Government Printing Office, early 20th-century public-domain editions:

- [Bulletin 111: Cotton Production and Statistics of Cottonseed Products: 1910](https://www.census.gov/library/publications/1910/dec/bulletins/agriculture.html), printed 1911.
- [Thirteenth Census, Volume V, Agriculture 1909 and 1910](https://www.census.gov/library/publications/1913/dec/vol-5-agriculture.html), Census publication page dated 1913, chapters and appendices; the [USDA historical archive for the 1910 census](https://www.nass.usda.gov/AgCensus/archive/census_year/1910-census/index.html) explicitly lists public domain (Public Domain 1.0).

The exact PDF URLs and SHA-256 hashes are in [manifest.json](manifest.json). PDF image inventories show embedded 1-bit, 300-ppi scan images with JBIG2 encoding; these are digital renditions of scans of printed publications, not new vector PDF forms. Poppler decodes the pages at 160 DPI. We ignore embedded searchable PDF text and inspect pixels directly, rather than using another OCR system to define truth. Two printed schedules are unfilled exemplars, not responses. No source images, PDF files, record names, or private responses are copied into this repository; only public printed targets and measured outputs are committed.

Six distinct pages, nine inputs:

- appendix PDF page 1 (title);
- cotton PDF page 7 (two columns of dense prose);
- cotton PDF page 5 (partially ruled table) and a crop of its data rows;
- chapter 10 PDF page 2 (dense statistical table, physically curved ruling);
- appendix PDF pages 28 and 36 (blank agricultural schedules with mixed layouts, fine print, dotted fields, and rotated labels);
- two crops from page 36 containing only blank paper and unfilled dotted grid regions, respectively.

The crop and its parent are correlated, as are the two negative crops with their parent. The sources share publisher, historical era, monochrome scanning process, English language and type styles. No picture of a receipt, handwriting, modern business form, phone-captured page, color or multilingual material was tested.

## Frozen method

The local pre-run protocol commit was `b0df1d95b8c294a2af83a452af6d232e17dd1b70`, tree `76ab0138c154f38e2a8bea7afb9b66e49502e1bd`. Its identical GitHub tree is in commit `6e64f103721fd838bb0c4b5e4ebfc807640c5fd1`. The 49 printed targets, coordinate windows, pairwise reading-order comparisons and source/crop hashes were chosen by visual inspection before executing either OCR run. No alternate candidate implementation was tested or tuned here.

- A line target is an exact case/punctuation-preserving substring of one reported OCR line whose center falls inside the visually specified pixel window. A word target requires the exact returned word string at its reported center within the window. No concatenation across word boxes or correction of OCR punctuation or capitalization is permitted.
- Classify exact, multiple exact matches (ambiguous), wrong/fragmented text in the window, or no returned box in the window. Missing-location is not necessarily a missing text token: the API limits word_boxes to 80 entries, and text can be present without a returned location. The exact target score is therefore a **public location-evidence test**, not character/word error rate.
- One target is an annotation error discovered after freezing: the left-column weather line is approximately 7–10 pixels below the specified y-window. Keep the frozen score and unresolved ordering pairs unchanged; do not assign this one miss to OCR or silently repair the label.
- For ordered pairs, both unique exact line matches must exist; otherwise unresolved. Count table detections and inspect reported grid dimensions/cells. The statistical tables have hierarchical headers and incomplete horizontal ruling; reconstructing them is not a claim or supported contract of the fully ruled-table module.
- Both blank crops must produce no OCR words; there is no assumed semantic field-value extraction from the blank schedules.

Run the two source trees in the same environment (Python 3.12.16, x86-64, NumPy 2.5.5, OpenCV 4.14.0 single thread, Pillow 13.0.0, pytesseract 0.3.13, Tesseract 5.5.0, Poppler 26.05.0). The preparation command checks the pinned PDF hash and prints PNG hashes; run refuses mismatching PNGs. Preparation needs curl, pdftoppm and Pillow. No new runtime dependency.

```sh
mkdir -p /tmp/blindsight-document-fixtures
python benchmark/real_documents/probe.py prepare /tmp/blindsight-document-fixtures
# Run from each checked-out version with the same Python environment.
# BENCH is the absolute path to this directory in the benchmark checkout.
PYTHONPATH=. python "$BENCH/probe.py" run /tmp/blindsight-document-fixtures /tmp/result.json
```

The checked trees were main 0.3.0 `b1d77c8895b145d71b052fdd1d9476ca1639ae5b` (tree `5ee2f9969ddd7ccb6d0e8bb663fa2d6363927752`), and evolution 0.6.3 `6ac5788a515f6436e6cb01462a592d2f3774e448` (tree `99fe75d6298716d5626955b7265949d2eb791be3`), in that same environment. Evolution was run first, then main. Module outputs, timing, exceptions and nearby evidence are preserved in [main.json](main.json) and [evolution.json](evolution.json).

## Observed results

Scores identical on the two trees:

| Input | Exact | Wrong/fragment | Missing location |
| --- | ---: | ---: | ---: |
| Title | 3/3 | 0 | 0 |
| Dense prose | 3/6 | 3 | 0 |
| Cotton full table (includes title) | 0/10 | 1 | 9 |
| Cotton rows crop | 0/9 | 3 | 6 |
| County table | 2/8 | 0 | 6 |
| General schedule | 3/6 | 3 | 0 |
| Plantation schedule | 2/7 | 2 | 3 |
| Total | 13/49 | 12 | 24 |

No ambiguous multiple exact-location matches; one of five selected prose-order pairs correct and four unresolved (including pairs affected by the single annotation defect). No claim about global reading order. Of the 24 exact numeric cell-position word targets (including the nine repeated crop targets), zero matched, 21 had no returned word box in the chosen location, and three had fragmented words. For example, the crop exposed two pieces for 11,965,962 and three for 12,005,688. The numeric text may still appear in nonlocalized line output; the result is evidence of unusable strict **cell-position** output, not proof that every digit is absent.

Neither version reconstructed the two statistical table pages or the cropped rows as a table (the partial-rule layout is outside the current contract). Both reported one 2-row by 4-column table in the general schedule, visually identifiable as the office memorandum grid at the upper right, whose printed grid has 2 rows and 6 columns. Both merged neighboring headers. Evolution's outputs include "Char. Ine," and "Products. .‘Prodnets nat fed.", rather than separate printed headers. Both returned no table on the rotated-header plantation form. These are not reliable field or table-cell extractions.

Both negative crops returned zero words and zero detected tables. This is two related negatives, not an estimate of real-world false positives.

Evolution detects 20 numeric disagreements on the county scan and seven on the plantation schedule. Main has no corresponding warning field. The warning is useful evidence of conflicting readings, not proof a reading is correct. The dense prose scan silently reads printed “30” as “80” despite 93.3% mean confidence and no disagreement flag; it used only the original pass. High confidence is not a guarantee of correctness. The general form used the original pass on evolution, binarized on main, with the same exact score (three of six). Differential candidate execution and the 10-second Tesseract cap can affect outputs.

One unreplicated, sequential timing run, including OCR module execution and possible multiple passes but excluding fixture preparation and context load: median 4.84 s main versus 4.63 s evolution per input; sum 65.82 s versus 54.86 s. Table medians 37.0 ms versus 35.9 ms. No speedup claim: shared-machine load, run order, differing pass choices and timeouts confound this. No OCR exception returned at the module boundary in this particular run. A candidate pass can fail without propagating an error.

## What to test next

This is a benchmark-only change with no version bump, API change or accuracy claim. The high-confidence numeric substitution and the 80-word spatial evidence cap are more actionable than indiscriminately adding OCR passes. Choose one candidate before collecting a fresh independent scan set: e.g. expose optional bounded complete word locations with explicit truncation, and compare true numeric-position retrieval against an independent source. Keep exact digits distinct from split fragments, and assess runtime/payload tradeoffs. Separately, evaluate structured rows for partially ruled statistical tables only if row/column association can be verified; avoid reporting guessed grids. Include modern public blank forms, separately licensed photographed print, negatives, mixed orientations and multilingual material before making broader claims.
