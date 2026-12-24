# Browser UI screenshots

How much of a real rendered interface can Blindsight describe using OCR,
coloured regions and geometry alone?

**Result:** the main and current extractors have identical measured UI
scores on this corpus. A proposed layout change removes misleading links,
but also removes valid ones. We rejected it. The library remains 0.6.1.

## Corpus and measurement

24 original, fictional self-contained HTML/CSS interfaces captured in real
Chromium 143.0.7499.0, 12 development and 12 confirmation screenshots.
Six families (dashboard, form, toolbar, cards, modal dialog, blank screen)
each have a large and small viewport, two themes and two base font sizes.
Confirmation uses distinct palettes, dimensions and labels, but the same
underlying layout families. No user screenshots, real accounts, network
requests, external assets, or model calls. The DejaVu regular and bold fonts
are embedded from local files; browser/font hashes and screenshot hashes
are in [manifest.json](manifest.json). Source and screenshot manifest were
frozen before development extraction. The candidate and decision were
recorded before decoding confirmation (see [DECISION.md](DECISION.md)).

The visible text and exact DOM rectangles come from the browser, never
from Blindsight. Bounds are normalized to image width/height. We score four
separate things:

- Words: case-sensitive literal text and one-to-one OCR centre within the
  browser word rectangle plus 3 pixels each axis. Unmatched predictions
  may be mistakes or unrecognized splits, not all hallucinations.
- Marked panel regions: one-to-one predicted rectangle overlap
  (intersection/union at least .65) and Euclidean RGB distance at most 50
  on an 8-bit scale. Unmatched output is not automatically false: the
  segmentation includes backgrounds and other visible areas not in the
  selected DOM panel annotations.
- Links: a distinct exact DOM label linked to a uniquely named/positioned
  predicted region matched to its DOM panel counts as correct. Missing
  associations, wrong matches to other annotated panels, and ambiguous
  outputs are separate. Background-only or unresolvable colour/position
  links are ambiguous, not automatically false. This strict score cannot
  fully adjudicate merged lines or connected same-colour panels.
- Relative positions: among words on distinct labels in the same marked
  panel, compare the direction along the greater pixel separation (at least
  8 pixels). Count eligible pairs separately from pairs with both endpoints
  recognized. This is geometry, not semantic reading order.

## Confirmation (12 images)

| Family | Words exact / expected (unmatched output) | Panels matched / expected (unmatched output) | Label links exact / expected | Links ambiguous (of emitted) | Correct position pairs / observed / eligible |
|---|---:|---:|---:|---:|---:|
| Dashboard | 16/28 (3) | 5/10 (4) | 4/20 | 6/10 | 8/8/16 |
| Form | 14/18 (2) | 4/6 (12) | 0/16 | 14/14 | 15/15/22 |
| Toolbar | 14/18 (0) | 7/10 (2) | 0/16 | 11/11 | 5/5/8 |
| Cards | 22/22 (0) | 8/8 (2) | 11/16 | 4/15 | 12/12/12 |
| Dialog | 12/14 (0) | 5/6 (2) | 8/10 | 0/8 | 14/14/14 |
| Empty | 0/0 (0) | 0/0 (2¹) | 0/0 | 0/0 | 0/0/0 |
| **Total** | **78/100 (5)** | **29/40 (24)** | **23/78** | **35/58** | **54/54/72** |

¹ One actual uniform background region on each blank screen, not a false
panel. Both blank screens had zero OCR text and zero links on every version.
Strict wrong links = 0, **but this is not a zero-error claim**.

These are the same observed strict counts for original main 0.3.0
(`b1d77c8895b145d71b052fdd1d9476ca1639ae5b`) and current 0.6.1
(`b9e6bdc45fd41880206cd4dc198e12398a1a678c`). Development scores for both:
80/100 positioned words, 31/40 matched panels, 14/78 exact links, 45/59
ambiguous links, 61/61/72 position pairs. The candidate preserved all these
exact counts and reduced ambiguous links by six on each split. No measured
gain in exact coverage. Inspect [results.csv](results.csv) for every image,
including viewport, theme and elapsed time.

