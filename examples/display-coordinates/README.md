# Follow a photo's display orientation

This synthetic order is stored sideways in [order-encoded.jpg](order-encoded.jpg) with EXIF orientation 6. A photo viewer can rotate it when displaying it. BlindSight's default still measures the stored raster.

| Stored pixels (420×600) | Display pixels (600×420) |
|---|---|
| ![Actual stored JPEG pixels, with metadata stripped](order-encoded-pixels.png) | ![Independently rotated stored JPEG pixels](order-display.png) |

The PNG previews are lossless pixel copies, not corrected/retouched documents.

```sh
blindsight examples/display-coordinates/order-encoded.jpg -m stats,ocr,codes --coordinate-frame display -f json
```

```python
from blindsight import extract

d = extract("examples/display-coordinates/order-encoded.jpg", coordinate_frame="display", modules=["stats", "ocr", "codes"])
print(d.width, d.height)  # 600 420
print(d.get("ocr").data["text"])
print(d.get("codes").data["codes"])
```

Actual output here with Tesseract installed: native text was `| | AGW3Y T6EL YACHO [230L ST'Z8`; display text is `ORDER 7391 [READY —s ae Total 82.15`. The extra punctuation and stray words are OCR errors, not part of the order. Both modes decoded QR value `DISPLAY-ORDER-7391`. No recognition guarantee follows from correctly oriented pixels.

MCP crop example (the upper-left of the displayed image, not the stored one):

```json
{"source":"examples/display-coordinates/order-encoded.jpg","coordinate_frame":"display","x0":0,"y0":0,"x1":0.5,"y1":0.5,"modules":["ocr"],"format":"json"}
```

Call `inspect_region` with these arguments. Its integer source box is `[0,0,300,210]`. Returned word positions are crop-local. Use the same coordinate frame for the overview and crop.

[Coordinate contract](../../docs/reference/reading-images.md#source-orientation-and-coordinates) · [Frozen benchmark](../../benchmark/display-coordinates/README.md).
