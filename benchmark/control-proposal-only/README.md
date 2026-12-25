# Fewer premature form refusals (0.23.1)

The existing opt-in `control_marks` detector sometimes runs out of proposals on ordinary forms before reaching any verified outlines. This patch skips impossible perimeter candidates and indexes horizontal strip pairs by their possible local vertical distance. Shape, state and grouping tests stay the same. No OCR, label association, new dependency, semantic inference or default selection change.

The independent post-push review found and fixed a rectangular ring-axis regression in 0.23.2. All 273 frozen/historical payloads and grades replayed exactly after the correction. [Counterexample and corrected replay](RECTANGULAR-WITNESS.md).

## What changed on actual forms?

| Independent agency family | Exact before | Exact after |
|---|---:|---:|
| IRS (two forms, three correlated crops) | 3/77 | 48/77 |
| EPA checklist | 0/33 | 0/33 |
| CDC (1982 scan and modern NHSN form) | 32/57 | 50/57 |
| FHWA | 14/28 | 14/28 |
| CMS | 0/12 | 0/12 |
| NIH | 6/6 | 6/6 |
| **Total** | **55/213** | **118/213** |

Exact means an independently annotated location (IoU ≥0.5), outline kind and local ink state, not inferred form values. IRS status section recovered 45/47 from a proposal-limit refusal; NHSN prevention section recovered 18/24 from refusal. Both recovered sections have no wrong kinds, confident wrong states or extra boxes. The other crowded IRS section still refuses (0/22); the EPA section now returns no observed marks instead of reaching the cap (0/33). Four spurious boxes on the actual 1982 NCHS scanned section remain, alongside 32/33 correct. Two text/grid negative crops emit no boxes. The real total gains 29.6 percentage points; the unweighted family gain excluding the strongest (IRS) stays positive (+6.32pp).

Actual controlled Chrome screenshots: 114/192→174/192. Dense circles 0/60→60/60; dense squares 84/84 unchanged. Nine 10px circles remain wrongly classified as squares, the dark case still misses all nine and one glyph scene still produces six extras. These are known limitations, not a general checkbox classifier or an accessibility, form-state or OCR enhancement.

## Why the change is bounded

The original geometry needs at least 9/12 dark samples on every square side (and corner evidence), or at least 28/32 ring samples with 6/8 per sector. Actual local background is ≤255, so the same sample positions and tolerances under the upper-bound background can reject only proposals that cannot satisfy the later witness. Filtering is in 256-box batches. Existing contour count, 30,000 locally possible strip-pair checks, 1,200 witness-compatible strip endpoints, 6,000 witness-compatible raw/expanded proposals, 512 accepted geometry candidates and 160 emitted controls remain bounded; at most 5×16,000 initial contour boxes and 3×16,000 strip candidates before filtering. These are processing limits, not universal time, decoding or memory guarantees. Candidate and output sorting is unchanged.

In this specific one-thread installed comparison, worst case baseline 0.545s and 242,924 KiB peak process RSS; candidate 0.946s and 243,488 KiB peak RSS. Total measured extraction time for 24 cases was 4.77s→5.96s. The previously refused real pages now perform real additional work; this is a recovery improvement, not a universal speed claim.

## Regression and replay

249 exposed historical cases are not confirmation. All original/follow-up 207 outputs are byte-identical as structured payloads. Prior label study mark-only exact count 55→105 (CDC19 and USDA31 recovered); prior combined-geometry mark-only count 100→188 (NIOSH16 and dense controlled72 recovered). No previously correct matched truth lost, no new wrong-state/kind/extra outputs, and no new negative detection. No shape/corner change: the previous rejected combined candidate is preserved separately.

See the frozen [protocol](PROTOCOL.md), [manifest with source hashes and visible truth](manifest.json) and [exact candidate patch](candidate.patch). The public US federal publications are blank/example technical form sections, without actual personal records; no source rasters are redistributed. PDF widget boxes used as grader-only labels are visually checked empty square borders, not detector inputs; other boxes are manually annotated. The NCHS page is a genuine historical scan; the other real forms are rendered PDF page crops. IRS and CDC documents are conservatively grouped by agency. Fresh browser screenshots are controlled, not additional real sources. CommonForms pools checkbox/radio localization and is not an appropriated ground-truth state/kind dataset: [paper](https://arxiv.org/abs/2509.16506).

Download exact source hashes from manifest into a local directory. With Python dependencies plus PyMuPDF 1.26.6 (evaluation only), Chrome for Testing headless shell 156.0.8078.4 and Playwright core 1.62.1:

```sh
CHROME_BIN=/path/to/chrome-headless-shell PLAYWRIGHT_MODULE=/path/to/playwright-core \
  node benchmark/control-proposal-only/browser.cjs /tmp/controls
python benchmark/control-proposal-only/prepare.py /tmp/sources /tmp/controls /tmp/manifest.json
cmp /tmp/manifest.json benchmark/control-proposal-only/manifest.json
# Run separately with actual wheels installed; comparison baseline is 99676fa v0.23.0.
python benchmark/control-geometry-2026/measure.py /tmp/manifest.json /tmp/controls /tmp/results.jsonl
python benchmark/control-proposal-only/check_entrypoints.py /tmp/controls /tmp/entrypoints.json
```

The [confirmation archive](confirmation.json.gz) stores full actual package outputs and grade rows for both compared wheels. [Regression archive](prior-regressions.json.gz) contains all old/new historical receipts. Compare payloads without timing/RSS. Entry point hashes include the supplied absolute source path, so compare old/new at the same path; JSON and text are checked directly at each invocation. [Verification summary](summary.json): 1,293 tests passed, independent final render/installed replay 24/24 exact. Wheel has the same 41 normalized member paths; only implementation, version and distribution metadata differ. [Entry point receipts](entrypoints.json) cover Python, CLI and actual MCP JSON/text; default selection and other module payloads are unchanged on these five scenes.

Use `extract("form.png", modules=["control_marks"])`, or `blindsight form.png -m control_marks -f json`. [Interpret results and limits](../../docs/reference/control-marks.md).
