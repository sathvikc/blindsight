# Chart evidence protocol

Original fictional data, rendered locally with Matplotlib Agg: 13 development and
13 separate confirmation figures. Each set includes positive vertical/horizontal,
grouped, stacked, floating vertical/horizontal, signed, nonzero-axis-start,
logarithmic, line, scatter, pie and blank controls. Palette, data, DPI and
viewport vary. The manifest records source-safe artist extents and PNG hashes,
not pixel guesses; explicitly marked blank figures have no text. This is not
an externally sampled real-world chart corpus.

Scoring is limited to measured facts and explicit checks:

* Positioned OCR: exact single-token artist text and approximate word-center
  containment within its extent (+.012 canvas fractions), one-to-one. The
  visually equivalent Unicode minus/hyphen is normalized. Multiword titles,
  rotated labels and mathtext are outside this denominator; unmatched OCR
  words therefore are not automatically false. Visible single-word tick
  labels only. Blank is a separate control.
* Rectangle regions: one-to-one greedy IoU >= .65 and RGB distance <= 50,
  with background regions excluded. This scores colored rectangle geometry,
  not detection of the abstract concept of a bar.
* Aligned groups: relate each reported element to a unique measured region
  using name, span and extent, then to source rectangles. A matched reference
  edge spread greater than .035 of the canvas is a contradicted alignment
  (.03 runtime tolerance plus .005 raster allowance). An entirely matched
  group with no excess spread is supported geometric evidence, not proof of
  chart semantics. Otherwise unresolved. Non-bar figures have no rectangular
  bar truth; groups there are unresolved and reported, not automatically false.
* Relative-length ranking: on actual rectangles sharing a reference bottom or
  left edge within .003, pairs with length difference >= .02 are eligible;
  report number observed and correctly ordered through supported groups.
  No numerical data values, scale type, trend or abstract category inferred
  from heights; signed, truncated and logarithmic axes explicitly recorded.
* Baseline labels: compare published group labels to the source category only
  when region membership uniquely maps. Report non-category text separately
  (could be a literally observed nearby word rather than a numeric falsehood).
  No legend/series inference, no interpretation of line, scatter or pie marks.

The image hashes and rendered-source annotations were committed before any
extraction. Before the first confirmation measurement the blank annotation
was corrected after development showed off-screen tick artists in the truth;
this correction changes no image bytes and only removes labels from the two
explicitly blank fixtures.

Development exposed alignment chaining: successive edge deltas can pass
the per-neighbor limit despite their entire group spanning well beyond it.
Candidate: veto the whole group when measured max edge minus min edge exceeds
the existing tolerance. Do not attempt to salvage arbitrary subsets. Freeze
the code, candidate decision, scorer and gate before extracting confirmation.

Gate: retain every previously supported group (same orientation and same
source rectangle membership), all matched bar IDs and every previously correct
category association within supported groups per image; no increase in wrong-span or
unresolved groups, no new falsely emitted category association. Reduce total
wrong-span claims by at least one, otherwise inconclusive and do not ship.
Keep all module data identical except relation groups and derived layout;
same blank result. Correct words nested in an invalid group are still present
in OCR; count and report any such removed category associations separately,
without claiming no association loss. Report all changes, including any lost unresolved claims,
and all per-family misses. No tune after confirmation. Timings are single
calls on a shared CPU and are descriptive rather than speed claims.
