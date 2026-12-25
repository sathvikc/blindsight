# Preserve the OCR engine's sequence

**Result: opt-in engine order in 0.23.0.** This addresses a specific library behavior, not recognition accuracy or general reading-order inference. BlindSight's default sorts native blocks by top-left position and can interleave distinct blocks across adjacent columns.

Discovery found 42.99%, 74.94% and 73.29% pair accuracy in emitted line order on three manually annotated BHL scans of one book, while native word order was 99.95–100%. One independent Federal Register page had 42.88% emitted line-pair accuracy versus 96.84% raw word-pair accuracy. These are different granularities; see [discovery receipts](discovery.json) and [source provenance](discovery-sources.json). The previous rejected column-corridor experiment is untouched.

## Frozen confirmation

The independently selected primary sources each have a clear authored column continuation. Some are explicit article/body crops, not entire complex pages. Whole OCR line rectangles must lie entirely in one independently annotated zone to enter graded cross-zone pairs. Same-zone pairs and ungraded crossing/margin lines are excluded; no oracle recognition is supplied.

| Real authored body scope | Graded lines / all | Default spatial correct pairs | Explicit engine correct pairs |
|---|---:|---:|---:|
| CDC MMWR page 3 | 91 / 96 | 312 / 2068 (15.09%) | 2068 / 2068 |
| NOAA scanned technical memo page 4 | 88 / 89 | 990 / 1932 (51.24%) | 1932 / 1932 |
| USDA Forest Service page 2 | 57 / 57 | 345 / 812 (42.49%) | 812 / 812 |
| National Archives 3-column article crop | 49 / 50 | 311 / 791 (39.32%) | 791 / 791 |
| NIST two-column introduction crop | 25 / 25 | 13 / 156 (8.33%) | 156 / 156 |

All 5 independent authored source families pass the literal gate. Mean per-page pair accuracy was 31.29% versus 100% on these observed, graded cross-zone line pairs. Excluding the strongest gain still improves mean accuracy by 62.97 percentage points. NOAA is an actual full-page bitonal scan, whereas CDC, USDA, NARA and NIST are rendered authored PDFs. This is not a population estimate or proof of accuracy on other pages.

Recognition did not change: 18/19 sampled literal source phrases were recognized on these five bodies (USDA's printed “Citation” anchor was missed). The winning OCR observation hashes were identical on all 19 nonempty inputs. All 20 inputs used the same recognition call counts, including two passes for the historical German newspaper and blank control. The candidate faithfully exposes the engine sequence; it does not improve upon the native engine itself.

New same-book BHL supplement: three source-correlated pages (not independent positive gate families) improved from 64–79% spatial line-pair accuracy to 99.90–100%. Independent PAGE XML gives human-marked region order. Merely preserving order is not enough to read the pages: actual case-sensitive token sequence matches within exactly assigned regions were 367/469, 311/378, 561/653 reference tokens. The German Fraktur challenge was 100% on its 31/56 graded line pairs but only 97/377 exact reference token sequence matches, with 71 returned words unassigned. The default English Tesseract cannot reliably transcribe this historical font/language. These are literal sequence matches, not a standardized word-error rate: segmentation and lost/extra tokens affect counts. See [recognition receipts](recognition.jsonl).

Drawn positives: all three achieved 100% on graded cross-zone pairs, compared with 26.25%, 61.33% and 100% spatial. The third full-width-title control only graded 4/11 lines because native line rectangles crossed zones; that is not full-document order recovery. Single-column controls, a real Wikipedia sidebar screenshot, CDC timeline, mixed NIST diagram/table page, synthetic inset/table and blank have no claimed unique human total order. Engine output always marks `human_order_verified: false`; blank OCR carries empty groups; unavailable OCR yields unavailable. No automatic semantic order classification.

The candidate's median line grouping alone was 0.178 ms versus 0.227 ms for existing spatial grouping (7 iterations per page, one machine). Explicit mode performs both groupings to preserve the original derived geometry link priority; OCR is still the dominant cost. One actual MMWR OCR-only extraction measured 2.81 s spatial / 2.76 s engine, Python-process peak RSS 202,976 / 203,020 KiB (excludes Tesseract subprocess), JSON 331,881 / 333,450 bytes with word extents and 2,000-word limit. [Raw one-page cost](one-page-cost.json). Group ranges and the extra line list are linear in native line count, with no new OCR, dependency or model. No general speed or memory claim.

## Reproduce

See [frozen protocol](PROTOCOL.md), [source identities, exact hashes, annotated zones and license links](manifest.json), [actual baseline](baseline.jsonl.gz), [candidate](candidate.jsonl.gz) and [score receipt](results.json). Public-source image bytes are not redistributed. The BHL images and PAGE annotations are from the pinned FineBooks IMPACT-BHL access-image dataset (CC-BY 3.0 ground truth; 1849 public-domain book). ENP public-domain newspaper and corrected region order are from the pinned public Berlin State Library dataset. The actual screenshots and government publications retain documented attribution.

Primary approaches [recursive XY-cut](https://haralick.org/conferences/71280952.pdf), [optimized XY-cut](https://static.aminer.org/pdf/PDF/000/295/221/optimized_xy_cut_for_determining_a_page_reading_order.pdf) and [Docstrum](https://ieeexplore.ieee.org/abstract/document/244677) support geometric segmentation and reading-order analysis but also leave ambiguous arrangements. We do not implement them to correct an already-ordered OCR stream.

Use `fetch.py /path/to/fixtures` to retrieve only exact frozen public inputs. With those sources locally available and the same Python 3.12, Pillow13, OpenCV4.14, Tesseract5.5, NumPy2.5.5 environment, use `prepare.py` to regenerate fixed images and compare to the manifest. Run `measure.py /path/to/fixtures baseline` with installed 0.22.1 and `measure.py /path/to/fixtures engine` with installed 0.23.0. It records actual winning group observations, same-pass spatial/top-down/engine variants, exact group evidence, coverage and call counts. The [verifier](verify.py) checks the saved raw records; `recognition-check.py` separately measures literal annotations. [Working example](../../examples/ocr-engine-order/README.md).


## Final installed checks

- Final 0.23.0 exercised wheel SHA-256 `33abe65b334ba66279ac51ede55bb63fd6b16610229f862262b6129413949739` before README pinning. The 41 normalized package paths and dependencies are unchanged. The prior evaluated candidate wheel differs only in version/distribution metadata.
- 1,291 full regression tests passed; 73 actual installed focused OCR/layout/CLI/MCP tests passed, including selected GIF frame, display coordinates, region follow-up, missing/empty OCR, exact engine group ranges and no extra calls.
- [Final frozen actual replay](final-replay.jsonl.gz) matches all 20 candidate receipts exactly except timing. Actual prior and final default full JSON/text hashes match 19/19 on 12 prior examples plus all five independent real scopes, one screenshot and one controlled image. All seven all-module explicit engine runs preserve every non-OCR module, including actual derived layout links on NOAA and NIST. [Old](modules-old.jsonl.gz) and [final](modules-final.jsonl.gz) receipts. Both single-column controls retain actual text and line order (37 and 11 lines).

No tagged/published release is implied.
