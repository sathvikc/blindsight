# OCR preparation: an exact experiment we did not ship

**Decision: keep the 0.7.4 runtime.** The alternative histogram median gave identical results but its small isolated improvement did not reliably reduce deskew preparation. On the real forms the expensive work is Tesseract recognition, not the median. Removing or caching OCR passes just because they are expensive would change evidence.

## Inputs and method

The eight cases in [cases.json](cases.json) were fixed before measuring the candidate. Two are real unfilled IRS forms (official [2025 Form 1040](https://www.irs.gov/pub/irs-prior/f1040--2025.pdf) and [Schedule A](https://www.irs.gov/pub/irs-prior/f1040sa--2025.pdf), each page 1, rendered at 130 DPI). Their exact source PDF hashes and render hashes are pinned. These are US government forms under [17 USC §105](https://copyright.gov/title17/92chap1.html#105); the IRS also [states its publications do not have copyrights](https://www.irs.gov/irm/part21/irm_21-003-006). They are blank, born-digital rather than physical scans; no personal information or actual return was processed. The tilted Schedule A is a correlated synthetic derivative, not an additional independent form. Five fresh synthetic cases cover light/dark tilted text, upright text, a blank negative, and a ruled table. Printed phrases were frozen from the form headers and generator. No external PDF/image is checked into this repository.

The locally frozen [protocol](protocol.md) and manifest tree were committed at `be81a9602bca666595aa584a8d972cba77b9256a`, tree `24d4a115dfa878746f927be0e32ed0684ffabc11` (chronology self-reported). Baseline is exact 0.7.4 commit `4d5810b985f27a86c80e3fe5d28e03e68281e1f2`. We changed only the deskew fill median in a temporary checkout. For a uint8 grayscale raster, a 256-bin histogram yields the middle two ranks, with integer averaging equal to the existing `int(np.median(gray))`. It avoids NumPy's raster-sized median partition copy on contiguous inputs. No peak memory measurement was made. The implementation is archived verbatim in [candidate.py](candidate.py), separated from production after the rejection. The only post-freeze adaptation to the paired runner is importing the same candidate deskew function from this benchmark file rather than the temporary module. The baseline function still comes from the exact old source.

Environment: Linux x86-64 shared cloud machine, Python 3.12.16, NumPy 2.3.5, Pillow 13.0.0, OpenCV 4.14.0, pytesseract 0.3.13, Tesseract 5.5.0, Poppler 26.05.0, DejaVu Sans Bold, OpenMP and BLAS thread environment variables limited to one. OpenCV's own default threads were not changed. No OCR calls were removed, no thresholds adjusted, and no new model or dependency installed.

Each public extraction uses stats, OCR, tables, colors, regions, structure, shapes and OpenCV codes; **not** face or EXIF extraction. One prime and three alternating measured old/new pairs per case. Instrumentation hashes every OCR input's pixels, mode, size, format and config/timeout. All pairs record canonical JSON/text SHA256, byte counts, word count, selection, angles and availability. The wall timings include this instrumentation (and module work); the subprocess timer wraps pytesseract's spawn/wait and includes child CPU. The temporary-file preparation timer ends when its save context yields; it includes image preparation, encoding and temporary-file creation but excludes cleanup. No OS cache flushing, host reservation or cold startup measurement.

A separate forced 9° deskew probe, six measured alternating pairs after prime, isolates the complete deskew preparation, including interpolation. Unlike natural OCR policy it always runs deskew. [Raw pairs](paired.jsonl), [summary](summary.jsonl), and an additional isolated [median-only diagnostic](median.jsonl) preserve every timed sample for the recorded runs. The latter was run after the paired study to verify the precise median operation separately; an earlier unarchived diagnostic also agreed on ranks, but the forced preparation timing—not this microbenchmark—is the decision gate.

## Result

All 88 pairs (24 measured extraction pairs plus eight primes, 48 measured forced deskew pairs plus eight primes) preserved the exact reported evidence, input pixels/configs and transformed pixels/maps. All selected modules reported available. 65,536 two-pixel value pairs and 16 candidate tests (including seeded odd/even sizes, noncontiguous arrays and exact deskew pixels) passed. The full temporary candidate test run passed 292 tests, comprising the baseline suite plus these 16. The final runtime is unchanged: 276 baseline tests passed again, alongside the 16 isolated candidate tests. An offline 0.7.4 wheel (SHA256 `1791acc06564fbff84a885c4e3c30918bb96861264d2252062a8c3c9da00e498`) had all 24 installed Python files byte-identical to the baseline Git tree. Installed CLI OCR on the upright synthetic returned both expected lines.

Medians in ms, reported from the three measured extraction pairs and six measured forced deskew pairs (ranges, child CPU, paired ratios in raw summary). The old input-serialization and subprocess columns are sums across all calls in a request.

| Case | Calls | Baseline save | Baseline subprocess | Forced deskew old → candidate | Extract old → candidate |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1040 | 3 | 215 | 9520 | 28.89 → 25.26 | 10686 → 10222 |
| Schedule A | 2 | 120 | 4851 | 23.67 → 18.59 | 5692 → 5428 |
| Schedule A +8° | 3 | 366 | 7690 | 21.22 → 21.46 | 8886 → 8178 |
| Rotated light | 3 | 166 | 1100 | 25.65 → 26.58 | 1916 → 2144 |
| Rotated dark | 4 | 175 | 1582 | 40.39 → 48.89 | 2467 → 2243 |
| Upright | 1 | 4 | 227 | 6.55 → 6.62 | 370 → 454 |
| Blank | 2 | 15 | 348 | 5.43 → 9.23 | 511 → 627 |
| Ruled | 3 | 40 | 758 | 5.32 → 4.39 | 1039 → 1067 |

Forced deskew medians improved in only three of eight cases; whole extraction medians improved in four of eight. The isolated median alone was faster in all eight recorded medians (e.g. light tilted synthetic 3.16 → 1.19 ms), but that saving was too small to reliably affect deskew preparation or total requests. Upright and blank controls never exercised the change during extraction, and their medians increased substantially, illustrating shared-host noise. No claim of overall speedup or slowdown is justified. The runtime patch was rejected rather than incrementing to 0.7.5.

The printed header phrases were present on all three actual form renders (including both selected labels and 625 words on the tilted Schedule A, which selected deskew). The 1040 selected binarized recovery, Schedule A original, and the two synthetic rotations deskewed. The upright synthetic labels were present. Blank returned zero words. The ruled synthetic returned zero **flat OCR** words in both versions, although a separate table OCR call ran; this is a baseline limitation and the labels are not counted as successes. These are phrase-presence checks, not WER, digit accuracy or cell correctness. No financial inference.

## What the profile rules out

- On real form requests, the measured save time was 120–366 ms while the actual subprocess stage cost 4.85–9.52 seconds. Even eliminating all preparation would not remove the recognition bottleneck.
- Input preparation is not simply moving original file paths into a subprocess: pytesseract's PIL preparation can re-encode the original format and composites alpha. Passing the original filename instead would change the compatibility/error/metadata boundary, and could produce different recognized pixels. This shortcut was not tested or implemented.
- Binarized, inverted and deskewed page passes use different pixels; table OCR cleans a crop and uses `--psm 6`. No identical-input/config reuse was observed in these archived requests. Reusing ordinary OCR words for table cells is not equivalent, nor is cross-request OCR caching with different runtime/engine state.
- Further work should focus on independently measured higher-cost opportunities. If trying a different encoding or process integration, freeze same input bytes/format/alpha/DPI, complete recognition and failure/timeout parity, and test concurrent requests. Do not trade correctness for a startup saving. The actual forms and the ruled synthetic also show why OCR coverage deserves separately labeled real-document tests rather than turning retries off.

## Reproduce

Use existing OCR dependencies, curl, Poppler and the standard DejaVu font. `PRIOR` is the exact 0.7.4 checkout above.

```sh
export PYTHONPATH="$PWD"
export OMP_THREAD_LIMIT=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
B=benchmark/ocr_preparation
D=$(mktemp -d)
python "$B/fixtures.py" "$D" > "$D/cases.json"
cmp "$D/cases.json" "$B/cases.json" || exit 1
python "$B/measure.py" "$PRIOR" "$D" > "$D/paired.jsonl"
python "$B/verify.py" summary "$D/paired.jsonl"
python "$B/verify.py" verify "$D"
python -m pytest "$B/candidate_tests.py" -q
python -m pytest tests/ -q
```

The candidate is never imported by Blindsight or its installed executable. This benchmark-only commit makes no runtime, version, packaging, dependency, or main branch change. No external images or personal data were uploaded or committed.
