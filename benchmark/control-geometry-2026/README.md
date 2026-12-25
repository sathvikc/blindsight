# Dense forms and tiny outline geometry

**Decision: reject the combined candidate.** It recovered a crowded scanned form and a dense controlled screenshot, corrected small drawn rings, and eliminated a new glyph false positive. It failed the independent-source gate and seriously regressed previously correct small antialiased squares. Runtime stays at 0.23.0. Neither change is shipped.

| Independent public source | Current exact location + kind + ink | Candidate |
|---|---:|---:|
| APHIS technical blank questionnaire (digital PDF) | 7/16 | 7/16 |
| NIOSH authentic historical scanned checklist | 0/16 | 16/16 |
| GAO historical blank questionnaire scan | 4/5 | 4/5 |
| CMS original embedded screenshot | 0/24 | 0/24 |
| VA original embedded screenshot | 13/24 | 13/24 |
| SAMHSA printed examples, two correlated crops | 9/16 | 9/16 |
| Total | 33/101 (32.7%) | 49/101 (48.5%) |

The real gain of 15.84 points exceeds the 10-point threshold, but all 16 new real matches came from one source. Removing NIOSH leaves **zero improvement**. Only two of six source groups reach 70% exact, not the required three. No new extra geometry, wrong kind or wrong confident state on these public positives. The two actual public negative crops have no detections; APHIS's text crop changed from bounded refusal to none. This is visible outline and interior ink measurement, not inferred selection or a completed form.

## Controlled evidence and the regression

| Controlled actual browser screenshot | Current exact | Candidate |
|---|---:|---:|
| 8 px squares | 8/8 | 8/8 |
| 10 px circles | 0/8 (all wrong kind) | 8/8 |
| 12 px circles | 8/8 | 8/8 |
| 14 px squares | 8/8 | 8/8 |
| 13 px mixed columns | 16/16 | 16/16 |
| Dense 72-control form | 0/72 (proposal limit) | 72/72 |
| Larger circles | 12/12 | 12/12 |
| Native controls | 10/10 | 10/10 |
| Pale circles | 5/8 | 5/8 |
| Dark controls | 0/8 | 0/8 |
| Total | 67/158 | 147/158 |

The new negative glyph list produced six spurious outlines in the current detector, none in the candidate. All eight controlled negatives (including grid, solid bullets, chart, unrelated icon row, rotated and partial outlines, dense text) had zero candidate detections. This proves only these controlled cases.

Prior exposed regressions are decisive. The original 0.14 confirmation corpus score under current 0.23.0 was 276/288 supported states, dropping to **174/288**: 51 formerly correct marks lost on each of the same NPS blank and controlled-added-ink images (54/54 → 3/54 each). These two images share one source. The prior 0.14 original dev/challenge and 0.14.1 follow-up dev/confirmation payloads stayed unchanged; all prior negative controls remain clear.

The prior 0.23 failed label study is also regression-only: CDC 0/19 → 19/19 and USDA 0/34 → 31/34 exact mark geometry/kind/state; NIH corrected all five real tiny radio circles but lost six formerly correct lower checkboxes (13/18 → 12/18, exact marks). No attempt to rerun label association. These gains are not fresh confirmation.

After the frozen gate failed, two fixed ablations isolated the causes. Proposal-only recovers the NIOSH scan, dense form, prior CDC and USDA cases; it retains all 108 former NPS correct results, but leaves the tiny circle and glyph issues. Corner-only fixes the eight drawn 10px circles, the five prior NIH circles, and six glyph extras, but loses 102 prior NPS and six prior NIH square outputs. It does not address proposal-limit cases. This is why combining the changes is unsafe; do not treat the proposal-only ablation as an accepted release either.

## Why remaining marks are missed

The candidate's actual proposals overlapping manually annotated misses were inspected after scoring, not supplied to detection. APHIS: all nine missed marks had nearby proposals; only two had any geometry passing before grouping, with most rejections caused by close text in the right strip or printed item numbers in the left halo. GAO's one remaining miss likewise failed close-stroke checks. VA: all 11 misses had nearby proposals, eight had a valid geometry before dedup/repeated-group filtering; horizontal groups and isolated marks are a distinct scope problem. CMS: 19/24 misses had nearby proposals, none valid; faint border/shape, radial and halo witnesses failed. SAMHSA's two missing circles had left-halo rejections; all five missed squares failed right-stroke/quiet-edge checks. These are actual guard traces, not a claim that relaxing those checks would be safe.

