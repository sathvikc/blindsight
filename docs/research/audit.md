# Branch inventory and benchmark audit

[Decision and milestones](README.md) · [Replication](experiments.md)

## What is on GitHub

Snapshot before creating the research ref, 2026-12-24 UTC. GitHub's branches and tags endpoints returned one and three records respectively on page 1, then zero on page 2 at 100/page. Git's full ref advertisement agreed. HEAD and the only live branch, `main`, were `b1d77c8895b145d71b052fdd1d9476ca1639ae5b`. No unmerged live branch to adopt. The tags below are annotated, shown by peeled commit. No claims about unreachable commits, unadvertised forks or private refs.

| Ref | Commit | Increment, goal and docs | Verification |
|---|---|---|---|
| [v0.1.0](https://github.com/sathvikc/blindsight/tree/v0.1.0) | `b83422326ed5edd9a4e52a88b978fb8394e24331` | 22 commits. Initial descriptor through accent colors, OCR reading order, symbolic regions, layout, CI, fixture guards, onboarding and architecture. Eleven examples and the revised badge. | 8 test files, 90 passed in 4.04 s |
| [v0.2.0](https://github.com/sathvikc/blindsight/tree/v0.2.0) | `13aceab4f6e6a3a6f615b03826c6609f1868a7b8` | 6 more. OpenCV <5, OCR recovery, ruled tables, MCP, README and showcase refresh including price table. No added grades. | 11 files, 124 passed in 11.94 s |
| [v0.3.0](https://github.com/sathvikc/blindsight/tree/v0.3.0) and main | `b1d77c8895b145d71b052fdd1d9476ca1639ae5b` | 7 more. Templates, project graph, opt-in plugin discovery, pipx instructions, changelog and release. Same benchmark. | 12 files, 134 passed in 14.61 s |

The branch history is linear, with 35 commits. Current CI targets Python 3.10 and 3.12 with headless OpenCV. All local tag runs here used 3.12 with the packaged OpenCV dependency. Git also advertised four historical PR heads. GitHub reports all merged. Each `git cherry` line was minus, and each head tree exactly matched the main commit shown. Across these refs there were 45 distinct commits and 35 trees. Test counts above are local runs on the corresponding release trees, not claims about historical CI.

| Historical branch | Head SHA | Patches already present | Unique work remaining |
|---|---|---|---|
| [#1 new-changes](https://github.com/sathvikc/blindsight/pull/1) | `a58aab59a6448ba875582d7c049170ae2bfd2f62` | 1 → `b834223`. CLAUDE, AGENTS, architecture and logo. No new test or score. | None |
| [#2 next-changes](https://github.com/sathvikc/blindsight/pull/2) | `2e28df2792b3630022fb8f405a5598a116446853` | 5 → `bc65a84`, `953ac9a`, `ed57d93`, `016a95d`, `606c0a5`. Pin, recover text, recover grids, expose stdio, document. Added hard OCR, tables and MCP suites and new fixtures. Existing badge unchanged. | None |
| [#3 add-plugin](https://github.com/sathvikc/blindsight/pull/3) | `6c379befb725cdff236415fd2d8b6d977d9fa907` | 3 → `7361c9a`, `f837606`, `27a42a7`. Extension contract, plugin tests, pipx/docs and graph refresh. No new measurement. | None |
| [#4 release/v0.3.0](https://github.com/sathvikc/blindsight/pull/4) | `d2b5daf8356da3f823acb86484e43d7df523739e` | 1 → `b1d77c8`. Two version strings and changelog. No extractor, test or benchmark delta. | None |

Earlier history matters. `62c8861` established the baseline. `1e2f2f5` through `457e3ab` developed the examples, color names, license and packaging. `515f70b` and `af11ad8` added the scored loop and results. `851c59f` and `6847afb` changed extraction **and scores**. `00e6fbf` and `e0b8f6e` introduced region geometry and gradients. `cd7cb9b` through `ff59b65` added and hardened layout, relation thresholds, noise rejection, randomized families, CI, contract tests and fixture checks. `f810ebe` fixed packet question rendering and revised the headline. `0146072` and #1 brought in instructions. After v0.1, #2 led to v0.2, then `c543e10`, `9825ed2` and `9bd3a94` added templates and graph tooling before #3 and #4. Preserve the threshold rationale and negative controls when trying new segmenters.

Recheck against the fixed base, even after new branches appear.

```bash
git ls-remote origin
for endpoint in branches tags; do
  for page in 1 2; do
    curl -fsS "https://api.github.com/repos/sathvikc/blindsight/$endpoint?per_page=100&page=$page"
  done
done
curl -fsS 'https://api.github.com/repos/sathvikc/blindsight/pulls?state=all&per_page=100'
git fetch origin 'refs/pull/*/head:refs/research/pr/*'
git log --graph --oneline --decorate b1d77c8
git log -p b1d77c8 -- benchmark/scorecard.csv
for pair in '1 b834223' '2 606c0a5' '3 27a42a7' '4 b1d77c8'; do
  set -- $pair
  git cherry b1d77c8 refs/research/pr/$1
  git diff --exit-code "$2" refs/research/pr/$1
done
```

## What the 93% vs 94% measures

[README](../../README.md) attributes a single pass to GPT-5 mini with descriptor versus real image. The [worksheet](../../benchmark/test_sheet.md) describes manual paired answers and grades with correct answers visible to the grader. [Packets](../../benchmark/run_benchmark.py) tell the descriptor reader to abstain if insufficient. No pinned snapshot, decoding settings, raw answers, matched image prompt, detail setting, usage, independent adjudications or abstention flags establish the actual run. No inference service was called here. We reproduced the **arithmetic** only.

The [36 graded pairs](../../benchmark/scorecard.csv) match the question, answer, class and index in [ground truth](../../benchmark/ground_truth.json). Eleven showcase images contain 27 “factual” and nine “perceptual” questions. Below is a new descriptive grouping of the factual rows by primary task, using one-based data rows excluding the CSV header.

| Group | Rows | Descriptor points | Image points |
|---|---|---:|---:|
| Text, receipt fields, titles, menus, wordmarks and text presence | 1–4, 9, 12, 13, 16, 17, 20, 29, 34 | 11/12 | 11.5/12 |
| Code presence, type and payload | 5–8 | 4/4 | 3/4 |
| Chart count and ordering | 10, 11 | 2/2 | 2/2 |
| Color or location-specific color | 14, 19, 22, 24, 28, 31 | 5/6 | 6/6 |
| People or face counts | 23, 32, 35 | 3/3 | 3/3 |
| All factual | | 25/27 = 92.59% | 25.5/27 = 94.44% |

- The descriptor has 24 full, two half and one zero. The control has 25 full, one half and one zero. Exact full-credit rates are 88.9% and 92.6%. Only four pairs differ. One QR payload win offsets three half-point losses. Excluding that QR image changes the gap from −1.85 to −6 percentage points (23/25 vs 24.5/25). Excluding only the QR-value question gives 24/26 vs 25.5/26, a gap of −5.77 percentage points.
- [audit.py](audit.py) resamples 11 images with replacement 20,000 times (seed 17), preserving all question pairs and taking the pooled factual mean difference each time. Empirical 2.5th–97.5th percentiles span **−10.7 to +8.7 percentage points**. This is a sensitivity check on a small selected set. It cannot establish equivalence, handle selection bias or measure run-to-run model variation.
- Perceptual scores are 1/9 vs 9/9. The class includes a toggle, an emblem, expression and scene interpretations. Some “factual” items also require perception, including counting people, reading a color behind a button and inferring a chart label. A zero conflates wrong and abstained. No evidence that the model reliably defers.
- The initial descriptor sum was 21.5/27. The two logo colors gained a combined 1 point at `851c59f`, chart count and menu gained 1.5 at `6847afb`, and chart maximum gained 1 at `f810ebe`. These are development examples. The [chart](../../examples/results/bar_chart.descriptor.txt) gives bar heights but the last label is `?`. The [barcode](../../examples/results/barcode.descriptor.txt) has the digits in OCR with no code decoded. Source names such as `qr_code.png` and `blindsight_logo.png` also reveal answers. Separate direct measurement from downstream inference.
- [score.py](../../benchmark/score.py) accepts arbitrary floats, skips invalid or missing cells independently and maps unknown classes to factual. Its final “roughly half” claim is hardcoded. The committed rows are complete, but the scorer does not enforce pairing. The worksheet still contains older descriptors. The [current example questions](../../examples/questions.json) add four price-table items absent from the CSV. No dedicated graded grid, metadata, shape-class or crop set. Do not regenerate the tracked worksheet/CSV in place.

## What the 32% measures

Counts from committed text with `o200k_base`, including the source and formatting. The cache at `f810ebe` reconstructs the historical claim. Dimensions for that recount come from descriptor headers. The current token script also confirmed the 12-image totals using file dimensions and cached text.

| Cache | Descriptor | Characters/4 fallback | Whole text packets | Script tile / area estimates | Script savings | 32 px patch scenario |
|---|---:|---:|---:|---:|---:|---:|
| `f810ebe`, graded 11 | 4,476 | 3,398 | 5,451 | 6,545 / 7,288 | 31.6% | 6,527 |
| v0.3, graded 11 | 4,543 | 3,453 | 5,518 | 6,545 / 7,288 | 30.6% | 6,527 |
| v0.3, all 12 | 5,109 | 3,886 | 6,181 | 6,970 / 7,587 | 26.7% | 6,808 |

[The script](../../benchmark/token_savings.py) uses 85 + 170 per 512 tile after its resize rule and a second vendor's approximate area/750. Totals use the minimum **of two totals**. Per-image rows use individual minima, which sum to 5,685 on the 12, yielding only 10.1% if mixed that way. Neither is a fixed model price. Without tiktoken the fallback would suggest 44.2% on the same 12. The 12-image cache costs more than the cheaper row estimate on six, including QR (359 vs 173), barcode (358 vs 196) and price table (566 vs 299).

The [OpenAI image guide](https://developers.openai.com/api/docs/guides/images-vision) associates the tile constants with other models and lists GPT-5 mini at a 1.2 patch multiplier. The last column models native-size `ceil(1.2 × ceil(w/32) × ceil(h/32))` on these small inputs only. It implies 25.0% less for current descriptors alone. It cannot reconstruct historical usage. [Claude's guide](https://platform.claude.com/docs/en/build-with-claude/vision-coordinates) describes 28 px patches and model-specific limits. Text encodings differ too. Packet counts include questions and instructions, so comparing them directly to images without matching prompts would bias the result.

**Next evaluation.** Freeze anonymous source IDs, input rights, versions, splits by template/source, expected evidence and scoring rules. Require paired unique IDs, allowed labels, finite grades and explicit abstain, wrong and unavailable states. Run local exact extraction metrics first. If separately authorized, compare same-snapshot text and image conditions with identical tasks, instructions, detail, tool permissions, randomized order, repeated runs, recorded outputs and blinded graders. Include OCR-only, module-only, full, crop and image controls. Report per-class accuracy, coverage, error among answered, macro and pooled scores, paired image-level intervals and negative rates. Compare actual complete requests including tool schemas, duplicate turns, crop calls, fallback images, outputs, caching, CPU time and cost per correct answer. Retire the badge as a release gate until those records exist.
