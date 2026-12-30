# Exact color evidence in an explicit 4K crop

A common UI or chart check knows the original image and a small native region. Previously the color palette, region and batch APIs refused the whole 4K source before considering that crop. A lossless exported crop works, but loses the original native coordinate provenance unless the caller records it separately. This change admits a bounded explicit crop of an eligible source, retaining original dimensions and rounded half-open pixel edges. It does not change the exact color algorithms or claim better image recognition.

![Actual 4K source and region proof, with fair direct-export timing comparison](proof.png)

## Frozen actual workflow

Old installed version 0.46.2, exact source `ef46a52169e37c15ccd3be0cc572af31241aa533`, wheel content tested from source SHA `a04d82df918973e5b0750a00e423ba0e2fe4dc3aabee7d188d54bf4301349357` (evidence rebuild differs only archive timestamps as documented in the prior release). Five source-authored 3840×2160 RGB PNG images: each explicit ROI's native edges and literal source RGB targets were frozen before queries. Two prior actual 4K UI sources, one prior 4K Bootstrap source, and two freshly rendered 4K captures of previously credited public chart SVGs. No claim they are all unseen source families for the whole project's earlier research. Raw freeze uncompressed SHA256 `92e6813369bd046fa6f5d01fd43aec158b62a432efedd87985e8516a08a840f1`.

All five current original-source explicit region/palette/batch calls abstained with `input_cap`, despite actual ROI sizes well below 4M. Full source, runs and connectivity also abstained. Current installed Python, CLI and three MCP stdio protocol/strict modes agreed on those refusals. A direct lossless ROI export and the current APIs returned exact outputs. Independent NumPy packed RGB counts and SciPy eight-neighbor component oracle matched all 19 frozen color requests, including absent controls. Scratch native source-header relaxation only on the prevalidated planned sources reproduced the same results and retained original native coordinates; not a product safety implementation. No source/runtime edit during feasibility.

| Actual source | Crop [left,top,right,bottom] | Actual literal color | Matching pixels / components |
| --- | --- | --- | ---: |
| Pure Compose | [39,88,261,172] | #1b98f8 | 11,143 / 5 |
| Skeleton twelve-column marker | [728,636,3112,768] | #0074d9 | 272,904 / 4 |
| Energy generation plot | [300,200,1900,1260] | #dd4444 | 18,644 / 13 |
| Stacked bar chart | [0,0,1384,790] | #00c000 | 130,500 / 6 |
| Bootstrap primary table | [1178,914,2688,1244] | #0d6efd | 18,300 / 1 |

The blue line in the energy plot is 15,918 exact `#6666dd` pixels in nine components; the stacked chart blue is 92,400 exact `#0000ff` pixels in six components. The Bootstrap literal `#212529` target has zero matching decoded pixels in the selected capture. A declared source CSS color may not appear exactly after rendering; no inferred chart value, semantic object, contrast or physical color interpretation.

## Resource choices and rejected hypothesis

All resource tests used fresh processes with exact installed runtime modules in one package-only target and the same Python 3.12 / NumPy 2.5.5 / Pillow 13.0.0 / OpenCV 4.14.0.94 dependency environment. RSS is Linux parent-process `VmHWM` immediately after the measured operation, before evidence serialization. It is neither allocated bytes nor a system-memory or time guarantee. Original image decode is complete; no partial-decoding promise.

13-source resource freeze (five actual and eight prior synthetic stress images), SHA256 `0a0cf788956e06c6f063f4198977e8f125ba69f9c91ccd536cabd7af508db343`. The first 279 fresh visits/93 triples compared a direct caller-owned lossless crop export plus actual existing APIs, a full native-array scratch header relaxation, and ROI-at-a-time scratch with source still loaded. All complete result hashes identical after explicitly mapping the exported crop back to its original coordinates. Real selected 4K ROI peaks were ~166 MiB with a full array, ~89–118 MiB with crop-only processing, and ~89–125 MiB with direct export. However, near9M high-entropy 4M palette ROI peaked at ~205.8 MiB with crop-only processing while the original decoded pixel core stayed live; full-array ~185.7. Ordinary ≤4M region had a higher peak with the ROI streaming variant than the existing full-array path. These adverse cases are retained; ordinary sources are not changed.

