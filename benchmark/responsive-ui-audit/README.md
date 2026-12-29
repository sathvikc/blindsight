# Screenshot regression evidence: local changes, scroll and reflow

A small visual change can be important even if the existing salient comparison emits no region. Conversely, a responsive layout or a scroll is not an ordinary pixel-aligned change. Use the operator that matches the question.

## Fixed public UI and controls

One previously hash-pinned [USWDS button example](https://designsystem.digital.gov/components/button/) is rendered with the same browser and CSS as the earlier capture, with all external resources and scripts blocked. The baseline bytes reproduce exactly. Independent authored DOM boxes are recorded for the complete first seven-button row. Separate controls are an identical repeated render, three controlled first-button changes at the same viewport, an actual 180-pixel scroll, a 1,000→640 pixel responsive viewport and an unrelated GOV.UK capture. The controlled edits are our local browser changes, not claims that the published USWDS site changed. The [freeze](freeze.json) SHA-256 is `f3b9191d1875cf511d395618dcd24ff80ba954d2c4a798b5c12a6d52798d66c0`, set before any BlindSight result was consulted.

![Actual baseline and edited button crops with exact pixel masks](contact-sheet.png)

The small source-derived crops are from [USWDS public design-system code and styles](https://designsystem.digital.gov/documentation/code-guidelines/) (CC0 code with documented exceptions); full screenshots and HTML/CSS are not redistributed. Top row baseline, second row edited pixels, third row exact difference mask; display-only 2× nearest-neighbor enlargement. The counts are native source pixels.

## Same viewport, caller knows the coordinate system

| Controlled edit | Exact changed pixels | Current salient comparison | Native changed pixels inside returned boxes |
| --- | ---: | --- | ---: |
| Identical | 0 | 0 regions | — |
| Recolor | 3,647 | 1 region | 3,647 |
| Hide text paint | 420 | 0 regions | 0 |
| Move first button up 8px | 2,308 | 0 regions | 0 |

All actual changes are inside the independently measured original/moved button union. The recolor result's returned box encloses 4,343 pixels; it is not a pixel-exact mask. Its mapped reference crop encloses the real changed pixels. All three edited pairs pass the existing whole-image location, and `compare_images` reports a supported comparison; **zero regions is not identical**. The two missed salient changes are real, not an unsupported orientation or bad placement.

Direct equal-coordinate NumPy RGB inequality and ImageMagick 7.1.1-43 `compare -metric AE -fuzz 0` agree on all four counts. A separately generated exact ImageMagick difference mask agrees pixel-for-pixel. This straightforward comparator is the stronger baseline when the caller knows the raster coordinates are equivalent. It does not establish alignment or classify the cause. Don't use it as a responsive-layout change locator.

A separate fixed follow-up [known-color plan](known-color-plan.json) uses original text bounds and the union of the original/moved button box. Current `measure_color_regions_batch` exactly agrees with independent native RGB masks and eight-connected boxes for all 15 queries. The original text rectangle contains 132 exact white pixels; hiding the label removes every exact white pixel there. Blue background count 3,335→0 and red 0→3,335 after recolor. Moving the button leaves 3,335 matching blue pixels, with the observed native bounds `[36,562,133,601]`→`[36,554,133,593]`. The fixed old text rectangle still has 100 white pixels after movement, illustrating why a count alone is not a label-existence or movement detector. These are known declared colors and caller-selected rectangles, not inferred semantics.

## Scroll and responsive reflow

- Scroll: `measure_viewport_overlap` returns **+180**, agreeing with actual browser scroll. All 620,000 independent overlapping native pixels equal the previous capture; full-image location/comparison abstain (query is not contained). The other same-viewport edited pairs are not interpreted as scrolling.
- Width 1,000→640: whole-image locator and salient comparison abstain, viewport overlap refuses different dimensions. The DOM row wraps and the last two elements move to another line. No single similarity transform or same-size scroll is assumed.
- Small known patch: `find_occurrences` locates the first-row DOM origin within one pixel for 7/7 wide and 7/7 scroll patches, and 5/7 narrow patches. Independent exhaustive exact RGB equality verifies those same five actual narrow positions. The full button DOM boxes are one pixel taller for some narrow elements; a matching raster patch is not proof of the full element geometry. `aria-disabled` and `Unstyled button` have no exact narrow match, and neither returns an occurrence. Other repeated or near-repeated buttons can also pass; no semantic identity or complete occurrence claim. No one of the seven very small patches passes the stricter similarity locator; use the same-scale patch tool for this scope.
- Unrelated control: whole-image location, comparison and overlap abstain. None of the seven small patches returns a match and exhaustive exact equality finds none.

Use the browser DOM for known UI element movement or layout when available. For image-only evidence, choose same-scale patches for exact/near-exact local appearance and overlap for same-size vertical navigation. No semantic layout, accessibility or compliance conclusion is made. For fixed-coordinate critical pixel differences, use the explicit direct mask above; don't reinterpret salient comparison as a strict diff. This scope alone does not justify a new general comparison API.

## Reproduce

Use the prior [hash-pinned public UI inputs](../ui-text-color-evidence/README.md) in `../ui-contrast/`, including the pinned Chrome for Testing 156.0.8078.4 headless shell, and the previously generated unrelated GOV.UK capture. Work in a new writable scratch directory. Use installed Blindsight 0.35.0 at [f7eb1438](https://github.com/sathvikc/blindsight/tree/f7eb143809b6b305bc6bc9ffa26c06ee4d1ee55f), Python 3.12.16, Pillow 13.0.0, NumPy 2.5.5, OpenCV 4.14.0.94, SciPy 1.17.0 (evaluation only), and ImageMagick 7.1.1-43.

```sh
D=/path/to/blindsight/benchmark/responsive-ui-audit
cd /tmp/responsive-ui-audit
node "$D/capture.js"
cmp freeze.json "$D/freeze.json"
cp "$D/known-color-plan.json" .
OMP_THREAD_LIMIT=1 python "$D/measure.py"
OMP_THREAD_LIMIT=1 python "$D/exact_and_color.py"
OMP_THREAD_LIMIT=1 python "$D/verify.py"
OMP_THREAD_LIMIT=1 python "$D/contact_sheet.py"
cmp proof.json "$D/proof.json"
cmp exact-color-proof.json "$D/exact-color-proof.json"
cmp transport.json "$D/transport.json"
cmp contact-sheet.png "$D/contact-sheet.png"
```

[Compact complete per-call result digests and bounded geometry](proof.json), [exact masks and color-query payloads](exact-color-proof.json), [13 actual installed Python/CLI/strict MCP transport checks](transport.json). Complete underlying results are regenerated as `results.json`. No runtime, dependency, version or detector changed.
