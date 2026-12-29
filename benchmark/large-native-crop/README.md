# Compare a known region of a 4K screenshot

![Actual 4K screenshot regions and exact comparison](proof.png)

The existing native comparison refused a 3840×2160 screenshot even when a developer already knew the small region to check. This is an adoption limitation, not an error in its deliberately bounded old contract. The new candidate keeps the existing exact coordinate and alpha rules, and admits only an explicitly cropped matching native RGB8 PNG/JPEG pair within a bounded larger original.

## Actual source workflow

[Protocol frozen before scoring](protocol.md), [24 original renders](freeze.json) SHA-256 `7e5cde9f95ae688de6b7f1f61c0b31a39bef35262ab4abc05b5b545d25fcd4fd`, [derived JPEG and bounded controls](supplemental-freeze.json) SHA-256 `6dd087602fb59aed30b9516fc3656b2228c7c4a774e08844d5ac114240bcfd67`. Three public independently authored HTML examples: Pure email layout (BSD), Skeleton grid (MIT) and W3C APG data grid (W3C Software and Document License). [Source commits, rights and notices](source-licenses.json). Chrome156 offline, fixed 1920×1080 CSS viewport at device scale1 or2, separate fresh browser processes, authored public DOM text/accent edit and no-edit repeat. External images/scripts/fonts blocked; no live-site change claim. No full source documents/screenshots redistributed; the illustrated crops retain source notices.

The source ROI is the union of the actual target DOM boxes for each view, with an eight-native-pixel margin. The caller supplies the same known native coordinates, not a guessed alignment. No comparison between different device scales. Direct signed RGB8 arithmetic and independent SciPy eight-connected geometry on the same decoded native samples establish the exact count/fraction/boxes; no semantic or perceptual claim.

| Actual 4K native target | ROI dimensions | Text edit changed pixels | Accent edit changed pixels |
| --- | ---: | ---: | ---: |
| Pure email Compose button | 222×84 | 2,205 | 528 |
| Skeleton grid label | 2,384×132 | 2,914 | 4,736 |
| W3C APG data cell | 269×99 | 2,076 | 436 |

No-edit repeat zero for each. Across the 30 source comparison plans, old 0.44.0 exact native refused all21 4K crop calls with input_cap (including JPEG mixed/same-source and explicit threshold16). All21 are exact in the experimental sequential full-decode/native-crop path and direct trusted crop/export, including crop metadata in the candidate. The nine ordinary 1x comparisons retain the old exact result. [All raw receipts](results.json.gz). General single-image inspect crop can already load the sources and report crop dimensions/metadata, but does not return exact pairwise native change counts.

## Source bounds and resource gate

Both originals must be local still PNG/JPEG with supported native opaque RGB8 semantics, same dimensions ≤4096 each side, ≤32MiB each and ≤9M original pixels for an explicit measured crop of ≤4M pixels. No 4K full comparison, grayscale PNG16 expansion, GIF/WebP expansion, network source, implicit resampling, alpha conversion or EXIF display orientation. Preserve original source size/bit-depth/frame/whole-opacity checks. Both sources still fully decode; crop immediately and release each source before decoding the next. No decoder-hardening or partial-decode guarantee.

The source-cap benchmark uses 51 balanced fresh actual installed0.44.0-based processes (three per plan) and 30 supplemental modes visits (three per mode/ROI), controlled source cap8,998,912 pixels, source files up to30,978,474 bytes, measured crop4M. Candidate local experiment used the existing source validators and native crop/CCL; the private test-only cap override is not shipped or global in production. Direct trusted crop/export writes two lossless derivatives and invokes the existing exact operation. An in-memory direct caller can also use the same arithmetic; no intrinsic advantage over manually reproducing the same safe pipeline, and export time includes file writing. Whole-process Linux VmHWM measured in fresh processes, not incremental allocation or a universal decoder memory bound.

