# Box connections · frozen protocol

No OCR, annotation, vector data, crop, color key or coordinates go into extraction.
Only RGB PNGs. Build with fixtures.py and verify the manifest's decoded RGB digest.
Manual labels on public renders, drawing coordinates on original layouts, source
edges and plain-layout bounds on original Graphviz examples. Splits separate cases,
not all renderers or styles. No previous Blindsight examples reused. Inspect dev
outputs only until code, scoring and decision rule are committed. Do not adjust
the detector or benchmark after seeing confirmation.

A node target is a drawn rectangular block (including rounded, filled and outer
containers). Each link is one identifiable direct box-to-box stroke, endpoints
given as zero-based indices into boxes. > means a visible head on the second
end, = both ends, - no head. Count separate routes between a pair separately.
Ignore arrows to text alone, other shapes, margins, and links through an
intermediate symbol. The computer figure includes all visually traceable routes
including color-separated crossings and routes across frames. The synthetic
monochrome plus and T controls deliberately have no unambiguous pair. Missing
ink, floating dividers and occluded shafts do not justify connecting the ends.
The cap has a shaft but no arrowhead. Negative claims are never required.

Greedily assign normalized predicted boxes to truth one-to-one by decreasing
intersection over union (minimum 0.75). Score nodes, unordered endpoint pairs
and individual arrow facts (ordered tail, head) as multisets. Duplicate, wrong
and unmatched outputs cost false positives. A link with no head prediction
makes no arrow claim. Misses include abstentions. Report TP, FP, FN, precision,
recall, exact whole scenes (all three multisets), cases with no emitted pair
and false pairs on controls. Separately check evidence completeness per emitted
link (existing distinct IDs, finite unit path, orthogonal nonzero steps, endpoints
close to indicated boxes within 1% of the long side, heads belong to endpoints).
This is structural validation, not proof each ink pixel is correct.

Compare public extract on 693ff44 with structure,shapes (retain raw output,
neither defines box coordinates or links) and candidate diagram alone. Also
compare an alignment heuristic using the *same detected nodes*, no oracle.
From each box choose the nearest right neighbor overlapping vertically and
nearest lower neighbor overlapping horizontally, predict right/down arrows.
Report warm wall ms for extraction including decode, excluding JSON and scoring,
median of five after one warmup per case, same host, single OpenCV thread.
Heuristic postprocessing depends on the candidate and isn't a standalone timer.
No speedup claim. Show public and synthetic results separately. Consider opt-in
only if confirmation shows >90% pair precision, higher pair recall than alignment
on synthetic cases, zero synthetic control pair errors, correct public arrows
and no wrong public arrow direction. Otherwise keep as research. No claim about
arbitrary diagrams, calibrated probability, text or process meaning.

## Public sources

Render these specific SVGs locally with Inkscape 1.4 on white at width 960.
No image assets redistributed. Attributions and license choices follow each
linked file page. Renders for this evaluation only change format, background
and scale. [BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/),
[BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/),
[CC0](https://creativecommons.org/publicdomain/zero/1.0/).

- [Simple feedback control loop](https://commons.wikimedia.org/wiki/File:Simple_feedback_control_loop.svg), Chetvorno after Ap and Ikiwaner, BY-SA 3.0
- [Block Diagram for Feedback](https://commons.wikimedia.org/wiki/File:Block_Diagram_for_Feedback.svg), Brews ohare and Serenthia, BY-SA 3.0
- [Shannon communication system](https://commons.wikimedia.org/wiki/File:Shannon_communication_system.svg), Wanderingstan and Stannered, public domain
- [C compilation steps](https://commons.wikimedia.org/wiki/File:C_compilation_steps.svg), Jfmantis, BY-SA 3.0
- [A Basic Computer](https://commons.wikimedia.org/wiki/File:ABasicComputer.svg), Lambtron and Surachit, BY-SA 4.0
- [Superheterodyne receiver block diagram](https://commons.wikimedia.org/wiki/File:Superheterodyne_receiver_block_diagram.svg), Chetvorno, CC0
- [Clean Architecture](https://commons.wikimedia.org/wiki/File:Clean_Architecture_%2B_DDD,_full_application.svg), Wikimedia Deutschland, CC0
