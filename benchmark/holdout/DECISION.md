# Before confirmation • 0.6.1 candidate

Freeze the runtime and these criteria in the same commit before measuring either reader on the [231 cases](README.md). The parent is `844e457f9d4a53430ca7b63306f12c1a936d47a3`. As specified in the protocol, measure the baseline at `e67e432fd54b69eda3867bde75f59a61ff73a08b`. Its package and packaging are byte-identical to the parent's. Use the unchanged measurement script and order in the protocol, one warmup and three serial trials per case per revision per reader. Require all manifest and image hashes. Results are paired within each reader.

## What the exposed photos show

- On [4005696301642](../photos/README.md), OpenCV's UPC-A passes checksum and the existing 30-bar test. But its sixth digit would need alternating widths 1,1,1,4. The centre line measures approximately 4.3,0.8,1.3,0.5 in seven-module units. The largest run discrepancy exceeds three modules on each of three scans, even allowing the opposite direction. Another prior UPC-A return had an inconsistent centre line but incomplete side scans. A single line is insufficient.
- On [4052700093079](../photos/README.md), the correct and spurious ZXing EAN-13 readings span about 68 and 5 working pixels. Their facing edges have identical horizontal endpoints at x=650 and 996, separated by 16 rows. Across this gap the largest absolute grayscale change from the stronger edge is 29, less than its standard deviation of about 64. The same bars continue through both readings. A height floor alone could erase a distinct label.

## Fixed scope

1. Keep OpenCV's centre bar count. For a typed UPC-A with corners, compare normalized alternating runs in both directions. Only veto a gross discrepancy of **more than two modules** at a consistent run position in each direction on all three complete lines (centre and both quartiles). Do not infer the EAN, change prefixes or add a second decoder.
2. For valid ZXing EAN-13 readings surviving the existing minimum span check, compare adjacent axis-aligned edges with exactly the same extent. For different values at most **32 working pixels** apart with a span ratio of at least **4**, discard the weaker one only when every pixel through the gap differs from the stronger edge by less than **one** of its grayscale standard deviations. Keep separate patterns, equal values and comparable spans. No scan of the whole frame or change to format selection.
3. Preserve the existing `unreadable` / `partial` contract for rejected candidates. Neither measure verifies product identity. Blur, tilt, occlusion and nearly indistinguishable touching labels remain risks.

## Decision rule

Require removal of both known wrong outputs while retaining the correct ZXing value, with no other changed label multisets on the 169 exposed photos or prior first and confirm suites. For the new suite require **zero** lost exact pairs per input (including copies and thin second symbols), zero lost exact multisets, zero lost representation aliases, zero new excess items or negative detections, and zero unstable, unavailable or failed runs. Check for any other output or status changes and explain them. Reject the patch if a gate fails. No tuning or rerunning variants on these cases. An unchanged confirmation result is evidence only of no observed regression here, never independent confirmation of fewer wrong EAN-13 photo reads. The new real photographs have no nonzero-leading EAN-13 targets. Report timings descriptively, with no speed gate or downstream savings claim.
