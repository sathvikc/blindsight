# Retail representation probe, frozen before decoding

Use independently generated standard module patterns (EAN-13, UPC-A, EAN-8,
number-system-0 UPC-E), fixed seed, and ordinary pristine/rotated/blurred
synthetic cases, two distinct mixed labels, two identical copies, invalid
check digits, and blank. Numeric QR and Code 128 use the installed ZXing
writer only as non-retail controls, not independent evidence of recognition.
These artificial strings are not asserted assigned identifiers. No source
photos or decoder-derived ground truth. No use of the earlier confirmation
as a fresh holdout. No change to decoder mode, format filters or detection.

Compare actual public codes-only extraction with default OpenCV and explicit
ZXing, one prime and three serial calls, both raw typed/value multiset and a
separate conservative *comparison string* for exact complete numeric
typed EAN-8, UPC-A, EAN-13 after check-digit verification. Never infer type,
repair digits, normalize untyped or binary content, expand UPC-E or deduplicate.
Keep both physically identical copies. No claim of product identity, assigned
GTIN or global uniqueness: EAN/UPC symbols can carry Restricted Circulation
Numbers. This recipe is evidence-only, not a proposed public field.
Direct examples include deliberately malformed, Unicode, extra-length,
nonretail and restricted numbers. Preserve raw outputs and statuses, report
all misses/extras, report no detection accuracy improvement from representation
equivalence. Source data, inputs and expected values frozen before decoder runs.
No upstream binaries committed. No change to runtime or version unless genuinely
new independent evidence justifies it; this protocol explicitly tests semantics.
