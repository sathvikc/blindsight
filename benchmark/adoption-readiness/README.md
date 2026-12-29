# Adoption check: three real workflows

Three public source families not previously used in the repository's benchmarks were selected for a normal developer workflow. The original 0.41.0 wheel was installed first, following the documented entry points. The code compared actual results with a separate raw-pixel or PDF-author oracle, not a model's interpretation.

![Annotated chart runs, OCR title box and exact screenshot edit](workflow-proof.png)

## Before the change

| Task | Actual result | Other available approach |
|---|---|---|
| Identify exact color from chart crop, then scan 8 rows and check 4 seeds | Leading #9999ff, 1,749 pixels in crop. Counts 172, 34, 310, 137, 275, 103, 68, 172. Groups 1, 1, 2, null. | Eight one-row native color queries gave the same counts: 4,406 compact JSON bytes vs one run result 992. On this simple chart the complete region boxes also suffice. Direct raw mask and connected-component script are comparable. |
| Locate known title in a PDF-rendered raster | 1 observed OCR candidate, 5 located words. Measured native ink envelope [101,59,1166,109). The PDF author text-layer envelope [98.37,37.73,1169.30,126.94] contains it. | The previous full OCR descriptor exposes exactly the same five word extents, but 60 recognized words and additional data. Here its compact JSON was 24,312 bytes vs the 2,081-byte targeted result (absolute source label included in both before sanitizing receipts). |
| Compare a dialog screenshot with a known 8 × 8 edit | Original contains 140,208 nonopaque pixels; direct exact comparison abstains. Caller explicitly renders both on white; exact comparison captures 64 changed pixels in [650,72,658,80). | Aligned salient comparison returned no residual regions, minimum region 576 pixels; zero regions is not equality. Direct raw array difference agrees with the exact result. |

The user-facing mismatch was not a wrong color, OCR box, or pixel count. The MCP server instructed the client to call the overview tool first for any image, even when a narrow tool directly answers the question. Also, the MCP guide's pairwise summary omitted the supported opt-in gray16 argument. Keep the existing measurements; guide a caller to the right one.

The base installation has no OCR wrapper. The documented known-text call correctly reports `ocr_unavailable`, while capabilities identifies the missing Python extra. After installing the exact wheel with `[ocr]` in an isolated environment, the title was located. Running that same environment with a PATH that omits Tesseract correctly reports that the executable must be checked. A missing OCR language pack has not been tested. Normal OCR requires a writable temporary directory; this audit supplied a dedicated local one.

Invalid limit and axis fail before accessing a missing file. A selected out-of-bounds seed on an admitted image and blank text query fail; the same controls report actual CLI/MCP errors, not an empty measured result. The explicit gray16 mode on an ordinary palette PNG returns a supported-operation abstention (`unsupported_sample_depth`), not a default RGB8 fallback. The positive gray16 behavior remains covered by the earlier [native gray16 benchmark](../native-gray16-diff/README.md).

## Replay

[Source manifest](sources.json), [prepare.py](prepare.py), [audit.py](audit.py), [failures.py](failures.py) and [make_proof.py](make_proof.py) reproduce this check. Inputs: Webaware's 2007 [chart](https://commons.wikimedia.org/wiki/File:BarChartExampleHorizontal.PNG), original upload log states self-made/public domain (previous chart Urzumph); CDC [poster](https://commons.wikimedia.org/wiki/File:Stop-the-spread-of-germs.pdf) public-domain U.S. federal work; Frap's [GNOME dialog](https://commons.wikimedia.org/wiki/File:GNOME_open_file_dialog.png) CC0-1.0. The image proof overlays measured coordinates, then zooms in on the modified source; the PDF content is used solely as an OCR fixture. Original chart PNG is also the runnable example; no external image source is bundled inside the wheel.

- On the same Linux host, Python 3.12.16, Pillow 13.0.0, OpenCV 4.14.0.94; base NumPy 2.5.5, clean optional OCR install resolved NumPy 2.6.0 and pytesseract 0.3.13, Tesseract 5.5.0. ImageMagick 7.1.1-43 Q16 and Poppler versions pinned in the manifest. Rendering or OCR variation is possible on other environments.
- From a writable copy of this folder, use `python prepare.py`. It verifies the public source SHA-256 and prepared raster hashes; a changed renderer/source is not silently accepted.
- Install a specific reviewed wheel into a base venv, and the same wheel with OCR extra into a separate venv. With each installed interpreter, run `python -I audit.py`; with the base one, run `python -I failures.py`. The code uses absolute local input paths for actual calls. Checked-in receipts replace the generated work path with fixture-relative labels; measurement geometry, counts and decisions are unchanged.
- The baseline [base receipt](audit-0.41.0-base.json.gz), [OCR receipt](audit-0.41.0-ocr.json.gz) and [failure controls](failures-0.41.0.json.gz) contain all eight positive/negative query outputs and three MCP protocol modes as well as CLI and Python parity.
- The image proof is regenerated with `python make_proof.py`, which reads the baseline OCR receipt and actual fixture rasters.

These are concrete example checks, not evidence of broader recognition accuracy, general speed advantage or proof of release quality. The recipe uses exact declared coordinates and explicit image scope; normal screenshots can differ in rendering, and OCR is fallible.

## After the change

The reviewed 0.41.1 source changes only the MCP guidance and version at runtime. Fresh installed base and extra-OCR environments used matching dependencies to their 0.41.0 baselines. All eight numerical/geometry/absence query outputs remain identical in each environment; Python, CLI, modern MCP, strict modern MCP and legacy MCP match. Prior crop/full OCR/salient recipes remain equal. Invalid options and wrong-depth abstention remain equal. Complete normal/strict modern MCP tool schemas and metadata are unchanged other than the intended overview description, and initialize/capabilities advertise the existing exact routes.

[Candidate base receipt](audit-0.41.1-base.json.gz), [OCR receipt](audit-0.41.1-ocr.json.gz), [failure controls](failures-0.41.1.json.gz), [exact parity script](parity.py), [parity result](parity-checks.json), [release and artifact checks](release-checks.json). Use the parity script with the two installed MCP executable paths to additionally compare all advertised tool schemas.

The 0.41.1 version is a guidance and documentation patch, not a new recognition feature.
