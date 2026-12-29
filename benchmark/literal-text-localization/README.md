# Locate exact OCR words: seven real pages

When a caller already knows some text, returning every recognized word is wasteful. The existing engine-order descriptor is sufficient to reconstruct observed word geometry, but that requires the caller to process the full response. `locate_text` selects only the requested evidence; it does not change recognition.

## Frozen results

| Source set | Tight word geometry | Tight line geometry | OCR-sequence matches outside authored oracle |
| --- | ---: | ---: | ---: |
| Development (Bootstrap + IRS, 4 pages) | 38 / 41 | 10 / 41 | 2 |
| Holdout (MDN + SSA, 3 pages) | 38 / 44 | 15 / 44 | 11 |

Geometry requires the [frozen protocol](PROTOCOL.md)'s IoU, size and center criteria. These are selected occurrences, not a random OCR accuracy test. Both existing public recipe and projected word geometry observe the same extents. Twelve unverified sequences are joins across adjacent independent labels: two development; five copies each of the two SSA name-field joins. One holdout `Social Security number` was actually printed twice, but the frozen Poppler line grouping gives only one expected occurrence. Its extra OCR rectangle corresponds to form item 2; keep the frozen score rather than retroactively changing it. OCR misses include W-9 `Part I/II`, pricing `Pricing` once, the MDN fifth card, and five SSA occurrences.

A caller-selected ratio of 1.0 (frozen before holdout) marks all twelve joined-field sequences as exceeding the limit and retains all 76 authored matches in these sets. Largest measured ratio for matched spans was 0.533 development and 0.8 holdout. The extra valid SSA phrase had 0.474. The result **does not establish** a general text boundary. The implementation returns all candidates, the measured ratio when possible, and an optional explicit policy annotation, not a default pass threshold. Query strings and geometry are not semantic labels or click targets. No OCR accuracy improvement.

The first 80 word boxes in existing defaults locate 18 of 40 observed candidates on development and 24 of 49 on holdout. A full public engine-order recipe locates all 89 observed candidates; the 2,000 cap still limits geometry for dense pages. The new query counts all emitted sequences but may report them as unlocated. Repeated or overlapping candidates remain separate.

The prototype response median was 99.66% smaller than the full compact descriptor on development and 98.57% on holdout; versus `read_text` 91.31% and 72.89%, respectively. The actual new result, including source and policy metadata, is 99.29% and 98.03% smaller than the same descriptors, 85.65% and 61.20% smaller than `read_text`. All 79 shipped projections exactly agree with the frozen public-recipe geometry and observed counts. The candidate receipts replace only the local source filename with a fixture label after measuring actual bytes. These are compact UTF-8 result bytes, not token costs. On the eight-word MDN form, some projections are bigger than the entire text-only `read_text`. A caller requesting many independent queries may prefer one full descriptor and its existing recipe. The query removes unrelated OCR text from the returned evidence only; OCR still reads the full selected raster. No cache or speed claim.

![Exact observed word boxes and separate field gap on a small public-domain SSA form crop](proof.png)

[Per-candidate policy scores](policy.json), reproducible with `python score_policy.py` in the benchmark folder.

## Holdout sources

