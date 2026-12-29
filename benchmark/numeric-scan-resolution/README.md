# Reading printed numbers: native scan vs upsampled image

A dense table may have recognized words that are absent from the default location list. It may also have real recognition errors. This independent source tests those problems separately, with no new detector or changed OCR options.

## Actual material and frozen targets

The [U.S. Census Bureau's Residential Building Permits 1969 state annual scan](https://www2.census.gov/econ/bps/Customer%20Request/Scanned%20PDFs%20by%20State%20and%20MSA/State_Annual%201969.pdf) contains a printed housing table. Page 1 is a native 300-ppi, 1-bit CCITT scan. This is a different publication/era from the earlier 1910 agricultural tables, not another crop of those images.

Before measuring, visually selected six rows (United States, Maine, Ohio, Texas, California and Alaska) and four columns. All 24 source cell rectangles and literal printed values (23 numbers and a dash) and three blank margin boxes are frozen. Direct 300-dpi and 160-dpi renders and the bicubic RGB upscale of the same 160-dpi raster are hash-checked. Source and generated rasters are not redistributed.

The table prints thousands groups separated by spaces, so a correct group of digit-only OCR tokens inside the same annotated cell is exact numeric evidence; single-token and grouped successes are counted separately. No other punctuation is ignored, and the printed dash must be read literally. An extra bracket, missing digit, wrong digit, unread position or unexpected text is not silently corrected. The fixed windows are independent annotations, **not** automatic table detection or a table reconstruction API.

Frozen manifest SHA-256: `a6773cbe85520f1fcba792a52cdc5dfe42b21eebb6492dec27168546cbc4315b`. It was recorded before the OCR trial.

## Actual results

Each row below uses the same 24 cell targets and three blank controls. S/G/D: exact single numeric token / exact grouped numeric tokens / exact dash.

| Raster, method | Exact / 24 (S/G/D) | Wrong or fragmented | Missing | False text on blanks / 3 | Seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| Native 300, whole default 80 | 0 (0/0/0) | 0 | 24 | 0 | 14.76 |
| Native 300, whole expanded 2000 | **19 (5/13/1)** | 5 | 0 | 0 | 14.84 |
| Native 300, isolated current crop | 4 (0/4/0) | 3 | 17 | 0 | 9.20 |
| Native 300, isolated PSM7 | 11 (1/10/0) | 12 | 1 | 3 | 3.81 |
| Direct 160, whole default 80 | 1 (0/1/0) | 3 | 20 | 0 | 10.48 |
| Direct 160, whole expanded 2000 | 13 (4/9/0) | 11 | 0 | 0 | 11.48 |
| Direct 160, isolated current crop | 7 (1/6/0) | 6 | 11 | 0 | 6.50 |
| Direct 160, isolated PSM7 | 12 (1/11/0) | 11 | 1 | 3 | 3.18 |
| Bicubic 160→300, whole default 80 | 1 (0/1/0) | 3 | 20 | 0 | 15.34 |
| Bicubic 160→300, whole expanded 2000 | 9 (3/6/0) | 7 | 8 | 0 | 15.55 |
| Bicubic 160→300, isolated current crop | 3 (1/2/0) | 3 | 18 | 0 | 10.43 |
| Bicubic 160→300, isolated PSM7 | 11 (1/9/1) | 13 | 0 | 3 | 3.11 |

Time is one local sequential run; whole-image calls include loading and OCR, isolated cells include all 24 calls plus three negatives. No general speed claim. PSM7 is an external Tesseract single-line evaluation on known cell crops, not a BlindSight option or comparable whole-page parser.

Within each raster, the default and expanded whole-image runs recognize the exact same text (matching hashes), word count, confidence and chosen OCR pass. The native render recognizes 1,498 words; direct 160 recognizes 1,365; bicubic 1,448. Expanded locations return every recognized center; default limits them to 80. This is **location availability**, not recognition improvement from the higher limit.

The best measured workflow on this one source is the actual native source render with the existing higher word limit: 18/23 exact numbers and the dash. Five native errors remain, including extra brackets in the U.S. total (1 352 372]), Ohio 1 885 as 1.885}, and California public 421 as 42. Direct lower resolution misses more, and enlarging the same lower-quality pixels makes this result worse, not better. Do not claim a universal upside from resizing.

Manual isolated cell crops were not better here; the narrow cells lose context and some retain ruling traces. Explicit PSM7 also emits an underscore in **all nine blank crop evaluations**, whereas all current whole-image and current crop blank controls remain empty. No new segmentation option is justified.

The earlier [archival longitudinal replay](../real_documents/longitudinal/README.md) found only two exact numeric positions out of 24 with expanded locations. This one newer table's result does not overturn that limitation. Different scan quality, print, layout and OCR behavior affect the outcome.

## Reproduce

Use the reviewed installed 0.34.0 package, Python 3.12.16, Pillow 13.0.0, OpenCV 4.14.0.94, NumPy 2.5.5, Tesseract 5.5.0 and pytesseract 0.3.13. Poppler 26.05.0 is used to render the pinned PDF. The measurement fixed OpenCV and Tesseract thread counts to one. Source URL and hashes are in [freeze.json](freeze.json).

```sh
python benchmark/numeric-scan-resolution/prepare.py /tmp/state-annual-1969.pdf /tmp/numeric
cd /tmp/numeric
OMP_THREAD_LIMIT=1 python /path/to/blindsight/benchmark/numeric-scan-resolution/measure.py
OMP_THREAD_LIMIT=1 python /path/to/blindsight/benchmark/numeric-scan-resolution/transport.py
```

The native expanded full descriptor was also identical through actual installed Python, CLI and initialized MCP JSON, including all 1,498 word centers and text hash. [Transport receipt](transport.json).

[Complete results](results.json) preserve all literal target boxes, recognized tokens, classifications, blank controls, counts, text hashes and local timings. No product code, dependency, package version or scorecard changed.
