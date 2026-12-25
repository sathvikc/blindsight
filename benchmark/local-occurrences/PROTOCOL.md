# Witnessed same-scale local occurrences (frozen gate)

The existing locator fits a single SIFT similarity and intentionally declines
competing valid placements. The new question is different: given a complete
raster crop, locate its distinct same-scale untranslated-in-appearance
copies in a reference. This is useful for repeated icons, identical marker
patches and visual component checks. Not object counting, semantic
classification, scale/rotation search, identity, text recognition, or
proof of absence for altered/occluded motifs.

Manually enumerate complete visible target patch positions before matching.
All related queries against one image are one source family. The reference
includes similar motifs with different interiors, backgrounds, scales and
partially visible icons; those are not valid copies. For same-source crop
queries count the anchor separately and report non-anchor recall. Real
sources are newly selected licensed screenshots, diagrams, game boards
and public blank questionnaire document rasters. Keep scanned and vector
raster distinctly labeled. Source overlap across old benchmark manifests
was checked by named asset; no prior named source matches. Synthetic JPEG
and altered/different-scale/occluded patches, flat query, overlapping
periodic pattern and over-cap instances are controlled cases.

Fixed input scope: complete RGB image, query side 8..256 px, reference
maximum side 4096 and <=8,000,000 pixels. No resizing for matching. Query
must have at least one channel spatial standard deviation >=8 and >=8
adjacent-pixel transitions of magnitude >=16. Flat query abstains.
Use RGB multichannel OpenCV TM_CCOEFF_NORMED correlation >=0.93, take 3x3
local maxima (finite results). If >1024 proposals, abstain, do not return
a misleading partial list. Verify each entire original pixel rectangle:
mean absolute RGB difference <=6; fraction of pixels with any channel
difference >35 <=1%; every 4x4 spatial tile mean RGB difference <=10.
These are deterministic pixel witnesses, not calibrated probabilities.
Greedy suppress only near-duplicate proposals with top-left within two
pixels both directions, choosing lowest mean RGB error then highest
correlation then top-left stable order. If remaining witnessed rectangles
overlap by positive area, return ambiguous overlap (no guessed count).
If >128 witnessed placements, abstain for cap. No silent truncated list.
Return no_match only for an exhaustive bounded search and no verified
patches; it is conditional on this fixed same-scale, near-pixel contract.

Baselines: existing actual locate_image (single result or abstention),
naive gray TM_CCOEFF_NORMED >=0.93 local maxima with usual greedy
non-overlap NMS, and strict exact RGB pixel equality on RGB correlation
>=0.999 local-max proposals. The latter is a practical exact-copy baseline,
not an exhaustive proof. Report all outputs and elapsed time.

Grade one-to-one boxes by IoU >=0.70 and center deviation <=3 px each axis.
Count unmatched prediction as false, unmatched truth as miss. Explicit
abstentions are misses unless input is declared ambiguous/flat/cap.
Per-category and source family, report anchor and non-anchor. For no-match
cases require zero returned matches; for overlap/cap/flat require abstain
with no partial list. Leave strongest positive family (most nonanchor true
retrievals) out and recompute nonanchor recall. No fencepost tuning after
evaluating candidate.

Ship only if ALL apply:
- >=80% real non-anchor recall, at least 5 independent source families
  each with at least one correct non-anchor (incl at least one UI/game,
  one diagram and one document family), >=70% non-anchor recall even
  after removing strongest source family, and zero false real matches.
- Compared with exact pixel baseline, >=3 additional correct real
  non-anchor matches with zero extra false; OR compared with naive
  correlation, >=3 fewer false and >=90% of its correct non-anchor count.
- >=90% controlled synthetic non-anchor (all placements) recall across
  exact and JPEG input, zero false from distractors/no-match,
  all overlap/flat/cap controls abstain with no partial list.
- Observed candidate median <=1 s and max <=5 s on real fixtures;
  input/proposal/result caps enforced. Scope and latency limited to
  these assets/hardware. If failed, archive without runtime/version change.
