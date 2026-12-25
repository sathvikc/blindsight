# Cell evidence gate (frozen before any candidate run)
Existing tables use global line support and OCR word centers. Check whether
local four-sided ink evidence and actual OCR extents yield more trustworthy
cell evidence, without extra OCR, assumptions about invisible boundaries,
text repair, or a change to default extraction.

Real cases are unaltered screenshots and tender pages or explicit crops of
public blank IRS forms, with manually selected cell rectangles and literal
text from inspection. VisualEditor before/after and both IRS pages each count
as one source family; do not treat these as independent images. Annotations
are sparse; this is not whole-image precision. A false cell is an implied
grid rectangle bisected by an absent separator, not a claim about the
intended merged cell. Blanks count in geometry but not text. A rectangle
matches at IoU >= 0.75; greedy maximum IoU one-to-one. Exact string match
after whitespace collapse only; no normalization of punctuation or numbers.
Unmatched genuine cells are misses. All accepted cells on negative images are
false positives. Synthetic cards use known bounds and labels. Crossing OCR
tokens must never be assigned by candidate if the native box crosses a side.

Gate: at least three independent real positive source families (including
one screenshot), each with >=50% of selected genuine cells supported and
>=3 exact nonempty cell strings (actual existing OCR; no oracle substitution).
Suppress at least one real annotated unsupported rectangle which the old
global grid implies; no supported matching false real or synthetic
rectangle, and no support on negative images. Across real known nonempty
cells, exact matches must retain >=90% of the baseline count. On synthetic
cases, >=90% of genuine geometry, >=90% of baseline exact string count,
all false cells abstained. Native OCR words crossing/without valid boxes
must be unassigned. If this fails, archive the measured experiment, do not
change runtime or version. No threshold adjustments after seeing results.

Candidate fixed: reuse existing ruling masks, support four sides when
>=95% of longitudinal pixel positions have ink within +/-2 working pixels
and both directional masks meet within +/-3 pixels at all four corners.
Map raw Tesseract boxes from actual full-resolution integer table crop
back to the working image; accept only if entirely within a supported cell,
with at least one working pixel clearance. Preserve native recognition
and its order; no inferred missing text, no merging pseudo cells. A missing
OCR pass is not an empty cell reading.
