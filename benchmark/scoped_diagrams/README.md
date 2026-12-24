# Routes inside observed frames

**Decision: experimental opt-in in 0.10.0.** Reuse two existing detectors.
The whole-image box detector clears each accepted box, including its
interior, before finding wires. This can discard a full graph inside a
rectangular enclosure. Instead measure the enclosure, crop to its witnessed
inner strips, and trace locally. Return the path in original normalized
coordinates and the frame ancestry. No caller-selected rectangle or OCR
label is needed.

A [runnable example](../../examples/scoped_diagram_paths.py) draws two
independently outlined nested frames with three boxes and two arrows inside.
Querying the innermost frame returns `{"frames":[0,1],"links":[0,1]}`.
Erasing a short pixel strip from the first arrow gives `None` for that
route; the second arrow remains supported. Node and link IDs are local to
each frame's graph.

## Frozen actual comparison

Baseline: exact 0.9.1 `d9851ea71e4360f81423d846b96da054518daaea`,
using both original `diagram` and `containment` modules. Candidate:
`7a7d4ce` using `scoped_diagram`. Synthetic geometry/truth was committed
at `1f4889f`; public raster hashes and human-annotated truth at `7cacf96`,
before detector implementation. See the [protocol](PROTOCOL.md).

The first scoring implementation wrongly treated two close, nested outline
matches as ambiguous even when one was exact. Its uncorrected results are
retained. The symmetric scorer fix `65eba8f` uses the unique maximum IoU
at the same frozen 0.8 threshold and also restricts baseline endpoint
matching to nodes inside the requested frame. No detector or truth was
changed for the rerun.

| Corpus | Method | Correct positive routes | Correct measured negatives | False answers | Abstentions |
|---|---|---:|---:|---:|---:|
| 12 synthetic scored images | 0.9.1 | 0 / 15 | 21 / 21 | 0 | 0 |
| | Scoped | **14 / 15** | **21 / 21** | 0 | 0 |
| 4 public scored images | 0.9.1 | 0 / 2 | 3 / 5 | 0 | 2 |
| | Scoped | 0 / 2 | 3 / 5 | 0 | 2 |

One synthetic dev image is excluded, one broken-frame synthetic control
withheld a scope, and four public sources have no scored route questions;
no target query was promoted to a false scoped route in those controls. The
candidate's one missed synthetic route has a dot-like connector stroke that
is physically contiguous but rejected as an unsupported local path. The
scope ancestry (including two nested frames and a 1800-pixel raster
resampled to the 1600-pixel working limit) was correct for the 12 scored
synthetic cases. The 21 negative answers are absence of a **measured**
route between measured endpoints, not proof of semantic disconnection.

**The public set did not gain a positive answer.** The swimlane example
contains actual arrows crossing shared vertical rules; neither method
recovered the two annotated routes. The UML package uses a dashed line
(the contiguous-stroke contract does not support it); the component and
object storage examples did not establish their annotated enclosing frames.
Other public drawings include rounded/filled boundaries, heavy arrows,
diagonals and no enclosure. There were no returned scoped links on these
eight public images. This dataset does not establish accuracy on arbitrary
diagrams, dashboards or screenshots, and this release does not claim that.
It establishes a bounded, opt-in fix for a particular structural failure.

The [pixel check](verify_witnesses.py) independently mapped all 18 returned
scope graphs back into the working-image coordinate space. All boxes were
strictly inside the corresponding witnessed crop; all 21 links had
orthogonal paths and 2,459 sampled centerline pixels (endpoints included)
fell on selected-polarity ink, with no non-ink samples. This is not a general
proof of arrow semantic identity.

## Controlled real-raster check (post hoc, not confirmation)