The candidate prefilters only impossible coarse witnesses under the maximum possible background luma, then retains the existing expensive validation cap; it indexes strip pairs by both x and feasible y before the existing check cap. For small ambiguous shapes, the experimental direct corner test required outer L support; that turned out too strict for antialiased squares. On this machine maximum full mark-module extraction time was 0.529 s current and 0.340 s candidate, peak process RSS 197,808 vs 198,052 KiB. Cases previously refused can take longer (NIOSH 0.087 → 0.315 s; controlled dense 0.102 → 0.303 s); no general time/memory or accuracy claim.

Next research: freeze another new independent dense-form corpus and test **proposal-only** separately before considering small-shape discrimination. For annotation only, official blank fillable forms may provide widget rectangles via PyMuPDF after checking the actual paths against visible marks; confirm shape and visible state independently. [CommonForms](https://arxiv.org/abs/2509.16506) uses PDF fillable-element annotations and a pooled choice-button type; it is a possible localization research lead, not proof of visible square/circle kind, mark state, permissible source licensing or a reason to add a trained model. Test close-text separation and horizontal grouping independently, not with thresholds tuned to these exposed cases.

## Reproduce

The [frozen protocol](PROTOCOL.md), [manifest](manifest.json) (sources/rights, SHA256, exact crops/annotations), [browser generator](browser.cjs), [preparer](prepare.py), [quarantined candidate patch](candidate.patch) and [scorer](measure.py) record the exact experiment. Public sources are blank or published examples; no submitted personal record or source screenshot is redistributed. Use Python 3.12, Pillow 13.0.0, OpenCV 4.14.0.94, NumPy 2.5.5, PyMuPDF 1.26.6 for fixture rendering only, DejaVu Sans; official sandboxed Chrome for Testing headless shell 156.0.8078.4 archive SHA256 `c3e50596aef52c58f8fda3c6b3411c33d34c88b177b3ed1c2243359fd3b8ba20`, Playwright core 1.62.1. Browser control truth is used only for grading; all requests are aborted.

```sh
mkdir -p /tmp/mark-cases
CHROME_BIN=/path/to/chrome-headless-shell PLAYWRIGHT_MODULE=/path/to/playwright-core \
  node benchmark/control-geometry-2026/browser.cjs /tmp/mark-cases
python benchmark/control-geometry-2026/prepare.py /tmp/exact-public-pdfs /tmp/mark-cases /tmp/mark-manifest.json
cmp /tmp/mark-manifest.json benchmark/control-geometry-2026/manifest.json
# Install the unchanged wheel in one isolated prefix. In a separate disposable
# checkout apply candidate.patch, then build/install another wheel. Never apply
# this failed patch to the production branch. Run the scorer from outside the
# source checkout with each installed prefix on PYTHONPATH.
OMP_THREAD_LIMIT=1 OPENBLAS_NUM_THREADS=1 python /path/to/measure.py /path/to/manifest.json /tmp/mark-cases /tmp/results.jsonl
```

[Confirmation archive](confirmation.json.gz) is a gzipped JSON object containing the exact two original JSONL strings; [diagnostics archive](diagnostics.json.gz) contains the exact ablation/guard-trace files from [diagnose.py](diagnose.py) and [regression_ablation.py](regression_ablation.py). [Historical regression archive](prior-regressions.json.gz) retains old/candidate detector payloads and grades from the prior original/follow-up scorer plus the 15 prior mark-only JSONL results, omitting the duplicated generic contour baseline. [Summary](summary.json) includes archive hashes, per-case grades, prior losses and installed entrypoint receipts. All 27 fresh regenerated raster hashes and both complete 27-record replay outputs matched exactly except timing/RSS; both prior historical manifests and the prior 15-case manifest regenerated exactly. Existing full suite on restored runtime: 1,291 passed. Both separately installed wheels (current and experimental) gave identical Python/CLI/actual MCP stdio JSON on five representative cases each. Restored final 0.23.0 wheel matches all 41 baseline member paths and contents, including metadata and RECORD; archive timestamps differ. No runtime, dependency, version, default output, documentation contract or release change.
