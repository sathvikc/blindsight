# Benchmarks and evidence

## Question-answering workflow

`benchmark/run_benchmark.py` compares how well a text model answers questions from the descriptor alone versus from the real image. It generates descriptors and ready-to-paste evaluation packets for a folder of images — no model API key required.

```bash
python benchmark/run_benchmark.py --images ./images --out benchmark/out \
    --questions questions.json
```

`questions.json` maps each image filename to its ground-truth questions:

```json
{
  "receipt.jpg": ["What is the total?", "What store is this?"],
  "chart.png":   ["How many bars are shown?"]
}
```

For each image you get a `*.descriptor.txt` and a `*.packet.txt`. Feed the packets to your text model, feed the real images to a multimodal model as the control, and score both against your ground truth. `benchmark/make_test_sheet.py` turns the ground truth into a gradeable `scorecard.csv`, `benchmark/score.py` tallies it, and `benchmark/token_savings.py` reports the cost side with no API key. See [`benchmark/README.md`](../../benchmark/README.md) for the full loop.

## What the scores cover

The [synthetic decoder evaluation](../../benchmark/codes/README.md) compares exact payloads and symbologies with v0.3.0. The [product-photo follow-up](../../benchmark/photos/README.md) compares 169 actual photographed labels and documents two confirmed wrong reads. Both use local extraction only; neither measures a language model's answers.

The [0.6.1 regression check](../../benchmark/holdout/RESULTS.md) removed those two wrong outputs in the exposed set. Results on 231 fresh cases were unchanged. ZXing reported UPC-A targets as zero-prefixed EAN-13 when it read them, and one photographed package still produced a suspected wrong extra.

The [local performance profile](../../benchmark/performance/README.md) separates startup, extraction and rendering; it records output bytes and per-module timings on selected images. A faster grayscale check preserves identical output in paired tests. The [OCR skew study](../../benchmark/ocr_skew/README.md) measures a separate reduction in point storage and fitting time on dense masks. Whole-request results vary by image.

