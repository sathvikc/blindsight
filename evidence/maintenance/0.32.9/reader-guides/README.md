# Can a new reader get a real result?

**Decision:** Put one runnable QR example first. Keep decoder limits and MCP wire details linked as references rather than asking every beginner to read them first. The older headings in both guides still work.

| Entry guide | Before | After | What moved |
| --- | ---: | ---: | --- |
| Reading images | 3,407 words | 1,488 words | Exact rules for transparency, bit depth, color profiles, orientation, animation and TIFF pages |
| MCP | 1,359 words | 767 words | Protocol negotiation, per-tool schemas, partial results and response costs |

These counts measure the entry guides, not all documentation. The guides plus the two references grew from 4,766 to 5,150 words. The change is **which details a reader has to see first**, not a claim of faster reading from a user study.

**Checked locally:** The QR image already in the repository returned one QR result and the literal URL printed in the guide. An installed wheel’s Python and CLI agreed. The eleven-tool MCP server, started outside the checkout, returned the same code result on all three negotiated protocol versions. Only 2025-06-18 supplied the native structured result; the older sessions supplied JSON in text. No code was opened as a URL. The checker also followed the 52 local reference links and anchors.

With Tesseract 5.5.0 and the optional OCR wrapper, the two printed Python OCR examples ran against `examples/images/receipt.png`. On this host there were 45 recognized words, 45 returned word extents and 12 wholly inside the upper-left quarter. The engine-order flag correctly did **not** claim verified human order. These numbers are a receipt for this image and local reader, not an OCR accuracy benchmark.

To repeat the QR and protocol checks, install the wheel in a clean virtual environment and run its Python with `-I evidence/maintenance/0.32.9/reader-guides/check.py` from the checkout. For the optional OCR snippets, use the same receipt in place of `document.png` and `report.png`. The complete suite still requires the full source checkout. No package feature, runtime dependency or version changed.

**Packaged links:** The two guides were frozen first, then the three README links to those guides were pinned to that commit. All 27 repository file links in the packaged README resolve to the intended file contents. At the same build timestamp, the wheel changed from 156,735 to 156,771 bytes; only the long description in METADATA and its RECORD entry changed. The source archive changed from 250,567 to 250,536 bytes; only its README and two metadata copies changed. These are packaging differences, not runtime changes or performance measurements.
