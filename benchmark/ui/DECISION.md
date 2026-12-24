# Frozen UI confirmation gate

The fixture source, manifest, and original scorer were locally committed as
`cd31724` before any development extraction. The scorer was corrected on the
development set: an unmatched page-background link is **ambiguous**, not
automatically wrong, because the DOM annotations cover marked panels rather
than every background pixel. No confirmation image has been decoded.

A development desktop dashboard has a contiguous, same-colour header and
left rail. The detected region spans almost the entire viewport but occupies
only 20.7% of its area. Layout associates text extending into the white
content with that navy region, although its bounding rectangle encloses
unrelated pixels. This is a specific false-association mechanism, not proof
that every emitted link is wrong. A long OCR line can likewise span three
controls but have its centre on only one.

Candidate: require a region to fill at least half its rectangle and at least
90% of the OCR line rectangle to be inside it, in addition to the previous
centre check. These are conservative necessary evidence checks, not pixel-level
proof of containment. The tradeoff is withholding some valid links on irregular
regions. The development candidate leaves the strictly matched labelled
regions/words unchanged; inspect all suppressed links, including valid ones.

**Gate, before decoding confirmation:** compare exact 0.6.1 and candidate on
all 12 untouched confirmation screenshots once. Accept only if:

- No change in OCR words, regions, colors or structure (ignoring execution time).
- No decrease in strictly matched label links in any image, nor increase in
  scored wrong links, or false text/links on the blank controls.
- The geometric regression tests fail on the previous runtime and pass on
  the candidate; the strict matches alone need not increase. Report the
  cost in suppressed ambiguous/valid links explicitly, even if the gate passes.

The fixture is a synthetic rendered UI family test, not a real-world
distribution or an LLM accuracy benchmark. It intentionally excludes invisible
text, real user data and overlapping text. A negative control is a flat
light/dark screen. The same template families are reused with distinct
palette assignments, dimensions and labels; this is a held-out configuration
test, not unrelated product designs. No tuning on confirmation; if any gate
fails, retain the benchmark and abandon the change.

## Final decision: reject the candidate

The strict gate passed all 12 confirmation cases, but it missed a material
tradeoff. On `confirm-dashboard-0`, all six suppressed links were classified
as ambiguous by the strict scorer because the combined header/rail did not
match either DOM panel individually. Inspection of the actual screenshot
shows:

- Three valid links lost: Mosaic, Travel, Calendar, each on the dark-brown
  header or rail.
- Two cross-region mis-associations removed: the OCR lines "rders Actions"
  and "Saffron 248 units" combine text from the rail with text on the
  light page or a card.
- One other suppressed malformed line ("Ordi i") remains ambiguous.

This is not an overall accuracy improvement. Keep the current 0.6.1 code
and version unchanged. The proposed fix is preserved only as an inert patch
for reproduction. A future candidate should use actual connected-component
occupancy near the text, or express uncertainty rather than discarding valid
associations, and must be evaluated against newly frozen confirmation imagery.

Local freeze record: fixture commit
`cd31724342a17308dd9dac480c842a86a7e2b8e1`, candidate commit
`e1c7b9b01da82e98eea20913bde804f118287aa5`, candidate tree
`5437daab9bfe619c415796202c2b6fa2a3d8348d`. Those local objects document
our recorded chronology, not an independently witnessed timestamp. The
candidate branch is not published; reproduce the runtime/test delta using
`rejected-candidate.patch` only in a disposable checkout.
