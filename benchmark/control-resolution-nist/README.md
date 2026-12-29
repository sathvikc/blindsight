# Small controls: render resolution matters

**Decision:** no detector change. A real published screenshot exposes both incorrect outline kinds and false interior-ink observations at low resolution. The stronger issue is reporting "marked" for a visibly empty control. A shape-only correction cannot establish reliable ink evidence.

## Actual installed 0.32.13 results

The input is the four unselected, blue radio outlines in Figure 5A-2, page A-32 (PDF page 126) of [NIST SP 1230-2](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.1230-2.pdf), a published Qualtrics screenshot with blank fields. The four empty circles were visually identified on the published figure before extraction; their exact bounding rectangles were later transcribed from the native raster to check correspondence. The native raster makes the empty interiors clear. This source is independent of the previous NPS/NIH and browser controls. No submitted personal data is used.

| Input | Circle | Square (wrong) | Missing | Empty (correct) | Ambiguous | Marked (wrong) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PDF render 1× | 0 | 4 | 0 | 0 | 1 | 3 |
| PDF render 1.25× | 3 | 0 | 1 | 0 | 1 | 2 |
| PDF render 1.5× | 4 | 0 | 0 | 0 | 4 | 0 |
| PDF render 2× | 4 | 0 | 0 | 4 | 0 | 0 |
| PDF render 3× | 4 | 0 | 0 | 4 | 0 | 0 |
| Embedded screenshot (native crop) | 4 | 0 | 0 | 4 | 0 | 0 |

These are six correlated views of **one** screenshot, not six independent sources. All emitted boxes match distinct visible mark locations (minimum IoU against the manually transcribed native outline boxes, projected into each render, is 0.69); no extra boxes were observed. The 1× marks are about 8 px wide, and the 2× marks about 14 px. At 1.25× two empty circles report 4 ink pixels out of 24; at 1.5× all circles report 2 or 3 out of 34. At 2× the four circles have zero measured interior ink. This is a loss of evidence in rendered pixels, not evidence of form selection.

When the original PDF or higher-resolution capture exists, render it at a higher resolution or use the native embedded raster before asking for control-like marks. Do not treat a low-resolution mark result as an answer. Merely upscaling existing low-resolution pixels has not been tested and is not recommended as a proven remedy.

Previous controlled shape experiments were not carried into this study because the temporary candidate and exact frozen receipts were lost. Do not count those earlier aggregates as independently reproducible proof. A separate future candidate must freeze additional real sources, compare wrong kinds, false confident ink, misses and extra geometry, and preserve historical antialiased square results. No candidate was tuned on this NIST result.

## Reproduce

Use the installed package from commit [4b6d0ac3](https://github.com/sathvikc/blindsight/tree/4b6d0ac3338f01598b38f6d3f0631cbcc5b3417d), Python 3.12.16, Pillow 13.0.0, NumPy 2.3.5, OpenCV 4.14.0.94 and PyMuPDF 1.26.6 (evaluation only). Download the NIST PDF from the link above; the exact SHA-256 is in [receipt.json](receipt.json). The [replay script](replay.py) renders the same page and extracts the original embedded PNG, crops the same visible question, checks the raster hashes and compares actual CLI JSON. Source raster images are not redistributed.

```sh
python replay.py /path/to/NIST.SP.1230-2.pdf /tmp/nist-mark-replay --cli /path/to/venv/bin/blindsight
```

The receipt includes full returned JSON, including normalized boxes and interior pixel counts. The unchanged checkout's complete existing suite passed: 1,962 tests, zero skips, 18 warnings (one additional local pytest/AnyIO deprecation). All six replay raster hashes and installed CLI payloads matched exactly. No product files, dependencies, default output, package version or published release changed.
