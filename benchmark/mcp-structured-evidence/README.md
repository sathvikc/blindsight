# Native structured MCP evidence

The transport change at 0.25.0 exposes the already measured JSON object; no detector, threshold, coordinate calculation or OCR pass is changed. See the [frozen acceptance protocol](PROTOCOL.md), [installed result summary](verification.json), [frozen results](frozen-results.json.gz) and [reproduction script](verify.py).

## What was verified

Two fresh wheels, baseline 0.24.1 at `a0628c933371cbef92445dee26e73398a57962e8` and 0.25.0, were installed independently. Both ran outside the repository. The 26-case installed test used MCP stdio, the Python API, and actual CLI entry points. The 25 non-crop cases had exactly equal JSON across all three transports; region inspection is an MCP-only operation. All 26 retained exact old default text and pretty-printed JSON text hashes. The two older negotiated versions had identical result bytes, and modern explicit JSON and modern opt-in JSON-only results had objects exactly equal to the old decoded JSON. The pre-existing 1,347-test suite passed. After tightening the malformed-plugin check, all 53 legacy and new MCP tests passed (45 existing, eight new), covering schema conformance, session isolation, errors, unavailable modules, truncation and malformed native plugin output.

The official MCP Python SDK 1.29.0 negotiated 2025-06-18 with the newly installed stdio entry point, discovered all nine tools and seven opt-in output schemas, and automatically validated all 26 successful JSON-only calls. It also successfully called the two unchanged text-only tools; an invalid color/path call was reported as a tool error without structured content. Independent JSON Schema 4.26.0 validation also checked the seven published shapes. Neither validator verifies the underlying visual measurements. Other MCP hosts were not tested directly.

The four original public image files were hash-checked against previously frozen sources: [CDC Data Brief 562 Figure 2 and Data Brief 556 Figure 1](../color-region-query/manifest.json) and [USGS Yellowstone and Appalachian waterfalls](../exact-placement-ambiguity/manifest.json). The CDC sources are government-authored published charts; the USGS photos are public domain. The real [USWDS viewport screenshots](../../examples/viewport-overlap/README.md) are from the project's prior sandboxed Chrome capture of the CC0 project. Other inputs are repository examples or locally generated derivatives. No external raster was added to this repository. A second Census image candidate was excluded because its downloaded hash no longer matched the prior manifest.

| Actual case | Preserved measurement |
|---|---|
| Published CDC chart and generated dense text | 180 and 192 OCR words, respectively; only 80 word positions and extents retained, truncation explicit |
| USGS waterfall local crop | supported mapping; blank and duplicate-control location calls abstained |
| Controlled opaque red edit to the waterfall crop | comparison reported one salient region; unrelated crop abstained |
| Oversized photo patch searches | explicit input-cap abstentions retained, no invented counts |
| Actual USWDS screenshots | signed +240 pixel displacement; identical raster and different-size cases remain distinct |
| White pixels in CDC chart | 436,325 matching pixels; component cap withheld the entire region list |
| Orientation, crop, alpha and animation examples | original source frame, analyzed coordinates, exact crop mapping and alpha assumptions retained |

Three [supplemental installed controls](supplemental/verification.json) intentionally brought the patch within its 256-pixel query cap. The 180×180 waterfall patch produced two measured matches in the composed reference; the other USGS patch returned no match. The actual CDC navy query returned exactly 37,620 pixels across four components, including the legend swatch. All three matched Python/CLI/MCP JSON, legacy text and the official SDK, bringing totals to 29 installed cases, 28 Python/CLI equivalents and 29 validated SDK calls. [Frozen supplemental payloads](supplemental/frozen-results.json.gz). The original cap cases remain in the main archive.

The transport test measures payload preservation, not new recognition accuracy. Positive, negative and capped measurements are all legitimate JSON outcomes. Transport errors are not measurements. Source filenames in the compressed archive are shortened for portability; the hashes refer to the exact original text in the paired run. The comparator uses the same absolute fixture paths on both sides so its byte parity is independent of the archive's portable labels.

## Cost

One sequential, controlled run; actual MCP frame sizes include the JSON-RPC wrapper and newline. Tool discovery bytes are the serialized tool-list object array (not the whole JSON-RPC frame).

| Output | Baseline bytes | Candidate bytes |
|---|---:|---:|
| 26 compact text replies | 31,816 | 31,816 |
| 26 JSON replies on either legacy revision | 264,031 | 264,031 |
| 26 JSON replies on 2025-06-18 | 264,031 | 381,373 |
| Largest chart JSON reply | 92,524 | 134,015 |
| Standard tool list | 11,546 | 11,546 |
| JSON-only tool list with schemas | n/a | 34,936 |

The duplicate native/serialized representation increased JSON wire bytes by 44.4% on this set. It did not add the JSON to default compact text calls. The largest chart's serialization-only benchmark (seven batches of 50 calls) took 4.02 ms median per legacy serialization versus 5.31 ms per native-plus-text serialization, with the same 388,415-byte traced Python allocation peak in that microbenchmark. The one-run whole-process child RSS maxima (413,116 and 409,100 KiB) include image processing and cannot isolate transport memory or demonstrate a memory saving. The full-session timings vary, and there is no extraction speed claim.

Python 3.12.16, OpenCV headless 4.14.0.94, Pillow 13.0.0, NumPy 2.3.5, pytesseract 0.3.13, Tesseract 5.5.0. Initial concurrent checks produced an existing Tesseract per-pass timeout on dense OCR in both versions; final comparisons reran sequentially with `OMP_THREAD_LIMIT=1` on both. The library's OCR timeout remains unchanged. JSON Schema and the official MCP SDK are verification dependencies only; no new runtime dependency.

## Reproduce

Download the four explicitly listed source files using the URLs in their existing manifests; name them `cdc-562-2.png`, `cdc-556-1.png`, `yellowstone.jpg` and `appalachian.jpg`. The runner refuses hash mismatches. It generates local derivatives and never downloads sources. Use separate installed baseline and candidate environments with the listed dependency versions (MCP SDK and jsonschema needed for client validation). Run these commands from outside the checkout, using the respective environment's Python:

```sh
python /absolute/path/to/checkout/benchmark/mcp-structured-evidence/verify.py --assets /absolute/path/to/inputs --out /path/to/baseline.json
python /absolute/path/to/checkout/benchmark/mcp-structured-evidence/verify.py --assets /absolute/path/to/inputs --out /path/to/candidate.json --candidate
python /absolute/path/to/checkout/benchmark/mcp-structured-evidence/compare.py /path/to/baseline.json /path/to/candidate.json /path/to/report
```

For separate `pip --target` installations, set `PYTHONPATH` to the installed package directory and pass `--bin` pointing to its generated console scripts. Add `--supplemental` on both runs to replay the within-cap controls. The comparer saves exact JSON payload parity, input hashes, wire sizes, and measured serialization cost. This is not a reason to send both copies of the payload to a model.
