# Copy only an already decoded RGB table crop

The existing table reader needs a full-resolution crop to retain small text. `convert("RGB")` made a full-image copy even when the native JPEG or PNG was already RGB. For those two exact decoder classes, Pillow's crop produces a new image with independent pixel storage. We can copy only the crop instead, then run the same reader. No new table detection, OCR recognition algorithm, public option or size limit is needed.

![Observed parent process peak on actual public table images](proof.png)

## Frozen comparison

Installed 0.46.1 source `1007c9af706d7fb76db339a190e69cdad87b10e0`; wheel SHA256 `6a3d0a6c519cf32eba7969558718589337d7d65ac0298a434ad2f5ecbbbf2af3`. One scratch change inside the running installed process, no product source edit during research. Actual browser and PDF raster inputs, source hashes, DOM boxes/cell boundaries and qualification protocol frozen before any BlindSight call (`frozen-cases.json.gz`, uncompressed SHA256 `61a67f9b409d82557f6d6298de1c52119468bb956670bc0622b07626e30b219b`). Bootstrap and DataTables captures use a 1920×1080 viewport at device scale 2 or 3, actual authored table centered by native scroll. Assets were served offline from exact public bytes, no analytics or outside site scripts. Bootstrap's stylesheet integrity matched the HTML SHA384. DataTables ran only the authored `new DataTable('#example')` using the exact public 3.1.8 assets, not the full site's dynamic script service. CMS PDF page 8 was rendered at 300 and 400 dpi, including a compound table embedded as a 3813×1527 monochrome image; no claim of added native detail at higher render resolution.

### Recognition qualification failed; resource comparison is separate

The predeclared full-grid gate required two distinct source families, a complete rectangular unmerged grid with exact authored row/column count, IoU ≥ .9 against the authored rectangle, crop area ≤40%, and actual reader call. Only Bootstrap met it; the three Bootstrap renditions are one source family, not three independent wins. DataTables' visible body was detected as 10×6, not the full DOM table 12×6 (header/footer), IoU .839. CMS is a compound table with merged/partial rows, a negative for full rectangular qualification; the detector returned 9×7, IoU .832 against embedded image containing title/footnote. Those miss cases remain in every comparison and are not promoted to recognition successes. Actual table-reader calls did occur in all seven images, allowing a meaningful *resource* comparison with exactly the same observed candidates and cell outputs. No recognition claim and no altered detector.

| Actual source | Authored target / observed grid | Target IoU | Parent peak MiB old → direct crop | Wall median ms old → direct crop |
| --- | --- | ---: | ---: | ---: |
| Bootstrap standard 4K | 4×4 / 4×4 | .975 | 148.93 → 118.90 | 698.4 → 546.5 |
| Bootstrap primary 4K | 4×4 / 4×4 | .963 | 148.76 → 119.16 | 619.9 → 635.3 |
| Bootstrap primary 6K | 4×4 / 4×4 | .962 | 230.61 → 165.12 | 1119.0 → 904.5 |
| DataTables 4K | 12×6 / 10×6 | .839 | 151.96 → 129.53 | 835.3 → 849.6 |
| DataTables 6K | 12×6 / 10×6 | .839 | 238.64 → 188.86 | 1357.7 → 1209.8 |
| CMS compound PDF 300 dpi | not rectangular / 9×7 | .832 image | 159.34 → 133.67 | 919.7 → 861.1 |
| CMS compound PDF 400 dpi | not rectangular / 9×7 | .832 image | 213.25 → 170.89 | 1196.4 → 1169.4 |

42 fresh visits (3 randomized AB/BA pairs per image), matched median pre-call process `VmHWM` 59.8–61.0 MiB. All 21 pairs returned identical complete JSON, text, grid/cell output, prepared reader ndarray SHA256 and shape, reader configuration/timeout and Tesseract output dictionary hash. The first baseline and all raw visits are retained. Peak is Linux parent-process `/proc/self/status` `VmHWM` immediately after extraction, neither an allocation count nor child/total-system memory. Timings are mixed, including adverse Bootstrap primary and DataTables 4K; no universal speed or memory claim. No full-default measurement is claimed.

