# Inspect small outlined marks

For a light-background form or screenshot, request `control_marks` to estimate small repeated square or circular outlines and measure darker ink inside them. No OCR or semantic input state is inferred.

```python
from blindsight import extract

result = extract("checklist.png", modules=["control_marks"]).get("control_marks")
if result.available:
    for mark in result.data["controls"]:
        print(mark["kind"], mark["state"], mark["box"])
```

```sh
blindsight checklist.png -m control_marks -f json
```

MCP: `describe_image` with `modules:["control_marks"]`. If the full image loses small detail, inspect a high-resolution crop with Python `extract(..., crop=(x0, y0, x1, y1))`, CLI `--crop x0 y0 x1 y1` or MCP `inspect_region`. Coordinates are relative to the resulting crop. Cropping cannot restore detail missing from the original raster.

## Read the evidence

- `status`: `observed`, `none` or `ambiguous` (a processing bound was reached); `controls` is empty on abstention. An empty result is not proof no outline exists.
- `box`: estimated normalized `[x, y, width, height]` on the stored image; multiply x/width by original width and y/height by original height. The working raster limits detail.
- `kind`: square or circle geometry, not a finding that this is an interactive checkbox/radio button.
- `outline_support`: for a square, top, bottom, left, right counts of 12 sampled points with dark luma support within a small perpendicular tolerance (each at least 9); for a circle, four consecutive angular sectors of eight samples, clockwise from the right (each at least 6, total at least 28). The minimum dark step is 24 luma units relative to the surrounding local background. Sampled support is not proof every point on the outline is visible. Squares additionally require all four near corners, quiet exterior edges and no continuing grid edges. Circles must have a reasonably consistent measured outer radius.
- `state`: `empty` (at most 3.5% darker samples in the interior mask), `marked` (at least 11% and sufficient spatial extent) or `ambiguous` (other evidence or an interior background more than 38 luma units darker than the surroundings). These describe local appearance, not selection, intent, acceptance, consent, checkbox value, a vote or a valid form.
- `interior_pixels`, `interior_ink_pixels`, `interior_background_luma`, `surround_background_luma`: counts and local luma reference used for classification. Interior masks exclude much of the boundary; a dark fill or slight ink can remain ambiguous.
- `adjacent_runs`: number of darker column runs in a measured region to the right. It is not OCR or label assignment. A column needs at least three similarly sized outlines and nearby strokes on a majority of them. Some members can have no text-like runs.

The working raster is at most 1600 px on a side (the usual context cap after decode). Only 8–64 working-pixel side proposals are considered. Contour, strip, candidate and result limits abstain rather than return a silently truncated list; these are not total time/memory bounds. From 0.23.1, impossible perimeter candidates are discarded early and strip pairing considers only the locally possible vertical range. Witness-compatible strip endpoints and proposals remain capped. Some previously refused dense forms now yield observed marks; other crowded forms may still abstain.

This detector can miss small, dark, rotated, disrupted, low-contrast or isolated controls, and groups that lack adjacent strokes; decorative shapes with the same appearance cannot be distinguished. A stricter 0.14.1 geometry check rejects the peer-reported glyph/grid false positives, but loses three formerly recovered square outlines on the public screenshot; the original small/dark trial recovered only two of ten supported-state labels. See the [fresh follow-up and regressions](../../benchmark/control_marks/geometry_followup/README.md). Small circles may still be classified as squares, and some glyphs or neighboring repeated shapes may be false positives. In the 0.23.1 [frozen proposal-only evaluation](../../benchmark/control-proposal-only/README.md), 118 of 213 real annotated outlines matched location, kind and state, versus 55 before. Existing errors remained, and one dense form still reached the cap. Do not use the data to determine legal or user decisions. [Results, provenance and failure cases](../../benchmark/control_marks/README.md).

Run the [synthetic demo](../../examples/control-marks/demo.py) from a source checkout to generate a local fixture:

```sh
python examples/control-marks/demo.py /tmp/control-demo.png
# ['empty', 'marked', 'empty', 'marked', 'empty']
```
