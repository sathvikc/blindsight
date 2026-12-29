# Known text: request a locally installed OCR language

![Actual exact observed labels by language](proof.png)

Default English cannot read many printed labels in other scripts. Tesseract already supports explicit language choices. This change forwards one or two caller-selected, locally installed text language codes only for literal known-text queries. It does not add a recognizer, download data at runtime, detect language automatically or change existing generic OCR/table/reading order behavior.

## Frozen actual source study (installed 0.42.1)

[Protocol](protocol.md), [frozen targets](freeze.json) SHA-256 `63e360015d57adc2d43993f593818b2922c84d24b4fa4853dc1882070a2f6c1a`, [source and pack hashes](sources.json). Eight actual public government-authored PDF page or explicitly clipped rasters from four authoring families: Census, CMS, CDC and IRS. Two sources per script/language; translated documents from one agency are correlated, not independent generalization. CMS rows and IRS form mix English with the selected language. Exact positive line-token counts agree between two PDF text extractors, MuPDF and Poppler, after removing only PDF extraction-generated directional controls. Selected source words are visibly present; no OCR result used to choose labels. The Census Arabic cover was excluded before scoring because its authored Unicode extraction disagreed; the separate CDC Arabic source is included.

All 48 real positive labels and eight impossible-label controls evaluated with the existing OCR engine-order transcript and projector, default English vs selected language vs both ordered combinations. No output Unicode normalization, fuzzy matching, or cross-line guessing. Counts below are **exact nonzero target count** matches; presence counts happen to agree in these plans. Some targets are overlapping/repeated, not independent recognition trials. All 32 real impossible-label controls, blank controls in four variants (16 queries), and English impossible-label controls pass.

| Source | Default | Single selected | Native + English | English + native |
| --- | ---: | ---: | ---: | ---: |
| Census Hindi | 2/6 | 5/6 | 6/6 | 6/6 |
| CMS Hindi | 1/6 | 5/6 | 6/6 | 6/6 |
| Census Telugu | 2/6 | 3/6 | 4/6 | 4/6 |
| CMS Telugu | 2/6 | 4/6 | 6/6 | 6/6 |
| CMS Arabic | 1/6 | 5/6 | 6/6 | 6/6 |
| CDC Arabic | 0/6 | 0/6 | 0/6 | 0/6 |
| CDC Spanish | 2/6 | 3/6 | 3/6 | 3/6 |
| IRS Spanish | 3/6 | 4/6 | 4/6 | 5/6 |
| **All real targets** | **13/48** | **29/48** | **35/48** | **36/48** |

The English fixture gives 3/3 with either unspecified or explicit English, and actual default output with the host language directory vs the byte-identical copied English data also matches. All blank queries correctly have zero observed counts, not proof of absence. The CDC Arabic poster misses every selected label even with Arabic; the Telugu Census misses due to spacing/zero-width characters remain literal misses. Source geometry search boxes are available for 29 positive targets: among located matches that have these optional PDF witnesses, 13/13, 23/23, 27/27 and 28/28 centers respectively lie within one corresponding source PDF box. This is sparse auxiliary location evidence, not exact glyph box truth or population precision.

[All observed candidates, full winning lines, direct comparator and raw engine-pass records](compact-results.json.gz) retain every evaluated language choice, result and source-local geometry, including misses. Full descriptor/text hashes retained; repeated descriptor bodies omitted to keep evidence removable and replayable. [Per-plan scores](summary.json). Full default/selected recognition wall medians on these eight heterogeneous sources (one visit each, not a latency benchmark): 1,082/585/701/647ms, with different winning/recovery passes. Language choice is a recognition setting, not a speedup.

## Direct engine and script limits

Direct raw CLI TSV differs from some original library reads. The source PDF-derived PNGs carry 96dpi metadata while the existing pytesseract PIL preparation strips DPI. A supplemental independent direct CLI run on the **exact provider-prepared input** (same pixels and engine configuration, explicit TSV output flag, no config file dependency) matches all 38 original-pass line sequences and all 28 winning-original word extents/confidence records exactly. Ten other runs selected a recovery pass, so original geometry is not compared to winning geometry. [Prepared-input hashes and exact comparisons](prepared-direct-results.json.gz). Direct engine remains the comparator; this is language forwarding, not better-than-Tesseract recognition. The initial raw TSV command tried an external config file unavailable in the isolated tessdata directory; corrected to the provider's explicit TSV flag before scoring, no target changes.

Arabic CMS single-language engine order finds 5/6 but the existing spatial word-order operation finds 0/6 because it sorts left-to-right. Both are kept in the evidence. Do not casually change that existing public behavior or claim Arabic reading-order correction. Known-text already preserves the engine sequence; the optional horizontal spacing diagnostic can be unavailable for right-to-left runs. The existing tables and read_text tools remain unchanged and do not accept this option.

## Verify requested language initialization

Tesseract's language listing alone is not sufficient. A deliberately corrupt dummy traineddata file is listed, and real engine invocations using either a missing or corrupt code plus English can exit **0** with stderr saying the requested language failed to load. Single missing/corrupt requests fail. Accepting a multi-language success code alone could fabricate confident zero counts from a partial choice.

