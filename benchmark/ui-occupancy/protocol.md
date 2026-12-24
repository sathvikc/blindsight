# Connected-surface ground truth

The previous 24 images are exposed development data, including the prior
confirmation set. The fresh 16 cases are original, local Chromium screenshots
with left/right header rails, a U frame, side-by-side buttons, forms, cards,
dialogs, and flat blanks; each family varies viewport and palette. Exact byte
hashes and DOM word/region rectangles are frozen before candidate extraction.

Region ground truth groups same-color touching DOM rectangles, not corner
contacts or disjoint same-colored cards. Match a measured non-background region
to an expected group using bounding-box IoU >= .65, RGB distance <= 50, and
measured area / union DOM area in [.35,1.25]. One-to-one matching is greedy by
IoU, color and area closeness. This is a deliberately approximate shape match,
not ground truth pixel segmentation. Score each actual link by unique line,
region name+position, and exact spatial/lexical label evidence. Count covered
labels on different surfaces as cross-surface mistakes if at least one word is
independently matched. Correct links require exact positioned full labels on
the matched group. Ambiguous claims remain separately counted; they are not
automatically errors. Recall counts unique valid label IDs over all annotated
labels on visible marked surfaces (including undetected and OCR-missed labels).
No new benchmark can infer semantic roles, pixel boundaries, or user intent.

Gate to freeze before fresh extraction: retain all previously correctly linked
label IDs on every fresh image; do not increase wrong links on any image;
reduce total independently classified wrong links by at least one, leave
OCR/regions/colors/structure data unchanged and blank images free of links.
Report ambiguous counts and all changed links; manually inspect all suppressed
claims, including those unresolved by the scorer. Reject any clearly valid
suppression, even if the automated gate passes. No tuning on fresh results.
If the baseline has no demonstrable wrong link, evidence is inconclusive and
the candidate is not accepted. Preserve the previous runtime and version if
rejected. No hosted model or private images; fixtures are synthetic, not a
real-world population. Timings from a shared CPU are descriptive only.
