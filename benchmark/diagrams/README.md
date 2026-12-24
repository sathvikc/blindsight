# Raster connections and paths

The [frozen rule](PROTOCOL.md) supports **opt-in** use. This is a
small test of outlined boxes and orthogonal strokes on selected diagrams.
It says little about the frequency of errors on an arbitrary screen.

On the [Shannon communication system](https://commons.wikimedia.org/wiki/File:Shannon_communication_system.svg)
render the detector found all six blocks and five directions. Two routes
converge on the small central square. The IDs are from the pixels alone.

```text
0 → 1 → 4 → 2 → 3
        ↑
        5
```

With the local raster, `d.diagram_path(0, 3)` returns link indices
`[0, 1, 2, 3]`. Starting at 5 yields `[4, 2, 3]`. The reverse from
3 to 0 gives `None`. The labels and the meaning of the arrows play no part.
See [raw results](confirm-after.json) and [the wheel check](check_wheel.py).
A [smaller offline example](../../examples/diagram_paths.py) breaks just
one stroke and reruns the query.

## Confirmation

Cases and scoring policy frozen at `f676ee1`. Implementation and executable
scorer frozen at `304203c`. No detector retuning on confirmation. Subsequent
text formatting distinguishes a straight path, one bend and multiple bends.
The installed wheel reproduced the exact module JSON on all 30 inputs.

Triples below give true positives / false positives / misses. Exact requires
the entire box, unordered pair and directed arrow multisets to match. Silent
means no links. Misses include abstentions. All 32 emitted links passed the
structural evidence check. It validates coordinates and references, not
arrow meaning, every path pixel or absolute geometric accuracy.

| Cases | Method | Boxes | Pairs | Arrows | Exact | Silent | Median ms |
|---|---|---|---|---|---|---|---|
| 16 synthetic | 0.7.4 | 0/0/56 | 0/0/31 | 0/0/29 | 1 | 16 | 22.54 |
| | Alignment | 56/0/0 | 22/19/9 | 17/24/12 | 2 | 1 | — |
| | Diagram | 56/0/0 | 25/0/6 | 24/0/5 | 13 | 9 | 23.94 |
| 5 public | 0.7.4 | 0/0/32 | 0/0/19 | 0/0/24 | 0 | 5 | 29.28 |
| | Alignment | 23/2/9 | 12/8/7 | 11/9/13 | 0 | 0 | — |
| | Diagram | 23/2/9 | 7/0/12 | 7/0/17 | 1 | 3 | 32.29 |
| 21 combined | 0.7.4 | 0/0/88 | 0/0/50 | 0/0/53 | 1 | 21 | 25.41 |
| | Alignment | 79/2/9 | 34/27/16 | 28/33/25 | 2 | 1 | — |
| | Diagram | 79/2/9 | 32/0/18 | 31/0/22 | 14 | 12 | 24.17 |

| Combined precision / recall | Boxes | Pairs | Arrows |
|---|---|---|---|
| 0.7.4 | undefined / 0% | undefined / 0% | undefined / 0% |
| Alignment | 97.5% / 89.8% | 55.7% / 68.0% | 45.9% / 52.8% |
| Diagram | 97.5% / 89.8% | 100% / 64.0% | 100% / 58.5% |

- 0.7.4 `structure,shapes` has line and shape evidence but no corresponding
  box bounds or graph claims. It gets the blank graph on the bar control.
  Alignment is a stronger comparison. It uses *the same detected boxes*,
  including mistakes, predicts a right or downward arrow to each next
  overlapping neighbor and ignores strokes. It found more public pairs,
  with eight wrong ones. It invented seven synthetic and four public
  pairs on cases having no pair targets. Diagram invented none there.
- The detector recovered both opposite elbow routes between the registers
  and combinational logic in [A Basic Computer](https://commons.wikimedia.org/wiki/File:ABasicComputer.svg),
  while missing ten other connections. A small space between strokes
  counted as an extra box. The other extra was part of a loudspeaker
  symbol. Seven missed rectangles came from the faint outlines and panels
  of the architecture figure. Both compilation arrows were rejected where
  lettering touches the shaft.
- The vertical Graphviz cascade lost all four connections. Its two-pixel
  contact narrows to one pixel off the chosen ray. The scaled detour and
  rectangular terminal cap each lost one link. The mixed crossing case kept
  the independent arrow and abstained on the intersection. A failure to
  trace is never evidence of disconnection.
- Development had nine cases, 23 boxes, eight links and seven directions.
  Diagram recovered these exactly after development. Alignment returned
  6/5/2 pairs and 4/7/3 arrows. Development informed the detector.
  The same drawing routines recur across splits. Only three public
  confirmation figures contain actual box-pair targets, and the dense
  computer figure dominates public misses. Zero measured false links
  cannot establish a zero population error rate.

## Reproduce

Run `python benchmark/diagrams/score.py` to recount both splits from saved
raw module outputs and timings without downloads. See [source credits,
licenses and method](PROTOCOL.md). For full replay, use Python 3.12.16,
NumPy 2.3.5, Pillow 13.0.0, OpenCV 4.14.0, Linux x86-64, DejaVu Sans,
Graphviz dot 2.42.4 and Inkscape 1.4. These last tools are fixture-only.
The explicit preparation step downloads seven pinned SVGs, verifies each
SHA-256 and renders on white. Different fonts and renderer builds can change
raster bytes. Stop at a mismatch and review the environment. Keep the
original manifest intact.

```sh
# From the repository root in an environment with dependencies installed
set -e
b="$PWD/benchmark/diagrams"
work=$(mktemp -d)
mkdir "$work/base"
git archive 693ff440b52318e179e61850b569101b3219020a | tar -x -C "$work/base"
python "$b/prepare.py" "$work/images"
python "$b/fixtures.py" "$work/images"
cp "$b/score.py" "$b/cases.json" "$work/"
for split in dev confirm
do
  (cd "$work/base" && PYTHONPATH=. python "$b/measure.py" "$work/images" "$split" before) > "$work/$split-before.json"
  PYTHONPATH=. python "$b/measure.py" "$work/images" "$split" after > "$work/$split-after.json"
done
python "$work/score.py"
python -m pip wheel . --no-deps -w "$work"
python -m pip install --no-deps --target "$work/lib" "$work"/blindsight-0.8.0-*.whl
(cd "$work" && PATH="$work/lib/bin:$PATH" PYTHONPATH="$work/lib" python "$b/check_wheel.py" "$work/images")
```

For each case, measure five warm public extractions including decode with
one OpenCV thread. The table gives the median of per-image medians. No
OCR, timing of rendering, startup, or isolated CPU. The work differs
between versions. These measurements give a cost estimate, not a speedup.
[Design and follow-up experiments](../../docs/design/DIAGRAMS.md).
