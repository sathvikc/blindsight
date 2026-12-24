# Which visible rectangle contains which?

**Decision: opt-in in 0.9.0.** No vision model, OCR, learned layout or caller
geometry. A frame must have four observed directional strokes and actual
corner intersections. Strict geometric enclosure is not semantic ownership.
The default and the earlier diagram graph are unchanged.

The [example](../../examples/containment_paths.py) creates three images. In the
first, the small rectangle has path `[1, 3]` inside the left panel. In the
second, moving it right returns `None` for that path and `[2, 3]` for the right
panel. In the third, removing the outside border leaves two measured roots.
The detector sees only the raster each time.

## Frozen comparison

The branch began at `f15216143e107359cf756dcdd2d295c87553523a`.
Fixture program, hashes and truth were committed at `fb52e69`, scoring and
acceptance at `c8348a2`, and the candidate at `2cf151c` before measuring
confirmation. Only five development scenes were used before freezing. The
baseline uses the actual previous `diagram` extractor with the simplest
nearest containing-box rule; it is not a hypothetical detector. The
candidate uses the actual new Python API. See [the protocol](PROTOCOL.md).

Boxes and immediate-parent columns show true / false / missed counts. Full
positive answers require the entire ancestor-to-child chain, including
endpoints, to agree. Exact requires all boxes and immediate edges to match.
The three explicitly ambiguous synthetic cases are separate below.

| Corpus | Method | Boxes | Immediate parents | Full positive queries | False queries | Exact images |
|---|---|---:|---:|---:|---:|---:|
| 18 synthetic | 0.8.0 box nesting | 57 / 4 / 17 | 43 / 0 / 14 | 68 / 88 | 0 | 13 / 18 |
| | Containment | 74 / 0 / 0 | 57 / 0 / 0 | 88 / 88 | 0 | 18 / 18 |
| 4 public | 0.8.0 box nesting | 3 / 0 / 15 | 0 / 0 / 12 | 0 / 22 | 0 | 0 / 4 |
| | Containment | 16 / 0 / 2 | 9 / 0 / 3 | 19 / 22 | 0 | 2 / 4 |

All 110 emitted frames, including development and ambiguous cases, passed the
independent [pixel witness audit](verify_witnesses.py): each normalized side
strip contained a contiguous row/column at the stated threshold and polarity,
all four corners had observed intersection pixels, and every parent strictly
enclosed the child within its inward strip bounds. This checks the spatial
evidence, not the meaning of the pixels.

| Corpus | Method | Negative queries with matched endpoints and no measured path | Abstained (positive + negative) | Median module JSON bytes | Median extraction ms |
|---|---|---:|---:|---:|---:|
| Synthetic | 0.8.0 | 174 / 218 | 64 | 297 | 15.0 |
| | Containment | 218 / 218 | 0 | 2,233 | 19.7 |
| Public | 0.8.0 | 6 / 98 | 114 | 37 | 15.7 |
| | Containment | 91 / 98 | 10 | 1,616 | 62.9 |

These negative answers mean there was no measured path between detected
endpoints, not proof of absence. Module-only JSON byte counts include evidence
coordinates and all fields, not a text-token estimate. Latency includes image
decode and three runs per method, then median across images; Python 3.12.16,
OpenCV 4.14.0, Pillow 13.0.0, NumPy 2.3.5. This is one machine and a small
sample, not a broad speed or accuracy ranking. Development scores used
17 positive answers (baseline 14, candidate 17).

## What worked, and what didn't

The fixed-threshold hole detector missed faint outlines on light canvases.
The new module recovered those along with dark mode, moved controls, a
removed border, partial occlusion (did not invent the missing outer frame),
and the outer frame of a grid without claiming the grid's interior negative
spaces as separately outlined frames. It did not require labels.

