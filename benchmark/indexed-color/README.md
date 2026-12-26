# Indexed color integration

**Decision:** expose the original indexed palette as an explicit experimental module, not a default or an image interpreter. The user chose to keep it optional. [Usage and limits](../../docs/reference/indexed-color.md).

The fixed algorithm is the one studied in the [third real-image holdout](https://github.com/sathvikc/blindsight/blob/78f4f528b14dd7c5b9ac35775140fac7249eeebf/benchmark/visual-to-text-representations/holdout-next/results/README.md). On 24 harder real cases with voluntary abstention, Luna/Terra indexed palette scored 8/24 and 12/24 vs compact JSON 4/24 and 2/24; all question-only items abstained. Earlier 20-case forced-choice results were mixed (palette 11/20 and 17/20 vs JSON 13/20 and 13/20). The experiments did not establish general recognition, actual token cost or calibrated confidence. No new model calls were made for this integration.

## Exact payload parity

Twelve licensed real sources, two per each of the six preexisting holdout categories. Source URLs, rights, exact originals, canonical raster hashes, original implementation hashes and actual judged palette-body hashes are [pinned here](manifest.json). No third-party image is redistributed. One originally published SVG diagram is rendered to a 960px PNG using the same MuPDF preprocessing as the research; the runtime does not add SVG decoding.

All 12 canonical RGB rasters reproduced byte-identically. The independent original encoder's body matched the actual earlier judged packet hashes; the new module renders the **same 12/12 exact text bodies** (697–769 ASCII bytes, before descriptor indentation). The current exposed module is deterministic and retains the same ASCII legend and grid body. The structured JSON wraps the palette/grid with size and experimental fields.

The original full source files (one rasterized SVG) processed in explicit display mode differ in 9/12 cases. All 12 grid dimensions match the prior canonical grids; three bodies match exactly. For the nine different bodies, mean absolute difference over reconstructed common grid RGB samples ranges 0.26–7.82 channel codes, including changed quantized palette entries. The existing working raster (up to 1600px) is reduced to 320px before quantization instead of direct full-source reduction. This avoids another full-resolution raster allocation or decode. Color contents and model results must not be extrapolated from the earlier canonical study to arbitrary original files.

The raw body limit is 1,650 ASCII bytes and compact module data JSON limit 4,096 bytes; complete-section formatter budget still applies. Grid has at most 475 cells and 12 used palette entries. A large original still incurs the existing image decode limits and memory. On these 12 sources, the ten-repeat median **module-only** time per source ranges 5.66–23.93ms (median 12.67ms); full original extraction median 279ms, max 997ms. Peak RSS of the entire sequential comparison process was 737,460 KiB, including source decoding, canonicalization and both implementations, not the isolated module. No speed ranking, memory guarantee or model-token estimate.

## Reproduce

Use existing Pillow 13.0.0/NumPy 2.3.5 and optional benchmark-only PyMuPDF 1.26.6 for SVG rendering. The [download script](download.py) retrieves exact public source bytes and the independent original encoder/normalizer from the pinned research commit. Stop if access or hashes change. No runtime network calls.

```sh
p=benchmark/indexed-color
python "$p/download.py" /tmp/indexed-raw /tmp/indexed-research
python "$p/measure.py" /tmp/indexed-raw /tmp/indexed-research /tmp/indexed-fixtures /tmp/indexed-results.json
```

[Raw measured records](results.json); elapsed times and process memory are machine-specific. [Protocol](PROTOCOL.md). New module is the only representation added; default, grayscale ASCII research and earlier holdout records are unchanged.

## Installed package checks

[Verification](verification.json): all 1,503 tests passed; all 24 new tests also passed on Pillow 10.4. Installed Python/CLI/MCP comparisons include 12 exact prior judged bodies, 12 exact crop representations, 64 normal/strict JSON replies, 32 schema validations, 33 text replies and ten unchanged default image results. Historical geometry and descriptor fixtures (236 and eight) remain exact. The wheel adds one module; required dependencies and 40 preexisting entry contents are unchanged before updating the packaged README links.
