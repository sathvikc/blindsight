# Rejected viewport sequence coverage map (0.18.0 unchanged)

**Do not ship this experiment.** Nine of ten real screenshot sequences produced exact relative offsets and almost entirely reference-exact repeated-pixel tiles. But the naïve first-seen concatenation was already extremely accurate on the static pages, and the proposed map did not meet the frozen minimum error-rate improvement. It deliberately leaves most of the document unclaimed. No sequence API, CLI or MCP tool has been added. The existing pairwise overlap remains unchanged.

## What was measured

The prototype uses the existing pairwise overlap method to require every successive screenshot to move forward. It then marks only complete 32-pixel tiles with at least two exact RGB observations, no disagreement among covering views and no exact same-screen-coordinate competitor. The tile's `box` is relative to the first image; each `sources` index identifies a screenshot whose source rectangle is the box shifted back by its measured vertical offset. All other pixels are unclaimed, including incomplete edges. This is not proof of the underlying page, not an image stitcher, not a scroll action detector and not a claim of complete visible or hidden content.

We froze the [protocol](PROTOCOL.md), [capture hashes and independent ground truth](freeze.json) and [downloaded asset manifest](assets.json) before implementing the candidate. Fresh sources were Go (CC BY 4.0; code BSD), PostgreSQL (PostgreSQL License), Kubernetes (CC BY 4.0), Apache HTTP Server (Apache 2.0) and Sphinx (BSD 2-clause; [license](https://github.com/sphinx-doc/sphinx/blob/master/LICENSE.rst)). The sixth planned source, GitHub Docs, returned HTTP 404 before capture and was excluded, not replaced. All five remaining groups supplied desktop/mobile layouts (55 viewport captures and ten independent full-page references). Each real positive consists of five frames. Captures from the same author/page are correlated, not ten independent sites. A separate full-page browser screenshot at scroll zero is the pixel reference; actual browser `scrollY` provides offsets. Chrome for Testing headless shell 156.0.8078.4 with sandbox enabled, Playwright 1.64.1, JavaScript and service workers disabled, same-site hashed static assets served locally, missing/external assets blocked. Reference can differ from viewport rendering even with identical scroll coordinates. No live account, personal data, dynamic app or arbitrary mobile/browser coverage.

No source images are redistributed by this archive. The capture script and SHA-256 manifests identify the exact upstream source bytes and PNG references; upstream pages may change, so downloading the same URL later is not guaranteed to reproduce the hashes. The browser capture log records missing-source and layout feasibility. The license and origin of each source is listed in the manifest, and the published upstream documentation is the attribution source.

## Real results

| Source | Layout | Exact offsets/map | Claimed span | Claimed full reference | Wrong reference pixels |
|---|---|---:|---:|---:|---:|
| Apache | desktop | yes | 30.8% | 2.34% | 0 |
| Apache | mobile | yes | 55.8% | 2.53% | 22 |
| Go | desktop | yes | 42.6% | 1.45% | 0 |
| Go | mobile | yes | 60.5% | 1.23% | 1 |
| Kubernetes | desktop | yes | 24.6% | 0.98% | 0 |
| Kubernetes | mobile | yes | 41.9% | 1.10% | 0 |
| PostgreSQL | desktop | yes | 36.8% | 3.28% | 0 |
| PostgreSQL | mobile | yes | 57.4% | 3.23% | 12 |
| Sphinx | desktop | abstain | 0% | 0% | — |
| Sphinx | mobile | yes | 39.0% | 3.47% | 0 |

Reference category (Apache, Go, PostgreSQL) 6/6; guide category (Kubernetes, Sphinx) 3/4. Leaving out any best source equals 7/8, not a single-source gain. Sphinx desktop failed at the first adjacent pair (`insufficient_moving_evidence`); no partial map was emitted. The nine accepted maps each cover 65.0–100% of the repeated full informative reference-tile opportunity, but only 24.6–60.5% of their span and 0.98–3.47% of the whole independent page.

| Method, on same nine accepted sequences | Claimed pixels | Exact reference pixels | Wrong reference pixels | Wrong rate |
|---|---:|---:|---:|---:|
| Proposed repeated exact tiles | 3,750,912 | 3,750,877 | 35 | 0.0009331% |
| Existing pairwise sample tile union | 1,746,944 | 1,746,922 | 22 | 0.0012593% |
| Naïve first-seen concatenation, measured offsets | 9,689,280 | 9,689,186 | 94 | 0.0009701% |
| Naïve first-seen concat, reference offsets (oracle) | 9,689,280 | 9,689,186 | 94 | 0.0009701% |

The candidate has 2.147 times the exact pixel evidence of the old sample union. The first-seen baseline is not a verified map and does not abstain on unobserved conflict within its accepted aligned span. However, **it claims 2.58 times as many pixels and is already almost exact** on these authored static pages. The candidate's wrong-pixel rate is only 3.82% lower than that baseline, missing the frozen 50% minimum. Its absolute error count is 35, not zero; equality among supplied views is not proof of equality to an independently rendered reference. No retuning or threshold changes. Sphinx desktop failed both measured-offset methods; the displayed oracle is the same nine accepted cases, not a credit for refusal.

All 19 real negatives abstained: five reversing order, five duplicate frames, five gaps with no adjacent overlap, four unrelated-source splices. This is not a general dynamic-page or repeated-layout guarantee; the new frozen set lacks an independent real periodic-row control. The existing pairwise overlap test suite separately contains a synthetic repeated-pattern ambiguity control.

The six controlled positives (seeded textured raster, two dimensions; plain, fixed overlay and one changed patch) were all exact both in offset and claimed pixels. Fixed overlays and changed patches reduced claims; the four intersecting changed tiles across both controls were rejected for conflict. All six controlled reverse/gap/blank sequences abstained. Controlled fixtures are not real browser evidence.

Single-host measured candidate median 0.322 s, maximum 1.044 s across all 41 sequences, excluding decode. OpenCV 4.14.0.94, NumPy 2.5.5, Pillow 13.0.0. Full reference comparison is benchmark-only and not part of candidate latency. Results are not general performance or cross-platform guarantees.

## Gate

- Five qualified independent source groups and ten feasible sequences: passed.
- 9/10 exact real maps; all 19 negatives refused; 7/8 when a strongest source is removed: passed.
- Exact pixels 99.99907% aggregate, worst case above 99%; nine of ten meet area/opportunity coverage: passed.
- 2.147× old sample exact evidence; all controlled positives exact and negatives refused; latency within 8 s cap: passed.
- ≥50% aggregate wrong-pixel-rate reduction vs naïve concat: **failed (3.82%)**.

The point of a strict gate is to reject a superficially attractive result when its real incremental value is insufficient. Preserve 0.18.0, no public sequence interface. Future research should test genuinely harder independently sourced scrolling workflows, rather than tune on this exposed set.

## Reproduce

Run `download.py`, then `capture.mjs` with the specified official browser and Playwright paths (environment variables `CHROME`, `PLAYWRIGHT`), then `freeze.py` only when reconstructing the original frozen corpus in a separate directory. Compare against the committed frozen hashes. Evaluate `measure.py` using the 0.18.0 package and `candidate.py`; the runtime has no reference or ground-truth input. Concatenate `results-*.jsonl` in lexical order for all 41 original result records. The raw output includes every source index, exact tile rectangle, adjacent overlap witness, baseline counts and reference errors.

Original concatenated result SHA-256: `3f38c9929d498eb3b7431fba011e6667728dae313cb4ee6fc96128395ecfd8f3`.

Full runtime suite: 488 passed (one environment/plugin warning); baseline and archive wheels have the same 40 members and identical bytes in every member (ZIP container timestamps differ). Actual installed Python, CLI JSON and MCP stdio JSON outputs match both each other and the pre-archive package byte-for-byte on the Go +240px pair. Archive wheel SHA-256 `7ce7443828dcb81574af87953bdb08921970302804293d6d05ce965d6e466d39`; baseline wheel SHA-256 `6b0d7aa1789aea91127359254fff2bd5d8572509e76838157f71c157bd246738`. No public runtime, dependency, default or version change.
