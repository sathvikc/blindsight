# Exact color runs: measured product evidence

Given a known color and 32 selected rows or columns, one native raster decode now returns the same exact intervals that previously required four color-region batches and coordinate translation. A complete 2D bounding box may not tell us which positions actually contain ink.

![One actual measured row, with exact and broader box-projection intervals](circuit-row-proof.png)

This CC0 electrical diagram row intersects blue ink at three separate intervals. The wider bounding-box projections include nonmatching pixels; they are not wrong boxes, just insufficient to answer the scanline question.

## What changed

The recorded protocol was frozen before any measured scores. Original exact plans cover 195 strips. A separate tolerance-16 addendum repeats 104 prespecified strips; this does not alter the exact cohort. The independent oracle checked ImageMagick Q16 raw RGB8 against OpenCV unchanged-depth decoding, then counted runs using scalar byte iteration. All 299 product strip counts, interval lists (when complete), and cap states matched both the oracle and the strongest existing 1-pixel crop batch recipe.

| Primary set (32 strips each) | Old batch JSON bytes | New run JSON bytes | Old repeated decodes → new | Old A1/A2 median ms | New median ms | Direct mask median ms | Whole ROI box projection exact |
|---|---:|---:|---:|---:|---:|---:|---:|
| Energy | 18,150 | 3,214 | 4 → 1 | 63.0 / 58.1 | 16.3 | 16.0 | 3/32 |
| Temperature | 17,918 | 3,202 | 4 → 1 | 35.6 / 34.2 | 8.3 | 8.6 | 0/32 |
| Educational line graph | 17,734 | 3,162 | 4 → 1 | 32.2 / 33.9 | 8.0 | 8.0 | 1/32 |
| Electrical diagram | 19,743 | 3,490 | 4 → 1 | 46.3 / 52.7 | 11.6 | 13.0 | 11/32 |
| Bulma standings table | 75,882 | 9,313 | 4 → 1 | 76.2 / 76.0 | 17.6 | 19.2 | 32/32 |

These are compact JSON object bytes, not token counts or wire overhead. Seven interleaved local timing rounds, OpenCV one thread, with the same old recipe twice to show A/A load variation; the product was timed during another local test run. The times are indicative, not general speed claims. Direct Python/Pillow/NumPy mask code is comparable and remains a good choice when you control the decoded raster. The benefit is a compact standard CLI/MCP/Python operation with existing native-source restrictions, no repeated geometry translation and explicit interval caps. There is no new recognition algorithm.

The Bulma full standings table's whole-ROI boxes already suffice for the measured strips; use that simpler approach when appropriate. A smaller correlated Bulma example uses 2→1 decode and 11,656→1,927 compact bytes. White-background and deliberately absent-color controls support only literal color conclusions. On the alternating control, 160 runs are correctly counted but geometry is withheld. The one-pixel duplicate control preserves both requested strips. Tolerance 16 agrees with the independent inclusive per-channel oracle; it is not perceptual distance.

Do not infer numeric graph data, same-color series identity, semantic absence, path continuity, or exact geometry between samples. Exact RGB matching can leave antialiased, compressed or differently styled pixels out.

## Reproduce

The product source is [d6c09625933122479bd955ee1189b1ca774791d2](https://github.com/sathvikc/blindsight/tree/d6c09625933122479bd955ee1189b1ca774791d2). A fresh benchmark with changed images/browser/font environment must be identified as such.

- [Frozen protocol](PROTOCOL.md), [exact input and query hashes](freeze.json), [addendum](tolerance-freeze.json), [independent scalar oracle](oracle.json) and [tolerance oracle](tolerance-oracle.json).
- [Initial prototype results](results.json), [actual product results and round times](product-results.json), [unchanged prior public queries](old-query-parity.json), [installed receipt](installed-results.json).
- Python 3.12.16, Pillow 13.0.0, NumPy 2.5.5, OpenCV 4.14.0, ImageMagick 7.1.1-43 Q16. Chrome headless shell 156.0.8078.4, Playwright 1.62.1, Linux device scale 1. The browser archive SHA256 was `c3e50596aef52c58f8fda3c6b3411c33d34c88b177b3ed1c2243359fd3b8ba20`. Local rendering fonts can affect exact pixel receipts.
- In this directory, run `python fetch_sources.py` and provide the pinned browser and Playwright: `CHROME_PATH=/path/to/chrome-headless-shell node capture.js`. Scripts are disabled and outside browser requests blocked. Run `python verify_frozen.py` before the oracle. It generates only the two synthetic controls and verifies all frozen source/raster/vector geometry hashes. Do not overwrite the frozen query plans with a changed screenshot.
- `python oracle.py` and `python tolerance_oracle.py` rebuild the raw byte witnesses. `python measure_product.py` uses the current installed package, or explicitly set `PYTHONPATH` to the reviewed checkout. The initial prototype used `measure.py` with the previous source, for exact queries only.
- Compare `old_query_parity.py` with `PYTHONPATH` pointing to exact 0.38 and 0.39 checkouts separately; outputs must match. On a clean 0.39 wheel environment, `python -I installed_receipt.py` verifies Python, CLI, modern structured MCP and legacy text MCP on all 14 plans. Regenerate the annotated illustration via `python make_proof.py`.

## Input provenance

The source bytes and screenshot hashes are frozen. The public source files/raster captures are not committed, and the proof uses a cropped annotated CC0 diagram only.

| Source | Authorship and license |
|---|---|
| [Energy generation graph](https://commons.wikimedia.org/wiki/File:20221231_Energy_generation_in_the_United_States_-_Rhodium_Group.svg) | RCraig09, CC BY-SA 4.0 |
| [Instrumental Temperature Record](https://commons.wikimedia.org/wiki/File:Instrumental-Temperature-Record.svg) | Leland McInnes, CC BY 3.0 |
| [Line graph 1-1](https://commons.wikimedia.org/wiki/File:Line_graph1-1.svg) | Smallman12q, CC0 (educational example, not factual numeric data) |
| [Poynting vectors of DC circuit](https://commons.wikimedia.org/wiki/File:Poynting_vectors_of_DC_circuit.svg) | Chetvorno and King of Hearts, CC0; raster scaled to 1200 × 527 |
| [Bulma table docs 0.9.4](https://versions.bulma.io/0.9.4/documentation/elements/table/) | Bulma authors, MIT; exact published [CSS](https://cdn.jsdelivr.net/npm/bulma@0.9.4/css/bulma.min.css) and [license](https://raw.githubusercontent.com/jgthms/bulma/0.9.4/LICENSE) |

The chart axes and chosen colors came from authored SVG or computed DOM geometry. They select positions, not the answer; measured raster truth comes from the independently decoded bytes.
