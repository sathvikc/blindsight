# Frozen gate: measured OCR column corridor

Goal: identify one continuous vertical corridor that separates two sustained
runs of observed words in the body of an image. The corridor must have actual
light-background raster support, not simply missing recognized text. Return the
measured band and original OCR word indices lying entirely on each side; do not
infer semantic reading order, missing text, article boundaries or table cells.
Header/footer, words crossing a boundary, unread/rotated words and insufficient
or truncated OCR remain outside or cause abstention. Multiple competing
corridors are unsupported. Existing recognition/defaults remain unchanged.

Truth is frozen before running any candidate: manually selected rectangular body
lanes based on visible public images and independent DocLayNet human Text
annotations, and originally drawn synthetic word locations. Public sources are
the official CDLA-Permissive-1.0 DocLayNet-v1.2 test split at pinned revision and
separate public-domain Wikimedia scans; image bytes and row metadata are hashed.
Only grade visually supported regions, not semantics or transcription. Do not
include prior BlindSight fixtures. Select positive two-lane pages, one-column
text, ruled/unruled tables, mixed graphics, multiple lanes or competing gaps.
The latter negative checks must abstain; challenge cases that are unreadable
remain explicitly labelled and not substituted into the positive gate.

A valid positive result must place its entire corridor within the annotated
gutter (allow at most 0.005 normalized margin for the human approximation),
cover at least 50% of the annotated common vertical body band (intersection
over true band height), and correctly assign at least 85% of the actual OCR
words fully inside annotated left/right text lanes *within the returned band*.
No returned lane word fully contained in the opposite annotated lane may be
assigned to the wrong side. Report all ungraded and crossing words separately.
Do not count unrecognized text as correctly assigned words. Also report the
fraction of all graded body words recovered, since a narrow band may omit words.

Compare an unconditional image-center split (same returned native OCR records)
and the widest globally empty OCR-word x gap, without raster support or local
vertical co-occurrence. Report whether the current OCR engine already keeps
recognized left/right words contiguous (lane transition count), and what
fraction of graded actual OCR words could be assigned by whole-line bounds.
These are geometry/reading-order baselines, not alternative recognition models.

Ship only if the untouched confirmation set recovers at least 70% of synthetic
positive pages, zero false accepted synthetic negatives, and at least half of
real positive pages with at least four successes across at least two document
categories (including at least one actual scan); zero false accepted real
negatives and no wrong-lane grading on accepted images. Require a genuine
benefit over the naive center and global-gap baselines on precision/abstention,
and at least one accepted public page where measured word-level grouping
recovers evidence not expressible by complete whole-line bounds or native
order is interleaved. If any gate fails, report results as an archive rather
than change runtime. No holdout tuning.
