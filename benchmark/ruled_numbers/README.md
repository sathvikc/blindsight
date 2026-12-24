# Ruled and partially ruled printed numbers
**Decision: keep 0.7.4.** This study expands the known evidence, not the runtime. The closed-grid cleanup worked well on development synthetic cases, but substituting its strings for the independently located flat OCR would not be a safe correction. Partial boundaries do not establish a complete grid. We did not test or ship a new candidate, nor change thresholds after confirmation.

## Lawful sources and scope

Two additional US Internal Revenue Service aggregate publications (not personal records):
- [Statistics of Income 1968, Individual Income Tax Returns](https://www.irs.gov/pub/irs-soi/68inar.pdf), PDF pages 13 and 14. Poppler `pdfimages -list` identifies one 300ppi bilevel CCITT image per sampled page (3654×3296 and 3663×3296). These are digitized printed scans.
- [Individual Income Tax Returns 2022, Publication 1304](https://www.irs.gov/pub/irs-pdf/p1304.pdf), PDF pages 51 and 52. These selected pages have no embedded raster images in the Poppler image inventory. They are born-digital; rotate the rendered sideways page clockwise before cropping.

Both are official federal agency statistical publications under [17 USC §105](https://copyright.gov/title17/92chap1.html#105); the [IRS's copyright guidance](https://www.irs.gov/irm/part21/irm_21-003-006) states IRS publications are not copyrighted. Credit: US Treasury, IRS, Statistics of Income Division. We sampled short numeric table regions rather than arbitrary whole pages; page numbers are **PDF indices**. Source PDF hashes, parent PNG hashes, transformations, exact final PNG hashes, value/window pairs and font hashes are in [manifest.json](manifest.json). No PDFs/images, personal records, EXIF or sensitive metadata are checked in or uploaded. Rendered rasters were visually enlarged and transcribed before any OCR, not labeled from the PDF's text layer. Omitted visually uncertain entries and a modern footnote marker are explicit in the source annotations. Partial historic crops lack horizontal row separators in the body; modern crops lack enclosing boundaries for a clean whole-grid score. Adjacent pages share source/layout; some values (modern income classes) are identical across split. Four real crops are not four independent document families.

Fourteen new original, generated synthetic images: seven per split. Different seeds, fonts (Liberation Sans vs Serif), dimensions and values, but the same layout families: fully ruled, heavy rules, partial internal separators, low contrast/blur, text close to a rule, unruled aligned text, blank. The four complete-grid synthetic families have 12 known cells each. The partial/unruled cases make no claim of a visible complete grid; report detections separately. Neither real photos of handwritten values nor multilingual material were tested.

Local pre-output [protocol](protocol.md) frozen at commit `85031cbca65a3ad291f689337751aab2a1a11966`, tree `ee27a5c209e81ac68e2dbd75f6346caeb1251276`; [development-only decision](decision.md) at commit `e5c6573982df7f9f6af5f3687f82682e398478b0`, tree `ec9556b77bdc53ffd8a69d3c43c86f6485bbb720`, before confirmation was run (chronology self-reported; remote trees are reproduced). Baseline exact report-only head `fce957ce481df216ce24baaca251f4bd95c737d2`, version 0.7.4. No primary runtime or package change.

## Evidence method and results
The public `extract(..., modules=["ocr","tables"], ocr_word_limit=2000)` entry point is used with Tesseract and OpenCV. The cap is explicitly raised from the default 80; no sample reached even 80 returned words, and no truncation occurred. Single exact token in a disjoint visually labeled half-open window is an exact *location* match; no digit or separator repair, substring or token joining. A wrong/ambiguous numeric target has at least one complete numeric-shaped token without the sole-exact result; it includes correct token plus extra text, not just wrong values. A fragment is nonempty other text, missing is an empty window. None establishes whole-page character or word accuracy. Raw OCR lines and word centers and raw table results in [development.json](development.json) and [confirmation.json](confirmation.json). Grid association separately scores known synthetic full grids only, requiring unique shape and bbox IoU ≥ .90; grid dimensions and bbox cannot independently verify every internal boundary, so this is a targeted row/column evidence test.

| Split/category | Exact / locations | Wrong or ambiguous numeric | Fragment | Missing | Exact cell associations |
| --- | ---: | ---: | ---: | ---: | ---: |
| Dev historic crop | 3/15 | 3 | 1 | 8 | not scored |
| Dev modern crop | 22/24 | 1 | 1 | 0 | not scored |
| Dev synthetic positives (including partial and unruled) | 70/72 | 1 | 1 | 0 | 48/48 closed grids |
| Confirmation historic crop | 6/16 | 7 | 3 | 0 | not scored |
| Confirmation modern crop | 22/24 | 1 | 0 | 1 | not scored |
| Confirmation synthetic positives (including partial and unruled) | 70/72 | 1 | 1 | 0 | 47/48 closed grids |

Totals: development 95/111 exact, 5 wrong/ambiguous, 3 fragmented, 8 missing; confirmation 98/112 exact, 9 wrong/ambiguous, 4 fragmented, 1 missing. Do **not** interpret the difference as an improvement from tuning — same runtime, different cases. Of the seven historic confirmation ambiguous numeric results, six actually contain the expected exact token plus another raw token (a vertical rule read as `|`). This descriptive breakdown does not alter the frozen strict score. One historic number is split into two tokens. A returned exact-looking number is not proof of correctness outside its annotated scope.

Representative errors:
- Dev modern printed `-50,445` read as `50.445`; confirmation printed `-164,160,281` read as positive `164,160,281`.
- Confirmation near-rule printed `4,411` lacked its thousands separator in flat OCR; tables had the correct cell string. In the closed-grid confirmation, both flat OCR and tables read `-244.84` as `-244,84`. The latter is not a valid numeric string under the frozen grammar and is scored fragment, but must not be treated as a safe value.
- No table reported for either partially ruled historic crop. Both modern crops yielded one reported 4×4 table. The crop truth covers only selected regions without a closed outer grid; we cannot score those detections as correct table structure, nor infer a missing column or reconstruct omitted rows. Partial-rule, unruled and blank synthetic cases had zero tables in each split. Both blanks had zero flat words. Every module returned available.
- Heavy-rule development flat OCR lost a sign/fragmented another value while all 12 table cells were exact. But the sign errors on actual publications and malformed cell in confirmation make blind replacement of OCR text unsafe. The prior numeric-retry study already showed worse wrong-value counts when trying alternative OCR modes.

Single exploratory request wall times (includes both OCR and tables) ranged 323–1173 ms development, 495–1480 ms confirmation on an unreserved shared host; no speed comparison or latency claim. No additional recognizers or per-cell retries. Reports include availability, pass selection, confidences and disagreement signals; these were not evaluated as error calibration. The value of this result is the evidence of which errors occur, not a reason to impose arbitrary OCR preprocessing or a generalized partial-grid parser.

## Reproduction

Environment: Python 3.12.16, NumPy 2.3.5, Pillow 13.0.0, OpenCV 4.14.0 (single thread), pytesseract 0.3.13, Tesseract 5.5.0, Poppler 26.05.0; Liberation font files pinned by SHA. Existing optional OCR environment only. No new runtime dependencies/model downloads. Exact all 18 generated fixture hashes/manifest reproduced byte-for-byte on this host. Full existing suite: 276 passed (one unrelated installed pytest plugin deprecation warning). No runtime files changed.

```sh
export PYTHONPATH="$PWD" OMP_THREAD_LIMIT=1 OPENBLAS_NUM_THREADS=1
python benchmark/ruled_numbers/probe.py prepare /tmp/ruled-fixtures /tmp/ruled-manifest.json
cmp /tmp/ruled-manifest.json benchmark/ruled_numbers/manifest.json
python benchmark/ruled_numbers/probe.py dev /tmp/ruled-fixtures /tmp/ruled-dev.json
python benchmark/ruled_numbers/probe.py confirm /tmp/ruled-fixtures /tmp/ruled-confirm.json
python benchmark/ruled_numbers/summarize.py
```

The summary classifies the checked-in raw evidence and asserts that scores reproduce the frozen annotations. Different OCR engine versions or font hashes may change results. For a new candidate, use independent pages/crops or synthetic layouts rather than tune on these exposed cases. Important numeric decisions still require pixel inspection or a trusted independent data source, no automatic sign/punctuation normalization or invented digits.