Three mixed OCR+tables pairs retained general OCR and all table reader calls with exact output; parent peak benefit was smaller (149.3→144.5, 152.6→144.6, 160.1→147.8 MiB single visits). The three `table_text=False` pairs called no cell reader and had identical output, parent peaks within about 0.5 MiB. See raw mixed/no-text receipts.

## Exact crop and ownership

The `table_text=False` control remains an explicit opt-out, not changed by this optimization. The exact native RGB JPEG and PNG classes are loaded by the existing context and their `crop` returns a fresh plain Pillow image with the same mode, class/format/filename, copied metadata and bytes as `convert("RGB").crop`. The full source remains live and untouched. The actual reader consumes a cleaned NumPy grayscale raster, not PIL DPI or EXIF metadata; the identical prepared ndarray and OCR dictionary are measured. Other classes and modes, including custom `.convert` override, non-RGB, composite alpha/other explicit visual paths, stay on the original conversion. The original crop integer rounding, out-of-bounds padding, tiny crop handling and reader timeout/failure behavior are unchanged; the table module does not implement OCR retries. General OCR retry behavior is unchanged.

43 controlled crop/reader records on Pillow13.0.0/NumPy2.6.0/OpenCV4.14.0.94, and again on Pillow10.4.0/NumPy1.26.4/OpenCV4.8.0. Same bytes, metadata/DPI/EXIF/ICC, type/format/size/filename, partial/full/tiny/padded crop, independent source pixels and custom override. Controlled success/failure uses a stub reader; legacy Tesseract is not claimed. 13 actual transformed real-source plans checked native JPEG, EXIF native/display, ICC decoded/explicit, keyed/alpha/gray/palette/CMYK, explicit crop, tiny and invalid crop. All exact, original pixels unchanged. These are related controls, not independent recognition sources. A local plugin discovered through the actual entry-point mechanism tested RGB/gray snapshot independence and legitimate visual source mutation after built-in tables on JPEG and PNG; existing built-ins run before plugins. No general third-party decoder or arbitrary monkeypatch equivalence claim.

## Reproduction and source rights

