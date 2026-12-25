# Freeze: measured word association on new diagrams

Before candidate scoring, freeze source/raster hashes and manually read selected
public labels, rectangular nodes and visible directed paths. No prior line or
OCR extent fixture is reused. Synthetic cases have actual Pillow glyph boxes.
The public phrase envelopes are approximate, not individually annotated glyphs.
Report unmatched and ungraded words explicitly. No semantic names are inferred.

Only associate a measured word whose complete native quadrilateral fits inside
exactly one observed box with a 0.001 normalized margin, and touches no competing
box. Report ambiguous and empty cases. Compare the same OCR data with center-only
assignment and the prior full-line association rule. Grouping is only contiguous
recognized words in engine order, never reconstructed or silently normalized.
A full exact path requires every mapped node to have the complete annotated
phrase in order, with no extra recognized words and existing witnessed links.

Gate: synthetic oracle >=90% positive recall and zero false definite
assignments; all explicit crossing, nested, outside and duplicate controls must
abstain or return ambiguity. Actual independent synthetic diagrams must recover
at least 4 full exact paths without false associations of graded tokens. Real
public sample must recover at least two full exact paths from two different
sources, at least 70% selected eligible exact recognized word attachments where
the graph detects its node, and no incorrect assignment of a graded actual word.
All requirements must pass. If any fails, archive evidence rather than expose
a module or bump version. No OCR model, recognition, or geometry changes; no
extra invocation or default output change. No cross-frame links. Unsupported
shapes, unread tokens and undiscovered edges remain unsupported.
