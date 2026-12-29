# Several literal text queries, one existing OCR extraction

![Actual one-transcript feasibility on six real source images](feasibility-proof.png)

The public batch avoids repeating image loading and the existing OCR pipeline when a caller checks several known labels. The full descriptor and direct caller matching are equally accurate on the measured observed tokens. There is no new recognition algorithm, model, dependency or cache.

## Frozen feasibility (0.41.5)

[Protocol](protocol.md) and [frozen inputs](frozen.json) (SHA-256 `285ca7a7d7260e7bb6f8b7e55393045ab549faa1a76511e7fc71bfa123fdc5ce`) predate this OCR comparison. Six actual public-source document/UI rasters, distinct source families from the original 0.38 study; some were used in other prior benchmarks. One separate synthetic dense-word control.

| Source | Queries | Repeated public median ms | One transcript median ms | Full descriptor bytes | Hypothetical batch bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| GNOME | 8 | 2,273 | 258 | 21,977 | 8,539 |
| CDC | 8 | 5,238 | 643 | 24,312 | 10,291 |
| FDA | 8 | 13,352 | 1,717 | 156,816 | 9,596 |
| NASA | 8 | 12,487 | 1,616 | 140,567 | 13,816 |
| VA | 8 | 7,893 | 1,010 | 88,766 | 15,594 |
| Pico | 4 | 735 | 173 | 2,165 | 2,528 |
| Synthetic dense control | 5 | 44,309 | 8,929 | 736,183 | 6,455 |

Real case times are three paired visits with randomized AB/BA order on the shared CPU, plus a separate single actual dense pair; exclude unrelated output rendering. The prototype uses the existing installed private projector on one public full engine-order descriptor. All per-query JSON fields match repeated public results; the separately implemented full-public-descriptor matcher verifies counts, lines, status, word extents and union independently. [All 49 queries and raw timings](results.json.gz). Compact bytes are UTF-8 JSON sizes with local source labels measured before neutralizing recorded filenames, not model token estimates. The tiny Pico full descriptor is **smaller** than the hypothetical batch.

Actual dense Tesseract output: 2,401 observed words with 2,000 word geometries; `Item` count 2,400, `Item Item` overlapping count 2,320, first three returned with a truncation flag. `TailMarker` is observed once but unlocated because its geometry is capped. The absent query is zero observed, not proof of absence. Duplicates and normalized whitespace remain separate query results. In the NASA example nine observed Hubble hits retain count nine and first eight geometry records.

[Actual invocation counts](count-results.json) on GNOME and FDA show eight source loads and eight engine calls vs one each. Ordinary recovery attempts may run more than one engine pass; the savings are repeated extractions, not a guarantee of one Tesseract call in every image. [Actual public CLI and modern/strict/legacy MCP](transport-results.json.gz) verify three representative plans, 12 transport comparisons and 80 exact query payloads, with the full descriptor also equal to Python. For the FDA example, repeated CLI calls took 16.218s vs one public full descriptor 2.393s; modern MCP 15.677 vs 1.891s, strict 14.827 vs 1.979s, legacy 12.989 vs 2.012s. Single mixed transport runs, not general throughput. The existing missing OCR base environment returns eight unavailable queries identically without a fabricated zero count; five malformed queries reject before I/O ([results](unavailable-results.json)).

## Why a shared response limit

The actual dense transcript supplies eight repeated four-token queries with 32 returned candidates: 1,024 word objects and compact 309,373 bytes. Eight repeated twenty-token queries return 5,120 objects and 1,473,669 bytes. Eight 32-token queries request 8,192 slots but observe none on this particular source; a bound must be enforced **before** OCR, not inferred from output. [Raw envelope measurements](stress-results.json). The single-query maximum is 32 tokens × 32 returned candidates. The new batch conservatively preserves that same total maximum across its queries; it does not promise a fixed byte count or bound total OCR work.

## Sources and replay

