# Cross-theme local edge geometry: rejected

**Do not add a theme-independent region locator.** Matching edge geometry can recover some corresponding raster regions across light, dark and forced-color modes, but it does not safely establish that an entire region is preserved. The candidate found 25/42 true theme-altered placements, fewer than the strongest safe tested baseline (26/42), and accepted three known structural changes. Runtime stays at 0.28.0.

## Actual browser captures

Seven independent source families, two preselected DOM regions each. Six are actual authored published HTML pages rendered offline with their linked CSS: Bootstrap checkout, Pico component preview, Python pathlib documentation, Furo customisation documentation, mdBook theme guide, and Material for MkDocs color setup. The seventh is the original Graphviz Clusters gallery DOT example, rendered with local Graphviz 2.42.4 into SVG and presented in a controlled light/dark CSS viewer. It is not a capture of the original Graphviz website.

All input bytes, source URLs, license URLs/credits, DOM boxes, screenshot hashes and actual CSS theme selectors are frozen in [freeze.json.gz](freeze.json.gz). Six source-page URLs and hashes do not appear in earlier tracked benchmark records. The final full prior-record scan found the exact Bootstrap checkout HTML and URL already used by the earlier vertical viewport-overlap benchmark. This is a source-disjointness oversight, not an independent new Bootstrap source: retain and report the frozen cases rather than replace them now. Excluding that family leaves candidate 25/36 (69.4%), safe gray 26/36, Canny 29/36 and Sobel 28/36; the gate still fails and the three changed-region accepts remain. The actual new theme captures and region labels differ from the earlier scroll task. The page versions are the recorded published bytes, not a claim that a mutable URL will always serve them. The Pico example is pinned to an exact commit. Bootstrap examples are MIT code / CC-BY-3.0 documentation, Pico and Furo MIT, Python PSF-2.0 / 0BSD code examples, mdBook MPL-2.0, Material for MkDocs MIT, Graphviz documented example EPL-2.0. No third-party source, graphics or screenshots are redistributed.

98 actual Chrome for Testing renders, normally 1200×780 DPR1 (the reflow variant is 960×780). Native HTML/CSS is mirrored and scripts disabled; external fonts, images and all unlisted requests are blocked. Thus these are real browser layouts of published authored content, not fully interactive or necessarily pixel-identical live sites. The browser theme/media controls, DOM scroll and measured geometry, not an image-matching algorithm, supply truth. The Graphviz CSS is explicitly controlled. The layout target sizes ranged from 149–950px wide and 27–521px high.

121 pairs: 42 same-size theme-altered positive cases (native dark, actual shifted dark, browser forced-colors), 14 identity controls, 28 source-local hidden/clipped changed-structure controls, seven unrelated-source negative pages (some with similar documentation layout), 14 duplicated actual dark raster fragments and two synthetic ambiguity/texture controls. Fourteen reflow stress cases use a narrower viewport and 125% root font size; two Graphviz regions retained their exact dimensions, twelve other regions changed dimension and are **out of scope**. Both one-pixel position tolerance and actual target geometry are required. All theme-altered positive crops had at least 1% of pixels change by more than five codes in some channel; no unchanged crop inflated this gate.

[Protocol](PROTOCOL.md), [frozen truth](freeze.json.gz), [methods](methods.py), [scorer](measure.py), [summary](summary.json), [all 847 raw rows](results.jsonl.gz), [literal-box diagnostic](literal-diagnostic.json). The initial first-case mechanical tile iteration exception occurred before any candidate or theme-altered result; see [erratum](ERRATUM.md) and the preserved [original hashes](pre-measure-original.sha256). Only row and column variable names were corrected, no truth or thresholds changed.

## Results

| Method | Correct theme-altered / 42 | Identity / 14 | Accepted changed or unrelated controls / 35 | Ambiguous controls refused / 16 |
|---|---:|---:|---:|---:|
| Existing same-scale occurrence | 0 | 0 | 0 | 16 |
| Existing strict locator | 0 | 9 | 0 | 16 |
| Existing local comparison | 0 | 9 | 0 | 16 |
| Gray polarity correlation + edge distance | 26 | 14 | 0 | 16 |
| Canny template + edge distance | 29 | 13 | 2 | 16 |
| Absolute Sobel XY + edge distance | 28 | 12 | 4 | 16 |
| Candidate directional gradients + orientation/tiles | 25 | 11 | 3 | 16 |

No method returned a wrong box on a positive case. Existing same-scale input limits reject **all 42** positive query sizes; its zero is not a claim of degraded same-scale accuracy. The current strict locator and comparator abstained on all actual theme-altered images; their RGB alignment contract is a different problem. The independent research baselines use different OpenCV proposals with a common direct bidirectional Canny edge-distance witness. The candidate adds blurred gradient/Canny proposal union, polarity-invariant orientation evidence and tile coverage. This shares the direct Canny distance implementation, not a fully independent second verifier.

| Family (6 positives each) | Candidate | Gray polarity | Canny | Sobel |
|---|---:|---:|---:|---:|
| Bootstrap checkout | 0 | 0 | 0 | 0 |
| Pico preview | 3 | 2 | 3 | 3 |
| Python docs | 6 | 4 | 6 | 6 |
| Furo docs | 6 | 6 | 6 | 6 |
| mdBook docs | 6 | 6 | 6 | 6 |
| Material docs | 0 | 6 | 6 | 3 |
| Graphviz clusters | 4 | 2 | 2 | 4 |

