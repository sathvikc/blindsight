# Literal observed token location study

Research only, no product runtime edits. Base `185fb255b508ada8ed48d01d7d88701f37424f70` (0.37.0).

## Question

When an agent needs the location of a known text string in a raster, `read_text` returns all text and line positions; the existing engine-order OCR descriptor returns capped word extents, requiring caller sequence/box composition. A query-specific projection might save actual response bytes and caller work without new recognition. Exact contiguous observed tokens within a native engine line are not proof of an authored phrase, text field, meaning, unique match, or absence. No semantic search or new OCR accuracy claim.

## Development sources, frozen before initial OCR

- [Bootstrap pricing example](https://getbootstrap.com/docs/5.3/examples/pricing/) and [checkout](https://getbootstrap.com/docs/5.3/examples/checkout/), published code MIT ([license](https://getbootstrap.com/docs/5.3/about/license/)); source style assets pinned by hash. Render offline with exact Chrome for Testing headless shell 156.0.8078.4 Linux64 SHA256 `c3e50596aef52c58f8fda3c6b3411c33d34c88b177b3ed1c2243359fd3b8ba20`, 1200x1500 DPR1, script and unlisted assets blocked. DOM Range captures authored token rectangles; within each text node and visual line, only visible text excluding SVG/select/visually-hidden. Not complete DOM semantics, placeholder coverage, or live-site pixel parity.
- Blank [IRS W-9](https://www.irs.gov/pub/irs-pdf/fw9.pdf), March 2024; [1040](https://www.irs.gov/pub/irs-pdf/f1040.pdf), 2026, US federal government forms, not filled with private information. Page one at 150 DPI using Poppler, independent authored PDF text-layer line/word rectangles. Source rectangles may extend past glyph ink. No PDF-reading capability claimed.
- 39 deliberate query strings in `queries.json`; oracle `frozen.json` SHA256 `e00de23e43846f6a0042dc52c41aea00a0f3523eeb71f57473b0437fa9b35620` was reproduced exactly after an environment reset before evaluation. Cases include repeats, exact subspans, absent partial token, negative cross-element and cross-line queries. Source files and full screenshots excluded from repo. `frozen.json` contains only selected geometry and hashes.

## Measurement

Case-sensitive, whitespace-delimited exact observed tokens. Geometry matches if IoU >=0.4, center within source oracle rectangle plus two native pixels, and predicted width <=1.5x source width. Greedy unmatched oracle association one per predicted rect. This detects overbroad line rectangles, not click targets or comprehensive OCR accuracy. Score literal OCR line union, word-union using existing public `ocr_order=engine` exact sequence recipe, cap80 and cap2000, and compact UTF-8 bytes of actual descriptor and read_text versus a local bounded projection of at most 8 observed hits. Projection is not a shipped API, also records recognized count, cap truncation, and per-word quadrilateral/box/confidence; no actual data minimization of OCR itself. Results contain query strings only and no full page text.

## Before independent holdout

Development set: tight observed word-union 38/41 authored occurrences, three missed, two adjacent-label sequences outside authored oracle. Line-only geometry 10/41, 30 broad/unverified rectangles, 31 missed. Cap80 located 18/40 observed candidates, 22 unlocated. Median projected compact bytes 99.66% less than compact full-descriptor, 91.31% less than read_text. A direct public recipe can produce identical geometry; no recognition improvement. Timings from one local serial run not speed claims.

**New holdout rule frozen now:** test caller-selected gap policy `max_gap_ratio=1.0` where the maximum positive adjacent horizontal bbox gap in native pixels is divided by the larger adjacent glyph height in pixels. No automatic threshold. In development real authored matched spans max0.533, two adjacent-label non-authored spans 1.125 and 19.5. Test policy on independent source documents before implementation or API decision. Do not claim authorship from passing gap threshold; either show per-token geometry/gap evidence or consider optional measured policy only if holdout retains real matched labels and demonstrably separates cross-element matches. Rotated, vertical or RTL should not be treated as validated horizontal policy; no hidden joining across lines. Sources do not establish semantics, directionality, scripts, all layouts or absence.

The implementation decision remains open pending holdout.