The [historical scorecard](../../benchmark/scorecard.csv) records a single graded pass on 11 selected images. On 27 factual questions it awarded 25 points to descriptor answers and 25.5 to image answers. The sample is too small to establish equivalence. The historical token estimate depends on the example mix, tokenizer and image pricing assumptions. See the [dated audit](https://github.com/sathvikc/blindsight/blob/abcc147d6a7e43ae78adc7976231c76423435992/docs/research/audit.md) for the recount.

## More extraction evidence

| Area | Result and method |
|---|---|
| Pairwise image comparison | [Whole-query image location](../../benchmark/image_relation/README.md), 48/54 controlled confirmation transforms and 17/17 negative abstentions; charts alone 9/14; [aligned changes](../../benchmark/aligned_changes/README.md), 28/32 localized opaque edits, all 16 mild tints missed |
| Geometry | [Diagram paths](../../benchmark/diagrams/README.md), [containment](../../benchmark/containment/README.md), [scoped diagrams](../../benchmark/scoped_diagrams/README.md), [rejected topology experiment](../../benchmark/diagram_topology/README.md), [word-scoped paths](../../benchmark/word_diagram_labels/README.md) (2/11 exact public routes) |
| Documents | [Ruled tables and OCR](../../benchmark/documents/README.md), [real documents](../../benchmark/real_documents/README.md), [photographed page outline](../../benchmark/page_geometry/README.md), [small outlined marks](../../benchmark/control_marks/README.md), [numeric evidence](../../benchmark/numeric_evidence/README.md), [word locations](../../benchmark/ocr_locations/README.md) |
| Images and layouts | [Ordinary photos](../../benchmark/natural_photos/README.md), [charts](../../benchmark/charts/README.md), [UI occupancy](../../benchmark/ui-occupancy/README.md), [tiny colors](../../benchmark/tiny_colors/README.md) |
| Codes | [Extended retail evaluation](../../benchmark/extended_retail/README.md), [representation](../../benchmark/retail_keys/README.md), [photo holdout](../../benchmark/holdout/README.md) |
| Presentation | [Output budgets and crops](../../benchmark/evidence/README.md), [performance](../../benchmark/performance/README.md) |

Each report states its input set, baseline and failures. Synthetic success does not establish public-image accuracy, and shared-machine timings are not general speed claims.

The [same-scale patch search evaluation](../../benchmark/local-occurrences/README.md) recovered 46/54 real non-anchor patches versus 43/54 for exact equality, with no false matches on this corpus. This is not a general object-counting benchmark.

The [vertical viewport overlap evaluation](../../benchmark/viewport-overlap/README.md) recovered 34/36 exact actual sandboxed browser scroll offsets across six source families, with zero wrong displacements; it abstains rather than claiming overlap where evidence is insufficient.

The [display-coordinate evaluation](../../benchmark/display-coordinates/README.md) matched independent full and crop pixel references on six fresh oriented camera JPEGs and 29 controlled inputs. Native output matched only 11/35 display references because it deliberately keeps the original decoder frame. Five unsupported/invalid controls refused; all 35 native descriptors remained unchanged. This tests coordinates, not general OCR accuracy.


The [engine-order evaluation](../../benchmark/ocr-engine-order/README.md) compares actual winning OCR observations on five independent authored multi-column body scopes and separate controls. Explicit engine sequence recovered all graded cross-zone line pairs in the five scopes versus substantially interleaved default spatial block sorting. Text recognition itself is unchanged; complex layouts and missed words remain limitations.

The [native MCP evidence verification](../../benchmark/mcp-structured-evidence/README.md) checks installed cross-transport parity, protocol negotiation, actual client schema validation and the wire cost of JSON duplication. It is not an accuracy benchmark.

The [region-composition verification](../../benchmark/region-composition/README.md) compares independent arithmetic, actual mapped crop pixel edges and installed transport parity on measured public-source transforms. It does not improve or re-grade the underlying location detector.

The [known-size occurrence study](../../benchmark/explicit-scale-occurrences/README.md) found 30/30 complete controlled lossless browser placements using independently rendered templates at four known sizes and the existing same-scale finder. The independent SQDIFF baseline matched all results; 24/30 matched in the JPEG stress. No multiscale detector was added.

The [cross-theme edge geometry experiment](../../benchmark/theme-region-evidence/README.md) tested 42 actual theme-altered region placements across seven sources. The candidate matched 25, versus 26 for a safe tested gray-polarity baseline, and accepted three partially changed diagram regions. No theme-independent locator was released.

The [embedded ICC sRGB evaluation](../../benchmark/icc-display/README.md) verified eight actual RGB/gray sources and controlled color/alpha/orientation cases against native Chrome and ImageMagick. All supported actual source samples agree within one browser channel code on this set; CMYK failed its independent gate and remains unsupported. Decoded defaults are unchanged.

The [16-bit PNG keyed transparency study](../../benchmark/png16-key/README.md) verified original-key comparison and an optional trusted-file conversion. The runtime refusal is unchanged.

The [canvas-color evidence study](../../benchmark/canvas-color-evidence/README.md) found that automatic border-color omission can delete marks. Caller-known bounds with the existing crop provided stronger palette evidence on the tested placements; no new runtime mask was introduced.

The [relative local sharpness study](../../benchmark/relative-sharpness/README.md) found the proposed matched-region frequency candidate inferior to standard normalized gradient comparisons; resize and noise-plus-blur confounds persisted. No optical sharpness detector or new runtime API was introduced.

The [calibrated bar-endpoint study](../../benchmark/calibrated-bar-evidence/README.md) converts caller-confirmed linear axis ticks and existing exact color components to approximate values: 38/38 eligible real endpoints within the frozen raster/rounding tolerance. The proposed occupancy projection failed on confidence-line overlays. No automatic chart parser or new runtime API.

The [experimental indexed-color integration study](../../benchmark/indexed-color/README.md) reproduces the exact original palette text bodies on 12 canonical prior-study images; nine larger original inputs differ after the existing working-raster cap. No new model or broad visual-accuracy claim.