Candidate matched 9/14 native dark, 9/14 shifted dark and 7/14 forced-color placements; gray polarity 10/14, 10/14 and 6/14. Candidate and Sobel recovered the two same-size reflow stress cases; gray and Canny one each. Sobel returned a region in one out-of-scope reflow case, which is not a correct same-size target match. All duplicate/periodic controls refused; that is not proof of uniqueness on other images.

The candidate recovered no Bootstrap or Material theme-altered target. At the literal Bootstrap boxes, nearly all light-query edges had a dark counterpart, but only 27–65% of the dark reference edges had a light counterpart (theme-dependent borders and control appearances). Literal Material code-region directed edge support was almost perfect, but the meaningful rendered code occupied one tile column; the frozen spread gate rejected it rather than treating a small text fragment as independent distributed layout evidence. Do not loosen these gates on this exposed set.

Most importantly, the candidate accepted **both hidden Graphviz cluster outlines and one clipped outline**. The SVG node and edge groups are siblings of the cluster group; they remain visible after the cluster group is hidden or clipped. Thus this is a genuine partial structural change, not wholesale removal of all region pixels. The three accepted controls changed 74.5%, 72.9% and 42.8% of the respective unaltered dark target pixels by more than five codes. In the clipped B cluster, 90.0% of query edges and 97.7% of reference edges still passed the one-pixel distance check. The matcher located remaining edge geometry, but would mislead a caller asking whether the complete region was retained. Canny accepted two of these Graphviz changes, Sobel two plus two Material changed controls. The gray polarity baseline had no returned negative/ambiguous control, but still missed 16/42 positives.

The candidate's literal-box witness passed 25/42; the independent direct Canny distance witness passed 31/42 at the known boxes. Candidate failures are therefore not simply missing proposals. Neither metric establishes unobserved content, full structural/pixel equivalence, semantic identity, provenance, accessibility or absence.

Median / maximum elapsed across 121 requests, one host, one OpenCV thread, including file decode: current same-scale 0.13/37ms (mostly pre-decode cap), strict locator 247/1059ms, comparator 238/665ms, gray 31/85ms, Canny 30/59ms, Sobel 51/104ms, candidate 86/276ms. These are machine-local measurements, not speed guarantees. Candidate failed the predeclared ≥80% positive, ≥60% per-source, zero changed-control returns and ≥10-point superiority gates. **No new API, default or version change.**

## Reproduce

Python 3.12.16, OpenCV 4.14.0.94, NumPy 2.5.5, Pillow 13.0.0, BeautifulSoup 4.15.0 (research acquisition only), sandboxed Chrome 156.0.8078.4, Playwright 1.64.1. Source acquisition uses explicitly listed public HTTP resources, never runtime networking. Graphviz consumes the inspected static graph source, not remote executable scripts. A changed publisher resource, missing font, browser version or render platform may invalidate reproducibility; the matcher checks all frozen input hashes.

```sh
D=benchmark/theme-region-evidence
python "$D/acquire.py" /tmp/raw
node "$D/capture.cjs" /tmp/raw /tmp/captures /path/to/playwright /path/to/chrome-headless-shell
python "$D/freeze.py" /tmp/captures /tmp/prepared
# Confirm freeze.json.gz matches the committed hash before any measurement.
python "$D/measure.py" /tmp/captures /tmp/prepared /tmp/results.jsonl
python "$D/summarize.py" /tmp/results.jsonl
python "$D/diagnose.py" /tmp/captures /tmp/prepared
```

Frozen manifest SHA-256: 72d25739ee9656f7b2d3fb26516ba3c29df51ec3c791dda0e8f9e949510bc89c. Candidate corrected implementation: 12151747d590d19c0f8f4a7ce6d285fb7cb80637a974a616fe4429afbc975ffe. Raw decompressed results SHA-256: 54fb6560d7a415cc05e840518e90449ae84ef1c815974dcefff414047c7a84f6.

Prefer DOM-based layout and accessibility checks when both pages are under the caller's control. Raster-only edge correspondence is incomplete, and this experiment does not improve the existing validated pixel or geometry operations.

A fresh browser capture reproduced all 98 DOM records and 92/98 exact raster hashes. Six Bootstrap screenshots differed by 20–44 pixels each, maximum channel delta one or two; all target crops were pixel-identical except 12 pixels in one out-of-scope reflow crop. The exact reproduction gate therefore did **not** pass. [Recapture receipt](recapture.json) and [checker](check_recapture.py) record this limitation. The original frozen results remain unchanged; the scorer rejects the changed screenshot hashes, rather than silently using them or rerunning against exposed cases.

[Verification](verification.json): all 1,434 current tests passed (13 existing warnings). Independent baseline and research wheels have byte-identical contents in all 46 members, including all 40 runtime members and metadata; different ZIP container hashes are expected. Fresh installed Python and CLI agreed on 51 actual calls across 17 selected frozen pairs and three existing operations; 102 MCP stdio calls returned the same payloads, including 51 strict schema checks. The first transport harness invocation used an incorrect compare flag, corrected to the existing documented compare-to option; the final run succeeded. See [installed checker](verify_installed.py). Historical code, examples, package version and previous results remain unchanged.