The already-known [Shannon communication system](https://commons.wikimedia.org/wiki/File:Shannon_communication_system.svg)
raster, by Wanderingstan and Stannered (public domain), has six detected
boxes and five directed links in the original 0.9.1 graph. We deliberately
selected it *after* the trial to isolate the nesting failure with a real
drawing rather than a new accuracy claim. Paste the exact pinned 960-pixel
raster unchanged on a white padded canvas, add one or two enclosing
rectangles, and repeat extraction.

| Raster | Original graph boxes / links | Scoped graph boxes / links in innermost frame |
|---|---:|---:|
| Unmodified, no frame | 6 / 5 | not needed |
| One added frame | 7 / 0 | 6 / 5 |
| Two added frames | 8 / 0 | 6 / 5 |

For each framed variant, every node ID, bounding box and all five link
endpoints, arrowhead IDs and path points match the original graph exactly
after translating the coordinates by the padding; the four-link route
survives with the correct frame ancestry. This is a deliberate intervention
on a known positive source, not an independently drawn or newly selected
public success. The eight-source confirmation results above remain
unchanged.

```sh
PYTHONPATH=/tmp/scoped-baseline python benchmark/scoped_diagrams/controlled_public.py /tmp/scoped-controlled baseline
PYTHONPATH=. python benchmark/scoped_diagrams/controlled_public.py /tmp/scoped-controlled candidate
```

[Controlled baseline](controlled-baseline.json) and
[controlled candidate](controlled-candidate.json).

## Cost

Three runs per image, median per image followed by median across the group,
including decoding. JSON sizes include module result objects but exclude
the surrounding descriptor. Python 3.12.16, OpenCV 4.14.0, NumPy 2.5.5,
Pillow 13.0.0, Inkscape 1.4. Same shared cloud machine; no generalized
latency improvement claim.

| Corpus (all confirmation images/controls) | Baseline ms | Scoped ms | Baseline JSON bytes | Scoped JSON bytes |
|---|---:|---:|---:|---:|
| 13 synthetic | 44.11 | 33.30 | 3,083 | 3,396 |
| 8 public | 184.46 | 209.39 | 3,413.5 | 3,306.5 |

The baseline runs two passes; the candidate runs one enclosure detector
and several local diagram passes. Different workloads explain why local
costs can move in both directions. These measurements do not establish
peak process memory, and include no OCR.

## Design boundaries

- Refuse clipped node outlines and residual link components touching a crop
  edge. Cropping never gives permission to connect wires across scopes.
- Skip frames with competing parents or overlapping/touching outlines, as
  well as their descendants. There is no nearest-label assignment, identity
  merge, cross-frame inference or extra OCR pass. A nested box can occur in
  more than one scope; those IDs deliberately aren't interchangeable.
- If the containment detector refuses its hierarchy, the candidate cannot
  generate scopes. Cap the candidate at 48 eligible frames and four working
  image-equivalents of cropped pixels; then refuse the complete set instead
  of silently returning a prefix. Four pixel passes is a crop-work budget,
  not an end-to-end memory or CPU bound. The detector still inherits scale,
  outline, polarity, stroke, branching and arrowhead limitations.
- All existing default outputs and explicit detectors are unchanged. Select
  only `scoped_diagram` when interested in frame and local path evidence;
  it already embeds the containment data. Separately requesting
  `containment` repeats that independent detector.
- Query validation reuses the original diagram/forest validators; available
  malformed forest, selected graph or invalid scope index is an error.
  Same-node query yields an empty link list; omitted/unavailable or skipped
  scope yields `None`.

## Reproduce locally

Seven of the eight public sources were not used in the previous diagram
benchmark; ABasicComputer was retained as a known difficult control. All
eight sources are rendered unmodified apart from SVG rasterization.
No external SVGs or PNGs are checked in, and no runtime downloads occur.

| Source | Author(s) and license |
|---|---|
| [Approvals.svg](https://commons.wikimedia.org/wiki/File:Approvals.svg) | Paul Kerr, SVG uploaded by Dino.korah; [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| [UML diagrams overview.svg](https://commons.wikimedia.org/wiki/File:UML_diagrams_overview.svg) | Derfel73, Pmerson; current revision by Sae1962; public domain dedication |
| [Reactor Pattern - UML 2 Component Diagram.svg](https://commons.wikimedia.org/wiki/File:Reactor_Pattern_-_UML_2_Component_Diagram.svg) | Zar2gar1; [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| [UmlPd Diagram-1.svg](https://commons.wikimedia.org/wiki/File:UmlPd_Diagram-1.svg) | Stkl, based on Gubaer; [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| [UmlVerteilungsdiagramm.svg](https://commons.wikimedia.org/wiki/File:UmlVerteilungsdiagramm.svg) | Stkl, based on Gubaer; [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) |
| [ABasicComputer.svg](https://commons.wikimedia.org/wiki/File:ABasicComputer.svg) | Lambtron, SVG by Surachit; [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| [CPU block diagram.svg](https://commons.wikimedia.org/wiki/File:CPU_block_diagram.svg) | R. S. Shaw, SVG by Booyabazooka; [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) or GFDL |
| [High level object storage architecture.svg](https://commons.wikimedia.org/wiki/File:High_level_object_storage_architecture.svg) | Leoinspace, Predatorix; [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |

```sh
python benchmark/scoped_diagrams/prepare.py /tmp/scoped-input
git worktree add --detach /tmp/scoped-baseline d9851ea71e4360f81423d846b96da054518daaea
PYTHONPATH=/tmp/scoped-baseline python benchmark/scoped_diagrams/measure.py baseline /tmp/scoped-input/synthetic /tmp/scoped-input/public
PYTHONPATH=. python benchmark/scoped_diagrams/measure.py candidate /tmp/scoped-input/synthetic /tmp/scoped-input/public
PYTHONPATH=. python benchmark/scoped_diagrams/verify_witnesses.py /tmp/scoped-input/synthetic /tmp/scoped-input/public
```

Exact source and decoded pixel hashes are in [public.json](public.json)
and [synthetic.json](synthetic.json). Raster font/tool differences cause
the preparation check to fail rather than silently changing the corpus.
Original measured [baseline](baseline-original.json) and
[candidate](candidate-original.json) results are retained alongside corrected
[baseline](baseline.json) and [candidate](candidate.json) scores.

Same-path regression hashes for the exact baseline and candidate were
identical for all 22 rasters: default text/JSON (with real Tesseract available),
explicit diagram text/JSON and containment text/JSON, 132 comparisons.
See [the shared hashes](unchanged-descriptor-hashes.json) and
[regression.py](regression.py).


The full repository suite passed 378 tests (including the declared optional
ZXing dependency). The wheel built and installed locally; all 22 scoped
JSON payloads matched through installed Python, CLI and actual MCP stdio.
The source preparation script also reproduced all 22 frozen raster hashes.
No package was published. The build emitted the pre-existing setuptools
license-table deprecation warning, unrelated to this feature.

### 0.10.1: validate mutable scoped output

Independent review found a text-rendering safety defect in 0.10.0. On the
actual extracted branch fixture, changing a measured frame's parent to
itself made text rendering time out after three seconds. Negative and
boolean scope IDs produced misleading frame headings; an out-of-range ID
leaked `IndexError`. The route query already rejected malformed lineage.

This patch uses one validator for the measured forest and scope IDs in both
rendering and queries. It follows an immutable parent snapshot and validates
displayed graph node IDs, endpoints and arrowhead references. The internal
scope extraction ancestor walk also uses the validated snapshot. Malformed
relationships now raise `ValueError` cleanly, including cycles outside a
queried branch. No pixel detection, valid output schema or meaning changes.

On all 22 same-path frozen rasters, exact JSON and text hashes were
unchanged for default, diagram, containment and scoped selection (176
comparisons). All 650 scoped route answers, including self/negative and
both direction choices, were byte-equivalent in canonical JSON. The
[shared hashes](unchanged-0.10.1-render-hashes.json) and
[parity script](render_regression.py) record this check. The absolute source
path is included in text/JSON, so compare both versions using the same
input locations.

A manually assembled reverse-ID forest with 25,000 parents rendered in
0.032s and queried in 0.025s; 100,000 parents rendered in 0.085s and queried
in 0.066s. Introducing an end-to-start cycle was rejected in 0.007s and
0.037s respectively. These are one-host observations, not general extraction
performance measurements; actual frame extraction is bounded far below
these counts.

The full 0.10.1 suite passed 398 tests, including 20 added validation
regressions. The installed wheel matched all 22 scoped Python, CLI and
actual MCP JSON and text outputs. No package was published.
