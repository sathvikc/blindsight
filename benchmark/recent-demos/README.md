# Internal evidence: two real before/after demos

This removable folder is not part of the user-facing documentation or package.

## 16-bit TIFF grayscale

<img src="tiff-before-after.png" width="720" alt="The same NASA TIFF decoded by Blindsight 0.32.1 and 0.32.4; before is solid white with one gray level, after shows the lunar displacement map's numeric proxy with 150 gray levels.">

The fix in 0.32.2 preserves 150 measured gray levels instead of clipping this TIFF to white.

Source: NASA Scientific Visualization Studio, [CGI Moon Kit](https://science.nasa.gov/svs/cgi-moon-kit/), Ernie Wright, Lunar Orbiter Laser Altimeter (LRO/LOLA), public domain under the [SVS reuse policy](https://science.nasa.gov/svs/svs-faq/); no endorsement implied. The small previews show the actual working RGB8 arrays, sampled to 316×158 by nearest-neighbor without a contrast change. The terminal card contains actual command stdout; gray-level and white-pixel counts are calculated from that array, while Brightness is an actual Stats descriptor field. This is not calibrated elevation, physical brightness or ICC display rendering. [Exact source and pixel benchmark](../gray16-tiff/README.md).

## Python path objects

<img src="path-before-after.png" width="720" alt="Actual Python output: 0.32.2 rejects JSON serialization of a PosixPath and uses two path lookups for page one; 0.32.4 serializes the source as sample.png and uses one path lookup.">

The fix in 0.32.3 makes a string-backed Python path serialize as its lexical string and evaluates its path protocol once for an explicitly selected TIFF page.

The demo calls the actual `extract` API with the Stats module. It serializes the complete descriptor, then prints the source field; the tiny TIFF has two authored pages and a counted path object. Byte paths and file-like objects remain outside this filesystem API. [Exact regression and transport tests](../path-label-serialization/README.md).

## Reproduce the screenshots

The PNGs are rendered from real captured stdout and measured arrays, not screenshots of a simulated app. [Captured output and hashes](capture.json), [TIFF command](tiff_demo.py), [Python command](path_demo.py), [capture/render script](capture.py). The only visual line wrap is the long TypeError; the raw stdout is preserved. No runtime dependency was added.

Use three separate installed environments built from the pinned repository commits:

| Version | Commit |
| --- | --- |
| 0.32.1 (TIFF before) | [3ad67d3](https://github.com/sathvikc/blindsight/tree/3ad67d3af58c81788e914fa71b4edd1503d53651) |
| 0.32.2 (Path before) | [e4f13d9](https://github.com/sathvikc/blindsight/tree/e4f13d9e8f6b3d1ba9bb2561a68e04b8658b3748) |
| 0.32.4 (both after) | [081b1fa](https://github.com/sathvikc/blindsight/tree/081b1fa369e1e5c114d439908f9035fb4f6f5cb3) |

The capture uses Python 3.12.16, Pillow 13.0.0, NumPy 2.5.5, OpenCV 4.14.0.94 and the local DejaVu Sans/Mono fonts (Linux path in the script). Download the exact [ldem_4_uint.tif](https://assets.science.nasa.gov/content/dam/science/cds/svs/a000000/a004700/a004720/ldem_4_uint.tif) from NASA and verify SHA-256 `e6668bec27fc9b8fbb02d198c7ddfb08eedeeb790167b494f95e6b34201da05e`. The repository's tiny authored `examples/indexed-color/simple.png` is used for the Path example. The capture uses disposable local folders; nothing is downloaded or sent by the script.

```sh
python benchmark/recent-demos/capture.py \
  --old-tiff /path/to/0.32.1/bin/python \
  --old-path /path/to/0.32.2/bin/python \
  --current /path/to/0.32.4/bin/python \
  --tiff /path/to/ldem_4_uint.tif \
  --out /tmp/blindsight-demo
```

Both PNGs and the receipt were reproduced byte-for-byte in a second capture on this setup. The old and new full working TIFF RGB hashes also match the previously frozen benchmark.
