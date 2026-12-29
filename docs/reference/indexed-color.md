# Indexed color grid (experimental)

Try this when measured regions or the 3×3 color summary do not show enough spatial detail. It produces a small, lossy diagram made of letters and a color legend. It does **not** identify objects, people, emotions, text or scene meaning.

## Try it

```sh
blindsight examples/indexed-color/simple.png -m indexed_color
```

Actual output excerpt from the [three-color example](../../examples/indexed-color/simple.png) (the command returns all 15 rows):

```text
[Indexed color (experimental)]
  Indexed RGB 31x15; square cells. a=#002b5c/sky blue b=#ff9933/orange c=#ffffff/white
  aaaaaaaaaaaaaaabbbbbbbbbbbbbbbb
  aaaaaaaaaaaaaaabbbbbbbbbbbbbbbb
  ...
  aaaaaaaaaaaaaaacccccccccccccccc
```

Each letter represents one quantized RGB color from the legend. Rows run top to bottom; columns run left to right. Here the left region is dark blue, the upper right orange and lower right white. The name is an approximate hue hint (even this navy RGB is called “sky blue”); use the hex value when the distinction matters. Cell boundaries and colors are approximations, not original pixel coordinates or exact swatches.

Python:

```python
from blindsight import extract

d = extract("examples/indexed-color/simple.png", modules=["indexed_color"])
r = d.get("indexed_color")
if r.available:
    print(r.data["palette"])
    print("\n".join(r.data["grid"]))
```

Get the same structured fields with `-f json`. In MCP, call `describe_image` with `{"source":"image.png","modules":["indexed_color"],"format":"json"}`, or select it in `inspect_region` to measure only a crop. Mix it with other modules if useful. The default descriptor remains unchanged.

## What it measures

- `width`, `height`: grid columns and rows. `grid`: one string per row using codes from `palette`. `sample_size`: size of the intermediate reduced visual raster, not grid or source dimensions. The descriptor's outer size and view metadata describe the actual selected image/crop.
- A fixed experimental preset: at most 475 cells, 12 palette entries and 320px on the sample's long side. Letter codes a–l are assigned to used quantized colors in stable dark-to-light order. Cell aspect is approximately square; rounding and extreme image ratios change it, and tiny images may be enlarged. BOX sampling averages pixels, so colors can be mixtures or quantized approximations.
- It reuses the shared working RGB raster (long side capped at 1600px) with the descriptor's selected orientation, frame, white alpha matte and optional embedded ICC conversion. Unsupported frame/ICC/coordinate requests are refused by the existing loader. No independent decoding, color conversion, model, network request or source metadata is produced by the module. Like other descriptors, the outer descriptor includes the source label; share only the module data/body if that label is not needed.
- Raw module text body is at most 1,650 ASCII bytes and compact module data JSON at most 4,096 bytes. Section indentation and the outer descriptor add bytes. A text budget (`--max-chars` or `to_text(max_chars=...)`) includes or omits the entire section; a too-small budget fails instead of cutting the grid. JSON is not affected by a text budget. These are byte bounds, not model token counts.

## What was tested

The [research holdout](https://github.com/sathvikc/blindsight/blob/78f4f528b14dd7c5b9ac35775140fac7249eeebf/benchmark/visual-to-text-representations/holdout-next/results/README.md) found the indexed palette helped low-effort text models answer some questions. On 24 harder real cases with optional abstention, indexed color scored 8/24 (Luna Low) and 12/24 (Terra Low), vs compact JSON 4/24 and 2/24; question-only real cases all abstained. Neither model solved the animal cases. On the earlier 20-case forced-choice holdout, palette scored 11/20 and 17/20 vs JSON 13/20 and 13/20. Results vary by model, question and prompt; no broad recognition or token-cost claim.

A [later matched test of the shipped outputs](https://github.com/sathvikc/blindsight/blob/6059959aea3e01ecb814ec4e0d2216a1dfbddc66/benchmark/visual-to-text-representations/combined-holdout/README.md) found no benefit from automatically sending both: Luna Low answered 5/16 with default JSON, 4/16 with indexed color, and 4/16 with both; the Terra run was incomplete. Use the grid separately when spatial color evidence is useful, rather than assuming that more data improves the answer.

Runtime body parity was verified on 12 canonical prior study images. Large originals differ because the shared 1600px working cap precedes the 320px step; only 3/12 original/rasterized-source body outputs were identical to the previous study. Use the [integration evidence](../../benchmark/indexed-color/README.md) for exact scope and reproducibility. This is an experimental representation, not a reliable answer generator.
