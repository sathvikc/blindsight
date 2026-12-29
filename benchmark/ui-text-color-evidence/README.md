# Can a screenshot establish a text-color pair?

**Use the existing exact color query for known opaque flat colors. Do not add a general screenshot contrast API.** The browser DOM is the better source of declared text/background colors, and screenshot pixels alone cannot reliably identify which colors correspond to text, opacity layers, gradients or rendering intent. This study does not test WCAG compliance.

## Actual examples

Ten published component previews: five [GOV.UK buttons](https://design-system.service.gov.uk/components/button/) and five [USWDS buttons](https://designsystem.digital.gov/components/button/), using exact fetched authored HTML and linked CSS. GOV.UK code is MIT ([source](https://design-system.service.gov.uk/components/)); USWDS code is CC0 with documented exceptions ([license](https://designsystem.digital.gov/documentation/code-guidelines/)). Seven authored controls cover tiny text, opacity, translucent text, gradient, layered background, transparent surface and canvas. The frozen original canvas was blank with scripts disabled, so it is infeasible rather than a successful visible negative. A separate local canvas addendum uses only our own drawing code, scripts enabled with all outside requests blocked.

Render in sandboxed Chrome for Testing 156.0.8078.4, Playwright 1.62.1, 1000×800 DPR1. Public-source scripts and external resources including fonts were blocked; fallback fonts are used. These are captured published styles, not pixel-identical live websites. No accounts or private images; public HTML/CSS and full captures are not redistributed. The small visual evidence crops below retain actual pixels, with occasional display-only reduction to fit.

![Visible and hidden-paint evidence contact sheet](contact-sheet.png)

The browser supplies computed foreground/background styles and literal text rectangles. A second capture hides only text paint without moving that rectangle. The changed pixels and hidden background are an independent **evaluation oracle**, unavailable to a screenshot-only caller. The [frozen protocol](protocol.md) only permits a pair when the DOM supports opaque flat colors, the underlying hidden pixels agree, and both colors have actual witnesses. No accessibility inference follows from these conditions.

## What happened

| Selected case | Eligible known flat pair | Exact foreground pixels in changed mask | Declared-color ratio (not compliance) |
| --- | --- | ---: | ---: |
| GOV.UK default | yes | 189 | 5.35 |
| GOV.UK secondary | yes | 123 | 17.65 |
| GOV.UK warning | yes | 171 | 5.16 |
| GOV.UK inverse | yes | 159 | 5.17 |
| GOV.UK disabled | no: group opacity | 175 | — |
| USWDS default | yes | 132 | 6.72 |
| USWDS secondary | yes | 132 | 4.61 |
| USWDS accent warm | yes | 132 | 7.69 |
| USWDS outline inverse | yes: opaque ancestor | 132 | 13.80 |
| USWDS disabled | yes | 161 | 5.79 |
| Authored transparent surface | yes: opaque ancestor | 251 | 10.06 |
| Tiny text | no: no exact foreground | 0 | — |
| Group opacity, translucent text, layered blend | no | 0 each | — |
| Gradient | no: variable background | 288 | — |
| Local canvas addendum | no: paint not DOM text | 142 known draw-color pixels | — |

- All 32 primary exact RGB queries matched independent direct raster counts. For all ten eligible pairs the hidden crop contains zero exact foreground pixels. The two most frequent exact raster colors match the known pair in all ten eligible samples, whereas **neither** approximate color palette nor experimental indexed palette contains both exact hex values in any of those ten. This small set does not establish that a histogram can identify text/background in arbitrary screenshots. The stats module's brightness-variation contrast category is not a foreground/background ratio.
- A fully opaque 9px computed text color still has no exact matching rendered foreground pixel because of anti-aliasing. The gradient contains 280 distinct hidden-background colors behind changed text pixels; the layered control contains 124. The GOV.UK disabled button's white glyph interior still exists after opacity, but its declared green background does not. A foreground match alone is not a valid declared-pair measurement.
- The corrected local canvas has no DOM text and computed CSS color #161616, yet the known draw color #501020 has 142 exact pixels, background #eeeeee has 15,500, and CSS #161616 has none. All three exact queries agree with masks; the caller's draw values are known only in this controlled fixture. Do not infer text semantics or contrast from a canvas element's DOM color.
- Actual installed Python, CLI and MCP returned identical complete native color ROI results for five selected requests, including a zero tiny-foreground match and a gradient with white foreground present. [Transport receipt](transport.json).

## Practical recipe

If you control the page, use its DOM/computed styles to establish the intended foreground/background, and inspect layering/opacity. For an explicit **known** opaque flat color pair, current `measure_color_regions(image, color, crop=edges)` can count exact color witnesses in the selected native rectangle. Use the actual returned pixel box; simple direct pixel counting gives the same measurement. A missing match may arise from anti-aliasing, and a match elsewhere in the crop does not establish that it belongs to the text. Do not calculate a single text-color ratio from an unknown, layered or variable-background screenshot. A formula for two known RGB colors is simple; no new library detector or API is warranted.

## Reproduce

Pinned source bytes and primary DOM/raster hashes: [freeze.json](freeze.json), SHA-256 `ae00b400ebc8992273849c25a26cfbab470e2af7b02e1547e5562c99fcc4f499`. Protocol SHA-256 `bd00a94eca2f9932f9eb46e905ddbcc5c0b6fcb8fe51193537551af75de39468`. The separately frozen local canvas addendum SHA-256 `a2f5309a08656e2b60b116d27d4602f322fe9fb796155b0be484c0458948842a` preserves the original infeasible canvas. A second capture reproduced both frozen manifests byte-for-byte.

Use the official Chrome for Testing 156.0.8078.4 Linux headless shell archive (SHA-256 `c3e50596aef52c58f8fda3c6b3411c33d34c88b177b3ed1c2243359fd3b8ba20`), unpacked under the scratch directory's `browser/` folder. Use the installed BlindSight 0.34.0 wheel, Python 3.12.16, Pillow 13.0.0 and NumPy 2.5.5. A different fallback font/render platform may invalidate the capture hashes; do not replace the frozen truth.

```sh
D=/path/to/blindsight/benchmark/ui-text-color-evidence
python "$D/prepare.py" /tmp/ui-color
# Unpack the pinned browser into /tmp/ui-color/browser
cd /tmp/ui-color
node "$D/capture.js"
node "$D/capture-canvas.js"
cmp freeze.json "$D/freeze.json"
cmp canvas-addendum-freeze.json "$D/canvas-addendum-freeze.json"
python "$D/measure.py"
python "$D/measure-canvas.py"
python "$D/transport.py"
```

[Primary result JSON](results.json) and [canvas addendum](canvas-addendum-result.json) preserve all measured counts, abstention reasons and color evidence. No source code, dependency, package version, OCR threshold or detector changed.
