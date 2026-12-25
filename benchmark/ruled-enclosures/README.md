# Ruled enclosure geometry: promising on some forms, not shipping

**Decision: reject the experimental API. Blindsight remains 0.24.0.** Native table geometry already uses global projected rule positions; the earlier combined cell/OCR experiment failed actual recognition. This candidate instead tries to report only visibly closed, rectangular rule enclosures and shared-border adjacency, including larger rectangles spanning several measured axis intervals. No OCR, implied missing cell, semantic merged-header intent, label, data or table classifier.

It uses long odd-kernel directional openings intersected with the actual thresholded ink; four-connected complement regions propose rectangles; each side needs actual local ≥98% continuous ink support with no gap longer than two pixels. A residual divider rejects the whole enclosure rather than silently merging a broken rule. Groups require real shared strips, not simply nearby boxes. It does not fill any gap. This general classical technique is related to [Camelot's PDF lattice approach](https://github.com/camelot-dev/camelot/blob/master/docs/user/how-it-works.rst) and [Tabula's ruling intersection extractor](https://github.com/tabulapdf/tabula-java/blob/master/src/main/java/technology/tabula/extractors/SpreadsheetExtractionAlgorithm.java). Those PDF-aware tools have access to vector and/or text-layer evidence that this raster experiment does not. [PubTables-1M/GriTS](https://www.microsoft.com/en-us/research/publication/grits-grid-table-similarity-metric-for-table-structure-recognition/) also distinguishes cell topology, location and content. No claim of superiority to those tools or learned models.

## Independent frozen results

Nine authentic core positive crops from fresh government publications (six core independent agencies), one genuine historical bitonal scan challenge (seventh agency), two real negatives and 12 original controls. Includes blank operational forms, real published tables and instructional examples, with no actual filled personal records. Two HHS documents and three EPA crops count as correlated families. Source and crop hashes, independent manual centerline boxes, complete expected cells and axis-relative spans are in the manifest. IoU ≥0.80, one-to-one. Old baseline captures the actual native installed grid axes at the OCR call boundary with OCR disabled only for geometry. Simple baseline is the same directional-mask complement without the candidate's local strip, residue and grouping safeguards.

| Actual published crop | Truth | Existing projected grid correct | Simple complement correct | Candidate correct | Candidate unmatched | Candidate correct nonunit spans |
|---|---:|---:|---:|---:|---:|---:|
| WH-347 payroll | 40 | 30 | 40 | 40 | 0 | 26/26 |
| CMS title header | 25 | 24 | 18 | 18 | 0 | 1/1 |
| NLM years, native screenshot | 119 | 67 | 75 | 75 | 44 | 8/9 |
| BLM example, native screenshot | 21 | 20 | 13 | 13 | 0 | 0/1 |
| EPA lab header | 51 | 41 | 41 | 41 | 0 | 5/13 |
| EPA transfer, native embed | 29 | 28 | 24 | 0 | 0 | 0/1 |
| EPA ordinary ruled, native embed | 77 | 77 | 77 | 77 | 0 | — |
| USDA crop summary | 78 | 76 | 78 | 76 | 0 | 0/2 |
| GSA open outer edges, inner cells | 8 | 8 | 8 | 8 | 0 | — |
| **Total** | **448** | **371** | **374** | **348** | **44** | **40/53** |

The old global projection emitted 137 unmatched boxes, simple complement 45, candidate 44 (one of the unmatched candidate boxes spans multiple axes). At frozen IoU cutoff, candidate real recall 77.68%, precision 88.78%, vs old recall 82.81%, precision 73.03%, simple recall 83.48%, precision 89.26%. The candidate reports 591/826 independently annotated real adjacencies, no wrong adjacency among matched endpoints, and 96 edges involving unmatched boxes. Existing baseline does not provide adjacency or distinct spanning rectangles, so its exact nonunit-span count is zero by construction; a positive span uplift is not sufficient to release.

The one strongest observed result, WH-347, measured all 40 rectangles including 26 nonunit geometric spans and all 70 annotated shared borders. This includes the colored deductions header and vertically split hourly-rate column; no payroll amounts, label meaning or source semantics inferred. GSA recovered all eight genuinely closed inner rectangles without implying the open exterior columns. The real historical Census scan was entirely missed (0/17 annotated rectangular printed structures); visibly degraded and broken lines remained unresolved.

All seven controlled positives: **57/57** exact boxes, all 4/4 nonunit spans and 76/76 adjacencies, no extras or wrong spans. On a deliberately broken divider, only the seven actually closed boxes survived, no fabricated large merge; an open outer rule left eight proper boxes. Both real negatives and all five synthetic negatives produced no groups. The simple complement gave eight spurious real boxes and eight synthetic-negative boxes. The decorative shared grid is a positive geometry control, not a claim that a decorative grid is a meaningful table.

### Why the gate failed (unchanged frozen scoring)

- Real ≥80% recall: **fail**, 348/448. Unmatched ≤1% of output: **fail**, 44/392.
- Zero unmatched/wrong spanning outputs: **fail**, one unmatched spanning rectangle. ≥75% actual nonunit spans and ≥20pp uplift over old: pass, 40/53 (75.47%).
- Four agency families ≥70% recall: pass (DOL 40/40, EPA 118/157, USDA 76/78, GSA 8/8); HHS 93/144 and Interior 13/21 below. Three agencies with at least one correct real span: pass (DOL/HHS/EPA).
- Drop strongest absolute span-gain source DOL: cell recall 308/408 (75.49%) and spans 14/27 vs old zero; pass. This does not redeem other failures.
- Preserve ≥95% of simple complement's real localized cells: **fail**, 348/374 (93.05%). Negative/controlled/scan-safety and runtime cap pass. No new API.

### The unmatched NLM rectangles are mostly a grading limitation

The NLM raster shows 119 complete cells and the candidate emitted exactly 119 rectangles, but the independent manually annotated y-boundaries drifted two to four pixels in short rows. The frozen IoU gate correctly remains unchanged. Direct post-gate inspection found reported rows y=328,346,369,386,421,444,462,479 each have 557/557 dark pixels on the row-wide actual line; the corresponding frozen hand-boxed rows y=331,348,371,389,424,447,466,482 have only 2–6 dark pixels. The single unmatched claimed-span box [5,421,513,444] is visually the existing 2001 header; its four recorded sides each have full directional support. These unmatched outputs are **not established hallucinations**. No post-gate relabeling, alternative score or lowered cutoff is credited. A sharper independent source-coordinate grader is necessary for such very short rows.

Even allowing for this grading issue would not justify shipping: the EPA native transfer table had 24 simple enclosed candidates; the residue test rejected ten, leaving fourteen that failed the ≥4 connected-group gate, so nothing was reported. USDA lost two true headline cells to the residue rule. CMS (18/25), BLM (13/21), and the historical scan fail before local witness validation, at complement generation. These failures suggest improving local line extraction and distinguishing boundary-touching letters from long residual dividers, and separately assessing bounded observed enclosures without a complete grid-group contract, using new source-disjoint fixtures and independently precise axes. Do not tune against these now-exposed results.

## Evidence and replay

[Protocol](PROTOCOL.md), [manifest](manifest.json), [prepare.py](prepare.py), the frozen [experimental candidate](candidate.py) and [grader](measure.py). Runtime is unchanged. [Raw results](results.json.gz) retain every actual rectangle, local witnesses, adjacency, score and timing; [post-gate diagnostics](diagnostics.json) are not confirmation. The diagnostic audit checked all 1,796 side and 763 shared-strip records, 225,998 sampled positions on actual thresholded pixels; all supported, no fabricated closure. This proves the returned witness samples are ink, not that any inferred semantic table is correct.

Original source files are legally reusable federal publications; no source raster is redistributed. Obtain exact URL/hash pairs from manifest, use PyMuPDF 1.26.6 only for evaluator renders/native source extraction, Pillow13.0.0, NumPy2.5.5 and OpenCV4.14.0.94; no new runtime deps. PDF crops use the specified rendered size, native screenshot/scan crops retain source resolution. Recreate in a scratch directory and compare manifest before scoring:

```sh
python benchmark/ruled-enclosures/prepare.py /tmp/sources /tmp/cases /tmp/manifest.json
cmp /tmp/manifest.json benchmark/ruled-enclosures/manifest.json
python benchmark/ruled-enclosures/measure.py /tmp/manifest.json /tmp/cases /tmp/results.jsonl
python benchmark/ruled-enclosures/diagnose.py /tmp/cases /tmp/results.jsonl /tmp/diagnostics.json
```

All 24 structured records independently regenerated/replayed exactly (exclude runtime timing and RSS). Candidate max .051s and peak RSS 178,988 KiB in this frozen evaluation; candidate time excludes shared image decode, existing old baseline includes its decode, so do not compare speeds. An additional 50×50 dense grid refused all results at the component cap in .113s including decode, 186,136 KiB peak process RSS. These are measured single-host costs, not universal guarantees. Full existing suite passed 1,340 tests. [Verification receipts](verification.json): baseline and archive wheels have the same 42 member paths and exact bytes (ZIP timestamps differ), and the actual installed public Python/CLI/MCP JSON/text records match for four real table/region/OCR inputs and two default examples. The rejected experiment was only a benchmark script, never installed as a public module.
