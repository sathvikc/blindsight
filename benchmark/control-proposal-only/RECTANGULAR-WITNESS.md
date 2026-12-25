# Rectangular ring witness correction (0.23.2)

Independent review found a concrete regression in the 0.23.1 perimeter prefilter. It used the horizontal radius for both coordinates, while the unchanged geometry validator uses the width for x and height for y. A 47×54 antialiased ellipse therefore had all 32 actual ring samples supported but was rejected early. A 420×420 image containing three repeated 54×47 ellipses and adjacent text produced three empty circular outlines in 0.23.0, no outlines in 0.23.1, and the exact original three measurements in 0.23.2.

The correction uses the height-based radius for y. It does not change the outline geometry, grouping, state, support, thresholds, cap, default selection or dependencies. The prefilter evaluates the same sample coordinates and tolerance as the later witness under maximum possible background (255); side sample rounding, ring centers, each radius and offsets, and corner clipping/tolerance were checked against the original scalar calculation. Width/height bounds and padding ensure all permitted sample coordinates stay inside the raster. An independent peer also checked 5,000 randomized strip lists, 92,858 feasible-range cases and 782 valid rectangular witnesses after this axis correction. The regression suite includes the minimal direct counterexample, an actual three-circle extraction and >1,000 valid samples across widths 8–64, aspect ratios, half-pixel centers, shifted boxes, antialiasing, local contrast and both image edges. This is an evidence-based correction, not a guarantee that every control is found.

## Replay

The exact [frozen protocol](PROTOCOL.md), [0.23.1 candidate](candidate.patch), [original results](confirmation.json.gz) and [regression results](prior-regressions.json.gz) remain unchanged historical evidence. The intended fix was tested against the same inputs after independently re-rendering and checking all manifests byte-for-byte; it is not a new holdout.

| Scope | Replayed cases | Payload/grade identical to 0.23.1 |
|---|---:|---:|
| Fresh real and controlled images | 24 | 24 |
| Original/follow-up regressions | 207 | 207 |
| Earlier label and combined-geometry regressions | 42 | 42 |
| **Total** | **273** | **273** |

The original real form gate remains 55/213→118/213 exact; controlled 114/192→174/192. No new wrong/extra outputs or lost correct results on those cases. The separately installed 0.23.0, 0.23.1 and 0.23.2 peer case counts are 3→0→3, with the corrected full mark payload exactly equal to 0.23.0. Installed Python, CLI and real MCP stdio JSON/text agree for that peer fixture and five frozen examples; the five default and non-control module digests match the prior receipts. The full suite passed 1,296 tests. On this host, the corrected 24-case installed extraction took 6.30s total, worst .975s, peak process RSS 244,856 KiB; these measurements do not establish a universal performance bound.

The [correction replay archive](correction-replay.json.gz) contains all 273 actual corrected outputs/grades, entrypoint receipts and the peer baseline/failed/corrected data. The normalized wheel has 41 paths; only the control module, package version and distribution metadata/RECORD differ. The tested correction wheel SHA256 is `617f644521858802fa736ecedef962596407edd372b2f16b3b97ca0c347560bd`. The original report describes real misses, false positives and scope limitations, which this correction does not address.