| Case | Old native or direct export median peak | Sequential native ROI median peak | Median ms baseline / candidate |
| --- | ---: | ---: | ---: |
| Real Pure 4K known small ROI (direct export) | 112.58 MiB | 112.45 MiB | 307.9 / 201.4 |
| Real Skeleton 4K known small ROI (direct export) | 121.82 MiB | 116.14 MiB | 271.2 / 199.9 |
| Real APG 4K known small ROI (direct export) | 113.23 MiB | 112.64 MiB | 201.3 / 199.0 |
| Near9M opaque RGB, 4M ROI (direct export) | 239.44 MiB | 195.17 MiB | 1648.8 / 416.1 |
| Near9M opaque RGBA, 4M ROI (direct export) | 239.48 MiB | 195.22 MiB | 1748.1 / 700.6 |
| Existing admitted near4M full fragmented pair | 205.05 MiB | — | 280.1 / — |

Actual small 4K ROI candidate peak112–116 MiB. Existing old full near4M stress peak205 MiB; all candidate measures satisfy the frozen ≤256MiB gate, and actual small ROI is below110% of the old full reference. Supplemental near9M fully opaque LA mode 4M ROI peaks up to206.45 MiB (slightly above the older near4M full reference), keyed-gray/palette ~174.5, 1-bit/JPEG-L ~165.5. Supplemental source cases also preserve exact direct counts/components at small and max ROI, with separate fresh-launch pre-call HWM74.3 versus primary77.1 MiB. Large JPEG-L work median1170.6ms. Some individual real source visits were slower than direct export (see raw receipts); no uniform speed claim, especially the old quick refusal at ~3ms does not decode or measure. [All primary visits](stress-results.json.gz), [supplemental source modes](extra-modes-results.json.gz), [supplemental freeze](extra-modes-freeze.json).

## Important refusal controls

Current native rejects above4M originals before invoking the lazy PNG decoder load. Scratch enlarged explicit crop path admits valid exact9M and 4M measured ROI; rejects excess area, side, bytes, measured crop, lowered caller Pillow limit, unsupported large GIF/WebP/animation, PNG16 and native mismatches before decoder load where recorded. A truncated admitted source raises. Actual transparent sample outside the ROI refuses on RGBA, keyed grayscale and LA, while trusted crop/export of the opaque-looking ROI returns zero for that exported pair: this is correct for the derivative and not proof of source opacity. Fully opaque RGBA is admitted; tagged JPEG preserves native coordinates. [Primary controls](controls-results.json.gz), [extra controls](extra-controls-results.json.gz), [whole-source boundary controls](last-boundaries-results.json.gz). Decoder load method invocation counts are not unique decompressions, and some codecs can do work when opening headers.

The first scratch-only supplemental run called a private box-rounder without the public normalized validator; an out-of-range native box was padded by Pillow. [Preserved failed control and valid timings](extra-review-first.txt). This was not a shipped API defect: existing public compare validates crop before paths. Corrected scratch using the public validator, reran every supplemental mode and verified invalid crop zero loads. The scratch path's early mismatch status is not the final source contract: final implementation allows the larger source bound only for an equal-size pair of PNG/JPEG with RGB8 and explicit crop; all other pairs retain the old header/refusal precedence. Actual rounded crop bounds are explicitly checked before decode. No production monkeypatch.

## Replay

