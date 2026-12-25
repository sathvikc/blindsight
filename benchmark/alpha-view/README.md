# Transparent pixels: one visible view

See the [0.19.1 precision follow-up](PRECISION.md) for independently discovered keyed-PNG limitations and the exact regression replay.

BlindSight 0.18.0 sometimes measured RGB values that were invisible under alpha. 0.19.0 uses a white canvas consistently for built-in extraction and says so in the descriptor. A different canvas can look different.

| Input group | Cases | Old output differed from white reference | New output differed |
|---|---:|---:|---:|
| Native nonopaque public images | 12 | 11 | 0 |
| Authored PDF rendered with transparency | 1 | 1 | 0 |
| Controlled nonopaque images | 7 | 7 | 0 |
| Opaque controls | 7 | 0 | 0 |

All 20 randomized hidden-RGB substitutes also exactly match their white references in all selected built-in visual module data. Every source's raw EXIF result and all seven opaque original JSON/text outputs match 0.18.0. The optional five visual modules were included on the six frozen inputs selected in the protocol. These are rendering-parity checks, **not** evidence of correct OCR, labels, object recognition or security.

The native inputs include an actual NASA/Hubble Mars photograph with a transparent edit, a NASA Fermi sky map, a blank negative, two Leaflet UI assets, an OpenMoji chart icon (not a quantitative chart), and six published GNOME screenshots. GNOME and Leaflet pairs are correlated. GNOME supplies six of eleven old failures; remove all six and the remaining five failures still disappear. The Fermi original already matched white visually; changing only its zero-alpha RGB caused old output to differ. The authored CDC PDF was rendered on a transparent canvas; the Census PDF render was opaque. Coffee and text are previous benchmark categories (text is the exact prior hash; coffee is the same scikit-image photograph), used only as opaque regression controls. Fifteen Wikimedia downloads were rate-limited; this is a convenience sample, not a general distribution.

## A concrete invisible-code error

The controlled input contains visible `VISIBLE 2468` above fully transparent pixels storing a second string and QR code. Both old code backends decoded `HIDDEN-ALPHA-13579`, invisible on white. Both now return zero codes; moving the same code into opaque pixels still produces that exact payload. OCR returned the visible line before and after; the opaque QR control was also misread as extra text (`Le`), unchanged. This is not a promise against hidden data or a general recognition improvement.

## Reproduce

Sources and licenses are in the four source receipt JSON files; SHA-256 and derived-reference hashes are in `manifest.json`. Each accepted public asset can be retrieved with `acquire.py`, which checks exact bytes, or supplied locally. No third-party image binaries are redistributed. PDF rendering and the synthetic font require the versions in the environment note. Use `prepare.py /path/to/fixtures` to regenerate controls/reference files and compare the manifest.

The frozen [protocol](PROTOCOL.md) predates the candidate. Run `measure.py /path/to/fixtures baseline.jsonl baseline` with 0.18.0 and the same command with `candidate.jsonl candidate` using 0.19.0; run `verify.py` in a directory containing those receipts and manifest. The compressed checked-in JSONL contains each output's module hashes, OCR and code results, timings and canonical RGB hashes. `results.json` lists differences per source; the original protocol uses exact equality, not a normalized similarity score.

## Installed checks and resource cost

Python 3.12.16, Pillow 13.0.0, NumPy 2.5.5, OpenCV 4.14.0.94, pytesseract 0.3.13/Tesseract 5.5.0, ZXing 3.2.2; Poppler pdftocairo 25.03.0. Synthetic font DejaVuSans.ttf SHA-256 `57f73e11f51999432bf7ab22ce55b6f945d5eca1bf824404cfa9ec2e3718c84e`. OpenCV and BLAS threads restricted during the evaluator.

Installed 0.18.0 and 0.19.0 default extraction on all 27 originals, serially in separate processes: median 0.645 s vs 0.676 s (+4.8%, passes the 2x budget), worst 4.036 s vs 6.293 s (Fermi map). One run only; this is not a performance guarantee. Nine original API/CLI/MCP JSON checks per wheel passed, plus three new full-region crops. 497 tests passed. Wheel members remained 40 with exactly twelve expected changed code/metadata files; no dependency or image input-cap change.

Decode/composite-only Fermi (6.48M source pixels): separate installed processes, Linux peak RSS includes imports. Actual receipts: 

```text
{'version': '0.18.0', 'working_shape': (800, 1600, 3), 'seconds': 0.3414260330000616, 'max_rss_kib': 167332}
{'version': '0.19.0', 'working_shape': (800, 1600, 3), 'seconds': 0.392019203000018, 'max_rss_kib': 196592}
```
The new view can retain a full-resolution RGB composite as well as the original; palette/other alpha modes may also require temporary RGBA and alpha planes. The working 1600-pixel side and Pillow input cap are unchanged, but peak memory can increase.
