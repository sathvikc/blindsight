# Quarter-turn and scale occurrence search: not ready to ship

**Decision: keep version 0.17.0 unchanged.** A finite template search with
full-color pixel witnesses can locate transformed opaque copies. The
frozen real and controlled gates failed, however. It is not robust enough
to add a new public API or weaken the existing same-scale finder.

This evaluated a fixed grid of 22 scales and four quarter turns. All
actual source rasters, manually annotated query/target boxes and
licenses are recorded in the [freeze manifest](freeze.json). The
[protocol](PROTOCOL.md) and source annotations preceded the first matching
run. The published icon-size chart, independently authored card artwork,
historical/printed scans and diagram illustrations are existing authored
assets. The two pasted photo-background cases are deliberately controlled,
not natural occurrence evidence.

## Real results

| Method | Correct transformed / 36 | All correct / 60 | Unmatched returns |
|---|---:|---:|---:|
| Existing same-scale finder | 0 | 10 | 0 |
| Existing strict single locator | 0 | 4 | 0 |
| Naive grayscale finite-grid correlation | 23 | 47 | 7 |
| RGB witness with overlap checks | 12 | 31 | 1 |

Neither existing operation was designed to solve multiple transformed
placements. The current candidate filtered many naive unmatched
placements but missed nearly two-thirds of the transformed truth. It
correctly retrieved 10 obvious anchors and nine other unchanged
repetitions; neither counts toward transformed recall.

| Independent positive source family | Transformed correct / truth, RGB witness | Naive |
|---|---:|---:|
| Nuvola icon-size chart | 1/10 | 4 |
| Byron Knoll card art | 3/3 | 3 |
| GW Simulations card art | 4/4 | 4 |
| Cburnett card art | 1/3 | 1 |
| OpenClipArt card art | 1/3 | 3 |
| French 1850 printed scan | 0/1 | 0 |
| World Web Playing Card Museum scan | 0/8 | 6 |
| Roo72 circuit illustration | 1/3 | 1 |
| Padleckas road marking illustration | 1/1 | 1 |

By intended use: UI 1/10, authored card art 9/13, printed scans 0/9,
diagrams 2/4. Removing the strongest family (GW Simulations, 4/4) leaves
8/32 transformed successes. Both real cross-source negatives produced
no candidate matches; naive correlation emitted two on the different-symbol
card negative.

The frozen candidate produced one unmatched returned diode patch at
rotation 0 where the manually annotated lower-right box expected 180.
Inspection suggests that repeated diode symbol's actual orientation may
have been ambiguously or incorrectly annotated. The frozen truth and grade
are preserved. Even treating this record favorably would not reach the
required recall, leave-one-family-out or timing bars.

Candidate real transformed recall 33.3% (required 65%), leave-strongest-out
25% (required 55%), overall returned-patch precision 31/32 = 96.9%
(required 98%). All matched real candidate corners are within the
frozen tolerance; median maximum corner difference 1.0 px, largest
3.162 px. Corner error reflects manually annotated patch margins as well
as localization. No guarantee about untested angles, sizes or objects.

## Controlled cases and cost

The separately composed icon-on-photo example recovered all six known
quarter-turn/scaled patches with exact corner coordinates. The independently
composed JPEG-photo case found none of six transforms, because the query
crop was too low in texture to pass the preregistered texture check before
matching. This is a real gate failure, but **not** evidence that JPEG
encoding itself breaks the algorithm; the selected controlled texture is
a limitation. We did not replace it after seeing the output.

Flat query and overlapping repeating stripe controls abstained without
partial lists. No match was returned for the explicitly unsupported
35-degree control; the old strict locator correctly found a transformed
patch there (its scope includes arbitrary rotation), even though the
quarter-turn grader marks that result out of scope. The candidate
recovered 6/12 controlled transformed targets (required 90%), no false
returned placements. No general scale/rotation claim follows from the
successful six.

In-memory real search: RGB candidate median 2.587 s, max 9.520 s (frozen
max was 8 s); gray naive median 0.600 s, max 1.694 s. Old same-scale
median 0.043 s, max 0.177 s. These timings exclude file decoding for the
two prototype routes; old public operations include file decode. They
are single-host measurements, not universal latency guarantees.

## Reproduce

Use BlindSight 0.17.0 dependencies, Pillow, Inkscape and Tesseract if
installed (no OCR is called here). Run [download.py](download.py) from
a temporary source directory; it downloads listed Wikimedia originals
and renders the SVGs at 500 px width with white background. Download
[Big Bend National Park PB112611.jpg](https://commons.wikimedia.org/wiki/File:Big_Bend_National_Park_PB112611.jpg)
as `background.jpg`; this public-domain NPS photo is used only for
the controlled composites. The local filename `tangram.svg` is the
OpenClipArt Simple h 3 card, not a tangram source.

```sh
python benchmark/transformed-occurrences/freeze.py /tmp/sources /tmp/patches
git diff --exit-code -- benchmark/transformed-occurrences/freeze.json
PYTHONPATH=. python benchmark/transformed-occurrences/measure.py /tmp/patches /tmp/results.jsonl
```

The source and prepared image hashes must agree with the frozen manifest;
do not silently replace changed downloads. Raw returned geometry, grades,
timings, and full pixel evidence: [part 1](results-1.jsonl),
[part 2](results-2.jsonl), [part 3](results-3.jsonl), [part 4](results-4.jsonl).
