# 0.48.1 review evidence

Two fixes before the owner considers publishing: qualify optional-reader
installation advice and correct low-bit grayscale opacity in appearance
occurrences and viewport overlap. The public PyPI name is occupied by
an unrelated project; no distribution name changed or was published.

## Installed guidance

An actual clean base-only wheel had previously emitted bare
blindsight[ocr] and blindsight[codes] hints across CLI help, actual
missing-reader results, MCP capabilities and two tool descriptions.
These now refer to the extra from this project's checkout or a trusted
local wheel. The existing direct pytesseract dependency note, separate
system Tesseract requirement, and unavailable/error state are unchanged.
Fresh-environment isolation remains important; a future distribution
rename alone does not establish import/command coexistence.

Actual Python, CLI and three negotiated MCP interfaces were compared
on common synthetic pixels in each pinned dependency stack: four
Python results, six CLI JSON results and CLI help; each protocol
initialize, all 18 schema discovery entries, and eight actual calls.
[Raw before/after](guidance-current-parity.json.gz), byte-identical to
the independently collected legacy receipt. Only seven enumerated
guidance string substitutions and the server version differ; all
unrelated schemas, result structures and values on these plans unchanged.
The clean installed distribution checker additionally verifies missing
reader crop/describe/single/batch and status parity, tool descriptions,
capabilities and qualified help. Both base-only wheels passed; no reader
was implicitly installed. [Local wheel-extra syntax](local-wheel-extra-current.log)
was checked with pip dry-run on the actual local archive; it did not
request the unrelated registry distribution.

## Validation and resources

Source tested: b8fc86463a83180508747148a9ec7e641aed3e31, previous
promoted ef46364dfa6f6ed5bebda1f3c2d52072f56ebdc7. Linux Python 3.12.16,
Tesseract 5.5.0. Current NumPy 2.5.5 / Pillow 13 / OpenCV 4.14;
legacy NumPy 1.26.4 / Pillow 10.4 / OpenCV 4.8.1.

| Gate | Actual outcome |
|---|---|
| Reference | 2,588 passed, 0 skipped, 18 warnings |
| Legacy | 2,568 passed, 20 existing AVIF decoder skips, 14 warnings |
| Statement/branch | 6,812/7,192 (94.72%); 2,799/3,110 (90.00%) |
| Coverage | No exclusions; exact changed-code/file/package gate passed, 11 checker tests |
| Installed distribution | Both stacks, 49 package source files, Python/CLI/MCP, pip check passed |

[Current JUnit](full-current.xml.gz), [legacy JUnit](full-legacy.xml.gz),
[coverage](coverage.json.gz), [gate](coverage-gate.log.gz). Paths in
logs/XML are replaced with a harmless bracketed scratch label; XML
parses and counts are preserved. Full-package coverage is not 100%.

The [opacity audit](../../../benchmark/appearance-gray-key/README.md)
contains the actual 25 frozen synthetic PNG fixtures' hashes, before and
after transport receipts and malformed cases. Corrected source reports
only the intended 28 current / 32 legacy opacity/error differences.

Near-cap opaque no-key controls (8×8 query, 4096×1953 reference; two
1600×1250 viewports): [matched 24 process visits](resource-matched.jsonl.gz),
same old/new interpreter and dependency files, candidate installed to a
separate local target, randomized visit ordering. Instrumented actual
Pillow pixel-core loads show exactly two decodes per call, unchanged
results, no duplicate core decode. Median Linux process HWM in MiB:

| Stack / operation | Before | After |
|---|---:|---:|
| Current occurrence | 165.96 | 165.95 |
| Current viewport | 110.45 | 110.51 |
| Legacy occurrence | 167.86 | 167.80 |
| Legacy viewport | 112.50 | 112.48 |

Median pre-call RSS 81.79–81.84 current and 83.44–83.51 legacy.
Median observed wall times (ms) current occurrence 72.9→138.5,
viewport 53.1→34.2; legacy occurrence 102.0→128.1, viewport 45.1→47.3.
Only three visits per cell and other tests were underway; the current
occurrence slowdown is an adverse observed sample, not a general
latency guarantee, and must not be hidden. Correct opacity is the
purpose of this fix, not speed. A preliminary separate baseline
[current](resource-current-base.jsonl.gz) and [legacy](resource-legacy-base.jsonl.gz)
was retained. Reproduce controls with make_near_cap.py and
resource_probe.py; no system memory guarantee. Independent source
review additionally reproduced valid and invalid opacity, reader
behavior, exact schemas and decoder load behavior.

## Archive and handoff

[Archive member proof](archive-proof.json): source-tested and final
README-pinned packages contain identical 49 runtime files. The only
member-content changes are README metadata/record files as recorded.
28 documentation and changelog pins link to the reachable exact source
commit; all target paths exist. Historical example and evidence URLs
were left pinned. Archive hashes identify these builds, not a general
byte-reproducibility guarantee. Both final base-only distribution checks
passed. No PyPI upload, tag, merge or deployment.

[Owner guide](../../releases/review-0.48.1.md).
