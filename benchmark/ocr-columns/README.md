# Why document column evidence is not shipped

A column break should be supported by visible space and words on both sides,
not guessed from an image center or missing OCR. We tested a narrow experimental
detector for one sustained light corridor. **It fails the prespecified gate.
BlindSight remains 0.16.1 with no runtime, dependency or output change.**

## Results

The sample contains 18 different source documents from the independently
annotated DocLayNet test split, 11 separately sourced scanned/photographed
public-domain or CC-BY pages, and 17 drawn controls. Nothing was tuned after
the freeze. Challenges such as short body sections or mixed graphics are
reported separately and do not count as successes or negatives.

| Confirmation result | Candidate | Image center | Global empty OCR gap |
| --- | ---: | ---: | ---: |
| Rendered document positives, full gate | 3/5 | 5/5 | 4/5 |
| Actual scanned document positives, full gate | 0/2 | 1/2 | 0/2 |
| Drawn positives, actual OCR | 1/8 | 6/8 | 6/8 |
| Rendered document negatives falsely accepted | 1/10 | 10/10 | 2/10 |
| Scanned document negatives falsely accepted | 0/7 | 7/7 | 0/7 |
| Drawn negatives falsely accepted | 0/9 | 9/9 | 5/9 |
| Challenges with any result | 1/5 | 5/5 | 2/5 |

The center baseline does not establish a visible gap: it makes a partition
unconditionally, even on a blank image. Its positive result is judged with the
same band and word scoring, but it is not a real measured corridor. The global
gap uses only the widest full-page gap between recognized word extents and
cannot reject every false layout. The candidate abstains more, but its misses
are too frequent to justify an API.

### What worked

DocLayNet row 2201 (scientific article) recovered 807/807 graded actual words
inside a body band covering 96.06% of the annotated interval. Complete
whole-line bounds recovered only 739 of those words. Row 750 (financial report)
recovered 786/786 versus 770 using line bounds, over 97.79% of the true band.
Row 602 recovered 340/340 versus 340 line-bound words, over 98.27% of the band.
These three successes recovered 84 more graded actual word placements than
the conservative whole-line comparison within their returned bands.

All accepted positive public bands together had 2,414/2,414 correct graded
word placements, but that includes row 2400, which found the correct gutter
and only 49.24% of its annotated band. The preregistered minimum was 50%, so
it is a miss, not a fourth success. The public lane annotations are approximate geometry, not transcriptions.
Across the four accepted positive public bands, 44 additional associated words
were outside the graded lanes. They are not certified.

### What failed

- DocLayNet row 302 has three visual columns. Only its first gutter gave enough
  support for the candidate, so it returned one split and would combine the
  remaining lanes. That is a false acceptance under the frozen two-lane goal.
- The dense two-column political book scan and the ruled patent text scan both
  produced many recognized words (1,017 and 825) but no sustained corridor.
  This is a geometry failure, not proof that printing or scanning prevented OCR.
- The drawn oracle itself passed only 1/8 (the small-type page), exactly the
  actual OCR outcome. Large printed type leaves too few rows in many fixed
  24-stripe bands for the repeated-row criterion. Geometry, not recognition,
  is the limiting part of this experiment.
- Three negative scanned pages had missing OCR results, not a proven negative
  geometry result: the DPLA newspaper photograph, Internet Archive dictionary
  page and Wellcome dictionary image. None of the returned OCR records hit the
  word cap. These unavailable pages count as abstentions only.
- Native word order already stayed contiguous by visually annotated lane on
  every real and drawn positive page (one left/right transition each). This
  experiment is not an improvement in reading-order accuracy.

The candidate fails the gate on real recall (3/7, no scan), synthetic recall
(1/8), and one real negative acceptance. It is not adequate even before
considering different scripts, vertical writing, worn pages, photos and
document types outside this small selection.

A later design should consider measured word-height-adaptive bands and local
competing-lane evidence, including more than two observed gutters. It should
check tilted extent angles in actual pixel coordinates rather than the
prototype's normalized aspect-ratio condition, and distinguish a local
sub-corridor from a supported whole body. Any such change needs a new
source-disjoint confirmation set. The exposed sample is evidence, not a
new tuning target.

## Reproduce

The public document dataset is [DocLayNet-v1.2](https://huggingface.co/datasets/docling-project/DocLayNet-v1.2),
CDLA-Permissive-1.0, Pfitzmann et al., *DocLayNet: A Large Human-Annotated
Dataset for Document-Layout Segmentation*, KDD 2022. Selected test row IDs,
source-document names, page IDs, human annotation boxes, exact image hashes
and pinned dataset image revision are in `freeze.json`. The scan source pages,
authors and licenses are in the same freeze. No public images are redistributed.
The PDF dataset images are rendered JPEGs, not photographed scans; the separate
scan results are explicitly distinct.

With Python 3.12, Pillow 13.0.0, NumPy 2.3.5, OpenCV 4.14.0, Tesseract 5.5.0
and pytesseract 0.3.13:

```sh
python benchmark/ocr-columns/prepare.py /path/to/fixtures
python benchmark/ocr-columns/measure.py /path/to/fixtures /tmp/results.jsonl
cmp /tmp/results.jsonl benchmark/ocr-columns/results.jsonl
```

An installed 0.16.1 replay of five representative pages reproduced four rows
exactly (one public positive, the public three-column false acceptance, one
drawn positive and one drawn miss). The political book scan changed from 1,017
recognized words to unavailable OCR; a separate installed retry took 10.58s
and reported `Tesseract process timeout`. It remained a miss; the first-pass
scores and gate are unchanged. The five replay rows are in
[installed-replay.jsonl](installed-replay.jsonl). Thus exact replay can differ
when the unchanged OCR's existing timeout is reached; do not overwrite the
first pass or count unavailable OCR as a positive result. All 38 installed
wheel member bytes (including metadata) match the previous 0.16.1 wheel.

The prepare script downloads only the frozen rows and refuses mismatched
revision, metadata, annotation or raster hashes. If the public image service
has changed, retrieve the pinned assets instead of rewriting the freeze.
The evaluator resumes after interruption from a complete JSONL line per image;
start with a new output path for clean replay. It calls existing OCR once per
image, using the explicit 2,000-word cap and native extents. Raster loading is
separate only in this archived benchmark. No experimental runtime module,
Python public method, CLI or MCP option was added.

See [PROTOCOL.md](PROTOCOL.md) for the prespecified gate and
[results.jsonl](results.jsonl) for every result, including actual OCR source
counts, ungraded words, omitted band coverage and the separate synthetic oracle.
