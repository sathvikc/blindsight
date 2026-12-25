# Finite similarity hypotheses: preregistered confirmation

Question: can a caller find multiple copies of a whole local raster patch
under an explicit bounded set of scale and quarter-turn rotation hypotheses?
Existing strict SIFT location is a different single-map operation; existing
same-scale occurrences use full-color evidence. Neither is changed.

New source families were selected and manually annotated before any matching.
They include a published icon-size illustration (independently rendered
icon variants), four independently authored SVG card decks rendered at
500 px width, two actual historical/printed card scans, and real schematic
and road-marking illustrations. These are authored real assets, not our
composited fixtures. The card scan is downscaled as a whole to side 1100,
and transparent authored images are flattened over white. A query rectangle
marks one complete visible pattern; annotation boxes approximate equivalent
patch margins. The same image may be correlated across several labels;
source family is the independent unit. Do not count obvious query anchor
or same-scale unrotated repetitions as transformed hits. Cross-source
negatives use different symbols. Separately controlled opaque compositions
place known transforms on a fresh licensed photo; one adds JPEG-96 encoding.
They are not real natural occurrence evidence.

All candidate parameters are fixed independent of per-case truth. Search
quarter turns 0, 90, 180, 270 degrees clockwise and the following common
scale factors: 0.25, 0.30, 1/3, 0.375, 0.4, 0.45, 0.5, 0.6, 2/3, 0.72,
0.75, 0.8, 1, 1.25, 4/3, 1.5, 5/3, 1.75, 2, 2.5, 3, 4. No arbitrary
continuous invariance, no oracle exact per-target scale. Resize the full
query with OpenCV INTER_AREA when downsampling and INTER_CUBIC when
upsampling, then integer quarter turn. Record actual raster dimensions
(rounding can differ by a fraction of a source pixel).
Source/query must be opaque RGB. Query side 8–256 px, reference longest
1600 px and <=1.8 million pixels; transformed query side 8–384 px and
must fit. Reject low variation as in 0.17.0. Skip impossible transforms;
budget all feasible score map cells before matching and abstain if total
>80 million. Deduplicate exact transformed dimensions/angles when applicable.
RGB TM_CCOEFF_NORMED >=0.90 local 3x3 maxima, <=256 proposals per
hypothesis and <=4096 total, else abstain. Independently compare original
full target patch to transformed query: raw pixel any-channel error >64
fraction <=3%; Gaussian blur (3x3, sigma 0.6) of both patches, mean absolute
RGB error <=8 and every 4x4 tile <=18. No interpolation of missing content.
Sort candidate by mean smoothed error, then higher correlation, position,
angle, size. Overlapping proposals with IoU >=0.7 and center distance
<=max(3,0.08*minimum patch side) represent the same locus; choose lowest
error but abstain if competing orientations are within 1 mean RGB error.
If another verified patch overlaps >20% of smaller area without being the
same locus, abstain. More than 128 distinct results abstain. No partial
count. Record transformed TL/TR/BR/BL corners, pixel witnesses, caps and time.

Baselines on identical input: old same-scale API and strict locator, plus
naive grayscale NCC with the same finite transform grid and >=0.90 peaks,
greedy same-locus/overlap NMS (no pixel verification). Report raw outputs
without pretending they solve identical tasks. Match one-to-one where IoU
>=0.70, exact clockwise rotation (excluding strict locator angle if its
quad does not support the quarter turn), and maximum corresponding corner
error <=max(4 px, 8% of annotated shorter side). Anchors, ordinary
unrotated, and transformed target scores separate. Unmatched returned
boxes are false, unmatched truth is a miss; per source/category; remove
the strongest source family by correct transformed hits. Report corner
errors in pixels and relative to annotated shorter side. Negative and
ambiguous controls require zero returned boxes; ambiguity controls must
abstain. Controlled JPEG and photo cases graded separately from real.

Gate (all required):
- Real transformed recall >=65%, no more than one false returned real
  patch and >=98% real precision, >=3 independent positive source families
  with recovered transformed patches (including at least one non-card /
  non-card-scan family), >=2 real use categories, leave strongest out
  transformed recall >=55%.
- At least eight additional correct transformed real patches versus
  stronger of old same-scale and strict locator with no new wrong matches
  beyond the above false limit; naive must have at least 3 more false than
  candidate OR candidate finds >=3 more true transformed patches without
  more false than naive. This tests usefulness beyond merely enumerating
  transform templates, not broad image understanding.
- At least 90% controlled transformed patches correct, no false controls,
  both real cross-source negatives clear; flat and periodic overlapping
  controls abstain with no partial list. Candidate median real <=3 s,
  maximum <=8 s (in-memory on this host, not universal latency guarantee).
- If failed, archive unchanged runtime and version. Do not retune these
  held-out cases. No synthetic-only ship, no general object-count guarantee.