The rule was frozen in [the development protocol](PROTOCOL.md) before the separate query/oracle freeze, SHA256 `c8cc45b92bb37f2c1bacd5cc68d7cc010c75b3f9950c43c0fb4f00ef3f3233da`. Sources: [MDN first form](https://github.com/mdn/learning-area/blob/main/html/forms/your-first-HTML-form/first-form.html) ([CC0](https://github.com/mdn/learning-area/blob/main/LICENSE)); [MDN responsive starter](https://github.com/mdn/css-examples/blob/main/learn/tasks/rwd/rwd-download.html) ([CC0](https://github.com/mdn/css-examples/blob/main/LICENSE)); [SSA blank SS-5 form](https://www.ssa.gov/forms/ss-5.pdf), December 2024 p5, US federal government document. Screenshots 640×350 and 1200×1800, same pinned offline Chrome and DOM Range oracle; Poppler independent authored word boxes for PDF. All 40 deliberate holdout queries (including punctuation, whitespace, repeats and negative separate labels) were frozen before OCR. No raw third-party source or full captures are redistributed. [Holdout source hashes](holdout/frozen.json) and [results](holdout/results.json).

## Replay

Use Python 3.12.16, Pillow 13, NumPy 2.5.5, Tesseract 5.5.0, Playwright 1.62.1, Chrome 156.0.8078.4, Poppler 26.05.0 as recorded in the protocol. Use a disposable directory; download and unpack the exact official Chrome for Testing headless archive at `chrome-headless-shell-linux64/`. From the repo benchmark folder set `D` to its absolute path:

```sh
python "$D/prepare.py"
node "$D/capture.js"
cp "$D/queries.json" .
python "$D/freeze.py"
# Compare the source map, query hash, raster hashes and cases to the frozen JSON.
OMP_THREAD_LIMIT=1 python "$D/measure.py"
mkdir holdout && cd holdout
python "$D/holdout/prepare.py"
node "$D/holdout/capture.js"
cp "$D/holdout/queries.json" .
python "$D/holdout/freeze.py"
OMP_THREAD_LIMIT=1 python "$D/measure.py"
```

File iteration order in the development source hash map can change with fetch order; compare the parsed maps as well as raster/case hashes. The original freeze was reproduced byte-for-byte after the cloud reset. Never substitute changed source bytes. The protocol used exact source SHA `185fb255b508ada8ed48d01d7d88701f37424f70` (0.37.0). `results.json` and `holdout/results.json` preserve the complete local prototype receipts, not final shipped response byte counts.

[Actual development projection](candidate-development.json) and [holdout projection](candidate-holdout.json) retain per-query outputs. After installing the candidate, `OMP_THREAD_LIMIT=1 python "$D/verify_candidate.py" /path/to/fixture-root /path/to/output-directory` verifies all matches against the original receipts.

[Installed parity receipt](installed.json) covers eight real query cases (seven distinct public pages and a crop) across Python, CLI, modern structured MCP, strict JSON-only MCP, and legacy MCP.

[Unchanged existing outputs](unchanged.json): all fourteen default/explicit engine-order CLI descriptor comparisons on the seven original source pages agree with exact 0.37.0; all 314 actual `read_text` line positions agree with the baseline engine descriptor. Reproduce with `verify_unchanged.py` and the exact baseline/source checkouts. The corrected final wheel has all 46 runtime files byte-identical to the exact corrected remote source. All eight installed OCR transports were rerun after the correction; the previous existing-output receipt is byte-for-byte identical.

## Independent review correction

Astra independently reproduced a boundary defect: on real W-9 `ZIP code`, a 5-pixel gap and 10-pixel height yielded `0.5000000000000031` after subtracting normalized floats, incorrectly exceeding an explicit 0.5 limit. Equal pixel centers could also appear ordered after floating addition. The correction reconstructs known original integer or binarized/inverted 2× half-pixel grid edges only when they exactly round-trip to the emitted normalized geometry. Integer edges determine direction, overlap and ratio numerator/denominator; only the final ratio is divided. Arbitrary fractional or rotated geometry remains located but its horizontal gap is unmeasured. Exact ratio and immediately lower/higher representable caller limits are distinct. The original source/prototype and its failed boundary remain in Git history; all 79 count/box receipts regenerated, cohort scores unchanged. Real W-9 full, crop (odd 383×149 raster) and a separate 1.0 boundary are tested at all three limits in the [installed boundary receipt](boundary.json).

### Separate close-label counterexample

![Two distinct authored buttons appear as the words Alpha Beta](close-labels.png)

This is a separately frozen synthetic post-review control, not another held-out source. The [original HTML](close-labels.html) has two distinct buttons, `Alpha` and `Beta`, with an 8px layout gap. [DOM and screenshot freeze](close-labels-freeze.json), SHA-256 `9203e16e746a19941a27224e9f3f7f7272bb029a57f73fdcba2667b93bb2467a`, was saved before OCR. The actual installed query `Alpha Beta` observes one candidate. Native OCR rectangles [20,36,119,70] and [134,37,210,64] give 15/34 = 0.4411764705882353, within an explicit limit1.0. The buttons are separate authored controls anyway. No pixel spacing rule establishes authorship or semantics. [Actual result](close-labels-result.json); `python verify_close_labels.py` checks the frozen inputs, exact geometry and all installed Python/CLI/MCP transports. No change to original cohort scores.
