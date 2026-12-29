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

The query is limited to 512 Unicode characters and 32 whitespace-delimited words. Results are bounded, not OCR work: the same existing OCR pass selection still reads the analyzed image. The helper sends less unrelated recognized text in its response; it does not keep unrelated pixels or text away from the local OCR reader. For very short documents or when you need the whole transcript, `read_text` or one full `extract(..., ocr_word_extents=True, ocr_order="engine")` may return fewer bytes. For several known queries, use the batch below rather than rerunning OCR. No shared OCR cache is implied.


## Locate several known strings in one image

Use `locate_text_batch` when you need a checklist of labels on the same raster.

```python
from blindsight import locate_text_batch

result = locate_text_batch("examples/ocr-engine-order/staggered-columns.png",
                            ["PART ONE", "Start here", "Second section follows.", "Missing label"])
for item in result["results"]:
    print(item["query"], item.get("observed_match_count"))
# PART ONE 1
# Start here 1
# Second section follows. 1
# Missing label 0
```

CLI (one JSON list of strings, bounded to 64 KiB):

```sh
blindsight examples/ocr-engine-order/staggered-columns.png --locate-texts '["PART ONE","Start here"]' -f json
```

MCP: call `locate_text_batch` with `{"source":"page.png","queries":["PART ONE","Start here"],"format":"json"}`.

Provide 1–8 literal strings. Every item in `results` has the same fields as `locate_text`. Input order and duplicates are preserved; all queries use the same crop, image selectors, `match_limit` (default 8) and optional `max_gap_ratio`. Results retain observed counts, unavailable or unlocated status and truncation; the gap policy still never filters candidates. The batch rejects invalid queries before reading the source, not after a partial result.

To bound returned geometry, the total number of whitespace-normalized query words multiplied by `match_limit` must not exceed 1,024. If you hit that limit, lower the match limit or split your queries. This is the same maximum number of requested word slots as the largest single query. It is not a byte-size or total OCR work guarantee.

One source extraction supplies the existing winning OCR transcript for all queries; its ordinary recovery attempts still apply. There is no shared cache between calls, no new recognition algorithm, no inferred phrase or absence. This can avoid repeated OCR work and omit unrelated recognized text from the response, but OCR still reads the selected raster. A full descriptor with local matching is equally accurate for these exact observations, and can be smaller if the image has very little text. [Measured workflow and limits](../../benchmark/text-query-batch/README.md).
