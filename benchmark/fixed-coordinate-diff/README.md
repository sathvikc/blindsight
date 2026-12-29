# Exact pixel changes when the caller already knows the coordinates

A regression test may already have two screenshots of the same viewport. In that situation it does not need to infer a similarity transform. A direct pixel comparison can give exact change counts and original-pixel boxes even when the current salient comparison cannot establish an alignment.

This is a separate public UI from the [USWDS button study](../responsive-ui-audit/README.md). It uses the [GOV.UK text input example](https://design-system.service.gov.uk/components/text-input/) (public authored code, [MIT license](https://design-system.service.gov.uk/components/)). The before/after states are controlled local browser interactions and one deliberate styling change, not changes to the live site. The typed values `Project A`/`Project B` are nonpersonal. All external assets and scripts were blocked, fallback fonts used, caret hidden for deterministic captures. Full source HTML/CSS and screenshots are not redistributed.

![Actual text-input details before and after, with independently verified exact masks](contact-sheet.png)

The image shows the actual left detail of the input (2× nearest-neighbor display), not the full changed region. Counts are from the native full viewport. The [frozen source/DOM/capture manifest](freeze.json) SHA-256 `c4bc36076072122e5657ba97738863da351bbd61119622a211eaaf9990261011` was set before measuring. The DOM input box is `[30,85,970,125]` for the same-size captures. Full extent is 1,000 × 800. The independent comparator uses any difference among the three decoded native RGB8 channels at the same coordinate, no resampling, smoothing, guessed alignment or color-distance threshold. NumPy masks equal independently generated ImageMagick masks pixel-for-pixel; SciPy and OpenCV eight-connected component boxes and areas agree exactly. Original-pixel half-open boxes are preserved separately from the optional fixed ROI.

## Observed outcomes

| Capture pair | Full changed pixels | In fixed input ROI | Full 8-connected components | Existing salient comparison |
| --- | ---: | ---: | ---: | --- |
| Identical repeat | 0 | 0 | 0 | abstains |
| One typed character A→B | 135 | 135 | 1 | abstains |
| One-pixel inset accent line | 936 | 936 | 1 | abstains |
| Actual browser focus | 9,788 | 3,872 | 2 | abstains |
| Same-size unrelated capture | 587,883 | 37,301 | 85 | abstains |
| Different dimensions | incompatible | incompatible | — | abstains |

The salient comparator and strict locator abstain on this sparse input family because the matching features are too concentrated (the unrelated capture has insufficient consistent matches). This is correct under the existing alignment contract. The viewport overlap API recognizes the equal raster but does not turn the other cases into a displacement. The current comparison never claims these pairs are unchanged.

Exact character component `[100,98,114,111]`, 135 pixels; thin line component `[32,87,968,88]`, 936 pixels. The focused state has outer component `[27,82,973,128]`, 5,916 pixels, and inner component `[32,87,968,123]`, 3,872 pixels. Cropping to the DOM input omits its real outer focus outline: ROI is an explicit measurement choice, not an enclosing semantic boundary. Same-size unrelated images can be compared numerically at their coordinate positions, but that is **not** evidence that they align or depict the same page.

Using current `extract(..., crop=...)` on the original DOM input bounds yields `ProjectA` and `Project B`, respectively, without guessing the source change. The first result misses a space; no recognition improvement is claimed. All six actual salient results and both rereads are identical via installed Python, CLI and strict structured MCP. [Transport receipt](transport.json).

## Alpha policy matters

Separate [frozen deterministic alpha controls](alpha_plan.json) (SHA-256 `f4264a13863bb2bccc727de93826893ca3a79f1ed4af5e402230c40c71537362`) change one pixel in an otherwise real opaque raster. Opaque RGB and opaque RGBA represent equal RGB pixels. Fully transparent red versus fully transparent blue has one raw RGBA difference but zero visible difference on either white or black compositing. Changing that alpha to 128 yields one difference on both canvases. Neither raw RGBA equality nor a chosen matte answers every visual question. A strict native opaque RGB comparison must reject nonopaque/ambiguous source formats rather than silently drop alpha or choose a canvas. No new alpha semantics are added here.

## Existing baseline and possible next step

For callers controlling both captures, an explicit fixed-coordinate mask is simple and strong:

```python
assert a.shape == b.shape
changed = (a != b).any(axis=2)  # two already-decoded opaque RGB8 rasters
```

```sh
magick compare -metric AE -fuzz 0 before.png after.png null:
```

The CLI metric gives an exact count for the tested opaque equal-size inputs; `measure.py` checks the full mask too. Component geometry can be independently obtained from eight-connected labels. This is not a substitute for alignment checks on unknown inputs, and the simple example doesn't implement source decoder or resource caps.

The original study proposed a distinct opt-in exact fixed-native-coordinate operation (now implemented in 0.36.0, see below) for Python/CLI/MCP clients that need reusable original coordinate provenance, ROI and bounded counts/boxes without building array or ImageMagick tooling. It must remain separate from existing aligned salient comparison. This experiment does not establish a speed advantage, general semantic recognition, an alignment method, or any accuracy improvement over the manual mask. The original evidence-only study changed no production API, version or threshold.

## Reproduce

Use installed BlindSight 0.35.0 at [f7eb1438](https://github.com/sathvikc/blindsight/tree/f7eb143809b6b305bc6bc9ffa26c06ee4d1ee55f), Python 3.12.16, Pillow 13.0.0, NumPy 2.5.5, OpenCV 4.14.0.94, SciPy 1.17.0 (evaluation only), Tesseract 5.5.0, pytesseract 0.3.13 and ImageMagick 7.1.1-43. Prepare the previous [public UI capture CSS, Chrome for Testing 156.0.8078.4 and unrelated USWDS screenshot](../ui-text-color-evidence/README.md) in `../ui-contrast/` relative to a new writable scratch directory. The public input HTML URL and exact SHA are verified in `capture.js`; no non-pinned network requests are made by the renderer.

```sh
D=/path/to/blindsight/benchmark/fixed-coordinate-diff
cd /tmp/fixed-diff-study
curl -fL https://design-system.service.gov.uk/components/text-input/default/ -o input.html
node "$D/capture.js"
cmp freeze.json "$D/freeze.json"
cp "$D/alpha_plan.json" .
OMP_THREAD_LIMIT=1 python "$D/measure.py"
OMP_THREAD_LIMIT=1 python "$D/transport.py"
OMP_THREAD_LIMIT=1 python "$D/contact_sheet.py"
cmp proof.json "$D/proof.json"
cmp transport.json "$D/transport.json"
cmp contact-sheet.png "$D/contact-sheet.png"
```

[Full observed outcomes, masks, geometry and source-control hashes](proof.json). No product code, dependencies or package version changed.

## Installed 0.36.0 exact operation

The final separately reviewed `compare_pixel_changes` implementation matches all 49 frozen real and control cases across Python, CLI, structured MCP, JSON-only strict MCP and legacy MCP. All 31 supported measurements agree with an independent exact SciPy mask and component boxes (30 compared and one component-cap result); all eighteen unsupported or incompatible cases explicitly abstain. Thirteen previous aligned salient outputs and all 38 native color single/batch results remain exactly unchanged. The earlier observed ImageMagick and OpenCV evidence is not altered. [Installed receipt](installed-proof.json), [unchanged color receipt](installed-color-proof.json), [version evidence](../../evidence/releases/0.36.0.md).

The exact same-size result refers only to decoded opaque RGB8 at supplied coordinates; there is no implicit alignment or alpha matte. The additional [adversarial receipt](installed-adversarial-proof.json) records different JPEG EXIF tags with independently identical native RGB8 samples and dimensions, plus four original raw 16-bit PNG color types rejected before the measured pixel loader even when Pillow opens them as an RGB/RGBA mode.

To repeat the installed check, prepare the original UI scratch directory named `responsive-ui-audit` from [its replay](../responsive-ui-audit/README.md); this independent scratch directory named `fixed-diff-study`; and `color-batch-research` from [the previous native color replay](../color-query-reuse/README.md). Keep the same source hashes and separate installed package targets (0.35.0 and final 0.36.0) with the same pinned dependencies. The verifier creates synthetic source controls in the supplied writable `pixel-feature-controls` directory.

```sh
D=/path/to/blindsight/benchmark/fixed-coordinate-diff
OMP_THREAD_LIMIT=1 python "$D/verify_installed.py" responsive-ui-audit fixed-diff-study color-batch-research pixel-feature-controls /path/to/0.35-target /path/to/0.36-target installed-proof.json
OMP_THREAD_LIMIT=1 PYTHONPATH=/path/to/0.36-target python "$D/verify_adversarial.py" pixel-feature-controls installed-adversarial-proof.json
cd color-batch-research
OMP_THREAD_LIMIT=1 python "$D/../color-query-reuse/verify_installed.py" . /path/to/0.35-target /path/to/0.36-target ../installed-color-proof.json
```

The three correctness receipts reproduce exactly with the pinned source inputs and dependencies. The result is not a claim of greater accuracy or speed than a direct manual exact mask.