A second predeclared strategy made bounded distinct arrays before measurement. 147 exact fresh visits, but it initially used only the Pillow context manager. This closes the file, not the pixel core if the decoded object is still referenced. Peaks reproduced the source-retained case (high-entropy palette ~206MiB), and distinct batch ROI preparation sometimes raised peak. This failed optimization hypothesis is retained, not silently replaced.

The final proposed scratch strategy explicitly calls `image.close()` after creating independent cropped RGB8 byte arrays, then performs the established color computations. The strongest direct caller-export comparator also explicitly closes the original raster before invoking its current APIs. All 174 fresh visits/87 pairs exact; matched pre-call peaks 55.2–57.4 MiB. At most 8M requested measured visits across the ordered batch (including duplicate queries), and at most distinct crop arrays within that bound (duplicate boxes are prepared once). Representative matched medians:

| Source and job | Explicit-close direct export MiB | Explicit-close native crop MiB | Previous full-array MiB |
| --- | ---: | ---: | ---: |
| Pure UI region | 87.9 | 87.4 | 166.5 |
| Energy plot region | 103.2 | 103.2 | 166.1 |
| Near9M RGB 4M palette | 179.9 | 171.6 | 185.7 |
| Near9M opaque RGBA 4M palette | 179.7 | 171.4 | 185.6 |
| Near9M LA two 4M batch | 159.2 | 170.6 | 210.6 |
| Near9M gray-key two 4M batch | 142.0 | 157.5 | 184.8 |
| Near9M RGB two 4M batch | 142.0 | 145.5 | 176.2 |
| Old near4M ordinary 4M palette control | 179.5 | 171.2 (not shipped) | 171.1 (existing) |

Distinct large batch crops can retain more memory than a direct export processed one derivative at a time: +11.4MiB in LA, +15.5MiB in gray-key. All raw repeated medians and adverse entries retained. The 4M ordinary source implementation stays exactly as before. No general speed or memory superiority claim.

36 additional actual synthetic fragmentation visits: a native 9M image with 1M isolated white matching components in a 4M ROI, cap withholds every box while retaining exact occupancy/component counts; black forms one region. Two 4M batch visits total 8M; palette exact two counts. Total peak medians new crop 127.95MiB (region), 139.33MiB (batch), direct export 141.04/141.70, widened full-array 175.7/175.63. The exact 4M old-size control is unchanged in product, with all comparison methods exact. No per-pixel or per-component unbounded output.

### Direct developer workflow: often faster to export once

If the goal is to discover the palette then check the first three actual listed values, the strongest manual recipe exports one crop and reuses the smaller image for two existing calls. The native API remains stateless and decodes the original again for the second independent call. All 30 paired visits exact with full source provenance restored for the manual recipe. Median manual-export-once → separate native calls: Pure 118→228ms, Skeleton 214→385ms, energy 796→687ms, stacked 475→586ms, Bootstrap 288→395ms. Direct export is faster on four of five measured sources. Native value is simpler local workflow and explicit original coordinates without an extra file, not a marketing speedup. No implicit cross-call cache, automatic color interpretation or new combined endpoint.

## Admission, metadata, matte and compatibility

Only standard still native 8-bit PNG/JPEG (including established lossless low-bit grayscale/palette expansion) may use this larger lane. Whole source retains the existing ≤32MiB local byte, ≤4096 side, caller Pillow cap and new ≤9M **only for explicit color crop**. Ordinary ≤4M source handling unchanged, including existing high-depth gray16→RGB8 proxy. Larger high-depth or CMYK not admitted; GIF/WebP/animation/full source/run/connectivity retain old source cap/unsupported behavior. Full original metadata and pixel load run once through existing source validation; no EXIF display transform or ICC conversion, no opaque-only policy introduced. Native color's existing alpha-on-white works pointwise after copying each crop, including full-source transparency metadata; pixels outside ROI do not affect the measured colors inside it. Entire source is decoded and validated; no new byte/format/depth/partial-decoding claim.