The exact source hashes in the freeze are replayable with prior licensed source recipes. [GNOME screenshot and CDC PDF](../adoption-readiness/sources.json), [Pico CSS example](../native-color-palette/sources.json). FDA, NASA and VA are first-page 144 dpi rasters from the earlier separate [perspective source manifest and fetch script](https://github.com/sathvikc/blindsight/tree/2d2337b55dfc5a4c68f8e82a79673035324e98cf/benchmark/explicit-perspective), U.S. government authored text; no raw source images are redistributed. The synthetic 2,400-label input is generated in `freeze.py`; no private data or hosted models.

Python 3.12.16, installed 0.41.5 (exact promoted `27fe4c94b45d1fbc0b2e0603a731b1fd54b90193`), NumPy 2.6.0, OpenCV 4.14.0, Pillow 13.0.0, Tesseract 5.5.0. Copy these scripts to the `text-batch-study` scratch folder alongside `adoption-study`, `palette-study`, and `perspective-study` source replay folders. The fixture paths/hashes must agree, do not substitute changed captures.

```sh
python -I text-batch-study/freeze.py
OMP_THREAD_LIMIT=1 python -I text-batch-study/measure.py
OMP_THREAD_LIMIT=1 python -I text-batch-study/stress.py
OMP_THREAD_LIMIT=1 python -I text-batch-study/count.py
OMP_THREAD_LIMIT=1 python -I text-batch-study/transport.py
python -I text-batch-study/make-proof.py
```
Run `unavailable.py` in the base installation without OCR extra.

## Installed 0.42.0 confirmation

The exact candidate wheel was installed in clean base and OCR environments, with the same OCR dependency versions as the 0.41.5 freeze. All seven actual input plans (49 queries) were replayed through Python, CLI, modern MCP, strict JSON MCP and legacy MCP; all 245 per-query results match the old public single-query results field for field after only neutralizing local source path names. One installed standalone query per plan also matches the prior single API. The six real plans and dense cap test all succeed; [full returned data and transport receipts](candidate-installed-results.json.gz). These are verification visits, some concurrent with selector tests, not an independent timing comparison.

Five distinct source-selector plans (display-oriented JPEG, later GIF frame, selected TIFF page, ICC-converted crop and alpha-matte crop) retain exact old public single results across all five transports, including view and crop metadata. Three local loopback requests, one per MCP mode, each fetch the image only once; invalid request attempts do not reach the server, and each server remains responsive to ping. Data URI and bare-base64 inputs agree with the file results except for their documented source labels. [Selector and ingress receipts](candidate-selector-results.json.gz). All 17 existing tool definitions are unchanged for regular, strict and legacy clients. The base-only environment returns the same missing-reader state, without count or invented empty evidence, across five transports ([receipts](candidate-base-results.json)).

The actual installed dense case accepts 1,024 requested word slots, returns all 1,024 word objects, rejects 1,025 before opening the source and does not alias mutable nested word geometry between duplicate results ([receipt](candidate-stress-results.json)). The actual CLI accepts the maximum eight escaped 512-character non-BMP queries (49,184 JSON bytes), matching Python, and rejects 114,720 bytes before source access ([receipt](candidate-unicode-results.json)). The installed instrumentation confirms one load and one engine pass for the two representative eight-query images ([receipt](candidate-count-results.json)); normal per-image recovery may still invoke multiple passes.

Full suite: 2,387 passed, no skips/failures/errors, strict changed-line coverage gate passed. Existing coverage ratios and dependencies are preserved, all 49 runtime files compared, only the five intended runtime modules differ. Wheel, sdist and installed package checks passed. [Exact release checks and evidence hashes](release-checks.json). No publication.

Replay by copying the four `installed-*.py` scripts beside the feasibility scripts, installing the exact wheel rather than registry name, and decompressing stored `results.json.gz` to `results.json` if it was not regenerated. The additional synthetic TIFF selector is generated by [the prior workflow script](../context-gray-memory/workflows.py); the alpha screenshot by [the existing preparation script](../adoption-readiness/prepare.py). Their source hashes are in the selector receipt.

```sh
OMP_THREAD_LIMIT=1 /path/to/ocr-042/bin/python -I text-batch-study/installed-candidate.py
OMP_THREAD_LIMIT=1 /path/to/ocr-042/bin/python -I text-batch-study/installed-selectors.py /path/to/ocr-0415/bin/python
OMP_THREAD_LIMIT=1 /path/to/base-042/bin/python -I text-batch-study/installed-unavailable.py /path/to/base-0415/bin/python
OMP_THREAD_LIMIT=1 /path/to/ocr-042/bin/python -I text-batch-study/installed-unicode.py
```
