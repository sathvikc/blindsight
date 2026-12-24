# Candidate freeze (before fresh confirmation extraction)

The exposed development replay uses archived OCR and independently recomputed
actual component masks from the prior 24 screenshots. The improved scorer now
counts the previous rejected experiment's three lost valid panel labels and two
cross-surface errors. The discarded broad bounding-box test is not revived.

Selected candidate: only regions whose bounding rectangles occupy at least
half the image and whose component fills less than half that rectangle retain
a private mask from the existing 256px segmentation. For a line whose usual
smallest containing region is one of these sparse frames, require at least
two-thirds of the line's horizontal columns to contain any component pixel in
the line band padded by two segmentation rows. This handles glyph holes
without claiming exact glyph support. It vetoes, rather than reassigns, the
claim when evidence is insufficient. Smaller or dense regions are unchanged:
a broad occupancy test incorrectly withholds labels within fragmented white
form panels. This is not a generic OCR-line correctness test.

These rules and the score thresholds are frozen before decoding fresh images.
Only the fixture hashes and DOM truth were read on the fresh set. Use the
protocol gate; no threshold changes after confirmation. Candidate commit and
tree are recorded in the final report. No speed/real-app/generalization claim.