34 strict actual source/geometry/metadata controls replayed on current Pillow13 and older Pillow10.4/OpenCV4.8/NumPy1.26.4. Native RGB, RGBA partial/zero alpha inside and outside, LA, palette keyed/partial, gray/keyed RGB/one-bit, grayscale/RGB JPEG EXIF6. Cropped matte bytes equal existing full-source matte then slice. Raw RGB16, larger gray16, CMYK, side/area/source byte limit, larger GIF, APNG, full/mixed queries, 4M+ ROI, aggregate 8M+ and caller lower Pillow limit rejected/refused before pixel loads as scoped; invalid normalized crop before source opens; real truncated PNG errors on decoder attempt. Exact 9M, 4M measured, 8M requested batch accept. Six additional actual low-bit gray/palette (2/4-bit) raw tRNS, native ICC, and malformed late-key controls frozen separately; both Pillow versions gave exact crop bytes and existing late tRNS decoder check raised. Fifteen independent integer matte/decoded palette/key calculations agreed; no claim for untested decoder formats. The first current controls raw result filename was accidentally reused for the legacy run; original successful log retained, current run reproduced separately using the same frozen inputs. Current/legacy receipt outputs both included. Initial scientific comparison failed with a system interpreter lacking cv2; reran exact same plan in the pinned scientific-reference environment.

## Reproduce and source credits

This removable benchmark contains frozen sources and exact computed DOM boxes/hash receipts, raw numerical outcomes, code for the scratch comparisons and the visual graph. No raw large image/document or third-party source files are bundled. Recreate the prior public source assets from the corresponding version benchmarks in a scratch sibling directory layout (original script paths preserved): `roi4k-study` from [large native crop](../large-native-crop/README.md) (`capture.py`, `prepare.py`, fixtures and `freeze.json`); `scanline-study` from [color runs](../color-runs/README.md) (`fetch_sources.py`, source `energy.svg`); `palette-study` from [exact color palette](../native-color-palette/README.md) (`fetch_sources.py`, `stacked.svg`); `table-crop-study` from [table RGB crop](../table-rgb-crop/README.md) (`source_receipts.py`, `capture.py`, freeze and raster). Copy the current benchmark into sibling `color-roi4k-study`, gunzip the archived input freeze/plan JSON files to their local names. Do not overwrite archived originals. Use `CHROME_HEADLESS_PATH=/path/to/chrome-headless-shell python freeze.py` (same Chromium156.0.8078.4), compare rebuilt raster/source hashes before scoring. The synthetic controls' ICC creation metadata may vary between independent generations; compare actual paired packages on the same generated bytes, not a claim of timestamp-independent encoded ICC. Run the scratch scripts against explicit authorized installed wheel package targets and common dependencies, as indicated by their `BLINDSIGHT_COLOR_TARGET` or command arguments. `freeze-resource.py`, `controls-freeze.py`, `extra-controls.py` recreate supplemental controls; `fragmentation-freeze.json` documents the explicit synthetic alternating pixel fixture. No raw asset fetch in runtime.

- Pure CSS and Skeleton actual public authored UI examples, source repositories/commits/licenses in [0.45 native crop proof](../large-native-crop/README.md), exact frozen original 4K screenshots; Pure site code/CSS: Yahoo BSD; Skeleton MIT.
- [Energy generation in the United States](https://commons.wikimedia.org/wiki/File:20221231_Energy_generation_in_the_United_States_-_Rhodium_Group.svg), RCraig09, CC BY-SA 4.0. Render actual author SVG content at source CSS dimensions in a 4K viewport, not a recreated plot; actual earlier [color runs source credits](../color-runs/README.md). No inferred metric values.
- [Charts SVG Example 9 stacked bar chart](https://commons.wikimedia.org/wiki/File:Charts_SVG_Example_9_-_Stacked_Bar_Chart.svg), original chart example CC BY-SA 3.0, previous [palette source credits](../native-color-palette/README.md). Newly rendered 4K screenshot, independent authored rectangles and literal fills.
- [Bootstrap bordered table evidence](../table-rgb-crop/README.md), docs CC BY 3.0, code MIT. Actual prior 4K original source and exact DOM box.

The composite proof image depicting the Energy SVG crop annotation is CC BY-SA 4.0 (source RCraig09 credited); other project code remains MIT. The graph compares numerical resource/workflow receipts, not invented chart data. No third-party endorsement or publication.
