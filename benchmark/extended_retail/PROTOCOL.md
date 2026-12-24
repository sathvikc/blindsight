# Extended reader readiness: pre-measurement protocol

The default library is unmodified. Test a single frozen, non-production
hypothesis: add EAN-8 and UPC-E to the existing three-format ZXing filter,
with the current validation/serialization unchanged. The script temporarily
interposes only on the backend's format argument in a single-process
sequential public API extraction, then restores the original function.
This is not a public option or concurrency-safe integration.

Two independently seeded synthetic splits each contain 50 images: 24
standalone small retail labels with six conditions, eight mixed/repeated
physical-label grids, six malformed/truncated retail-only controls, and
12 no-intent barcode texture/blank controls. The barcode module patterns
come from the previous direct encoder, not decoded labels. QR/Code128
writer controls use ZXing and are therefore not independent of that reader.
Positives are fresh artificial strings, checked against known exposed
retail benchmark payloads (including expanded UPC-E). No physical product
assignment or full detection truth is inferred. Strict type/text hits and
separate representation hits retain multiplicity; UPC-A's EAN-13 leading
zero and UPC-E's documented typed expanded-13 text are listed as expected
representations only. Unknown type or unexpected payload remains visible.
Malformed patterns may coincidentally encode another valid symbol;
unexpected returns are not silently dismissed. Negative texture contains
no intentionally encoded symbols. No claim of field false-positive rate.

Before any run: generate and freeze both splits, labels, method and
candidate. Run development once, record decision, then confirmation once
without changes. Report raw results/false extras/omissions and no broad
performance claim; two serial runs per case, shared-host timings only.
No release unless there is independent, credible licensed real product
photography for BOTH small retail types, no material new unexpected
output, no established-symbol loss, and an explicit opt-in API contract.
If real photos cannot be substantiated, this remains report-only regardless
of synthetic results. No new dependencies, no default expansion and no
normalized GTIN output. No old holdout tuning.
