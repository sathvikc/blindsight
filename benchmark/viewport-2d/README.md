# Two-axis viewport overlap: rejected

BlindSight measures vertical movement between same-size local rasters. Transposing the images can test pure horizontal movement, not diagonal movement. This experiment tests a bounded two-axis generalization on actual browser captures.

**Do not release it.** The candidate recovered 18/36 exact moving offsets, including 10/24 diagonals that the existing vertical and transposed baselines could not recover. It made no wrong moving claim. But the strongest safe independent baseline recovered 19/36, and none of the six sticky/fixed-layout pairs worked. The frozen accuracy and source-diversity gates failed. Version 0.27.0 and the existing vertical API stay unchanged.

## Real captures

82 original sandboxed Chrome for Testing 159.0.8154.112 captures (640×480, DPR1) of six separately authored assets, plus one controlled 620×460 crop (83 total rasters):

- NOAA NCEI daily weather records and USGS Earthquake Catalog records, rendered as wide scrollable tables.
- Requests v2.32.3 and jQuery v3.7.1 source files, rendered as scrollable unwrapped code with line numbers.
- USGS National Map base-layer graphic and a NASA solar-system poster, rendered as pannable images.

These are actual browser renders of public-source content in a controlled local viewer, **not screenshots of the original websites or editors**. Tables and code display a bounded leading excerpt; images preserve aspect ratio. Exact URLs, rights, sizes and byte hashes are recorded in [sources.json](sources.json); none of those URLs or hashes overlap earlier committed benchmark files. Agencies and institutions overlap with older studies. This is a small lawful convenience sample, not a random population. No source bytes or screenshots are redistributed.

The [freeze](freeze.json) records browser scroll coordinates, viewport dimensions, literal overlap boxes and PNG hashes before matching. The second capture run reproduced all 82 browser captures and the controlled crop (83 raster hashes). The frozen protocol's shorthand count of 83 screenshots includes that crop; its original text and hash are preserved. There are six moving pairs per source, six unchanged repeats, six no-overlap browser movements, three unrelated-source pairs, one controlled periodic repeat of a genuine raster fragment, one changed fixed toolbar without movement, and one incompatible crop size. The sticky table uses CSS sticky header/column; code and graphics use fixed toolbar and left panel.

No external request was permitted during capture, and no remote scripts or source code were executed. The [capture receipt](capture-receipt.json) pins browser and dependency versions and the actual official Chrome archive hash.

## Method and results

[Protocol](PROTOCOL.md), [candidate](candidate.py), [strong baselines and scorer](run.py), [summary](summary.json), [per-pair evidence](results.json.gz), [literal-offset diagnostics](diagnostic.json.gz). Frozen SHA-256: cca19dbd104d1a81c49b2e88b45968a9ecb317ccc8da22bb611e2a00b4ebcf48; candidate f7026b3601f19ebfe5266fa12a1c886038db535ef476d35d092cacb1fcdd06dc. No method or threshold was tuned against these results.

Positive dx/dy describes matching content left/up in the second image. Propose offsets with bounded 2D OpenCV template correlation of moving informative patches; verify full-color corresponding tiles. Same-screen-coordinate RGB witnesses may exclude fixed-looking tiles. Require spatial support in both directions, at least 80% eligible matches, eight matching tiles and 3.5% matched overlap area. Refuse competing supported offsets separated by more than one pixel on either axis. The eight focused tests check signed half-open boxes, actual RGB sample rectangles, repeated ambiguity and dimension/identity refusals.

Independent proposals use zero-padded phase correlation with intensity and gradient representations and reciprocal SIFT feature translation votes. Both use the same moving-tile verifier, isolating the proposal mechanism rather than independently validating the shared verifier. The union verifies up to 64 offsets versus the candidate's cap of 32. Transposed vertical is a benchmark-only use of the existing search, not a public operation.

| Source (6 each) | Candidate exact | Existing vertical | Transposed vertical | Phase+SIFT union exact |
|---|---:|---:|---:|---:|
| NOAA weather | 0 | 0 | 2 | 1 |
| USGS earthquake | 5 | 0 | 2 | 5 |
| Requests source | 5 | 0 | 2 | 5 |
| jQuery source | 3 | 0 | 2 | 3 |
| USGS map | 5 | 0 | 2 | 5 |
| NASA solar poster | 0 | 0 | 0 | 0 |
| **Total** | **18/36** | **0/36** | **10/36** | **19/36** |

