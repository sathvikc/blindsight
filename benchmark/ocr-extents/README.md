# OCR word extents: frozen geometry comparison

The baseline at 54767e2 captured the native selected OCR records before implementation. `frozen.json` stores parsed original Tesseract rows (not hand-annotated glyph bounds), existing OCR output, attempted passes and independently calculated original-image corners. The selected-pass record is the geometry oracle, not a transcription oracle.

## Reproduce

Download these original public files into one directory. The frozen JSON records their SHA-256 hashes; replay checks every fixture byte hash. The script creates the four synthetic fixtures itself with DejaVu Sans.

| File | Source and license |
|---|---|
| Water_cycle_flowchart.png | [Entropyrider, CC0](https://commons.wikimedia.org/wiki/File:Water_cycle_flowchart.png) |
| Importance_flowchart.png | [Microchip08, public domain](https://commons.wikimedia.org/wiki/File:Importance_flowchart.png) |
| BARGRAPH.png | [Sadesterbo, CC0](https://commons.wikimedia.org/wiki/File:BARGRAPH.png) |
| 2014-04-19_Max-min_Temperature_Map_NOAA.png | [NOAA, public domain](https://commons.wikimedia.org/wiki/File:2014-04-19_Max-min_Temperature_Map_NOAA.png) |

From the checkout, with Tesseract 5.5.0, pytesseract 0.3.13, Pillow 13.0.0, NumPy 2.3.5 and OpenCV 4.14.0:

```sh
PYTHONPATH=. python benchmark/ocr-extents/audit.py replay /path/to/fixtures
```

Do not use the `freeze` mode to overwrite the supplied baseline when verifying a new implementation.

## Results

Eight scenes: four fresh unrelated public sources, three variants of one synthetic nine-word layout and a blank negative. The same recognition process selected the original, doubled-resolution binarized and deskewed passes. The bar chart and blank returned zero recognized words; no extents were invented. The synthetic scene variants recognized all 27 expected tokens including accented text and a decimal. The public diagrams contain transcription errors and the NOAA map recovered only a heading; no recognition-rate claim is made for the public images.

| Fixed rectangular containment decisions | Results |
|---|---:|
| Measured word rectangles | 118 |
| Queries (2×2, 3×3, 5×5 partitions per word) | 4,484 |
| Geometry disagreement vs independent affine oracle | 0 |
| Center-only false definite inclusion | 95 |
| Center-only missed definite inclusion | 0 |
| Conservative line-envelope heuristic false inclusions | 0 |
| Conservative line-envelope heuristic missed definite inclusion | 193 |

The line heuristic takes any line box containing a word center and assigns that word only if the line fits inside the target. It is approximate, not a separate OCR model. Fixed partitions are arbitrary regions, not ground-truth diagram nodes. We compare containment of the selected engine rectangles, not semantic associations or pixel-perfect glyph extent. The candidate matches the existing OCR record when its additional key is removed, with the same OCR pass sequence. Native text and confidence match all 118 frozen rows; each normalized quad coordinate differs by less than 1e-9.

No guarantee for other OCR languages, complex text, or image categories. The improvement is knowing an OCR box crosses a boundary, not improving OCR recognition. No additional OCR invocation or dependency; only the capped requested words keep the mapped corners.
