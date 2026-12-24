# Connected-surface UI links

A narrow correction to a specific error: a large L-shaped header/rail
component can surround unrelated content box coordinates. Version 0.6.1 used
a containing rectangle, so even text on the other side of the page could
appear to belong to that rail. The first broad rectangle filter
([previous experiment](../ui/DECISION.md)) removed valid links and was not
shipped. This experiment uses existing segmentation pixels, only for large,
sparse enclosing regions. It does not change OCR, segmentation outputs,
baseline labels, or the meaning of existing settings.

**Decision: accept the narrow fix.** The independent fresh confirmation
contains six clearly wrong earlier claims, all removed while preserving
verified valid associations and unchanged ambiguous claims. Not all links
can be verified: the result is not a general UI parser, and the experiment
does not establish that every output on ordinary screenshots is correct.

## Reproducible data

- Exposed development: all 24 previous fictional browser screenshots
  (including the old confirmation set). [Replay](development.jsonl) uses
  archived OCR/region JSON; actual segmentation masks are recomputed from
  the exact old pixels. Connected-surface scoring now detects the previous
  rejected candidate's valid-label loss.
- Fresh confirmation: 16 distinct fictional HTML/CSS Chromium screenshots
  (eight families, two viewport/palette variants each). Left/right rails,
  U-shaped frames, controls, forms, cards, dialogues, and flat negatives.
  No uploads, real accounts, live services, or external assets. Browser and
  local embedded font hashes, word boxes, panel geometry, and exact PNG
  SHA256 hashes are in [manifest](manifest.json). Geometry comes from DOM
  rectangles, not OCR or the candidate. Images are generated locally, not
  checked in.
- [Protocol](protocol.md) defines how contiguous same-color rectangles are
  grouped and how claims/recall are scored, with ambiguity explicitly counted.
  [Decision freeze](DECISION.md) defines the candidate and acceptance rules.

## Results

| Measurement | Exact 0.6.1 | Candidate |
|---|---:|---:|
| Exposed 24-image replay: valid label IDs | 64 / 156 | 64 / 156 |
| Exposed correct links | 53 | 53 |
| Exposed wrong links | 5 | 2 |
| Exposed ambiguous links | 59 | 57 |
| Fresh 16-image set: valid label IDs | 25 / 106 | 25 / 106 |
| Fresh correct links | 23 | 23 |
| Fresh wrong links | 6 | 0 |
| Fresh ambiguous links | 31 | 31 |
| Fresh total links | 60 | 54 |
| Fresh matched connected groups | 40 / 48 | 40 / 48 |

All 16 comparisons had identical OCR, regions, colors and structure payloads.
Both flat controls had no text or layout links. Every previously verified
valid label ID remained on its original image. The fresh OCR itself did not
improve, and the strict label recall remains low (25/106). Forms and controls
in particular still have many unresolved associations. Ambiguous does not mean
wrong or correct; it means the annotation or OCR is insufficient.

Every suppressed fresh link was visually inspected against its actual
screenshot and DOM labels:

| Image | Suppressed claim | Observed issue |
|---|---|---|
| fresh-left-0 | Dispatch Report | Rail label and page heading are separate |
| fresh-left-0 | Quartz 39 cases | Rail label and card text are separate |
| fresh-right-0 | Notice | Heading on main page, not right rail |
| fresh-right-1 | Roster | Heading on main page, not right rail |
| fresh-u-0 | Port Summary | Rail label and content heading are separate |
| fresh-u-0 | eget 39 cases | Damaged OCR of Agate plus separate card text |

No legitimate link suppressed on those fresh cases. This is not evidence that
the threshold cannot suppress legitimate links on other images. In particular
thin text, irregular shapes, quantization, small controls and merged OCR can
still lead to missed or ambiguous associations. The absence of a link is not
evidence of absence. No claim of semantic roles, visual identity, model
accuracy, performance improvement or cost savings.

The sequential fresh run on the shared Linux CPU had median wall times
723.04 ms before / 755.975 ms candidate (full extraction, not isolated layout).
The stages ran at different times; no timing guarantee or speed conclusion.
See [raw baseline](confirm-before.jsonl), [raw candidate](confirm-candidate.jsonl),
and [per-image rows](results.csv).

## Reproduce

From the repository checkout, with Playwright 1.62.1 and Chromium
143.0.7499.0, the manifest's exact font and browser bytes, and the listed
Python dependencies:

```sh
CHROMIUM=/path/to/chromium node benchmark/ui-occupancy/generate.mjs /tmp/ui-fresh
cmp /tmp/ui-fresh/manifest.json benchmark/ui-occupancy/manifest.json
python benchmark/ui-occupancy/measure.py --repo /path/to/exact-0.6.1 \
  --fixtures /tmp/ui-fresh --manifest benchmark/ui-occupancy/manifest.json \
  --out /tmp/before.jsonl
python benchmark/ui-occupancy/measure.py --repo . \
  --fixtures /tmp/ui-fresh --manifest benchmark/ui-occupancy/manifest.json \
  --out /tmp/candidate.jsonl
python benchmark/ui-occupancy/recount.py
```

The recount reads committed observations and does not require a browser.
The fixture generator blocks all outside requests. If your Chromium or fonts
differ, pixels may differ; the measurement command refuses mismatched hashes.
The baseline is verified remote tree `ff047dffab80cd4e65e7f06b0b1e680632658038`
at `3b5216c1807296e0fe154a7d34cbdb16ab4fad10`. Candidate runtime/decision were
locally committed before extracting confirmation as
`59920f737d7c1c677df4aa031a2c42f1cd88d597` (tree
`410dd586fce5c4252e4a443d8c750c12aa7ad995`). One replay-loop variable was
fixed before confirmation (no runtime changes); exact pre-extraction local
commit `df1bec69aafc381f751d285ca490fafed7e394d9`, tree
`4e21cb757aecde75fc0d9585b0e68c051d3fd578`. Those are local chronology
records, not independently witnessed timestamps. Subsequent version bump
and documentation do not change the frozen algorithm. Measurement JSON
records Python, OpenCV, Pillow, NumPy and Tesseract versions.

## Verification

- All 206 source tests passed (Python 3.12.16, OpenCV 4.14.0, Pillow
  13.0.0, NumPy 2.5.5, Tesseract 5.5.0). Two added focused tests exercise
  retained valid rail labels, suppressed cross-surface lines and mask/region
  alignment.
- A byte-identical repeat rendering of the full 16-image manifest confirmed
  all PNG hashes in this environment.
- The local 0.6.2 wheel was built offline from existing dependencies and
  installed into an isolated directory. Installed Python API, CLI and MCP
  returned the exact frozen module payload for fresh-left-0; all 24 shipped
  Python files matched the source and installed wheel. Wheel SHA256:
  `b95fde65ba7a523218f92316ac80983ff66ee677640b1d830f2ef7fef2afc706`.
  No new dependencies, public API parameters or package publication.
