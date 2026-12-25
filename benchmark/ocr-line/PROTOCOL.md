# Known single-line OCR, frozen confirmation protocol

Existing OCR handles unknown page layouts using Tesseract automatic layout and
conditionally tries Otsu, inverse Otsu and deskew. It chooses the highest total
native confidence mass. A developer who already knows the label/line region
cannot explicitly tell the engine it is a single line. Small single digits
and short labels have little surrounding layout context.

Scope: a caller-selected, approximately horizontal crop containing **one line**
or no text. Not automatic fine-text localization, page layout, correction,
language inference, or document reading. No image-descriptor default change.
Native confidence is not probability of correctness.

All original sources were chosen without running any OCR, then crops inspected
and literal truth transcribed; each image is a separate source family, and
all crops from it are correlated. All selected real crops (including tiny
menu labels, dark UI, chart numbers, historical print, photographed numerical
food labels, painted sign and faded postcard) are graded separately from
synthetic cases. Do not tune on previously exposed examples. Negatives
include blank paper, colored UI rectangle, chart grid, forest texture,
photo texture, stain, packaging and random noise. Synthetic faint text has
known string truth regardless of legibility.

Candidate is fixed: convert crop RGB to grayscale, add 10 source-pixel padding
with median of original four corner pixels, resize at 2x bicubic and 3x
Lanczos (OpenCV INTER_CUBIC/INTER_LANCZOS4), run Tesseract --psm 7 independently
on both, native word order left-to-right. Timeout 5s per call, no retry, no
automatic model/lang download. Accept the exact same nonempty whitespace-
collapsed string from both only when every retained native word confidence
is finite and >=70 on both. Otherwise return no accepted text, plus native
alternatives/confidence, not a synthesized best reading. Explicit bounded
scope at most 2048x256 px and 262144 input pixels; scaled pixels at most
(2048+20)*(256+20)*9. No threshold, inversion, dewarp or dictionary correction
beyond Tesseract's ordinary behavior. The native default language is unchanged.

Baselines on the identical crops: actual installed BlindSight default OCR
with its current candidate policy, raw Tesseract PSM7, and grayscale
padded-but-unscaled PSM7 (isolates benefit of scaling). Also record each
scaled candidate's text alone to show effect of agreement. Exact string and
character edit distance with case, punctuation, digits preserved; whitespace
collapse only. Abstentions count as missed positives and full CER deletion,
not correct reads. Report exact, wrong nonempty, abstained and false positive
on empty truth, per family and category; aggregate CER over nonempty truth.
Time each route and count native calls; thresholds based on observed outputs,
not oracle choice. Freeze before evaluating any method.

Release gate (all required):
- >=5 additional exact real positive strings versus current OCR, recovery in
  >=3 independent real source families, and no family loses more than one
  exact relative to current OCR.
- Compared with stronger of two simple PSM7 baselines by exact count: either
  >=2 additional exact real positives without increasing wrong nonempty
  predictions, OR >=90% of its exact count and >=3 fewer wrong nonempty
  predictions. This recognizes material abstention value without rewarding
  a strategy that simply refuses everything.
- At most two wrong nonempty candidate real positives, zero real and synthetic
  negative accepted strings, synthetic exact count >=70% of current OCR's,
  and aggregate real exact >=75%.
- Candidate observed median wall time <=2.5s and all calls bounded as above.
  Report p95/max, no claim of latency on other hardware.
- If any gate fails, archive actual results without a runtime/version change.
  No tuning these held-out cases. If passed, narrow opt-in interface only:
  return observed alternatives, acceptance status and native confidences,
  preserve raw OCR and all existing outputs.
