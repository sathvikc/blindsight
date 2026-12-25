# Preserve the engine's text sequence

![A staggered two-column document](staggered-columns.png)

This is an actual controlled input. The intended body order is the left column, then the right. The right column starts higher, so the default spatial block sorting can put it first.

```sh
blindsight examples/ocr-engine-order/staggered-columns.png -m ocr --ocr-order engine -f json
```

```python
from blindsight import extract

ocr = extract("examples/ocr-engine-order/staggered-columns.png", modules=["ocr"], ocr_order="engine").get("ocr")
print(ocr.data["lines"])
print(ocr.data["reading_order"])
```

Actual Tesseract output on this image:

| Default starts | Engine sequence starts |
|---|---|
| Second section follows. | PART ONE |
| Review the measured result. | Start here |
| Save the original reference. | First section begins here. |

The engine-mode left column's last line is `Read the left side first.`; then `Second section follows.` starts the right column. All 18 observed lines are preserved. JSON has six observed engine blocks, for example the first block covers line indices `[0,2)`.

This is the engine's sequence, not a verified reading-order algorithm. Real documents may still have unread, misread or ambiguously ordered text. [Measured real-page evidence](../../benchmark/ocr-engine-order/README.md) shows actual improvements and limitations.