## What failed, and why we did not ship the change

A full-width header joined to a same-colour left rail forms an L. Its bounding
rectangle can contain almost anything on the page, even where the component
has no pixels. The existing layout step may then associate an OCR line
with the wrong colour merely because its centre is in that rectangle.
A long OCR line spanning multiple controls presents a similar problem.

The trial patch required at least 50% component fill and 90% of the OCR line
box inside the candidate rectangle. It passed strict predeclared checks
and two targeted original-baseline regressions, but on the frozen held-out
dashboard it suppressed six ambiguous-scored links. Manual pixel inspection
of the original screenshot disambiguated three genuinely valid links (Mosaic,
Travel and Calendar on the dark rail/header), two genuinely misleading
merged lines (sidebar words paired with Actions or 248 units on the light
content) and one malformed OCR line that remained uncertain. The strict
metric's 23→23 exact count masked that loss because the colour-connected
L does not match either of the distinct DOM panel rectangles. We do not
trade three known useful associations for two corrected claims without
better evidence.

[Rejected candidate patch](rejected-candidate.patch) is inert benchmark
material, **not applied to the library**. Both new unit tests fail on
0.6.1 and pass on that experiment; all 206 candidate tests passed, and its
locally installed wheel produced identical API, CLI and MCP JSON on
the held-out dashboard. Those tests are evidence of behavior, not a reason
to ignore the coverage tradeoff. No version bump, new dependency or runtime
change is included. Next experiment: evaluate actual component occupancy
around OCR text or explicit uncertain associations, using a new frozen
confirmation set including overlapping/occluded controls and different
layout families. Do not tune further on these confirmation images.

## Reproduce

Python environment recorded in [environment.json](environment.json).
Chromium and fonts are not downloaded implicitly or distributed here. Obtain
the matching browser/font binaries from your trusted local installation;
the manifest records their SHA-256. Playwright 1.62.1 is a benchmark-only
tool. Install it separately if not already available.

```sh
# Generate synthetic screenshots and DOM ground truth locally.
CHROMIUM=/path/to/chromium node benchmark/ui/generate.mjs /tmp/ui-fixtures
# With nonstandard module layout, set PLAYWRIGHT_MODULE to your installed
# Playwright module path.
cmp benchmark/ui/manifest.json /tmp/ui-fixtures/manifest.json

# From repository root, use an environment with OpenCV and optional OCR.
# The script verifies frozen image bytes before extraction.
PYTHONPATH=. python benchmark/ui/measure.py --fixtures /tmp/ui-fixtures \
  --manifest benchmark/ui/manifest.json --split confirm --out /tmp/ui-current.json
# Independent recount of committed raw observations, no image engine needed.
python benchmark/ui/recount.py --csv /tmp/ui-recount.csv
```

To replay main or the rejected candidate, use a separate disposable checkout
at its exact base commit. Apply `rejected-candidate.patch` only to the
0.6.1 base. Keep the benchmark script and manifest separate so that the
target checkout is the imported Blindsight module. Do not overwrite existing
confirmation results. Raw per-image module data and elapsed ms are in
[observations/](observations/); all strings are fictional. Candidate development
was run before the experimental version bump and therefore reports 0.6.1
in that run's metadata, while the frozen candidate confirmation records
0.6.2. Neither was published.

Same host, sequential single extraction per image, not an alternating
performance experiment. Confirmation median latencies: main 548ms, current
875ms, candidate 994ms; development 1103ms, 581ms, 946ms, respectively.
The variation is too large to attribute to the small geometry change.
No token savings, model accuracy, or performance improvement asserted.

This is a small synthetic browser family benchmark, not arbitrary app
screenshots or visual perception. Layout does not infer UI roles, button
actions, disabled/selected state, identity, security or semantics from
pixels. The corpus does not cover complex overlays, real app fonts or
occlusion; extend those with fresh data rather than interpreting these
results as general UI capability.
