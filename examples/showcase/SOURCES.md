# Reproduce the image gallery

The source files stay local. The checked-in previews are small derivatives used only to illustrate the results. Install BlindSight 0.31.3 from this checkout with `pip install ".[ocr]"` and system Tesseract. Save the exact originals below into a folder using the given filenames. The script checks each full SHA-256 against the linked prior benchmark; it does not download anything or modify the originals, and creates the controlled waterfall derivative in a temporary directory.

| Save as | Source and credit | Rights |
|---|---|---|
| `umbrellas.jpg` | [Original](https://upload.wikimedia.org/wikipedia/commons/b/b8/Colorful_umbrellas_over_the_Szinva_Bridge_01.jpg), [Szalax, Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Colorful_umbrellas_over_the_Szinva_Bridge_01.jpg) | CC0 |
| `dirt.png` | [16-bit displacement map](https://dl.polyhaven.org/file/ph-assets/Textures/png/1k/dirt/dirt_disp_1k.png), [Charlotte Baglioni, Poly Haven](https://polyhaven.com/a/dirt) | CC0 |
| `rock_path.png` | [16-bit displacement map](https://dl.polyhaven.org/file/ph-assets/Textures/png/1k/rock_path/rock_path_disp_1k.png), [Amal Kumar, Poly Haven](https://polyhaven.com/a/rock_path) | CC0 |
| `arene.tif` | [1888 TIFF scan](https://upload.wikimedia.org/wikipedia/commons/d/d5/Ar%C3%A8ne_-_La_Ch%C3%A8vre_d%E2%80%99or.tif), [Paul Arène, BnF](https://commons.wikimedia.org/wiki/File:Ar%C3%A8ne_-_La_Ch%C3%A8vre_d%E2%80%99or.tif) | Public Domain Mark 1.0 / PD-scan |
| `chevalier.tif` | [1891 TIFF scan](https://upload.wikimedia.org/wikipedia/commons/8/80/Chevalier_-_Cartulaire_de_Paray-le-Monial.tif), [Ulysse Chevalier, BnF](https://commons.wikimedia.org/wiki/File:Chevalier_-_Cartulaire_de_Paray-le-Monial.tif) | Public Domain Mark 1.0 / PD-scan |
| `loc-window.jpg` | [Bounded reference window](https://tile.loc.gov/image-services/iiif/service:gmd:gmd370:g3701:g3701p:rr000950/15800,4700,2200,1450/1100,/0/default.jpg), G.W. & C.B. Colton & Co., 1883 railroad map, Library of Congress Geography and Map Division | Source link only |
| `loc-published-crop.jpg` | [Published derivative](https://tile.loc.gov/image-services/iiif/service:gmd:gmd370:g3701:g3701p:rr000950/16374,5055,1342,732/532,/0/default.jpg), [LOC IIIF article](https://blogs.loc.gov/thesignal/2018/05/iiif-at-the-library-of-congress/) | Source link only |
| `yellowstone.jpg` | [Original](https://d9-wret.s3.us-west-2.amazonaws.com/assets/palladium/production/s3fs-public/styles/full_width/public/yellowstonefalls.jpg?itok=8ErxWdw9), [USGS Lower Yellowstone Falls](https://www.usgs.gov/media/images/lower-yellowstone-falls) | USGS public-domain photograph |

The three-color image is authored in this repository: [simple.png](../indexed-color/simple.png). The umbrella photo is resized and its grid preview is redrawn from actual returned palette/grid data. The Poly Haven previews use the declared nearest-code mapping from 16-bit samples to 8-bit grayscale; they are not a color-managed display. The two BnF previews are exact independently decoded page selections resized for the gallery. The edited USGS derivative is a controlled rotated/resampled crop with a deliberately added solid magenta patch. No LOC raster is redistributed: the earlier pilot could not reopen the item-level rights page. See the [prior retention study](../../benchmark/region-retention/README.md).

Original source manifests and hashes: [indexed color](../../benchmark/indexed-color/manifest.json), [grayscale](../../benchmark/gray16-samples/frozen.json), [TIFF](../../benchmark/tiff-pages/sources.json), [required-region retention](../../benchmark/region-retention/manifest.json). Rights: [CC0](https://creativecommons.org/publicdomain/zero/1.0/), [Public Domain Mark](https://creativecommons.org/publicdomain/mark/1.0/), [Poly Haven license](https://polyhaven.com/license).

Run from outside the checkout with the virtual environment active:

```sh
OMP_THREAD_LIMIT=1 python /path/to/blindsight/examples/showcase/replay.py /path/to/originals /tmp/showcase-replay
cmp /path/to/blindsight/examples/showcase/receipts.json /tmp/showcase-replay/receipts.json
```

The local run used Python 3.12, Pillow 13.0.0, NumPy 2.5.5, OpenCV 4.14.0, pytesseract 0.3.13 and Tesseract 5.5.0. OCR and image registration can vary with dependencies; a changed source hash fails instead of silently substituting a different image. The current installed CLI measured all module excerpts, and installed Python measured both retention cases. The previous exact pixel/sample and geometry receipts are checked in the replay. All thumbnails are illustrations; use the full verified originals for measurements.
