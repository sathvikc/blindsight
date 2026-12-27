# OCR word-to-line links: no new API

If you need OCR text in the recognition engine's order, use the existing `ocr_order="engine"` option. It preserved the annotated body-region order on the historical newspaper where the default spatial order did not. No new reading-order heuristic or word-link field is warranted by this study.

## What we tested

The native OCR exposes both lines and individual word boxes. This experiment asks whether a caller can link a returned word to its emitted line and position using only those public results. It does not test whether the recognized words match the source transcription.

The frozen inputs were 8 rendered DocLayNet pages from different authored documents, 2 BHL scans from different books, 1 ENP historic newspaper page and 1 Arabic newspaper stress page. A four-degree rotation of one DocLayNet page, a blank raster, a drawn mixed-layout page and six literal native-word controls were reported separately. The Arabic page tests stress under the ordinary default OCR setup, not Arabic recognition quality. DocLayNet provides region labels, not a human reading sequence. Only lines uniquely contained in explicitly ranked BHL/ENP regions enter the external order comparison.

The study captured winning-pass native line IDs and compared them to the emitted text/boxes; a proposed explicit link is the native oracle, not a separately implemented production API. The public alternatives were a center-in-box and exact-token baseline, a stronger geometry + exact token-sequence reconstruction, and native engine order with exact sequential concatenation. The pre-frozen gate and all controls are in [PROTOCOL.md](PROTOCOL.md).

## Results

| Actual independent source documents (12) | Default cap 80 | Cap 2,000 |
|---|---:|---:|
| Returned words | 960 | 3,978 |
| Center baseline: correct membership | 960 | 3,977 |
| Strong spatial baseline: correct membership | 960 | 3,978 |
| Strong spatial baseline: exact position | 959 | 3,978 |
| Strong spatial baseline: lost adjacent pairs | 1 / 815 | 0 / 3,476 |
| Existing engine order: exact position | 960 | 3,978 |

No wrong strong-baseline links; the only actual capped position abstention was BHL row 150. The rotated derivative had 11/559 position/membership abstentions and 15 adjacent pairs not exact at cap 2,000. The drawn mixed page had one capped position abstention. Across six literal controls (18 words), strong spatial recovered 13/18 exact links, abstaining on identical overlapping boxes/text and a zero-extent word; existing engine order recovered 18/18. Empty output is not evidence of absent text. No observed independent source met the pre-frozen multi-document threshold. The exact-position prototype would add 27,659 compact JSON bytes across the 12 actual full-cap documents (mean 2,305 bytes); that is the hypothetical field alone, not measured MCP/token cost.

External order checks:
- BHL: 348/348 cross-region line pairs in both modes.
- ENP row 5: spatial 256/1,280; engine 1,280/1,280.
- No order score for other pages. Pairs are dependent within each page, not independent observations, and the results do not certify complete semantic reading order.

Measured OCR calls: 1–2 per independent source; 0.859–9.340 seconds in this single local run. The combined public baseline reconstructions took 0.075 seconds total across these 12 full-cap documents; native-oracle bookkeeping 0.053 seconds total. These local instrumented measurements are not production timing comparisons or speed claims. The raw receipt includes every case, output digest and abstention.

## Existing usage

```python
from blindsight import extract

doc = extract("page.png", modules=["ocr"], ocr_order="engine",
              ocr_word_limit=2000, ocr_word_extents=True)
ocr = doc.get("ocr")
if ocr.available:
    for line in ocr.data["lines"]:
        print(line)
```

For exact word-to-line positions in that engine presentation, the measured [engine_sequential](measure.py) recipe takes the returned word_boxes and line_boxes, and consumes the returned word texts in sequence, checking exact line concatenation and accepting only a verified prefix at the cap. Retain its abstentions; do not apply those indices to separately reordered spatial lines. No extra OCR call is needed when the engine descriptor was selected initially.

## Sources and replay

- [DocLayNet v1.2](https://huggingface.co/datasets/docling-project/DocLayNet-v1.2), Pfitzmann et al., IBM Research, [paper](https://doi.org/10.1145/3534678.3539043), CDLA-Permissive-1.0.
- [BHL IMPACT ground truth](https://huggingface.co/datasets/finebooks/bhl-impact-gt), PAGE annotations CC BY 3.0; Butler, *Birds of Great Britain and Ireland*, vol. 2 (1907), [scan](https://archive.org/details/birdsofgreatbrit02butl); Cuvier and Valenciennes, *Histoire naturelle des poissons*, vol. 10 (1835), [scan](https://www.biodiversitylibrary.org/item/25923).
- [Europeana Newspapers PAGE ground truth](https://zenodo.org/records/2583866), CC0, [dataset](https://huggingface.co/datasets/biglam/europeana-newspapers-ground-truth), Berlin State Library newspaper scan.
- [Al-Iqbal first issue, 1902](https://commons.wikimedia.org/wiki/File:Al-Iqb%C4%81l_Newspaper.jpg), public domain.

Distinct source documents were selected before OCR; collections shared with earlier studies are not claimed as independent research populations. Original source pixels/transcripts are not included. The frozen source manifest includes exact image hashes and annotations. Pinned environment: Tesseract 5.5.0, Pillow 13.0.0, NumPy 2.3.5, OpenCV 4.14.0, `OMP_THREAD_LIMIT=1`. Download locally (hash mismatch must fail, never substitute images); exact locally generated raster reproduction depends on the pinned Pillow and DejaVu Sans font.

```sh
python benchmark/ocr-word-line-links/fetch.py /tmp/ocr-links
OMP_THREAD_LIMIT=1 python benchmark/ocr-word-line-links/measure.py /tmp/ocr-links/images /tmp/ocr-links/results.json
```

Protocol SHA256: `920a984781f87ba6267daad740a7f63cba6ff7a230b996074d167d48bbd12577`; frozen source manifest: `5962bd24289a1ed800ebae2e49246bedf95ebd1d1e04ed3f20183a4a40681cbd`; literal controls: `538f2bce8ce5211fb85a223a7c329ec3c3aea11d4c600cad3ff3e89f29d9037b`.
