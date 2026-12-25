# Can observed outline marks be paired with nearby text?
 
**Decision: do not release.** The existing outline detector misses crowded printed sections and misclassifies small radio circles. A word-based row fragment is sometimes more useful than a nearest OCR line, but the real combined results do not justify a new API. BlindSight stays at 0.23.0. No mark detector, OCR pass, dependency, runtime/default output or API has changed.

| Independent public source | Correct kind + location | Correct visible ink among matched | Exact first row + state: line baseline → words |
|---|---:|---:|---:|
| CDC technical blank questionnaire | 0/19 | — | 0 → 0 /19 |
| GAO blank questionnaire example | 6/6 | 6/6 | 0 → 5 /6 |
| USDA software request, three columns | 0/34 | — | 0 → 0 /34 |
| NIH actual screenshot | 13/18 | 13/13 | 5 → 5 /18 |
| Total | 19/77 | 19/19 | 5 → 10 /77 |

The candidate improved 6.49 percentage points (6.49% → 12.99%); the frozen gate required 10 points, at least three real sources with 60% coverage (only GAO qualifies), and positive average source improvement without the strongest source (0 points after removing GAO). All 10 exact first lines were complete single-line labels, 10/59 such real labels. Wrapped labels are not reconstructed. Every real mark+OCR result was produced by the installed package, not supplied oracle boxes/text.

- CDC and USDA: the unchanged geometry detector refused both busy crops with `proposal_limit`. OCR returned 102 and 212 words, respectively, but without measured outlines there was no candidate association. Raising the cap, tuning the detector or supplying manual coordinates would be a different study.
- NIH: all 18 controls were localized as boxes, but five visibly circular radio outlines were classified as squares. The frozen kind-aware localization gate counts these five as mismatches and their five emitted associations as false (the text is often actually on the same row). On 13 correctly typed marks all emitted ink labels matched the visible expectation. Actual OCR also read `University/college researcher` as `Universityicollege researcher`, and adjacent help links as `2`, `>` or `?`. Removing these based on known answers would overstate performance.
- GAO: the nearest-line baseline often retained the numbered/checkbox prefix; measured word fragments removed that outside text. Five of six were exactly correct. OCR still emitted `Nosteady employment` in place of `No steady employment`.
- The GAO lower yes/no grid and FDA ordinary bullet checklist yielded zero candidate associations, as did the two controlled no-right-label negatives. No confidently wrong ink state among correctly located/typed marks and no wrong-region association among correctly localized marks, but the five incorrect-kind NIH associations are not excused.

| Actual offline browser screenshot (controlled truth) | Exact first row + state: line baseline → words |
|---|---:|
| Native checkboxes | 3 → 6 /6 |
| Custom outlined squares | 3 → 6 /6 |
| Custom outlined circles | 0 → 5 /5 |
| Two columns | 6 → 8 /8 |
| Dense native controls | 5 → 5 /6 |
| Dark native controls | 0 → 0 /5 |
| Distracting table | 0 → 5 /5 |
| Left labels / no-label decorations (negatives) | 0 → 0 associations |

These are controlled browser captures, not independent real-world UI sources; the three required outline/circle/columns controls pass, but they cannot rescue the failed real gate. Actual browser pixels are screenshot inputs; DOM truth only grades. The candidate adds zero OCR calls, consumes the same capped observations and took at most 0.69 ms on this one machine; the prior whole extraction took 0.16–0.96 s. No general speed or accuracy claim.

## Reproduce

The [frozen protocol](PROTOCOL.md), [source URL, hashes and truth](manifest.json), [PDF generator](prepare.py), [local browser fixture generator](browser.cjs), and [candidate/baseline/scorer](measure.py) document the experiment. Source crops use public federal agency publications, no personal entries or actual submitted form records; original source rasters are not redistributed. Download the five exact PDFs in the manifest into a temporary source directory, verify SHA256, and use PyMuPDF 1.26.6, Pillow 13.0.0, Python 3.12.16, Tesseract 5.5.0, OpenCV 4.14.0.94 and NumPy 2.5.5. Browser setup: Google official Chrome for Testing headless shell 156.0.8078.4 archive SHA256 `c3e50596aef52c58f8fda3c6b3411c33d34c88b177b3ed1c2243359fd3b8ba20`, Playwright core 1.62.1 and DejaVu Sans. Run with the normal browser sandbox; the script aborts all network requests. These are research tooling, not runtime dependencies.

```sh
# From a source checkout. Use separate scratch directories.
mkdir -p /tmp/control-labels-frozen
CHROME_BIN=/path/to/chrome-headless-shell PLAYWRIGHT_MODULE=/path/to/playwright-core \
  node benchmark/control-labels/browser.cjs /tmp/control-labels-frozen
python benchmark/control-labels/prepare.py /tmp/control-labels-source /tmp/control-labels-frozen /tmp/control-labels-manifest.json
cmp /tmp/control-labels-manifest.json benchmark/control-labels/manifest.json
OMP_THREAD_LIMIT=1 OPENBLAS_NUM_THREADS=1 python benchmark/control-labels/measure.py \
  benchmark/control-labels/manifest.json /tmp/control-labels-frozen /tmp/control-labels-results.jsonl
```

The [full compressed JSONL](results.jsonl.gz) contains untouched actual OCR words/lines/extents, mark outputs, both association payloads and each graded case. [Summary](summary.json) includes raw archive and wheel hashes; timing fields vary. [Entry-point receipts](entrypoints.json) verify Python, CLI and actual MCP stdio agree on four representative cases, including an abstention. No source screenshot is claimed as a successful real marked-form interpretation. The clearest follow-up is separately testing the detector's resource cap and small-circle kind accuracy against new independently sourced mark-only truth; do not retune on this corpus to pass the present gate.

Verification: all 15 regenerated raster hashes and truth manifest matched exactly; all 15 complete actual replay records matched except timing. Full existing suite: 1,291 passed. Before/after wheel member paths and contents (41) match exactly, including metadata and RECORD; container timestamps differ. Exercised archive SHA256 is in summary.json; rebuilt archive SHA256 is `c5dcc4945bafe143b1edef20187204223b913447f764e5d37e8bbe0a1260924c`.
