# Examples

<a name="showcase"></a>

## Image to measured data

Here are eight examples of what Blindsight 0.31.3 actually returns. The previews are small illustrations; the commands measure the verified original images. Results below are selected fields or lines, not full descriptors. [Get the exact inputs and reproduce every example](showcase/SOURCES.md). [Actual output excerpts](showcase/receipts.json).

### See coarse color placement

| Input | Returned data |
|---|---|
| <img src="indexed-color/simple.png" alt="Authored blue, orange and white rectangles" width="180"><br>**Three-color diagram** (synthetic) | `Indexed RGB 31x15`<br>`a=#002b5c/sky blue b=#ff9933/orange c=#ffffff/white`<br>`aaaaaaaaaaaaaaabbbbbbbbbbbbbbbb`<br>`aaaaaaaaaaaaaaacccccccccccccccc` |
| <img src="showcase/umbrellas.jpg" alt="Colorful umbrellas suspended over a bridge" width="200"><br><img src="showcase/umbrellas-grid.png" alt="Returned palette and grid rendered as colored square cells" width="200"><br>**Umbrellas** ([CC0 source, Szalax](https://commons.wikimedia.org/wiki/File:Colorful_umbrellas_over_the_Szinva_Bridge_01.jpg)) | `Indexed RGB 29x16`<br>`h=#c44db8/magenta j=#8ab7eb/light sky blue`<br>`ecelllljjejjjhhhhhjjjbafdadba`<br>The second picture is drawn from the actual returned grid, not a separate image model. |

```sh
blindsight examples/indexed-color/simple.png -m indexed_color
blindsight umbrellas.jpg -m indexed_color --coordinate-frame display
```

Each letter points to a quantized RGB color. This experimental grid shows approximate spatial color, not object identity, exact boundaries or complete scene understanding. Color names are approximate; use hex for numeric evidence. [Module and limits](../docs/reference/indexed-color.md).

### Read high-depth grayscale samples

| Input (8-bit sample proxy preview) | Returned JSON fields |
|---|---|
| <img src="showcase/dirt-proxy.jpg" alt="Gray numeric proxy of a dirt displacement texture" width="180"><br>**Dirt** ([Poly Haven, CC0](https://polyhaven.com/a/dirt)) | `resolution: "1024x1024"`<br>`brightness: "mid"`<br>`channels.r.mean: 104.8`, `channels.r.std: 21.4` |
| <img src="showcase/rock_path-proxy.jpg" alt="Gray numeric proxy of a rocky path displacement texture" width="180"><br>**Rock Path** ([Poly Haven, CC0](https://polyhaven.com/a/rock_path)) | `resolution: "1024x1024"`<br>`brightness: "mid"`<br>`channels.r.mean: 114.2`, `channels.r.std: 30.1` |

```sh
blindsight dirt.png -m stats -f json
blindsight rock_path.png -m stats -f json
```

The opaque grayscale PNG16 samples map from 0–65,535 to 0–255. Earlier releases incorrectly clipped both examples to white. These are numeric proxy measurements, **not** physical height, light intensity or a color-managed display. Keyed 16-bit transparency remains unsupported. [Exact original sample comparison](../benchmark/gray16-samples/README.md).

### Select one page from a scanned book

| Input (selected-page preview) | Returned JSON fields |
|---|---|
| <img src="showcase/arene-page.jpg" alt="One selected page of La Chèvre d'or" width="170"><br>**La Chèvre d'or** ([1888 public-domain BnF scan](https://commons.wikimedia.org/wiki/File:Ar%C3%A8ne_-_La_Ch%C3%A8vre_d%E2%80%99or.tif)) | `source_page.ifd_index: 50`<br>`width: 2592`, `height: 3508`<br>`ocr.word_count: 78`, `confidence: 84.4` |
| <img src="showcase/chevalier-page.jpg" alt="One selected densely printed page of Cartulaire de Paray-le-Monial" width="170"><br>**Cartulaire de Paray-le-Monial** ([1891 public-domain BnF scan](https://commons.wikimedia.org/wiki/File:Chevalier_-_Cartulaire_de_Paray-le-Monial.tif)) | `source_page.ifd_index: 40`<br>`width: 2592`, `height: 3508`<br>`ocr.word_count: 258`, `confidence: 83.8`<br>`word_boxes_count: 80`, `word_boxes_truncated: true` |

```sh
blindsight arene.tif --page-index 50 -m stats,ocr -f json
blindsight chevalier.tif --page-index 40 -m stats,ocr -f json
```

The index is zero-based TIFF directory order, not the printed page number. Coordinates refer to that selected page only; OCR confidence is a model/engine hint, not measured character accuracy. The second output caps word centers at 80 without truncating its line text. [Supported subset and limits](../docs/reference/tiff-pages.md).

### Check whether a required region survives a crop

| Input pair | Returned JSON fields |
|---|---|
| **1883 map, published crop**<br>[Master window (1100×725)](https://tile.loc.gov/image-services/iiif/service:gmd:gmd370:g3701:g3701p:rr000950/15800,4700,2200,1450/1100,/0/default.jpg) · [Derivative (532×290)](https://tile.loc.gov/image-services/iiif/service:gmd:gmd370:g3701:g3701p:rr000950/16374,5055,1342,732/532,/0/default.jpg)<br>Library of Congress, G.W. & C.B. Colton & Co.; source links only. | Master rectangle `[900,350,1000,450]` in pixel edges<br>`status: "partial"`<br>`estimated_visible_fraction: 0.5797891455544587`<br>`region_pixel_agreement: "not_measured"`<br>About 58% of the selected rectangle is visible. |
| <img src="showcase/waterfall-master.jpg" alt="USGS grayscale Yellowstone waterfall master" width="180"><br><img src="showcase/waterfall-edited.jpg" alt="Controlled crop of the waterfall with deliberately added magenta patch" width="180"><br>**USGS waterfall + controlled edited derivative** ([public-domain original](https://www.usgs.gov/media/images/lower-yellowstone-falls)) | Master rectangle `[518,249,588,309]` in pixel edges<br>`status: "fully_retained"`<br>`estimated_visible_fraction: 1.0`<br>`region_pixel_agreement: "not_measured"`<br>The region is in frame even though the derivative was visibly edited. |

```python
from blindsight import locate_image, measure_region_retention

location = locate_image("loc-published-crop.jpg", "loc-window.jpg")
print(measure_region_retention(location, [900/1100, 350/725, 1000/1100, 450/725]))
```

The input rectangle uses normalized master pixel edges (divide x by width, y by height). The [replay script](showcase/replay.py) also reconstructs the exact edited waterfall crop and measures its region using `compare_images`. Neither coverage result proves that the subject or pixels are unchanged. Failed or ambiguous alignment is indeterminate, not evidence of absence. [Geometry contract and limits](../docs/reference/region-retention.md).

## More image descriptors

Start with the [nested diagram demo](scoped-diagram/README.md) for a runnable before/after example. The other examples are the original showcase inputs and committed descriptor snapshots. They are not fresh 0.10.1 evaluations: OCR and face results can vary by environment.

| Input | Descriptor snapshot |
|---|---|
| [Receipt](images/receipt.png) | [Text](results/receipt.descriptor.txt) |
| [Ruled price table](images/price_table.png) | [Text](results/price_table.descriptor.txt) |
| [QR code](images/qr_code.png) | [Text](results/qr_code.descriptor.txt) |
| [Barcode](images/barcode.png) | [Text](results/barcode.descriptor.txt) |
| [App UI](images/app_ui.png) | [Text](results/app_ui.descriptor.txt) |
| [Bar chart](images/bar_chart.png) | [Text](results/bar_chart.descriptor.txt) |
| [Blindsight logo](images/blindsight_logo.png) | [Text](results/blindsight_logo.descriptor.txt) |
| [Lume logo](images/logo.png) | [Text](results/logo.descriptor.txt) |
| [Synthetic portrait](images/portrait_face.jpg) | [Text](results/portrait_face.descriptor.txt) |
| [City skyline](images/landscape.jpg) | [Text](results/landscape.descriptor.txt) |
| [Street scene](images/street_scene.jpg) | [Text](results/street_scene.descriptor.txt) |
| [Embossed text](images/photo_square.jpg) | [Text](results/photo_square.descriptor.txt) |

These snapshots show why the descriptor is useful for measured facts but insufficient for unsupported questions. A face count is not identity or expression; readable numbers may still be wrong; detected regions do not automatically establish chart label/value relationships.

A current check of the [ruled price table](images/price_table.png) illustrates an OCR limit. On one local run of 0.10.1 (Tesseract 5.5.0, OpenCV 4.14.0, Pillow 13.0.0), the Team storage cell returned `27TB` instead of the printed `2 TB`, even though the Team price `$29.99` was preserved. Reproduce with:

```bash
blindsight examples/images/price_table.png -m tables -f json
```

This is a single observed error, not an accuracy estimate or a claim that other versions behave the same way.

See [the original showcase observations](SHOWCASE-HISTORICAL.md), [benchmark index](../docs/reference/benchmarks.md) and [questions](questions.json). The corresponding `results/*.packet.txt` files are historical ready-to-use question packets. To refresh descriptor fixtures after intentional output changes, run `python examples/regenerate.py`; do not hand-edit them.

<a name="how-to-read-the-verdicts"></a>
<a name="the-factual-wins--where-text-is-enough"></a>
<a name="receiptpng--document-ocr"></a>
<a name="price_tablepng--ruled-table"></a>
<a name="qr_codepng--machine-readable-code"></a>
<a name="app_uipng--app-screenshot"></a>
<a name="blindsight_logopng--clean-wordmark-the-projects-own-logo"></a>
<a name="the-partial-cases--close-but-read-the-fine-print"></a>
<a name="barcodepng--code-the-detector-missed-ocr-caught"></a>
<a name="bar_chartpng--data-viz"></a>
<a name="logopng--clean-wordmark-brand-colour-recovered-from-a-thin-accent-the-lumejs-logo"></a>
<a name="the-perceptual-cases--text-is-honestly-not-enough"></a>
<a name="portrait_facejpg--a-person"></a>
<a name="landscapejpg--outdoor-scene-city-skyline"></a>
<a name="street_scenejpg--colour-dominant-scene"></a>
<a name="photo_squarejpg--embossed-text-in-a-photo"></a>
<a name="what-the-showcase-demonstrates"></a>
