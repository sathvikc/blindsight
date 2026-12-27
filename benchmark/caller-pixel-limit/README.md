# Honor a caller's lower Pillow pixel limit

A Python application can lower Pillow's `Image.MAX_IMAGE_PIXELS` before calling BlindSight. Ordinary extraction, local registration and color queries already turn Pillow's warning range into an early ValueError. In 0.32.3, exact occurrence and viewport overlap instead continued decoding if the file fit their own smaller operation caps.

0.32.4 uses the existing warning-range guard after each operation's normal bounds check, before requesting raster decoding. It does not change the global Pillow setting, default image size caps, matching predicates or abstention order. A Pillow error during opening can still occur before a BlindSight size gate.

## Evidence

The public-domain/CC0 [actual USWDS screenshots](../../examples/viewport-overlap/README.md) are 1024×720 (737,280 pixels). With the limit set to 737,279, the earlier viewport operation returned an alignment, and an exact 160×160 source crop matched the reference. The two operations now raise the same pixel-limit ValueError as extraction. Additional cases isolate the query slot, both slots, boundary equality, above-limit and disabled settings, the decoder's hard error, own-cap and dimension-mismatch priority, and a 24-byte truncated PNG header. No large image or artificial resource stress was needed.

With Python 3.12 and each of Pillow 13.0.0 and 10.4.0:

| Frozen cases per installed build | 0.32.3 | 0.32.4 |
| --- | ---: | ---: |
| Four stricter caller-limit cases | 4 returned evidence/status | 4 refused |
| PNG decoder load calls in those four cases | 16 | 0 |
| All other rows | 42 | 42 identical |

The 16 load calls are method invocations, not a count of independent pixel decompressions. The guard prevents BlindSight from requesting these loads for the tested lazy PNG decoder; it is not a guarantee that every decoder opens lazily, bounds compressed bytes, avoids header work, or is safe for arbitrary untrusted files. The tests deliberately set a low limit locally, not globally in library code. No universal speed or memory improvement is claimed.

[Frozen protocol](PROTOCOL.md), [fixture and result generator](exercise.py), and [exact comparison](compare.py). The original uncompressed baseline result hashes are `b5d912008cc1b530ce1f282cc1f72bcf751fb2f4db2c477efdda0fcd14ab8bcb` (Pillow 13) and `992ff3ebf0193ba19b6dc79eadf3a36413aa8509c3d4ffd76a7726e11ee5eda3` (Pillow 10.4), recorded before the correction. The lossless gzip receipts preserve original results: [13 baseline](base-13.0.0.json.gz), [13 candidate](candidate-13.0.0.json.gz), [10.4 baseline](base-10.4.0.json.gz), [10.4 candidate](candidate-10.4.0.json.gz).

Run `exercise.py` using the two installed wheels and pinned Pillow versions; run `compare.py` on the four archived receipts. No additional dependencies or downloaded images are required. The candidate wheel before refreshing README links was 159,721 bytes vs 159,535 bytes for a fresh build of 0.32.3. 44 of 49 normalized wheel members were identical: only both operation modules, version module, METADATA and RECORD changed.

[Installed verification](verify_installed.py) passed on both Pillow builds: four ordinary CLI JSON/text pairwise outputs unchanged and four limited CLI calls corrected; eight MCP pairwise replies across four protocol/strict combinations unchanged and eight corrected refusals; two ordinary and two limited text-mode MCP calls, two strict output schemas, eight ordinary descriptor CLI JSON/text checks, 236 historical geometry replies and eight archived descriptor payloads exact per build. See [13 receipt](installed-13.0.0.json) and [10.4 receipt](installed-10.4.0.json). The five new focused tests and twelve existing pairwise tests pass on both builds; the full suite on Pillow 13 reports 1,667 passed (13 warnings) in 211.48 seconds.
