# Query observed words in diagrams

In a fresh sample, measured word extents recovered 15 of 15 eligible public
recognized tokens, compared with seven from conservative full-line association.
The word-center baseline also recovered all 15. On these images, full extents did
not increase recall over centers; they provide evidence that a crossing or
overlapping word cannot be definitely attached.

Only **2 of 11** expected public directed paths were recovered with exact
recognized words at every node: "Seek a compromise" → "Make an edit" in Consensus
Flowchart, and "Scheduler/Spooler" → "Filters" in Cups simple. Both were verified
through the installed Python query. Most public paths are still unsupported.
The first path includes a separate ambiguous OCR token from the connector; its
index is explicitly reported and it is not part of either word sequence.

| Measure | Drawn (12 images) | Public (10 images) |
| --- | ---: | ---: |
| Measured graph nodes matched to selected rectangles | 33/34 | 17/28 |
| Exact recognized words, correct node | 55 | 15 |
| Exact recognized words, positive miss | 2 | 13 |
| Exact recognized negative words abstained | 10 | 35 |
| Incorrect positive or negative attachment of graded words | 0 | 0 |
| Correct via prior line bounds | 23 | 7 |
| Correct via word centers | 55 | 15 |
| Exact recognized groups across every node on expected path | 13/18 | 2/11 |
| Exact runtime query (unique observed endpoints) | 11/18 | 2/11 |

Synthetic oracle boxes/words returned 57/57 correct positive attachments and
11/11 negative abstentions. Seven explicit boundary/nested/duplicate controls
passed; a crossing extent can have its center inside a box while the full extent
touches or crosses the edge. Duplicate observed labels deliberately prevent two
otherwise valid synthetic path queries. An additional nested drawing confirms
a scoped query [0,1] while the whole-image graph abstains.
The rotated synthetic case was not graded against axis-aligned truth, and
recovered four OCR words but no graph or association.

Public scoring is intentionally limited to manually selected phrase envelopes
and exact whitespace-delimited tokens inside them. Out of 148 OCR words, 63
matched selected tokens spatially and exactly, four differed in text within a
selected envelope, and 81 were ungraded; three of the latter attached to boxes.
Zero graded false positives does **not** certify those ungraded words or all
text in these images. OCR and graph accuracy remain unchanged. In particular,
colored boxes, thin nested frames, diamonds, rounded boxes, faint symbols,
long lines and outside labels are not general supported node-name inputs.

The frozen gate in [PROTOCOL.md](PROTOCOL.md) passed. This justifies a narrow
Python query over existing evidence, not semantic diagram understanding. Exact
groups are consecutive engine words, never inferred complete labels. Ambiguous
words are listed separately. An absent or unmatched sequence is not evidence of
absence. No new OCR calls, dependencies, extraction defaults or CLI/MCP schema.

## Reproduce

Download each original from its source page below. Rasterize the unmodified SVG
with Inkscape 1.4 at width 1400 on a white background:

```sh
inkscape example.svg --export-type=png --export-filename=example.png \
  --export-width=1400 --export-background=white --export-background-opacity=1
```

No public image is redistributed in this repository. Source and rendered byte
hashes, authors, licenses, selected phrase envelopes and synthetic truth are in
`freeze.json`. The fixture generator creates the 12 drawn images locally using
DejaVu Sans. Use Python 3.12, Pillow 13.0.0, OpenCV 4.14.0, Tesseract 5.5.0 and
pytesseract 0.3.13 to reproduce the recorded results.

```sh
python benchmark/word_diagram_labels/fixtures.py /path/to/images > /tmp/freeze.json
cmp /tmp/freeze.json benchmark/word_diagram_labels/freeze.json
python benchmark/word_diagram_labels/measure.py /path/to/images
```

The script compares the archived candidate, center and prior line baselines
and the actual runtime API. It reports source-level misses and ungraded words;
`results.txt` contains the exact run.

| Source (original) | Attribution / license |
| --- | --- |
| [FlowChart](https://commons.wikimedia.org/wiki/File:FlowChart.svg) | Abbas2024, CC0 |
| [GettingStarted workflow](https://commons.wikimedia.org/wiki/File:GettingStarted_workflow.svg) | Steven (WMF), CC BY-SA 3.0 |
| [Consensus Flowchart](https://commons.wikimedia.org/wiki/File:Consensus_Flowchart.svg) | Locke Cole, after Kevin Murray, CC BY-SA 3.0 |
| [Flowgorithm Input Process Output](https://commons.wikimedia.org/wiki/File:Flowgorithm_Input_Process_Output.svg) | Dave Braunschweig, CC BY-SA 4.0 |
| [CPT Hardware InputOutput](https://commons.wikimedia.org/wiki/File:CPT_Hardware-InputOutput.svg) | Pluke, CC0 |
| [Compiled Code Flow Diagram](https://commons.wikimedia.org/wiki/File:Compiled_Code_Flow_Diagram.svg) | Fishpi, unconditional use |
| [General Feedback Loop](https://commons.wikimedia.org/wiki/File:General_Feedback_Loop.svg) | GliderMaven, CC0 |
| [Cups simple](https://commons.wikimedia.org/wiki/File:Cups_simple.svg) | Sven, public domain |
| [Wireless power system](https://commons.wikimedia.org/wiki/File:Wireless_power_system.svg) | Chetvorno, CC0 |
| [TRF receiver diagram](https://commons.wikimedia.org/wiki/File:Tuned_radio_frequency_(TRF)_receiver_block_diagram_2.svg) | Chetvorno, CC0 |
