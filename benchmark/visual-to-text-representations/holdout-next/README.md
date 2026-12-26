# Third matched visual-text holdout

**Frozen research, not a production addon.** The four payloads are the exact original compact JSON, grayscale ASCII and indexed RGB representations, plus a question-only control. The earlier named grid is not included. See the [predeclared design and integration gate](PROTOCOL.md).

24 new real images (four per six strata) plus four authored controls. The 30 public-domain/CC0 candidates came from Wikimedia Commons file metadata and original downloads, and 24 were selected from direct source inspection; a malformed-looking rasterized phase diagram, distant tiny birds and redundant/less clear alternatives were omitted before text rendering. We selected 19 CC0 and 5 public-domain files only where Commons metadata explicitly reported the applicable rights (see individual credits and rights fields in sources.json). The Art Institute of Chicago search returned HTTP403 and was excluded; no retry through alternate sources. Source credits and links are retained, source image bytes are not redistributed. No exact source URL, page or SHA256 matched the 805 preexisting tracked benchmark paths. All 28 canonical hashes (PNG and RGB) are disjoint from 40 earlier pilot/holdout inputs. Source organizations and styles can overlap; this is not an independent random population sample.

The question/choice order is identical across each case's four arms and both models, and each packet contains six real cases per arm, six correct answers per letter, exactly one case per source, every stratum distributed across the four arms. Correct positions are balanced, question-only includes no visual evidence. Choices were authored from direct source inspection, not textual encoder outputs. Source identifiers, titles, credits, metadata, URL, correct position and gold key never enter a judge packet. Four controls are excluded from the real score; two intentionally unanswerable controls permit either explicit not-discernible alternative or abstention.

| Evidence | Median bytes per real case |
| --- | ---: |
| Question only | 0 |
| Original compact JSON | 718 |
| Original grayscale ASCII | 825 |
| Original indexed RGB | 726.5 |

Byte counts exclude common question and choice text. Real model token counts are unavailable because no verified tokenizer for those specific native models is available. No estimates labeled as token counts.

[Source and rights records](sources.json), [frozen visual labels](labels.json), [canonical/implementation hashes](frozen.json), [packet SHA256 and payload measurement](measurements.json), [strict scorer](score_next.py). Labels and answer key are **not judge material**. Four exact packets are separated from the gold key. No judge should inspect repository files other than its designated anonymous packet.

Reproduce from the repository root with the existing Python environment, optional PyMuPDF 1.26.6 for the two SVG diagrams, Pillow 13.0.0, OpenCV 4.14.0 and NumPy 2.3.5:

```sh
p=benchmark/visual-to-text-representations/holdout-next
python "$p/download.py" /tmp/new-source
python "$p/prepare_next.py" /tmp/new-source /tmp/new-canonical
python "$p/generate_next.py" /tmp/new-canonical /tmp/new-replay
for f in answer-key.json choices.json measurements.json examples.txt; do
    cmp "$p/$f" "/tmp/new-replay/$f"
done
diff -r "$p/packets" /tmp/new-replay/packets
```

No model outcomes are claimed by the preparation commit. Model outputs and independent review will be added separately.