- [Bootstrap tables](https://getbootstrap.com/docs/5.3/content/tables/) and [license](https://getbootstrap.com/docs/5.3/about/license/): docs CC BY 3.0, code MIT. Standard/primary bordered examples, same example data.
- [DataTables cell-border example](https://datatables.net/examples/styling/cell-border.html), [documentation license](https://datatables.net/license/cc-by-sa) CC BY-SA 4.0, [code license](https://datatables.net/license/mit.html) MIT. Actual example rows; no raw screenshot or source distributed here. The graph contains measured numbers, not source image content.
- [CMS Federal Register 2005 final rule](https://www.cms.gov/regulations-and-guidance/regulations-and-policies/quarterlyproviderupdates/downloads/dwnlds/cms1502fcpdf.pdf) page 8, Table 1 aggregate example; [CMS reuse policy](https://www.cms.gov/about-cms/web-policies-important-links/about-website/link-to-us). Government source credited, no endorsement. No patient data. Raw PDF not distributed.

Use exact source bytes (`python source_receipts.py`), PyMuPDF 1.26.6, Chromium headless shell 156.0.8078.4, Python 3.12, the host fonts and Playwright. `CHROME_HEADLESS_PATH=/path/to/chrome-headless-shell python capture.py` produces local rasters and a rebuilt freeze; verify against the archived hashes before scoring. If the upstream bytes or browser rendering differ, do not claim this exact run. `BLINDSIGHT_PYTHON=/path/to/installed-0.46.1/bin/python python measure.py` repeats the scratch comparison using exact source hashes. `controls.py`, `selector-probe.py` and `plugin-probe.py` verify crop semantics with the same installed dependencies; plugin-probe expects selector controls created first. The initial selector-probe filename collided with the standard library `selectors` import; failed run retained, corrected filename used without changes to fixtures/protocol. Raw inputs and generated rasters are intentionally ignored. No model or dataset was downloaded at runtime.

## Actual installed wheels

Exact candidate runtime source `afe77e359cb255560d3e640b8fbcefcf4218ffd6`, tree `86536073f0e6accbc6dee92fb85d793b2e0b60ab`. The wheel is 191,050 bytes, SHA256 `a04d82df918973e5b0750a00e423ba0e2fe4dc3aabee7d188d54bf4301349357`. Old and new wheels were installed without dependencies into separate package-only targets and called via the same Python and actual OCR/dependency installation. No scratch replacement in these runs. Median pre-call HWM 56.0–57.2 MiB, matched within ~0.02 MiB per source. All 54 fresh visits / 27 pairs equally exact, including 6 mixed and no-text pairs. The ordinary primary table-only results:

![Actual installed package parent memory measurements](installed-proof.png)

| Actual source | Parent peak MiB old → new | Wall median ms old → new |
| --- | ---: | ---: |
| Bootstrap standard 4K | 144.68 → 114.66 | 637.2 → 597.1 |
| Bootstrap primary 4K | 144.48 → 114.63 | 634.0 → 648.6 |
| Bootstrap primary 6K | 226.48 → 161.89 | 1186.1 → 971.6 |
| DataTables 4K | 147.79 → 124.89 | 880.9 → 890.5 |
| DataTables 6K | 234.34 → 184.58 | 1324.3 → 1277.0 |
| CMS compound PDF 300 dpi | 154.89 → 129.13 | 1043.2 → 800.0 |
| CMS compound PDF 400 dpi | 209.07 → 166.45 | 1210.2 → 1217.2 |

These installed numbers do not retroactively pass the primary full-grid gate. Bootstrap had two detected candidates; target qualification matched the maximum-IoU observed candidate (not a claim the table was the sole detected candidate). DataTables and CMS remain misses for the original recognition qualification. The resource savings are genuine on the actual unchanged table-reader workloads, but the frozen primary **optimization qualification criterion** also required two independent full grids; that criterion **failed**. No exception to it is inferred from the primary resource data alone.

## Separate supplementary qualification: pass

Because the primary qualification failed, the team held this candidate and froze a new independent cohort before running any detector or resource comparisons on those new sources. This is a separate prospective study motivated by the failed first pass, not a replacement or a pooled result. The original primary protocol and raw receipts remain byte-identical. [Supplementary freeze, score and actual visual proof](supplement/README.md) show that a new W3C WAI family and new MediaWiki family independently qualify with exact grid counts, IoU ≥ .9, real reader calls and ≥20 MiB parent memory peak savings. The USWDS family also qualifies, but its design-system lineage relates to previously seen NLM examples and is not needed for the gate. All negatives remain visible. No recognition change was made or claimed. The supplementary freeze chronology is documented locally, not backed by a separately notarized external timestamp.

The package source change remains the same tiny crop helper; only final evidence was added after source review. 2,511 reference tests passed with 17 known warnings and no skips/errors; strict exact reference and changed-line coverage gate passed (6,594/6,976 statements, 2,681/2,994 branch exits), no exclusions. Clean installed base archive, CLI/Python/MCP checks passed. 12 actual old/new plans through five transports each (120 exact results) include real table OCR, disable-cell-reader, mixed OCR, crop, display and base missing reader. All 18 tool definitions are unchanged.

Actual installed candidate on both current and older supported dependency environments passed 43 crop/reader controls each, retaining the original conversion fallback and both positive/control-failure bytes. Actual unmodified old and new installed wheels also passed the 13 real-source selector and 2 discovered-plugin probes with exact outputs/source bytes. Some derived selector rasters include locally generated ICC metadata; regenerate them once then compare both packages on the same bytes, not a claim of timestamp-independent ICC fixture hashes.
