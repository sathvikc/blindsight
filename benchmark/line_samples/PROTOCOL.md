# Frozen line-sample protocol

This is a conditional raster-evidence experiment, not a chart parser or a
new Blindsight mode. Runtime baseline: exact 0.7.4 at 33a171576076281a60e819d2f3a08799572ff619.
Freeze this protocol, source SHA256, exact fixture hashes, explicit point labels
and the candidate before running any Blindsight extraction.

The 10 original families per split include rising, falling, oscillating,
different-color crossings, line segments with known gaps, multiple same-color
runs, filled band, disconnected scatter, pixel-identical decorative counterpart,
and blank. Development and confirmation have different dimensions, artist
seeds, target color and thickness. Decoration and oscillating deliberately
share raster bytes within each split to expose why semantics cannot be
established from the raster. They are reported as correlated, not independent
examples. Four real USGS charts are separately annotated by visual inspection
of the exact source previews. Real labels are approximate sample locations,
not numeric tick readings, reconstructed data or digitized time series. Source
pages individually state Public Domain; originals remain in scratch only.
No metadata beyond dimensions and decoded pixels is examined.

Baseline reports existing colors, regions, shapes, structure, stats and OCR
through the public extract function, excluding faces/EXIF. A missing sampled
trajectory field is a contract limitation, not a false value or chart
accuracy measurement. Matching a color region only means bbox/area evidence;
it is not a curve.

Candidate is a benchmark-only single-column probe with caller-supplied ROI,
RGB color and x location (all provided by the fixture manifest). On the exact
decoded RGB raster, color distance <=70 defines candidate pixels; low-chroma
target colors abstain. Exactly one contiguous vertical run of thickness <=12%
ROI height can emit a midpoint. Multiple or overly wide runs are ambiguous;
no matching pixel is absent. No interpolation across gaps, no axis scaling,
legend detection, semantic inference, multi-series association or correction.
The candidate deliberately receives oracle-like caller hints; coverage is
conditional and not comparable to general chart recognition. No production
schema addition is planned for this experiment because the hints are not
available to ordinary extraction. If errors appear in development, record them
without retuning; confirmation remains untouched. Score each eligible unique
sample as recovered within the frozen tolerance, wrong, or abstained. Score
nonunique controls on whether a midpoint is incorrectly emitted; absence vs
ambiguity is not a recognition classification. Report synthetic and real
separately, including unsupported monochrome. Approximate visual real labels
are inherently less precise than original synthetic artist geometry.

No broad timing claim: one wall time per actual extraction on a shared host
excludes serialization and the conditional benchmark probe.
