# Examples

<a name="showcase"></a>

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
