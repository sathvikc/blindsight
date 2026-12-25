# Repeat a visible patch, not a semantic object count

The frozen gate passed for the narrow same-scale local patch operation.
Existing `locate_image` remains a strict single transformed-image locator.
The new API accepts an exact-sized query crop and returns independently
verified full RGB patches, or abstains on ambiguous/capped results.

## Real sources

| Method | Correct non-anchor / 54 | Correct anchors / 14 | False returned patches |
|---|---:|---:|---:|
| Existing strict locator | 0 | 0 | 0 |
| Naive grayscale correlation | 54 | 14 | 23 |
| Exact RGB equality | 43 | 14 | 0 |
| RGB witness | 46 | 14 | 0 |

The strict locator intentionally solves a different problem; zero here is
not evidence of inferior single-localization quality. The new method gains
only three additional real non-anchor hits over exact equality, with no
additional false matches, and rejects 23 false placements from naive
correlation. The value is an explicit multiple-occurrence interface rather
than a general recognition breakthrough.

| Source family | Correct non-anchor / annotated | Exact equality |
|---|---:|---:|
| Nautilus file icons | 12/12 | 12 |
| Dolphin folder/tab patches | 6/6 | 6 |
| Synaptic status boxes | 7/7 | 7 |
| GNU Chess same-background pawns | 7/7 | 7 |
| Basic local network diagram | 5/7 | 3 |
| JPEG telephone diagram | 0/1 | 0 |
| Scanned 1990 census black markers | 1/6 | 0 |
| Rendered 2020 census answer squares | 8/8 | 8 |
| Tree tower (single anchor only) | 0/0 | 0 |

Seven independent source families found at least one non-anchor patch.
Leaving out the strongest family (Nautilus, 12 matches) still gives 34/42
(81.0%) correct non-anchor patches. Overall non-anchor recall is 46/54
(85.2%), or 60/68 when including the obvious anchor crop. By intended use:
UI 25/25 non-anchor, game 7/7, diagrams 5/8, documents 9/14. Three real
cross-reference / different-background negative cases returned no matches.
The old scanned document and JPEG diagram are the main misses; the
rendered legal-form square patches are a geometry result, not selection
or interpretation of anyone's answers.

The selected real corpus contains manually enumerated same-scale locations
for these particular query rectangles, not general object categories.
A folder tab can match seven times without establishing a folder count.
A pawn on a different square color is not the same raster patch.
Queries drawn from the reference test local repeat appearance, not
independent camera identity or real-world recognition. Source-level
correlation and small breadth limit generalization.

## Controlled cases

The exact and JPEG-quality-96 controls recovered 10/10 true complete
placements, with zero extra matches. Naive grayscale recovered 10/10
with four extra placements across those two positives; exact pixel
equality recovered 5/10 with no extras. No transformed/occluded/recolored
nonmatch patch was accepted. The flat query, overlapping repeating pattern,
and 340-copy result cap returned abstention without a partial list.
The 340 actual copies and overlapping exact windows in these last two
controls are not semantically false; returning a partial/ambiguous list
is a **control contract failure**, not a false-object claim. Raw comparison
files count these outputs as ungraded/false relative to the intentionally
empty expected lists; do not add them to the four distractor errors.

Real candidate median / max wall time for in-memory search was 0.048 /
0.419 seconds, excluding file decoding. The existing locator and naive
baseline operate separately; no cross-machine latency claim. Input caps
and result checks also run through the installed API.

## Reproduce

The [protocol](PROTOCOL.md) and [source manifest](freeze.json) were frozen
before any matcher was run. All source references and licenses are listed
in the manifest. Download Wikimedia files with [download.py](download.py)
into a temporary source directory. Download the official [Census 2020
English informational questionnaire](https://www2.census.gov/programs-surveys/decennial/2020/technical-documentation/questionnaires-and-instructions/questionnaires/2020-informational-questionnaire-english_DI-Q1.pdf)
and render page 1 at 144 DPI with
`pdftoppm -png -r 144 -f 1 -l 1 -singlefile census2020.pdf census2020`.
No public source images are redistributed in this benchmark. Run from the
checkout, compare the generated manifest to the frozen version, then
measure using the unchanged baseline locator and the fixed research
candidate:

```sh
python benchmark/local-occurrences/freeze.py /tmp/sources /tmp/patches
git diff --exit-code -- benchmark/local-occurrences/freeze.json
PYTHONPATH=. python benchmark/local-occurrences/measure.py /tmp/patches /tmp/results.jsonl
```

Measurement rejects changed query/reference bytes. Full outputs, pixel
witness values and grading: [part 1](results-1.jsonl),
[part 2](results-2.jsonl), [part 3](results-3.jsonl),
[part 4](results-4.jsonl). The fixed research candidate was replayed
through the runtime API with identical boxes, reasons and evidence.
