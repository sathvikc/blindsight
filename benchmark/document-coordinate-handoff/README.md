# Check a screenshot's text against the original

A screenshot can contain a wrong OCR character even when the higher-resolution original is available. Rather than guess, locate the screenshot in that original, use its measured word boxes to map a smaller rectangle, then read the original pixels again.

## Actual example

The source is page 3 of the [FDA's public blank Form 3500](https://www.fda.gov/media/76299/download), not a completed patient record. The original is rendered at 2× PDF scale (1,224 × 1,584). The query is a separately rasterized 1.5× clip of the same PDF page (846 × 1,020), not an independently captured or altered document. An exact crop of the 2× master is a positive control; another page of the same form is an unrelated-page control.

Both query images locate in the original and give zero reported local change regions; both refuse placement in the unrelated page. Zero reported change regions does not prove equal pixels.

| Selected query text | Original reread | Max mapped corner error, lower-res clip | Exact black pixels in original crop |
| --- | --- | ---: | ---: |
| Low Test Range | Low Test Range | 0.209 px | 329 |
| High Test Range | High Test Range | 0.222 px | 351 |
| Date (e.9., 01-Jan-1900) | Date (e.g., 01-Jan-1900) | 0.271 px | 206 |

For the exact-crop control, the same three labels were already correct and remain correct (maximum observed corner error ≤0.062 px). Black pixel counts independently agree for all six mapped crops. These are errors against literal PDF clip geometry for the returned rectangles, not detector confidence or geometric error bounds. Three labels on one page do not establish better OCR in general.

## Use the existing tools

1. Locate the query with `locate_image(query, reference)`. Continue only when it maps.
2. Read the query with `extract(query, modules=["ocr"], ocr_word_extents=True)`. Select the measured word boxes of the phrase you want to check. Create a normalized rectangle enclosing them; add a small margin if needed (the example uses six master pixels).
3. Pass that rectangle to `map_region(location, rectangle)`. Use the returned `inspect_region` edges for `extract(reference, modules=["ocr"], crop=edges)`, or MCP `inspect_region` with the same original source.
4. If exact color occupancy is relevant, the same native edges are accepted by `measure_color_regions(reference, "#000000", crop=edges)`. Its crop-local boxes and actual original pixel bounds let you cite the measured rectangle. Pixel counts do not certify the recognized text.

The sample corrects a real recognition error by re-reading better source pixels, without changing the OCR engine. No new detector, coordinate API, dependencies or version is justified.

## Reproduce

Download the PDF under its own name and supply an existing writable scratch directory. The script checks the original SHA-256, declared raster hashes and the literal independent PDF text before measuring; source and generated images are not redistributed. Use installed Blindsight 0.34.0 at [6090bdc](https://github.com/sathvikc/blindsight/tree/6090bdcb409900984278cce529e7d1bab53b1cb6), Python 3.12.16, Pillow 13.0.0, NumPy 2.5.5, OpenCV 4.14.0.94, Tesseract 5.5.0, pytesseract 0.3.13, and PyMuPDF 1.26.6 (evaluation only).

```sh
python benchmark/document-coordinate-handoff/replay.py /tmp/fda3500.pdf /tmp/handoff /tmp/handoff.json
```

All 28 stages of the actual replay compare Python, CLI and initialized MCP stdio JSON exactly. The [receipt](results.json) preserves complete placement/comparison outputs, measured word extents, returned mapped and original crop coordinates, independent corner and pixel count checks, and the actual reread. No benchmark score or detector threshold changed.