| Motion type (6 each) | Candidate | Safe union |
|---|---:|---:|
| Horizontal forward | 4 | 5 |
| Horizontal reverse | 4 | 4 |
| Diagonal forward | 4 | 4 |
| Diagonal reverse | 3 | 3 |
| Larger diagonal | 3 | 3 |
| Sticky/fixed diagonal | 0 | 0 |

All verified methods returned identity on six unchanged repeats and refused all 12 other negative controls. SIFT alone recovered 21/36 but made one wrong moving claim: NOAA diagonal [170,10] instead of [170,150]. Verified phase alone recovered 19/36 without wrong moving claims. Ordinary unverified phase correlation gave a correct raw integer estimate in 24/36 cases, but returned nonzero offsets on nine negative cases. Each accepted candidate returned exact literal half-open overlap boxes; matching informative tile area was 25.6–100% of geometric overlap.

## What fails

- **Repeated table values.** All five plain NOAA motions had exact 100% RGB agreement at the literal overlap. But at +190px horizontal motion, alternate [190,-70] and [190,70] overlaps were still 91.41% exact and met the selective tile rule. The candidate correctly refused to choose among supported alternatives. It also refused the sticky pair at the proposal cap. A future exact-RGB discrimination experiment would need fresh confirmation cases, not tuning against these exposed results.
- **Sparse texture.** All six NASA poster cases abstained. Five plain overlaps were exactly equal, while the true-offset verifier had only 0–5 informative matched tiles. Smooth regions do not establish a unique displacement.
- **Sticky and partially moving content.** All six sticky pairs failed the true-offset witness gate. Overall exact RGB overlap was 54.85–74.04%. A fixed element moving only along one axis may not produce a same-screen exclusion. The method cannot identify what belongs to a scroll container.
- **Code whitespace.** Two jQuery diagonal cases had exact literal overlap but insufficient spatial witness spread.

Of 18 missed moving pairs, five had ambiguous offsets, eight insufficient evidence, four no proposal and one hit the candidate cap. The post-trial diagnostic evaluates literal offsets to explain failures and independently recomputes sampled RGB witnesses; the matcher never sees the literal offset. No semantic identity, actual scroll action, complete overlap equality, stitching or hidden content is established.

The gate required at least 30/36 exact, 3/6 per source, 20/24 diagonal cases, no wrong/false alignments and meaningful advantage over independent proposals. It failed: 18/36, two families at zero, 10/24 diagonals and one fewer exact than the safe union. No threshold change. Median candidate processing 0.200s, max 0.632s (excluding decode); combined phase/SIFT/union 1.171s median, max 3.544s (three separate verification passes, not equivalent single-method cost); existing vertical public call including decode 0.080s median. Machine-local timings only.

## Compatibility and reproduction

All 1,430 package tests passed (13 existing warnings), plus eight focused research tests. Fresh baseline and candidate wheels had identical bytes in all 45 members. [Core parity](core-parity.json): 35 previous mapping and 24 retention results over four modes (236 exact objects), eight archived image payloads and 77 exact tool reply pairs. Actual installed [viewport parity](viewport-parity.json): all 54 new pairs returned exact baseline/candidate MCP objects; the historical USWDS +240px screenshot example retained 118/133 matching tiles and six excluded fixed tiles, with Python/CLI/MCP exact. No production file, package version or default changed.

Download exact source bytes from sources.json into /tmp/raw/<id>.src and obtain the pinned official Chrome archive in capture-receipt.json. A changed source rendition or platform font may alter hashes; the freeze check rejects such changes. Use Python 3.12 and the dependency versions in the receipt. Run:

    study=benchmark/viewport-2d
    python "$study/capture.py" /tmp/raw /tmp/screens /path/chrome-headless-shell
    PYTHONPATH=. python "$study/run.py" /tmp/screens /tmp/results
    PYTHONPATH=. python "$study/diagnose.py" /tmp/screens /tmp/results/results.json /tmp/diagnostic.json
    PYTHONPATH=. python -m pytest "$study/test_candidate.py" -q
    python -m pytest tests/ -q

The research-only candidate is not a public API. No release is proposed.