The exact configured engine executable can initialize the requested ordered choice with `--print-parameters -l LANG` without an image, bounded to five seconds. Suppress its large stdout; nonzero status, any stderr bytes, timeout or OS error means that initialization was not verified. No raw stderr appears in the known-text result. A synthetic benign-looking success warning is rejected conservatively, not classified as definitely missing data; synthetic timeout/OS failure and actual bad pack controls are kept. The check is point-in-time, not atomic against local changes.

[Initial per-code and combined initialization controls](preflight-results.json.gz), then [104 balanced visits](combined-probe-results.json.gz) covering thirteen valid single and ordered combined choices with clean initialization; all six missing/corrupt single and both combination orders rejected by either guard. Combined alone is sufficient for these measured failures and saves repeated initialization work. Examples median combined vs individual+combined: hin+eng 96 vs 223ms, tel+eng 108 vs 242ms, spa+eng 190 vs 342ms. Single median ~21–103ms. No default-path preflight, no universal initialization overhead claim, no global cache.

## Data and replay

Sources are public US government material, with official records and hashes in the source manifest. The two PDF text extractors use only authored text as the oracle; no model labels or external OCR used. No source document/images or language data files are redistributed. The official Tesseract [data-file instructions](https://tesseract-ocr.github.io/tessdoc/Data-Files.html), [ordered language command usage](https://tesseract-ocr.github.io/tessdoc/Command-Line-Usage.html), and pinned [Apache-2.0 tessdata_fast](https://github.com/tesseract-ocr/tessdata_fast/tree/87416418657359cb625c412a48b6e1d6d41c29bd) describe the existing engine behavior. This study copied the host eng/osd bytes unchanged and downloaded the four explicitly tested fast packs to a disposable directory only.

Use exact installed 0.42.1, Python 3.12.16, NumPy 2.6.0, Pillow 13.0.0, OpenCV 4.14.0.94, pytesseract 0.3.13, Tesseract 5.5.0, PyMuPDF 1.26.6 and Poppler 25.03.0. Reconstruction scripts and their inputs belong in `multilingual-ocr-study` beside the source checkout; put exact input PDFs in `inputs/` and exact packs in `tessdata/`. Verify every recorded SHA-256 before playback. Create a separate `bad-tessdata/` containing exact eng/osd copies and text file `broken.traineddata` with contents `not a traineddata archive\n`. This is a dummy invalid file, not a real model.

```sh
python multilingual-ocr-study/prepare.py
python multilingual-ocr-study/freeze.py
export TESSDATA_PREFIX="$PWD/multilingual-ocr-study/tessdata"
export OMP_THREAD_LIMIT=1
/path/to/ocr-0421/bin/python -I multilingual-ocr-study/measure.py
/path/to/ocr-0421/bin/python -I multilingual-ocr-study/prepared-direct.py
/path/to/ocr-0421/bin/python -I multilingual-ocr-study/preflight.py
/path/to/ocr-0421/bin/python -I multilingual-ocr-study/combined-probe.py
/path/to/ocr-0421/bin/python -I multilingual-ocr-study/control-default.py
python multilingual-ocr-study/compact.py
python multilingual-ocr-study/make-proof.py
```

The replay reference is the frozen manifest, not a newly selected source or corrected OCR result.

## Installed 0.43.0 confirmation

Fresh actual base and OCR wheels passed the package and dependency checks. The shipped API reproduces all **38 frozen language plans (248 query results)** exactly, plus the requested-language field only when explicit. Instrumentation observed one no-image initialization per explicit plan (28) and none for the ten defaults; all OCR passes used the same choice as the prototype. Sixteen representative plans (single and batch) independently matched Python, CLI, modern MCP, strict modern MCP and legacy MCP.

All six actual missing/corrupt pack choices (single and with English in both orders) return unavailable, not zero counts, across all five entry points. A fresh base-only wheel returns unavailable with the same provenance across all five. Four old default queries reproduce 0.42.1 without the new field. Sixteen unrelated MCP tools and their definitions are identical; only the two known-text schemas gain the optional input and result field. Controlled loopback valid reads fetched once in each of the three MCP protocol modes. Invalid language syntax and unrelated tool usage caused no fetch, followed by successful ping. Valid inline and bare base64 agree, and explicit crop evidence agrees in the three protocols.

[Full installed query and initialization receipts](installed-language-results.json.gz) · [Five-transport receipts](installed-language-transports.json.gz) · [Error/source/default controls](installed-controls-results.json.gz) · [Base-only controls](installed-base-controls.json.gz) · [Release checks, exact archives and file hashes](release-checks.json). No source images or language packs are in the package.

To replay with these exact dependencies, extract the frozen compressed prototype receipt as `multilingual-ocr-study/compact-results.json`, copy these replay scripts into that same scratch directory, and use the actual candidate wheels in separate virtual environments:

```sh
/path/to/ocr-0430/bin/python -I multilingual-ocr-study/installed-language.py
/path/to/ocr-0430/bin/python -I multilingual-ocr-study/installed-controls.py /path/to/ocr-0421/bin/python
/path/to/base-0430/bin/python -I multilingual-ocr-study/installed-controls.py /path/to/base-0421/bin/python base
```

Use the explicit local language directory and invalid dummy directory above for OCR replay. These measurements are limited to the frozen inputs, engine and packs. A missing observed label is not proof that the source omits it.
