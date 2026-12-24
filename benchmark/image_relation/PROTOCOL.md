# Automatic crop correspondence: predeclared trial

Frozen from Blindsight 0.10.1, e2df0011eabdcced331b5e109c17e6dd26b41617. No existing pairwise localization API was found in the runtime. The task is *locate a whole query image within a reference* under rotation, uniform scale, translation and JPEG re-encoding, not scene/object recognition, source attribution, copy detection under arbitrary editing, or a guarantee of global uniqueness.

## Truth and split

Use the individually licensed public-domain USDA/USGS photos and CC0/public/CC BY-SA diagrams/charts with pinned original source hashes in sources.json. Previous Blindsight studies saw these sources for different tasks; these are fresh transforms and source-disjoint dev/confirmation pairs for this task, not previously unseen source images for all of Blindsight. No source pixels are committed. Generated interface illustrations and patterned controls are synthetic, not real screenshots. Each positive transform is a known OpenCV inverse sampling matrix from query pixel centers to reference pixel centers. JPEG changes intensity, not geometry. Every case is generated before candidate implementation. The negatives deliberately include same-category photographs, charts and similarly composed synthetic interfaces; repeated exact tiles and periodic lattices have no unique location; a flat area has no locating evidence; a partly copied interface is not a whole-query match.

## Scoring

A mapping is correct only if all four query corner centers map within the reference at maximum absolute Euclidean error <= max(4, 0.005 * max(reference width, height)) original pixels. An emitted incorrect mapping is a false match, even if the source was actually shared. An abstention on a positive is a miss, not an incorrect claim. Every emitted result on a negative is a false match. Report all outcomes separately by split, family and transform kind (not just aggregate). Relative output geometry is mapped back via original dimensions; do not compare cropped-coordinate centers to normalized image edges without the half-pixel correction.

Baseline: exact decoded RGB pixels equality, and illustrative whole-image 32x32 luma DCT perceptual hash, Hamming distance <=8 as a similarity signal. Neither baseline can localize a crop; report baseline similarity counts separately, never award them a correct location. They are intentionally simple controls, not competitive image registration. Include timing as one-host observational evidence only.

Candidate go/no-go gate, applied once after development: zero negative or wrong-positive emitted matches in confirmation; >=75% correct confirmation crops overall, >=70% each public-photo and public chart/diagram aggregate, >=2/3 correct on each crop/rotate/reencode and quarter-turn variant when present. At least one correct emitted real photo and one real chart/diagram in each split. If failed, report and archive the detector as research only; do not ship a threshold tweaked against the same confirmation cases. Preserve existing default extraction outputs and full suite.

## Method reference

OpenCV's [feature matching tutorial](https://docs.opencv.org/4.13.0/dc/dc3/tutorial_py_matcher.html) describes classical SIFT descriptor nearest-neighbor/ratio and reciprocal matching. The [calib3d reference](https://docs.opencv.org/4.13.0/d9/d0c/group__calib3d.html) describes four-degree-of-freedom rotation, scale and translation RANSAC. These are library primitives, not new learned components. Verify whole-query color/intensity agreement and spatial support in addition to descriptor correspondences. Report what the features and pixel tests cannot distinguish.
