# Frozen containment evaluation

A frame is a visible, closed, axis-aligned rectangular outline. The truth is
not DOM identity or intended grouping. Annotated parent is the nearest visible
strict enclosure; missing intermediate frames count as a missed edge and a different
nearest-parent answer counts as incorrect. Filled, curved, broken or occluded
frames are out of scope. Shared borders and crossing outlines can be ambiguous;
three explicitly marked images are shown separately, never counted as successes
or failures against one semantic interpretation. Grid cells are not independent
frames; the closed perimeter is annotated, even if the detector abstains.

Truth boxes are half-open pixel extents. Public diagrams were annotated by visually
reading the rendered raster before development. Match one-to-one by IoU >= .85;
score true, false and missed boxes and immediate edges independently. For every
ordered pair of truth IDs, score the exact containment witness chain, not simply
reachability; if a matching endpoint is gone, count an abstention. A negative
answer is not a proof of absence. All emitted unmatched edges count as false.

Baseline is the existing 0.8.0 diagram module's detected boxes with a simple
smallest-strictly-containing-rectangle rule, no additional detection. Candidate
must improve true immediate-parent and positive query answers on fresh confirmation
without increasing false relationships, and produce no false claims on blank/open
controls. Report public results separately even if worse; no universal accuracy claim.
No tuning on confirmation or public cases. Full raw output provides each witness,
payload size and median three extraction latencies. Timings are end-to-end on this
machine, not production guarantees. Confirm default and diagram output equality
on the older diagram suites and all new cases. If the gate fails, do not release.
