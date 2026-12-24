# Frozen scoped route trial

Question: can one establish a visible route *inside a witnessed frame* even
when a global graph erases all pixels inside the enclosing rectangle? Compare
the actual 0.9.1 extraction of both diagram and containment with a scoped
candidate. No caller-supplied crop is used by the candidate. A baseline
answer requires endpoint and enclosing frame matches, then a global path
whose every node and point is inside the frame. A candidate answer requires
the same frame chain plus endpoint and path matches, in that frame's graph.
Using a hand annotated crop is an oracle and not part of the score.

Match boxes by unique IoU >= 0.8 against frozen coordinates. A positive answer
must match every ordered node along the route and the declared frame ancestry.
A negative answer must have both endpoints and frame chain matched; absence of
a supported route is not proof of absence. Missing geometry is an abstention.
A reported path in a negative case, or path with wrong intermediate nodes,
is a false answer. Frames with broken or boundary-intersecting outlines are
scope refusal controls, separate from route accuracy. No scope IDs are
inferred from labels or ground truth at runtime. Measure decoding+extraction
latency, serialized JSON bytes, and misses. The first synthetic dev case may
be examined before freezing; confirmation is not a tuning set.

The public set retains every source inspected at this stage. The eight actual
rasters include rectangular and rounded frames, lane subdivisions, dashed and
diagonal arrows, ports contacting boundaries, and unframed graphs. A dashed
dependency is a negative for the *supported contiguous* route contract, not
a statement that no semantic dependency exists. For unframed examples,
report candidate scopes with links but do not equate abstention with correct
semantic class detection. The touching-boundary synthetic control has an
intact frame; its intersecting branch must not be accepted as a path.

Scorer correction after first measurement: closely nested rectangles exceeded
0.8 IoU with *both* true outlines, including an exact match, so the initial
implementation incorrectly marked all three two-level controls as abstentions.
Use unique maximum IoU above the unchanged 0.8 floor, with exact ties still
abstaining; require baseline endpoint matches among nodes strictly inside the
scope. This correction applies identically to both methods; no detector or
labels were changed, and the original run remains in the results report.
