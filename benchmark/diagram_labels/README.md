# Why labeled diagram paths are not shipped

We tested whether BlindSight can attach OCR text to rectangles and then show
that text along an observed diagram path. The geometry works. The OCR does not
yet produce enough separate lines for this to be useful as a path-label feature.

**Decision:** keep 0.14.1 unchanged. This folder is an experiment, not an API.

| Measure | Drawn (7 images) | Public (4 images) |
| --- | ---: | ---: |
| Annotated nodes matched by existing graph | 21/21 | 16/16 |
| True labels, given annotated boxes and lines | 19/19 | 22/22 |
| True labels, given detected boxes and annotated lines | 19/19 | 21/22 |
| Negative lines falsely assigned by nearest-center baseline (annotated boxes) | 4/4 | 6/6 |
| Negative lines falsely assigned by conservative containment (annotated boxes) | 0/4 | 0/6 |
| Exact OCR text and spatial match | 5/23 | 12/28 |
| Exact OCR lines attached to correct node | 2 | 9 |
| Exact OCR negative lines falsely attached | 0 | 0 |
| Expected directed paths found | 10/10 | 0/2 |
| Expected paths with any unique line evidence | 1/10 | 0/2 |
| Expected paths with a unique line on every node | 0/10 | 0/2 |

The actual OCR nearest-center baseline attached 12 exact positive lines
correctly and five exact negative lines incorrectly. Conservative containment
attached 11 correctly and abstained on all five negative lines. One additional
exact positive line was ambiguous. Public groups of words may have been
split differently from the human annotation: exact text-and-location matching
does not score these as correct. There are 31 unrated OCR lines (27 public, 4
drawn) including 11 public lines with geometrically definite associations.
Their text or attribution is **not** certified. There are 17 exact matched
annotations out of 51; that is a sample-specific exact-line score, not OCR word
accuracy.

This is why the oracle result is not a product result. The existing OCR often
groups horizontally separated labels into one line, e.g. “Validate Archive”
spanning two different boxes. The experiment reports both candidates instead of
pretending it belongs to one node. In a public image, it did attach "User",
"Discussions", "Watchlist", "Topics", "Tags", "Groups", "Suggestions", and
"Users" to the corresponding observed boxes. The other real positive is
"Problem solved". None of the expected public directed paths was recovered.
The colored, unlabeled flowchart is a no-text control; no node-label evidence
was invented. This sample is small, selected, and not a representative
distribution; unannotated boxes and labels are not scored.

The precommitted geometry gate passed: 41/41 positive oracle lines and 10/10
negative abstentions. Six explicit nested, border-touch, outside-image and
outside-box controls passed. But no fully labeled path was recovered, so we
reject the runtime feature on practical utility rather than treating the
geometry gate alone as sufficient. A candidate source change was removed;
this archive can rerun the exact scoring using the unchanged runtime.

## Next experiment

Tesseract's existing image_to_data produces measured left/top/width/height for
each recognized word. The current OCR module already maps those extents back
to the source image internally but exposes only word centers and line boxes.
An optional, explicit word-extent output could expose the measured bounds from
that same pass, respecting the existing word cap and deskew transform. It
must not construct a word box from a center, rerun OCR silently, or convert an
overlap into a semantic node name. Compare word-to-box association and scoped
path coverage on a new source-disjoint holdout before exposing a feature.
Existing scoped diagrams should keep frame-local node IDs and no cross-frame
path. No change to default JSON/text, dependencies or OCR behavior.

## Reproduce

The freeze is in `freeze.json`; `fixtures.py` captures rendered-source hashes,
licenses, selected manual labels and original synthetic drawing coordinates.
Fetch each SVG from its Wikimedia file page; save as the matching short name
(`flow.svg`, `problem.svg`, `example.svg`, `flow01.svg`). Render with:

```sh
inkscape flow.svg --export-type=png --export-filename=flow.png \
  --export-width=1200 --export-background=white --export-background-opacity=1
```

Repeat for the other three. The test used Inkscape 1.4, Python 3.12,
OpenCV 4.14.0, Tesseract 5.5.0 and DejaVu Sans. No public image is copied
into this repository. The four sources:

- [Flow - Process Diagram](https://commons.wikimedia.org/wiki/File:Flow_-_Process_Diagram.svg), Jorm (WMF) and Wikiwide, CC0.
- [Problem-Solving](https://commons.wikimedia.org/wiki/File:Problem-Solving.svg), KEBman, public domain.
- [Flowchart example](https://commons.wikimedia.org/wiki/File:Flowchart_example.svg), Manuela knoop, CC BY-SA 3.0.
- [Flowchart01](https://commons.wikimedia.org/wiki/File:Flowchart01.svg), Kenokabe, CC BY-SA 4.0.

From the repository root, use an installed copy of the unchanged package with
the OCR extra; run:

```sh
python benchmark/diagram_labels/fixtures.py /path/to/fixtures > /tmp/freeze.json
cmp /tmp/freeze.json benchmark/diagram_labels/freeze.json
python benchmark/diagram_labels/association.py
python benchmark/diagram_labels/measure.py /path/to/fixtures
```

`results.txt` contains the full per-image score and totals. The script
uses the actual existing OCR and graph modules, plus the archived experimental
geometry function. It measures only selected manually annotated public lines;
zero false assignments in this subset is not a guarantee on all OCR.
