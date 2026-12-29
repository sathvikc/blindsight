# Locate known text in an image

Use `locate_text` when you already know the words you want to find. For example, a screenshot may have three labels that say “Help center access.” This returns the observed candidates and their word boxes, without sending back the rest of the screenshot's recognized text.

Install `blindsight[ocr]` and system Tesseract first.

```python
from blindsight import locate_text

result = locate_text("screenshot.png", "Help center access")
for match in result["matches"]:
    if match["status"] == "located":
        print(match["bbox"])
```

CLI:

```sh
blindsight screenshot.png --locate-text 'Help center access' -f json
```

MCP: call `locate_text` with `{"source":"screenshot.png","query":"Help center access","format":"json"}`.

## What the result means

- Matching is case-sensitive and punctuation-sensitive. Whitespace is normalized; Unicode spelling is not changed. Words must be contiguous in one recognized OCR engine line. No fuzzy or semantic search, and no crossing lines.
- `observed_match_count` counts matching sequences in the winning OCR transcript, including overlapping matches and matches without word geometry. It is not a count of printed matches. Zero does not prove the words are absent. OCR can miss or misread them.
- `matches` returns the first eight candidates in engine order, or 1–32 with `match_limit` (`--text-match-limit`). `matches_truncated` means additional recognized candidates were not returned. The count still covers the whole observed transcript.
- `located` means the candidate has all its measured word boxes and quadrilaterals inside the analyzed raster. `bbox` encloses those word boxes. Native engine word confidence is evidence, not a calibrated probability. `ocr_confidence` is the winning transcript’s mean word confidence, not a confidence score for this query. `unlocated` means geometry could not be verified; it never substitutes a line box or guesses a position. Only the first 2,000 recognized words can have geometry; `word_boxes_truncated` tells you if the cap was reached. Use a crop for further inspection.
- `ocr_unavailable` means the reader could not run, not zero observed matches. The query result reports numeric disagreements as a flag without returning unrelated digits. Important text still needs visual verification.

The rectangles are normalized to the selected raster (fractions from 0 to 1, top-left origin). Use `crop=(x0,y0,x1,y1)` or CLI `--crop x0 y0 x1 y1` to analyze a smaller original-image region. The coordinates are now crop-local, and the result includes the original pixel rectangle. Existing frame, page, display-coordinate and color selectors retain their source metadata and restrictions.

## Words that are near each other

OCR may put two unrelated labels into the same engine line. A candidate is an **observed token sequence**, not a verified phrase, field, button or click target. Each word's own geometry is available for inspection.

For ordinary axis-aligned left-to-right words on the original or 2× OCR pixel grid, with vertically overlapping boxes, `gap_ratio` is the largest positive horizontal gap divided by the larger adjacent word-box height, in pixels. A single word has ratio zero. The ratio is `null` when this measurement is not supported, for example a rotated span or reverse word order. It does not establish semantic adjacency. Grid edges are recovered exactly before computing the ratio; arbitrary transformed rectangles are not snapped to pixels.

If your layout has a spacing rule, supply it explicitly:

```python
result = locate_text("screenshot.png", "Help center access", max_gap_ratio=1.0)
```

CLI: `--text-max-gap-ratio 1.0`. MCP: `"max_gap_ratio":1.0`.

Limits from 0 to 1,000 are accepted, including the exact measured boundary. Each returned candidate then has `gap_policy` equal to `within_limit`, `exceeds_limit` or `not_measured`. **Nothing is filtered out.** The caller decides how to use that measured spacing. There is no default threshold or universal correct ratio.

The query is limited to 512 Unicode characters and 32 whitespace-delimited words. Results are bounded, not OCR work: the same existing OCR pass selection still reads the analyzed image. The helper sends less unrelated recognized text in its response; it does not keep unrelated pixels or text away from the local OCR reader. For very short documents or many different queries, `read_text` or one full `extract(..., ocr_word_extents=True, ocr_order="engine")` may be more economical. No shared OCR cache is implied.
