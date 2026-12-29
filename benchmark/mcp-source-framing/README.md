# URL and inline image ingress

An installed 0.41.1 MCP audit used a controlled loopback HTTP server serving the existing public-domain [chart fixture](../../examples/native-measurements/README.md), exact bytes SHA-256 c5f4902e9806f58f0064cbd8dd08276fb59c427da2cc864305d936ece28ae2c9. No external endpoints, credentials or private files were accessed.

Valid file, URL, redirect, lengthless HTTP response, chunked response, base64 URI and bare base64 all gave the same measured descriptor, as expected. But the decoder also received incomplete declared messages and inputs whose claimed encoding was not what the library decoded.

| Controlled request | 0.41.1 outcome |
|---|---|
| Valid HTTP response / relative HTTP redirect / no length / chunked transfer | Same correct measurement |
| Length one hundred bytes longer than the actual, closed response containing a complete PNG | Incorrectly measured |
| Negative or plus-signed Content-Length; inconsistent repeated lengths | Incorrectly measured |
| Both Transfer-Encoding and Content-Length | Incorrectly measured |
| Identical duplicate Content-Length fields | Measured |
| Same two decimal lengths combined into one comma-separated field, connection kept open | Generic numeric conversion error |
| Markerless data URI with base64-encoded PNG string, duplicate bare marker, or parameter base64=1 with no real marker | Incorrectly measured |
| URI with an explicit final base64 marker (case-insensitive), valid parameters or omitted media type | Correct measurement |
| Header declaring more than 30 MiB, actual streamed or chunked body of 30 MiB + 1 byte | Rejected |
| 404, redirect to controlled public local-file URL, absent final chunk, invalid base64 payload, markerless plain percent payload | Error |

A test-only shortened socket timeout of 0.25 seconds still allowed a drip-fed response (roughly 0.85 seconds total including process startup), while a stalled response exceeded the socket timeout and errored. The production socket timeout remains 30 seconds; there is no whole-transfer deadline claim. Every result was followed by a successful MCP ping on the same session. URL and inline crop/literal text results matched the local file across modern, strict modern and legacy protocol modes.

[First observed 0.41.1 receipt](probe-first-0.41.1.json.gz), [expanded baseline receipt](probe-expanded-0.41.1.json.gz). The expanded set has 40 outcomes (including six groups of crop/known-text parity checks) and 29 explicit loopback requests. These receipts sanitize the ephemeral port and authorized generated chart path, not the measurements or outcomes.

## Decision

- Normalize identical decimal Content-Length values only; refuse malformed, conflicting or ambiguous framing. Read an admitted declared length explicitly and check that it was fully received. Reject truncation before decoding, even when the prefix happens to be a complete image. Unknown-length reads remain capped; no change to implicit external authority or redirects.
- Chunked framing recognized by the underlying HTTP decoder is accepted when there is no conflicting length. Unsupported transfer codings are refused. The cap and existing socket timeout remain; no new HTTP stack or total deadline guarantee. Independent review found that the header parser can omit malformed framing fields (e.g. a space before the colon or a broken line hiding a later Content-Length). Reject structural header parser defects; a MIME body-related defect on otherwise well-formed HTTP headers is not a framing error. Python accepts some malformed chunk delimiters, signed chunk sizes and missing trailer blank lines; tests record this boundary rather than promise wire-level validation.
- A supported data URI explicitly ends its metadata with the base64 marker. Validate URL-safe MIME tokens and percent escapes in the media type and parameter structure, permit omitted media type and URL-escaped parameter values, and retain valid terminal-marker case and bare base64. The actual encoded image format is still determined by the decoder, not the MIME label. Do not add percent-decoded payloads or reinterpret plain data.

Relevant specifications are [RFC 9110 §8.6](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.6) (identical duplicate decimal lengths may be normalized or refused), [RFC 9112 §6.3](https://www.rfc-editor.org/rfc/rfc9112.html#section-6.3) (message framing), [RFC 9112 §8](https://www.rfc-editor.org/rfc/rfc9112.html#section-8) (declared incomplete body) and [RFC 2397 §2–3](https://www.rfc-editor.org/rfc/rfc2397#section-2) (base64 marker distinct from a plain URI payload). This is not a full HTTP validation, SSRF defense or RFC data-URI implementation; keep the library limited to its documented trusted-client workflow.

## Replay

Use the installed candidate wheel with the OCR extra and system Tesseract, and run `python -I probe.py` from a writable working copy with this repository layout. The script verifies the exact chart SHA-256 and starts an ephemeral local loopback server; no external HTTP request is made. It creates a local temporary directory for OCR and sends deliberately malformed and valid loopback responses through real installed stdio. For the actual cap controls approximately 60 MiB of non-image bytes are streamed over loopback, not onto the internet. The shortened timeout is used only in two controlled subprocesses; product timeout is unchanged.

The focused pytest cases use much smaller injected limits to keep regression tests fast and demonstrate that malformed/over-cap messages never reach extraction. They check real HTTP response headers, raw body, and subsequent ping, not just mocked exceptions. [compare.py](compare.py) compares the observed expanded 0.41.1 baseline with the candidate replay.

## Final corrected candidate

The installed 0.41.2 runtime corrected all eight false accepts in the original 40-outcome cohort and normalized the valid combined identical Content-Length. The eleven unchanged valid forms, thirteen existing error controls, six crop/text parity groups and pings retained their behavior. [Exact comparison](comparison.json) and [raw receipt](probe-expanded-0.41.2.json.gz).

The independent reviewer added 18 real loopback/inline controls. The prior 0.41.1 accepted all 18; the corrected candidate refuses seven structural-header cases and four invalid URI metadata cases (eleven total). It still measures the legitimate multipart-labelled image, three valid encoded/raw metadata forms, and three malformed chunk wire forms accepted by Python's decoder. This last result is a documented limitation, not a framing-validation success. [Peer control comparison](peer-controls.json), [before](probe-peer-0.41.1.json.gz), [after](probe-peer-0.41.2.json.gz). Replay these additions with `python -I probe.py --peer-controls`.

The previous eight real adoption plans in both base and OCR installations remain equal across five transport paths; exact matching outputs and tool schema except four source-description changes are recorded in [measurement parity](measurement-parity.json). The same prior licensed inputs and [preparation instructions](../adoption-readiness/README.md) apply; use `adoption_audit.py` for this version. Run `python measurement_parity.py <prior-base-blindsight-mcp> <candidate-base-blindsight-mcp>` from a writable working directory to compare stored receipts and the live tool lists. No additional measurement API.

[Release checks](release-checks.json) identify the exact independently reviewed runtime and final metadata-pinned archive hashes. All 49 runtime files in the final archive are byte-identical to the wheel used in the detailed probes; the final archive was independently installed and checked. The probe does not require credentials or fetch external endpoints.
