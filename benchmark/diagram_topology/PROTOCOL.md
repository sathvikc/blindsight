# Frozen topology evaluation

Original Pillow layouts, original Graphviz source pairs and a separately
licensed public raster. The manifest gives decoded RGB SHA256 and truth boxes
and links. Development and confirmation are disjoint layouts. Before opening
confirmation, commit the candidate. No fitting on confirmation results.

Use the previous test's box matching threshold (IoU >= .75), multiset node/pair/
head counts, structural path checks and exact scene counts. Score all ordered
nonself truth node pairs through public diagram_path, for each direction mode.
Missing nodes/routes are misses; emitted paths against unreachable truth are
false positives. No labels or vector truth are passed to extraction. Compare
default descriptor digests ignoring the package version. Replay prior 30 known
cases as a regression, not fresh accuracy. Accept code only if confirmation gains
a true pair without new pair/head false positives or losses, old cases have no
lost true pairs or heads and no added false positives, and default data unchanged.
The identical-raster ambiguity control excludes pair/node accuracy because two
opposed scene interpretations have exactly the same bitmap.

FlowChart.svg: Abbas2024, CC0 1.0, Wikimedia Commons
(https://commons.wikimedia.org/wiki/File:FlowChart.svg). Source SHA1
17800c246800198b5bf063f5119c2da0f3844707; render at 480px with Inkscape on white;
the three visible rectangular/rounded endpoints and final direct arrow are
the targets, not diamond or parallelogram edges. No public source copied into
git. All remaining layouts are original code-generated research cases.
