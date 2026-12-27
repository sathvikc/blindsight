# Internal evidence: unsupported pairwise frame/page requests

The four MCP pairwise tools have no frame or page selector. In 0.32.5, they could silently accept these unadvertised arguments and measure a default raster instead. Version 0.32.6 rejects any nonzero or invalid frame index and any explicit page index (including zero and null) before file access. An explicit integer frame zero still means the existing default. No geometry, decoder, output schema or new method is added.

<img src="pairwise-selector-before-after.png" width="720" alt="Actual MCP locate_image reply: requesting frame one formerly succeeded on decoder frame zero; the corrected version returns a clear unsupported later frame error.">

This is a real terminal readback from two isolated installed wheels, not a simulated result. The evidence folder can be removed before publication; public docs do not link to this image.

## Actual cases

The [source screenshots](../../examples/viewport-overlap/README.md) are the unchanged CC0 USWDS table page browser captures at distinct scroll positions. We authored a local GIF and TIFF from those two files, plus a smaller exact crop. The existing authored status GIF also has distinct selected code evidence. All source and generated file SHA-256 values, independent decoded RGB hashes and exact result counts are in [verification.json](verification.json).

On the actual two-frame GIF, legacy `locate_image(frame_index=1)` returned mapped evidence with `decoder_frame_index=0`; the independent decoded frame-zero and frame-one SHA-256 values differ. On the distinct two-page TIFF, compare_images with page_index=1 returned the same result as the unselected first-page comparison. On still examples, find_occurrences and viewport overlap also silently accepted these selectors. Their separate still-only behavior on actual animation inputs remains an intentional abstention. The real describe_image later GIF frame, TIFF page and status-GIF request remain successful and unchanged. This is a request-meaning correction, not an alignment accuracy improvement.

| Actual stdio cases | Corrected tool errors | Exact unchanged |
| --- | ---: | ---: |
| 2024-11-05 normal text/JSON | 20 | 16 |
| 2025-03-26 normal text/JSON | 20 | 16 |
| 2025-06-18 normal text/JSON | 20 | 16 |
| 2025-06-18 strict JSON | 12 | 24 |
| Invalid selector types/values and six controls | 32 | 6 |
| Total | 104 | 78 |

Each corrected request previously returned the identical unselected response; now it is a tool error with no structured evidence. This includes null, string, float and boolean frame values. Strict mode's pre-existing explicit text refusal and every advertised tool schema are unchanged. Missing-path probes and the focused tests establish selector refusal before attempting a file check. The validation remains deliberately limited to these unsupported selector arguments and existing checks, not arbitrary unknown arguments.

## Reproduce

[Predeclared protocol](PROTOCOL.md), [runner](exercise.py), [comparer](compare.py), [original baseline raw replies](base.json.gz), [candidate raw replies](candidate.json.gz). The baseline raw SHA256 `0c48c851de999c40d12eac0a0b0d88f07e64e02363b0d1591d392d8f396f81e2` was obtained before implementation.

Build 0.32.5 at `7d6293d32dc7e76139e79f80d4a36a66b4e9d0e8` and the candidate in two isolated environments with Python 3.12, Pillow 13.0, NumPy 2.5.5, OpenCV 4.14.0.94 and the existing OCR test environment. Run outside the checkout; the runner uses only local repository fixtures and generated derivatives.

```sh
p=/path/to/blindsight/benchmark/pairwise-selectors
/base/bin/python "$p/exercise.py" >/tmp/base.json
/candidate/bin/python "$p/exercise.py" >/tmp/candidate.json
python "$p/compare.py" /tmp/base.json /tmp/candidate.json /tmp/verification.json
OMP_THREAD_LIMIT=1 /candidate/bin/python "$p/verify_installed.py" /base /candidate /tmp/installed.json
```

[Installed parity](installed.json): eight default pairwise CLI JSON/text results, eight explicit frame-zero CLI results, 24 CLI refusals, four Python pairwise results, four strict output schemas, 12 existing coordinate/OCR/color refusals, eight ordinary descriptor CLI outputs, 236 historical geometry replies and eight archived descriptors remain exact. Four missing-path selector cases now explicitly fail before the path check. The 52 new tests and the 105-test focused MCP suite pass; full suite 1,731 passed (13 warnings). No new dependency. Package 49 members on both builds; 45 byte-identical, changed MCP server, version, METADATA and RECORD. Pre-guide-pin compressed size 159,803 → 159,910 bytes.

The [demo command](selector_demo.py), [actual capture](demo-capture.json) and [render script](render_demo.py) reproduce the thumbnail. Its PNG and capture JSON replayed byte-identically using the two installed environments and local Linux DejaVu fonts. The image is an excerpt of measured fields and error text, not the complete JSON-RPC response.
