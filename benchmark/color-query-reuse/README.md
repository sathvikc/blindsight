# Reuse one native decode for several exact color queries

The existing public Python, CLI and MCP operation measures one color and optional crop per call. It opens and decodes the source again for each call. The original research below evaluates a bounded one-decode sequence on actual workflows; that evidence-only checkpoint added no public API or runtime code. The independently reviewed 0.35.0 implementation now appears in [the installed results](#0350-installed-implementation) at the end.

## Frozen workloads and correctness

Six ordered queries each on three independently sourced real images: the CDC navy-bar chart (whole, plot and stripe), a GOV.UK button capture (whole and native text rectangle), and NASA's solar-panel photograph (known pixel color with explicit tolerance/filter, whole and panel). Five additional source-format controls (alpha, palette, grayscale16, ICC-tagged PNG and native JPEG) use two queries each. Five source-limit/unsupported controls use two queries each. These sources and query rectangles derive from the earlier [native ROI](../native-color-roi/README.md) and [UI color evidence](../ui-text-color-evidence/README.md) studies. No new model or detector. All source hashes, actual query plans and timing protocol were fixed before running: [freeze.json](freeze.json), SHA-256 `2ea535c95d72235d4a9d886b9af1e9f2bffe379d7784d0c4764f64bf48093bbe`.

All 38 per-query payloads equal the current installed public operation field-for-field, in order. For all 28 measurable cases, decoded RGB equality and independent SciPy eight-connected masks verify exact counts, fractions, complete/capped component lists and every returned box. The other ten results retain their original abstentions (source bytes, side/area, TIFF, animation). [Full results](proof.json).

Actual source opens and measured-source loads reduce 6→1 for each six-query real case and 2→1 for each supported two-query control. Unsupported-format/size/animation headers open once instead of twice and do not load pixels; source-byte cap opens neither. Count and invalid later option reject before any open. The aggregate over-limit control opens a header once, zero measured loads. [Counters](decode-counts.json).

A missing file, directory, actually truncated PNG and unsupported 16-bit PNG key propagate identical error type and message. A physically empty later crop in the same batch rejects before any measured decode or component calculation. [Error receipt](errors.json). A second included control run reproduced the counter and error receipts byte-for-byte. The prototype returns only after all measured outputs are ready, with no cache or partial output.

## Actual timing and memory

Nine interleaved rounds with one warmup; A1 and A2 are the **same current public repeated-call implementation**, B is the bounded research witness. One local CPU host, OpenCV one thread; end-to-end per workload including source opening, decoding and all component calculations.

| Six queries | A1 median ms | A2 median ms | One decode median ms | Difference from A1/A2 mean | A/A difference |
| --- | ---: | ---: | ---: | ---: | ---: |
| Chart | 139.42 | 139.64 | 98.36 | 29.5% less elapsed | 0.2% |
| UI | 324.04 | 354.36 | 254.65 | 24.9% less | 8.9% |
| Photo | 222.86 | 219.94 | 64.72 | 70.8% less | 1.3% |

| First single query only | A1 median ms | A2 median ms | One-decode prototype median ms |
| --- | ---: | ---: | ---: |
| Chart | 24.42 | 24.27 | 25.74 |
| UI | 258.72 | 242.86 | 241.24 |
| Photo | 39.10 | 40.40 | 43.11 |

Single-query overhead is modest but not zero; this is a multi-query benefit, not a reason to replace the existing single-query path. Timing varies with decode cost, ROI area and component complexity. UI full-white processing is expensive even after one decode; A/A noise is material.

Independent standalone fresh-process peak RSS (KiB, including shared imports) A/B: chart 139,472/139,348; UI 145,044/146,016; photo 151,484/149,468. The first subprocess measurement inside the already-large timing process inherited a common high-water value (preserved in [raw timing receipt](timings.json)); the separate [standalone receipt](fresh-rss.txt) is the better comparison. No memory-saving or universal speed claim.

## Recommendation

The measured speed and exact parity are worth considering for a distinct opt-in ordered query list, not a persistent cache. A possible production contract is 1–8 valid queries, each with existing color/tolerance/minimum/crop rules; all option validation before source I/O, original whole-source byte/side/area restrictions, and at most eight million aggregate measured pixel visits after crop rounding (overlap/repeated regions count each time). Decode at most once, return existing per-query payloads in input order, retain native source/crop provenance, preserve all-or-nothing error handling and unchanged single-query behavior. This is a proposed boundary, not shipped. Independent review and explicit approval are required before implementing.

## Reproduce

Use reviewed installed BlindSight 0.34.0, Python 3.12.16, Pillow 13.0.0, NumPy 2.5.5, OpenCV 4.14.0.94 and SciPy 1.17.0 (evaluation only). Reproduce the previous [ROI study](../native-color-roi/README.md) and [UI capture](../ui-text-color-evidence/README.md) from their original hash-pinned assets. Copy their named chart/photo/alpha/palette/grayscale and cap files into a scratch directory, copy frozen `govuk-default.png` as `ui-button.png`, copy repo `examples/icc-color/swapped.png` as `icc.png` and `examples/display-coordinates/order-encoded.jpg` as `native.jpg`. Generate the bytes-cap control as a sparse 32 MiB + 1 byte file. Copy this study's freeze.json to the scratch directory. All actual input hashes are checked; no images are redistributed.

```sh
D=/path/to/blindsight/benchmark/color-query-reuse
cd /tmp/reuse
OMP_THREAD_LIMIT=1 python "$D/measure.py"
OMP_THREAD_LIMIT=1 python "$D/controls.py"
for case in chart ui photo; do
  for mode in A B; do
    printf '%s %s ' "$case" "$mode"
    OMP_THREAD_LIMIT=1 python "$D/measure.py" --rss "$case" "$mode"
  done
done
```

No product source, dependencies, default behavior or version changed.

## 0.35.0 installed implementation

The final product uses a shared loader and preserves the same single-query result fields. The original analysis and timings above remain unchanged. The actual installed 0.35.0 batch replayed the same frozen cases: all 38 results are identical across the old single path and the new single and batch Python, CLI and MCP paths. The batch was also independently checked with legacy and structured/JSON-only MCP; no change to the 28 independent pixel-mask oracles.

| Workload | Candidate single A1/A2 median ms | Installed batch median ms | Less elapsed |
| --- | ---: | ---: | ---: |
| Chart, six queries | 125.09 / 129.00 | 92.82 | 26.9% |
| UI, six queries | 311.89 / 313.81 | 248.01 | 20.7% |
| Photo, six queries | 215.87 / 219.87 | 61.74 | 71.7% |

A/A differences 3.1%, 0.6%, 1.8%; same nine-round controlled local procedure, not a claim for all images. One-query medians and fresh process RSS are in the raw receipts; no memory-saving claim. Open and measured-source calls fall 6→1 for each real image. The invalid-query, later physical crop, aggregate, source path and decoder controls return no partial results.

- [Installed frozen payload replay](installed-proof.json)
- [Actual open and load counters](installed-decode-counts.json), [actual errors](installed-errors.json)
- [Nine-round timing samples](installed-timings.json), [standalone RSS in KiB](installed-fresh-rss.txt)
- [Version evidence and package hashes](../../evidence/releases/0.35.0.md)

To reproduce, prepare the same frozen scratch inputs and extra generated error controls using the earlier commands and the 0.34.0 package. Use two separately installed package directories (0.34.0 and final 0.35.0; same pinned dependencies). From the frozen working directory, with `D` set to this benchmark's path:

```sh
OMP_THREAD_LIMIT=1 python "$D/verify_installed.py" . /path/to/0.34-target /path/to/0.35-target installed-proof.json
OMP_THREAD_LIMIT=1 PYTHONPATH=/path/to/0.35-target python "$D/verify_performance.py"
for case in chart ui photo; do
  for mode in A B; do
    printf '%s %s ' "$case" "$mode"
    OMP_THREAD_LIMIT=1 PYTHONPATH=/path/to/0.35-target python "$D/verify_performance.py" --rss "$case" "$mode"
  done
done
```

The installed correctness receipt should reproduce exactly; timing and RSS will vary.