On the actual [Nestedsets.svg](https://commons.wikimedia.org/wiki/File:Nestedsets.svg)
image, all ten frame boxes, nine immediate-parent edges and nineteen positive
ancestor chains were recovered. Diagonal connecting lines touching boxes did
not defeat the directional stroke evidence.

On [Computer structure.svg](https://commons.wikimedia.org/wiki/File:Computer_structure.svg),
the blue outer frame with a shadow and red connecting strokes was missed; five
other frames were recovered. Consequently all three known parent relationships
were missed. The rounded/filled internal layers in
[Computer abstraction layers-sat.svg](https://commons.wikimedia.org/wiki/File:Computer_abstraction_layers-sat.svg)
are out of scope, and the outer frame was also missed. The
[Lattice of rectangles.svg](https://commons.wikimedia.org/wiki/File:Lattice_of_rectangles.svg)
outer perimeter was recovered, without claiming independent cells. Four
public diagrams cannot establish how this performs on arbitrary screenshots,
and no real-world UI screenshot is in this confirmation. The synthetic UI-like
layouts are original. The scope excludes rounded or filled-only panels, curved
edges, labels, inferred roles and occlusion recovery.

Three ambiguity controls are deliberately not scored against one intended
semantic tree. The parallel-stroke example recovered two independent frames,
not the shared-border rectangular negative space; the overlapping rectangles
were both reported with an overlap conflict and no parent; the touching panel
only recovered the outer frame. The test
`test_shared_edge_ambiguity_same_raster` constructs two different source
interpretations (two connected frames versus three shared-edge rectangles)
with exactly equal raster bytes. The returned geometry is identical. No
pixel-only algorithm can establish which interpretation the author intended.
A missing frame, missing parent or no path is not proof that there is no
semantic container. Unusual dense masks or too many frame hypotheses trigger
explicit abstention rather than a silently truncated tree.

## Reproduce

Public sources are fetched only by the explicit benchmark setup, rendered
locally with Inkscape 1.4 at 960px wide on an opaque white background, and
verified by source SHA-256 and decoded RGB SHA-256 in [cases.json](cases.json).
No third-party SVG or PNG is committed.

- [Nestedsets.svg](https://commons.wikimedia.org/wiki/File:Nestedsets.svg), Daf-de,
  [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) or GFDL.
- [Computer structure.svg](https://commons.wikimedia.org/wiki/File:Computer_structure.svg),
  MesserWoland based on Pierfranco, [CC BY-SA 2.5](https://creativecommons.org/licenses/by-sa/2.5/).
- [Computer abstraction layers-sat.svg](https://commons.wikimedia.org/wiki/File:Computer_abstraction_layers-sat.svg),
  Miko3k / translated by R ashwani Banjan Murmu, [CC0](https://creativecommons.org/publicdomain/zero/1.0/).
- [Lattice of rectangles.svg](https://commons.wikimedia.org/wiki/File:Lattice_of_rectangles.svg),
  Daniel Maak, [CC0](https://creativecommons.org/publicdomain/zero/1.0/).

```sh
python benchmark/containment/prepare.py /tmp/containment-input
PYTHONPATH=. python benchmark/containment/measure.py /tmp/containment-input baseline confirm
PYTHONPATH=. python benchmark/containment/measure.py /tmp/containment-input candidate confirm
PYTHONPATH=. python benchmark/containment/measure.py /tmp/containment-input candidate public
PYTHONPATH=. python benchmark/containment/verify_witnesses.py /tmp/containment-input
```

The baseline detector was unchanged in 0.9.0; the earlier checkout can also
be used with this scorer via PYTHONPATH. Raw evidence, queries and timing:
[development baseline](dev-before.json), [development candidate](dev-after.json),
[confirmation baseline](confirm-before.json), [confirmation candidate](confirm-after.json),
[public baseline](public-before.json), [public candidate](public-after.json).

## Compatibility and packaging

The existing default JSON and text descriptors and standalone diagram JSON
were byte-equivalent across 85 input rasters: 30 earlier diagram images, 24
topology-study scratch images, and 31 new-input images (30 scored or ambiguity
cases plus an exploratory unscored raster). Comparison used the exact prior
branch head and the candidate with py3.12 on the same paths; see
[matching hashes](unchanged-descriptor-hashes.json) and [runner](regression.py).
The full test suite passed 314 tests. The installed 0.9.0 wheel reproduced all
30 frozen containment payloads exactly, along with the Python query, CLI and
MCP JSON outputs from outside the checkout. [Wheel replay](check_wheel.py).
No publish or tag was performed.
