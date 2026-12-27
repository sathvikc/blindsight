# Verify a trusted SVG's rendered raster, not its XML

**Decision: no new SVG decoder or parser.** Existing BlindSight raster APIs answer useful asset QA questions once a caller chooses the actual rendered pixels. An SVG source is not a raster: CSS, fonts, clipping, transforms, gradients, opacity, references, viewport and renderer can all change the painted output. Source labels are useful separate information, but not evidence that they were visible.

## Recipe

Export a **trusted, already reviewed** static asset in your chosen offline renderer at a known viewport, font configuration and resolution. For example, with Inkscape installed and the renderer appropriately isolated from network/external resources:

```sh
inkscape chart.svg --export-area-page --export-width=960 --export-type=png --export-filename=chart.png
blindsight chart.png -m stats,colors,ocr -f json
blindsight chart.png --measure-color '#4f81bd' --color-min-pixels 4 -f json
```

Keep the SVG and export hashes, rendering settings and PNG size with the result. All reported boxes refer to the **exported raster**, not the SVG viewBox, source DOM geometry or a browser at another viewport. Transparent pixels are measured on the existing white canvas. For another theme/background, render that intended view explicitly. Do not run graphics tools on arbitrary untrusted SVGs. The export command is not a sanitizer or sandbox. BlindSight does not execute SVG or resolve references for you.

## What actually differed

The [pinned sources](sources.json) and [frozen protocol](PROTOCOL.md) cover six independently sourced licensed published assets, including a technical schematic, illustrative chart, embedded-raster map, gradient test, graph and UI icon. One authored control has a red rectangle clipped to 20×30 source units, hidden/zero-opacity red shapes and hidden/title text alongside one visible label. Two static renderers and two widths (480/960) supply 28 PNGs. No source image or derivative is redistributed.

Every existing exact color-query result matched separately computed integer white-matte RGB8 samples, a NumPy mask and SciPy 8-neighbor components/half-open boxes: **28/28**. This verifies the measured raster query, not SVG semantics or which renderer is correct.

| Example, 960px wide | Inkscape target-color pixels / regions | resvg target-color pixels / regions |
|---|---:|---:|
| Bar chart, #4f81bd | 95,296 / 5 | 95,885 / 5 |
| Schematic, black | 51,945 / 40 | 57,921 / 40 |
| Embedded map, near-black ±8 | 0 / 0 | 0 / 0 |
| Gradient test, #808080 ±8 | 15,414 / 22 | 7,896 / 15 |
| Graph, #0081cd | 2,800 / 4 | 2,896 / 4 |
| Icon, black | 308,648 / 3 | 308,714 / 3 |
| Authored clipped red, #ef4444 | 9,600 / 1 | 9,600 / 1 |

Regions count only components of at least four matched pixels; exact total occupancy includes smaller components. E.g. the red control gives one box `[80,40,160,160]` (9,600 pixels) at 960px and `[40,20,80,80]` (2,400) at 480px. Its source red mark before clipping is larger, and two other red rectangles never paint. The map's zero near-black count means no matching **pixels at this tolerance**, not that it is blank. Its embedded PNG is 426×206 pixels.

Every same-size renderer pair differed in at least some white-matte RGB samples. At 960px, the chart differed at 18,490 of 467,520 pixels (mean absolute channel difference 1.064), the map at 242,848 of 460,800 (12.579), and the gradient at 105,186 of 614,400 (24.768). This is a scoped observation, not a renderer quality ranking. The icon uses `currentColor` and the standalone exports use black; a host page may supply another color.

### Visible text is not source text

Manually checked label probes were frozen before running BlindSight OCR. The bar SVG's source includes `9750` and `0.1` even though those strings do not paint in either export. The authored control has a hidden `HIDDEN` and descriptive title `GHOST TITLE`.

- Chart: 22/40 exact visible label probes recovered across renderer/width pairs. At 960px Inkscape was 10/10 and resvg 4/10.
- Schematic: 0/16 exact visible phrase probes recovered, despite visually readable labels including 9 V and 1 kΩ. Use trusted source labels or manually inspect the image when needed; do not infer circuit meaning from OCR.
- Authored visible label: 4/4. None of the 20 specifically checked hidden/title probes appeared exactly in OCR; this is not proof of absence (one gradient output hallucinated “o”).

OCR is an optional trained Tesseract component, not vector text extraction. Reading XML labels directly can preserve spelling but also return unpainted strings, unlike a raster pixel query. [SVG rendering model](https://www.w3.org/TR/SVG2/render.html), [SVG processing modes](https://www.w3.org/TR/SVG2/conform.html), [resvg static renderer scope](https://github.com/linebender/resvg/blob/main/README.md). No semantic label assignment, object count, chart reconstruction or general accuracy claim.

## Safety and reproducibility

Only the exact trusted hashes in the source list and the authored positive control are dispatched to renderers. Nineteen malformed/entity/DTD, script/event/animation, external or CSS reference, nested SVG, recursive, viewport and size controls fail the bounded research audit and are **never rendered**. Six direct SVG extraction attempts on the reviewed originals also refuse with the installed default Pillow build; no SVG renderer is registered by BlindSight. This is not a claim about arbitrary caller-registered decoder plugins. The audit is not a universal sanitizer; it is deliberately not part of BlindSight. No browser, remote reference lookup or automatic dependency/model download is involved in runtime. Study subprocesses use the Linux libseccomp socket-denial guard (tested socket creation returns EPERM), CPU/file output limits, no external resolution callback, and reviewed exact sources; this is not a filesystem or general execution sandbox.

Per export local wall-time medians were Inkscape 680ms and resvg 538ms, including process startup/temporary config; exact color query median 34ms. PNGs ranged 3,642–226,620 bytes; five selected descriptor sections 3,032–5,537 compact JSON bytes. No token estimates or general speed comparison.

Use Python 3.12/Pillow13/NumPy2.5.5 (standard environment), SciPy1.18.1 and defusedxml0.7.1 (research-only), Inkscape1.4, Node24.24 and `@resvg/resvg-js@2.6.2` in a separate local folder. Install renderers yourself, not through BlindSight. [Environment and font fingerprint](environment.json): both used system fonts (the authored control specifies DejaVu Sans; the schematic uses sans-serif and chart Calibri). Fallback differs between engines. Download exact source bytes from the manifest to a scratch directory, then run:

```sh
p=benchmark/svg-proxy
RESVG_MODULE=/path/to/node_modules/@resvg/resvg-js python "$p/freeze.py" /tmp/originals /tmp/proxies > /tmp/frozen.json
python "$p/measure.py" /tmp/originals /tmp/proxies > /tmp/results.json
```

The measure script verifies the frozen PNG and independent mask hashes before scoring. A different renderer build or font configuration may produce different PNG bytes; do not silently replace the frozen record. [Frozen inputs/pixel oracle](frozen.json.gz), [frozen label witnesses](labels.json), [actual results](results.json.gz). [Transport check](verify_transport.py): three actual CLI and six older/strict MCP proxy results matched Python. Both independently built wheels have all 49 archive members byte-identical (159,256 bytes). Source-only research; no new library, dependency, version or default.
