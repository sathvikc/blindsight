# Measure exactly what you need

For an overview, use a descriptor. When you know the fact to check, ask for the measurement directly. Check its status before reading the result; an omitted, unavailable or abstained measurement does not establish absence.

## Find a color, then follow its pixels

This [sample chart](../../examples/native-measurements/README.md) is a public-domain horizontal bar chart. It has eight purple bars separated by gaps.

```python
from blindsight import measure_color_palette, measure_color_runs, measure_color_connectivity

source = "examples/native-measurements/chart.png"
palette = measure_color_palette(source, limit=4, crop=(.30, .16, .61, .20))
assert palette["status"] == "measured"
color = palette["colors"][0]["color"]
print(color, palette["colors"][0]["pixels"])  # #9999ff 1749

# Rows and seed points refer to the original image, not the palette crop.
runs = measure_color_runs(source, color, axis="rows", positions=[60, 93, 126],
                         span=(148, 494))
assert runs["status"] == "measured"
print([strip["matched_pixels"] for strip in runs["strips"]])  # [172, 34, 310]

groups = measure_color_connectivity(source, color,
                                   points=[(160, 60), (310, 60), (160, 126), (160, 70)])
assert groups["status"] == "measured"
print([seed["group"] for seed in groups["seeds"]])  # [1, 1, 2, None]
```

The first two seeds share a matching-color connected component. The third is in a different one; the fourth does not match. These are sample counts and pixel groups, not chart-axis values or semantic objects.

CLI, from the repository root:

```sh
blindsight examples/native-measurements/chart.png --measure-color-palette --palette-limit 4 --crop .30 .16 .61 .20 -f json
blindsight examples/native-measurements/chart.png --measure-color-runs '{"color":"#9999ff","axis":"rows","positions":[60,93,126],"span":[148,494]}' -f json
blindsight examples/native-measurements/chart.png --measure-color-connectivity '{"color":"#9999ff","points":[[160,60],[310,60],[160,126],[160,70]]}' -f json
```

MCP: call `measure_color_palette`, `measure_color_runs` or `measure_color_connectivity` with the same fields and the absolute local image path as `source`. Add `"format":"json"` and check both the tool error and measurement status. No model is needed to read a known exact number from the result.

## Locate known text

For a scanned page or screenshot already saved as an image, install the OCR extra and system Tesseract ([setup](installation.md)). In the tested public PDF page, the known heading `STOP THE SPREAD OF GERMS` returned one observed candidate, with five measured word boxes.

```python
from blindsight import locate_text

result = locate_text("page.png", "STOP THE SPREAD OF GERMS")
if result["status"] == "observed":
    for match in result["matches"]:
        if match["status"] == "located":
            print(match["bbox"])
else:
    print(result["reason"])
```

CLI: `blindsight page.png --locate-text 'STOP THE SPREAD OF GERMS' -f json`. MCP: `locate_text` with `source`, `query` and `format: "json"`. For several known strings in this image, use `locate_text_batch("page.png", ["STOP THE SPREAD OF GERMS", "Wash your hands"])` (MCP `locate_text_batch`; CLI `--locate-texts`). This returns only the queried observed words, not the full OCR transcript. A zero observed count is not a proof of absence. OCR can miss or misread text; check the original when it matters.

## Compare a screenshot with transparency

If corresponding screenshot coordinates are already known, use `compare_pixel_changes`. It refuses nonopaque sources by default instead of guessing how they should be rendered. For example, if the two images are explicitly meant to be shown on white, export that chosen canvas separately:

```python
from PIL import Image
from blindsight import compare_pixel_changes

for path, target in [("before.png", "before-white.png"), ("after.png", "after-white.png")]:
    with Image.open(path) as opened:
        foreground = opened.convert("RGBA")
        canvas = Image.new("RGBA", foreground.size, (255, 255, 255, 255))
        Image.alpha_composite(canvas, foreground).convert("RGB").save(target)

result = compare_pixel_changes("before-white.png", "after-white.png")
if result["status"] in ("compared", "component_cap"):
    print(result["changed_pixels"])
else:
    print(result["reason"])
```

CLI: `blindsight before-white.png --compare-pixels-to after-white.png -f json`. MCP: `compare_pixel_changes` with `first`, `second` and `format: "json"`. For supported unsigned grayscale PNG16, use the separate `sample_mode="gray16"` option instead; [precision and refusal rules](../reference/pixel-changes.md).

For a known region of a matching native opaque 4K PNG/JPEG pair, you can compare with an explicit crop directly; [source and crop limits](../reference/pixel-changes.md#compare-a-small-region-in-a-4k-screenshot). Both originals fully decode.

If you explicitly accept small decoded RGB8 channel differences, use `channel_tolerance=16` (integer 0–254; exact by default). This can miss real edits; see [the precise rule](../reference/pixel-changes.md#ignore-small-channel-differences-optional).

This compares appearance on the chosen canvas, not original alpha or hidden source colors. It does not align photos. In the tested transparent dialog, a known 8 × 8 edit changed exactly 64 pixels on white; the original alpha-bearing pair abstained.

[Source fixtures, independent oracles and installed CLI/Python/MCP receipts](../../evidence/releases/0.41.1.md).
