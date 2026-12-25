# Vertical viewport overlap: frozen confirmation gate

Two same-sized opaque screenshots of a vertically translated viewport can
share pixels without either whole image being contained in the other.
The existing single-query locator and aligned change comparison do not
solve this. Test an independent integer vertical translation estimate,
with no screenshot stitching, DOM access at runtime, semantic identity,
or claim that a page actually scrolled.

Real fixtures are actual sandbox-enabled Chrome156 screenshots of
downloaded authored public source pages and their static assets. Browser
requests are fulfilled offline from recorded source bytes; JavaScript
and service workers are disabled, external/unavailable assets not
requested live. This is the actual static-page rendering, not a
reconstruction of any interactive production site. Desktop 1024x720 and
mobile 390x720 CSS pixels at DPR1. Ground truth is actual browser
scrollY delta, not requested scroll or inferred matching. Capture
fixed/sticky DOM evidence for evaluation context only; no DOM input to
candidate. Each positive is same-source and viewport with actual integer
delta 80..520 px, so both images overlap by at least 200 rows. Offsets can
be positive or negative. Negative no-overlap pairs differ by >=720px;
unrelated or same-site different pages are separate negatives; actual
repeated zero-offset captures are separate identity controls. Bootstrap Dashboard has an internal scrolling region and no document-scroll range in this viewport; before any matching, the already selected Checkout example was captured as the Bootstrap positive family, while Dashboard remains a no-motion control. Source
family independent; all pairs from one source correlated. Selected source
URLs/assets, hashes and captured states freeze before candidate runs.
Controlled crop translations, JPEG, synthetic fixed header and repeated
periodic patterns are not real browser positives.

Fixed candidate:
- Require same width/height, min 160x200 px, max side1600 and max
  2M pixels. Compare encoded RGB without resize/EXIF. Require overlap
  >=max(128,round(0.28*height)). Byte-identical RGB returns
  `identical_raster` (no claimed displacement or actual motion).
- Propose signed offsets using informative grayscale template patches
  from both directions (four column bins, six row bins; center a strip
  up to160px wide in each column bin; 48px height, choose highest count
  of >=16 adjacent gradient transitions among 24px row starts in bin).
  Require grayscale std>=6 and >=24 such transitions. Skip screen-fixed
  patches independently measured at identical coordinates (mean absolute
  RGB error <=1 and fraction any-channel error >16 <=1%). Search the
  same-x strip in the other screenshot using normalized grayscale
  correlation >=0.97 local 1-D maxima. A patch with >32 peaks is
  repetitive and not a vote. Offsets need >=2 patch votes; zero offset
  is not a moving-overlap hypothesis. Max32 candidate offsets or abstain.
- Verify independently using every original full RGB tile in geometric
  overlap, 64x32 pixel tiles (skip edge tiles <16px). A tile is informative
  if either grayscale tile has std>=8 and >=12 adjacent transitions
  of >=16. If either original screen coordinate is screen-fixed by the
  same independent RGB check, exclude it from moving-content evidence.
  On remaining informative tiles, require mean absolute RGB error <=3
  and fraction any-channel error>24 <=1.5% to match. Require >=8
  matching tiles, pair support >=80% of eligible informative tiles,
  matching tile area >=3.5% entire overlap, >=3 vertical tile rows spanning
  >=35% of overlap height and >=2 horizontal column tiles. Report
  matching tiles/eligible/excluded, area and samples; not all pixels
  are claimed matched. Both moving and unchanged screen-relative pixels
  can coexist (sticky header/sidebar). No pixel reconstruction.
- If distinct accepted offsets differ by >1px, abstain as ambiguous;
  adjacent estimates choose lowest mean tile error then greatest
  supported matching area. No accepted offset -> abstain, not proof of
  no overlap. Report signed delta = first y - second y for matching content;
  exact geometric first and second overlap boxes and evidence.

Baselines: actual strict locate_image; whole-gray phase correlation
(response >=0.20, horizontal shift <=2px); naive single-center gray
48px-high template at B center in A same-x strip (correlation>=.97).
Both simple baselines reject impossible vertical overlap, not motion
from identical raster. Grade real positives exact integer delta within
1px and both predicted overlap boxes max edge error <=1px, wrong
accepted displacement is false and miss. No positive displacement on
negative or no-motion pairs. Controlled truth equally scored, ambiguity
and low texture must abstain/identity (no invented offset).
Report per source/category and remove strongest family by count of
correct real positive pairs. Timings in-memory for candidate/simple
baselines; old locator includes decode. Freeze before evaluation.

Release gate (all required):
- >=85% real positive correct; >=5 independent source families with
  a correct real positive, >=2 use categories (docs and UI), >=75%
  correct after removing strongest family. Zero wrong real
  displacement and zero accepted negative/no-motion displacement.
- >=3 additional correct real positives vs strict locator; AND vs stronger
  simple baseline by correct count: either >=3 additional correct
  without more false, or >=95% of its correct count and >=2 fewer
  false displacement.
- >=90% controlled positives, no false displacement on controlled
  negatives and all designated ambiguity/low-texture/identical controls
  do not claim moving offset. Median candidate real <=1.5s and max<=5s
  on this host; no cross-machine or decoder security guarantee.
- If any gate fails, archive results without runtime/version changes.
  No post-freeze threshold/fixture replacements. If passed, narrow
  opt-in local file pair operation, preserve existing APIs/defaults.