Exact earlier installed0.44.0 [b96bab716](https://github.com/sathvikc/blindsight/tree/b96bab7160e862ecb3364d3a3b77c14f4514360c), Python3.12.16, NumPy2.6.0, Pillow13.0.0, OpenCV4.14.0.94. Independent evaluator uses SciPy1.18.1 and NumPy2.5.5. Source URLs pinned through the manifest; public W3C base stylesheet is recorded by content hash rather than immutable upstream revision. Download exact permitted files into scratch `roi4k-study/inputs` with the filenames in freeze.json and verify source hashes. Use exact Chrome156 in sibling `literal-text-study/chrome-headless-shell-linux64` and Playwright. A different raster hash means a new cohort.

```sh
python roi4k-study/capture.py
python roi4k-study/prepare.py
python roi4k-study/measure.py /path/to/0440/bin/python
python roi4k-study/stress.py /path/to/0440/bin/python
python roi4k-study/extra-modes.py
python roi4k-study/extra-review.py /path/to/0440/bin/python
python roi4k-study/last-boundaries.py /path/to/0440/bin/python
python roi4k-study/make-proof.py
```

Current raw evidence normalizes scratch paths, not measurement fields. Source fixtures remain out of repository and package. 

## Installed 0.45.0: actual package confirmation

Fresh installed wheel, Python3.12.16, NumPy2.6.0, Pillow13.0.0 and OpenCV4.14.0.94. All30 real/coded source plans match the frozen signed RGB arithmetic, fraction, cap and complete component geometry. The nine ordinary old results remain exactly identical and omitted tolerance preserves its old shape. Ten supplemental near9M mode/crop plans match the scratch result, now through the actual native API. [Actual real receipts](installed-real-results.json.gz) · [mode receipts](installed-extra-results.json.gz).

Twenty-seven five-transport plans (12 actual source,15 exact cap/source/refusal/precision controls) agree across Python, CLI, modern MCP, strict modern MCP and legacy MCP. All18 MCP input/output schemas remain identical; only the compare tool description changes. Other17 definitions unchanged. Invalid selectors/coordinates error and ping succeeds. Existing color measurement original cap unchanged. [Transport receipts](installed-transports.json.gz).

Actual integrated source and memory confirmation: 57 fresh resource visits (51 new large-source/crop cases plus six old/new ordinary near4M reference), 21 additional source and option controls. Invalid crop, rounded-empty region, cap/format/precision/animation/caller limit and mismatched dimension conditions have witnessed zero decoder load invocations where claimed. Source-byte and invalid public normalized-crop controls also have zero image open invocations. True whole-source alpha outside ROI refuses. Exact9M source and 4M crop boundary admitted, old source-specific cap/reason precedence preserved for ineligible pairs. Max actual candidate HWM 224.91 MiB in the LA source with near9M original and4M ROI; all within frozen256MiB study gate. Actual 4K small ROI peaks123.38–128.02 MiB. [Full resource receipts](installed-resource-results.json.gz) · [Boundary receipts](installed-boundaries.json.gz).

### Match the resource baseline before comparing versions

The initial separate installed environments had different pre-call memory (old/new near4M full median VmHWM56.14/85.60 MiB and post183.83/215.83). Six additional separate-environment exact ordinary calls show the pre difference is resident file-backed pages: median Pss_File30.34/58.86 MiB, Pss_Anon23.83/23.84, pre HWM56.21/84.75 and post183.77/215.43. This does not establish the cause of different residency or a code regression.

Repeat on the **same interpreter and exact dependency files**, with separate wheel-only --target installations, verified package import origin and identical dependency versions/file hashes. 28 balanced fresh processes, same exact output. Old/new ordinary near4M full median pre56.16/56.17, Pss_File29.58/29.59, post183.64/183.72 MiB (five each). New real crop post90.37–94.98, near9M RGB/RGBA with4M ROI157.24/157.35, LA191.72 (three each; max191.77). These observations retain all higher separate-environment measurements, not just favorable numbers. Absolute process HWM/PSS is not incremental space, total system memory or universally bounded decoder allocation.

[Matched-target receipts](installed-common-results.json.gz) · [Dependency provenance](installed-common-dependencies.json.gz) · [Separate environment PSS](installed-separate-pss.json.gz). [Package and full test checks](release-checks.json).

Replay actual installed receipts from the same frozen sources and earlier research raw results, with the two exact wheel environments. The resource script instruments image open and decoder load method invocations (not unique decompression events). The current worker additionally records PSS and package origin; recorded earlier resource rows do not have these telemetry fields. Compare actual result payloads and status, not timing equality.

```sh
/path/to/0450/bin/python -I roi4k-study/installed.py /path/to/0440/bin/python
python roi4k-study/installed-resource.py /path/to/0450/bin/python /path/to/0440/bin/python
python roi4k-study/separate-pss.py /path/to/0440/bin/python /path/to/0450/bin/python
# For matched-resource checks, install only the two wheels into separate targets:
mkdir -p roi4k-study/common-targets
/path/to/0440/bin/python -m pip install --no-deps --target roi4k-study/common-targets/old /path/to/0440.whl
/path/to/0440/bin/python -m pip install --no-deps --target roi4k-study/common-targets/new /path/to/0450.whl
/path/to/0440/bin/python -I roi4k-study/common-resource.py /path/to/0440/bin/python
```

No arbitrary-source decoder or whole-system guarantee follows. The default full, gray16, GIF/WebP and other native tool limits remain.
