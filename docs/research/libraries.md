# Library choices and alternatives

[Recommendation](README.md) · [Local comparisons](experiments.md)

**Keep NumPy, Pillow and one OpenCV 4.x distribution. Offer ZXing-C++ first.** It is small relative to the existing stack and materially changed exact payload recovery. Keep pytesseract as the portable fallback. Test a persistent binding for repeated OCR after proving output parity. Do not make a document AI toolkit a transitive requirement for an image descriptor.

## What ran here

Wheel sizes are compressed decimal MB for this Linux x86-64 Python 3.12 environment, rounded from PyPI metadata on 2026-12-24. Dates identify the sampled wheel upload, a maintenance signal only. Check the pinned releases and native notices before redistribution. Sizes omit transitive libraries, system packages and model files unless bundled. Other platforms and wheels differ.

| Choice and primary sources | Observed distribution | Decision |
|---|---|---|
| [OpenCV Python](https://github.com/opencv/opencv-python) [4.14.0.94](https://pypi.org/project/opencv-python/4.14.0.94/) | 77.39 MB manylinux 2.28, July 2026. OpenCV Apache-2.0, packaging MIT, bundled third-party notices. Linux, macOS and Windows wheels. | Already present. Use [typed barcode decoding](https://docs.opencv.org/4.x/dc/df7/classcv_1_1barcode_1_1BarcodeDetector.html), [connected components](https://docs.opencv.org/4.x/d3/dc0/group__imgproc__shape.html) and [morphology](https://docs.opencv.org/4.x/d9/d61/tutorial_py_morphological_ops.html). Retain <5 until migration tests, especially classifiers. |
| [ZXing-C++](https://github.com/zxing-cpp/zxing-cpp) [3.2.2](https://pypi.org/project/zxing-cpp/3.2.2/) | 1.12 MB, Dec 2026, Apache-2.0. Python ≥3.10. Native wheels, C++20 build if necessary. | Best first extra. Reads QR, EAN and Code 128 from one grayscale array. Measured 20/24 vs 8/24 stock exact payloads on the sweep; symbology accuracy was not independently scored. Prefer typed OpenCV with no added install for QR-only. Verify format and binary payload behavior per platform. |
| [pytesseract](https://github.com/madmaze/pytesseract) [0.3.13](https://pypi.org/project/pytesseract/0.3.13/) and [Tesseract](https://github.com/tesseract-ocr/tesseract) | Wrapper 0.015 MB, Aug 2024. Both Apache-2.0. Needs executable, native dependencies and language files on PATH or configured explicitly. | Existing TSV and timeout support suit occasional CLI calls. Set real time limits across passes. One subprocess per pass and another per accepted table are meaningful costs. |
| [tesserocr](https://github.com/sirfz/tesserocr) [2.13.0](https://pypi.org/project/tesserocr/2.13.0/) | 5.60 MB, Nov 2026. MIT binding. Supported Linux, macOS and Win64 wheels bundle native runtime, language data separate. | 22.7 ms warm plain-text median vs 145.4 ms via pytesseract auto. Different engine builds and initialization excluded. Test word boxes, memory per worker, timeouts and repeated-image state before making it a server option. Own one API per worker. |
| [Pillow 13](https://pillow.readthedocs.io/en/stable/reference/Image.html) and [orientation handling](https://pillow.readthedocs.io/en/stable/reference/ImageOps.html#PIL.ImageOps.exif_transpose) | Already installed. [MIT-CMU license](https://pillow.readthedocs.io/en/stable/about.html#license), cross-platform. | Use alpha, nested EXIF IFD access and explicit transforms before adding a metadata library. Keep reported encoded and display frames separate. |

Locally `du -sh .venv/lib/python*/site-packages/{cv2,opencv_python.libs,tesserocr,tesserocr.libs,zxingcpp,pytesseract}` returned 84, 119, 4.8, 29, 2.0 and 0.06 MiB respectively. These are selected installed directories, not incremental RSS. Check `combine_tessdata -d /usr/share/tesseract-ocr/5/tessdata/eng.traineddata` to see the measured LSTM assets. The [Tesseract data guide](https://github.com/tesseract-ocr/tessdoc/blob/main/Data-Files.md) describes fast integer and best models. [Haar cascades](https://docs.opencv.org/4.x/db/d28/tutorial_cascade_classifier.html) likewise use trained parameters. “Local CPU” is accurate for this installation. An unconditional “no trained models” claim would be misleading.

## Alternatives to test only if the use case needs them

Source review only. No speed or accuracy ranking for these packages. Library metadata and release dates come from the linked projects and their PyPI files. Dependency examples are intentionally incomplete.

| Alternative | License, maintenance and footprint | Where it fits |
|---|---|---|
| [opencv-python-headless 4.14.0.94](https://pypi.org/project/opencv-python-headless/4.14.0.94/) | Same core licensing, 61.96 MB manylinux 2.28, July 2026. | CI already uses it. A service install could avoid GUI libraries and save ~15 MB download. The project currently requires the GUI distribution. Change packaging deliberately and test clean installs. Never co-install two cv2 providers. |
| [pyzbar](https://github.com/NaturalHistoryMuseum/pyzbar) [0.1.9](https://pypi.org/project/pyzbar/0.1.9/) | MIT binding, 0.033 MB universal wheel from March 2022. Needs ZBar (LGPL-2.1), bundled on Windows, separate on Linux/macOS. | Reasonable comparison where ZBar is already deployed. Additional system dependency and older wrapper favor ZXing for new installs. |
| [img2table](https://github.com/xavctn/img2table) [2.0.0](https://pypi.org/project/img2table/2.0.0/) | MIT, 3.27 MB Linux wheel, May 2026. Adds contrib OpenCV, pypdfium2 and export dependencies. Also offers macOS wheels. | Closest table competitor. Compare topology, merged cells, borderless false positives and cell text in a separate environment. Keep implicit rows and borderless recovery disabled by default here. |
| [pdfplumber](https://github.com/jsvine/pdfplumber) [0.11.11](https://pypi.org/project/pdfplumber/0.11.11/) | MIT, 0.060 MB universal wheel, Nov 2026. pdfminer.six, Pillow and native PDFium runtime. | Prefer original PDF characters and vector lines for machine-generated invoices. Rendering those pages to pixels discards evidence. Does not replace scan OCR. |
| [scikit-image 0.26.0](https://pypi.org/project/scikit-image/0.26.0/) and [region adjacency graphs](https://scikit-image.org/docs/stable/api/skimage.graph.html) | 13.56 MB, Dec 2025, [BSD family and bundled notices](https://scikit-image.org/docs/stable/license.html). Requires Python ≥3.11 plus SciPy, NetworkX and other packages. | Useful research reference for boundary-weighted merging, SLIC and segmentation metrics. Compare against existing small label maps first. Too much dependency cost for just adjacency. |
| [RapidOCR](https://github.com/RapidAI/RapidOCR) [3.10.1](https://pypi.org/project/rapidocr/3.10.1/) and [ONNX Runtime 1.32](https://pypi.org/project/onnxruntime/1.32.0/) | Apache-2.0 project, 27.29 MB wheel, Dec 2026. MIT runtime wheel 27.78 MB, Nov 2026, Python ≥3.11 for that release. Also expects headless OpenCV. | First isolated enhanced CPU comparator for rotated or multilingual text detection and recognition. Verify packaged weights, license and offline operation per language. Never auto-fetch models. |
| [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) [3.8.0](https://pypi.org/project/paddleocr/3.8.0/) and [EasyOCR](https://github.com/JaidedAI/EasyOCR) [1.7.2](https://pypi.org/project/easyocr/1.7.2/) | Apache-2.0 code. 0.15 MB and 2.87 MB wrappers, Dec 2026 and Oct 2024. PaddleX plus inference engine or Torch/torchvision plus other dependencies. | Alternatives for difficult scripts and scene text in an explicit learned track. Check CPU builds for each OS. Wrapper sizes conceal the engine and model cost. |
| [Docling](https://github.com/docling-project/docling) [2.159.2](https://pypi.org/project/docling/2.159.2/) | MIT code, separate model licenses. Dec 2026 metapackage delegates to docling-slim extras. Supports Linux, macOS and Windows. | Compare end-to-end document layout, tables and export when full document conversion is required. A broader task than low-cost factual image extraction. |

One lower-risk comparison uses no new package. [Tesseract's quality guide](https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html) covers adaptive Otsu, Sauvola, page segmentation and skew. On a fixed offline language pack, vary one factor at a time, measuring exact fields, false text, OCR calls and peak memory. Only then compare [fast](https://github.com/tesseract-ocr/tessdata_fast) and best packs under identical binaries. Treat both as learned OCR.

For reproducible package inspection, substitute each linked version and select the compatible file. The CV size comparison uses the same manylinux 2.28 target on both sides.

```bash
python - <<'PY'
import json, urllib.request
for name in ("opencv-python/4.14.0.94", "opencv-python-headless/4.14.0.94",
             "zxing-cpp/3.2.2", "tesserocr/2.13.0", "pytesseract/0.3.13",
             "pyzbar/0.1.9", "img2table/2.0.0", "pdfplumber/0.11.11",
             "scikit-image/0.26.0", "rapidocr/3.10.1", "onnxruntime/1.32.0",
             "paddleocr/3.8.0", "easyocr/1.7.2", "docling/2.159.2"):
    with urllib.request.urlopen(f"https://pypi.org/pypi/{name}/json", timeout=20) as f:
        release = json.load(f)
    print(name, release["info"]["requires_python"], release["info"]["requires_dist"])
    for item in release["urls"]:
        file = item["filename"]
        if "none-any.whl" in file or ("manylinux" in file and "x86_64" in file
                                      and ("cp312-" in file or "abi3" in file)):
            print(file, item["size"], item["upload_time"])
PY
```
