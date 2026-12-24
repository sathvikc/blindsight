# Frozen confirmation protocol

Measure whole OCR lines only: existing word locations are centers, not
bounding boxes. Evaluate measured geometry and OCR text separately. Do not
reinterpret letters or attach outside or crossing lines as definite labels.
No extra OCR, model, dependency, or default output change.

Freeze the generator and public checksums before candidate implementation.
Public samples are unmodified white 1200px rasterizations using Inkscape 1.4;
public annotations are manual approximate selected line/cell bounds, not
external OCR ground truth. Synthetic bounds are from drawing calls. Use a
0.6 IoU graph-to-truth box match, then compare attachment to annotated node.
Compare naive nearest-box-center assignment (always attaches to a detected
node) against conservative full containment. Gate on 0 false definite
synthetic associations for oracle boxes/lines, >=90% definite positive
synthetic oracle recall, and no definite ambiguity in the explicit nested/
partial rectangle fixtures. Real detector and OCR misses, geometry precision,
verbatim text correctness, and end-to-end witnessed paths must be reported
separately; exact OCR grouping or casing differences do not count as text
success. Report all unrated public lines as unrated rather than correct.
A public group with no recovered evidence is not proof of general usefulness.
No semantic relationship inference. No cross-scope path. If the bounded
contract fails, archive evidence rather than shipping a module.
