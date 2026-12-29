# Blindsight 0.36.0: review guide

Historical candidate. See the [0.41.1 review guide](review-0.41.1.md) for a newer verified walkthrough.

**Candidate, not a release.** The reviewed package is [21ab3623](https://github.com/sathvikc/blindsight/tree/21ab3623472bec3f1b39b5da6b27c94ad9e3ffed); later evidence-only work ends at [b624fe6e](https://github.com/sathvikc/blindsight/tree/b624fe6e9f05b73d792d0db7f579f51c1ed9f997) on `evolution/accurate-descriptors`. This guide does not merge, tag or publish. Main remains [b1d77c88](https://github.com/sathvikc/blindsight/tree/b1d77c8895b145d71b052fdd1d9476ca1639ae5b). All 45 current runtime files equal the reviewed wheel byte-for-byte.

## What improved

| Version proof | Review first |
| --- | --- |
| [0.32.0](0.32.0.md)–[0.32.2](0.32.2.md) | Explicit later AVIF frames; precise unsigned PNG16/TIFF16 proxy instead of clipped white pixels. [PNG demonstration](../../benchmark/gray16-color-query/README.md) |
| [0.32.3](0.32.3.md)–[0.32.13](0.32.13.md) | Path labels, source caps, alpha notices, frame selectors, OCR coordinates, CLI/MCP error handling and PNG metadata verification. [Individual records](README.md) |
| [0.33.0](0.33.0.md), [0.33.1](0.33.1.md) | Original-pixel crops across Python/CLI/MCP; actionable display-orientation diagnosis without silent fallback. Eight installed crop cases agree exactly. |
| [0.34.0](0.34.0.md) | Native exact color ROI and its original source bounds, without exporting another crop. 19 measured cases and five abstentions match a manual independent pixel oracle. |
| [0.35.0](0.35.0.md) | Ordered color batch: six source decodes become one; exact parity across 38 cases. Three measured six-query workloads took 20.7–71.7% less elapsed time; no universal speed or memory claim. |
| [0.36.0](0.36.0.md) | Exact same-coordinate opaque RGB8 diff. 49 frozen outcomes, 31 exact independent pixel masks/boxes, previous 13 salient and 38 color results unchanged. |

The complete [version index](README.md) includes every increment, with package size, decisions, tests and rejected alternatives. Real public examples demonstrate a hidden UI label changing 420 pixels and a single character changing 135 pixels, where the old salient method either reports no region or abstains; the new exact comparison deliberately does not align images.

## Quick check on the actual installed wheel

Run from a checkout with the reviewed wheel installed in a fresh environment (examples are not shipped in the wheel). These three short Python checks reproduced against the reviewed installed package:

```python
from blindsight import extract, compare_pixel_changes, measure_color_regions_batch

before, after = "examples/scoped-diagram/whole.png", "examples/scoped-diagram/cut.png"
for image in (before, after):
    print(extract(image, modules=["scoped_diagram"]).scoped_diagram_path(1, 0, 2))
result = compare_pixel_changes(before, after)
print(result["changed_pixels"], result["components"])
batch = measure_color_regions_batch("examples/images/bar_chart.png", [
    {"color": "#ffffff"},
    {"color": "#000000", "crop": [0.1, 0.2, 0.9, 0.7]},
])
print([r["matched_pixels"] for r in batch["results"]])
```

```text
{'frames': [0, 1], 'links': [0, 1]}
None
33 1
[194364, 420]
```

The first pair is an existing scoped synthetic example, not a claim about arbitrary graph recognition. For equivalent CLI/MCP commands and real-image receipts, see [exact changes](../../docs/reference/pixel-changes.md), [native colors](../../docs/reference/color-regions.md) and [installed benchmark](../../benchmark/fixed-coordinate-diff/README.md).

## What is not proved

- Arbitrary diagrams: one of 15 directed arrows was recovered on the real Bazel graph, although all eight node rectangles were found. [Result](../../benchmark/bazel-graph-workflow/README.md); [source-aware QA recipe](../../benchmark/source-path-qa/README.md) is useful when the SVG is already known.
- General OCR gain: the historical 49-target rerun was unchanged; a larger location limit exposes more results, including errors. Native higher-resolution render helped a separate printed numeric table (19/24 versus 13/24 low-resolution and 9/24 bicubic), not a universal upscale/recognition gain. [Numeric study](../../benchmark/numeric-scan-resolution/README.md).
- Screenshot accessibility or visual identity: [text-color audit](../../benchmark/ui-text-color-evidence/README.md) verifies known flat pixel colors, not WCAG compliance. Fixed-coordinate diff is not semantic alignment, and [transparent assets](../../benchmark/transparent-asset-comparison/README.md) require a caller-chosen explicit matte for visible comparisons.
- Text-only vision: [indexed color](../../docs/reference/indexed-color.md) stays opt-in and experimental. Mixed lower-model and later combined-grid trials do not justify default ASCII or automatic combined output; no scene understanding claim.

## Release review status

- Python runtime minimum 3.10, MIT, three base dependencies (NumPy, Pillow, OpenCV); OCR and codes remain optional. Version agrees in package metadata and runtime. Actual final archives: wheel 166,261 B (SHA-256 `2578ea70f15d871831537ea4716224970314751d89eb5e7b34f3387eab3a71c6`); sdist 278,724 B (SHA-256 `8bbc691bb3ed662aab02575add63609d2cb49c82573a0815c8b597dbf6601c7c`). Metadata and file inventory checked again: neither archive contains benchmark or evidence paths.
- Local pinned reference: 2,114 passed, zero skips, 18 warnings; 5,695/6,093 statements (93.47%), 2,255/2,580 branch exits (87.40%), zero exclusions. The new exact comparison module has full statement/branch coverage. This is **not** a 100% overall coverage project. Reference gate, 11 gate self-tests and clean base-only installed CLI/Python/MCP checks passed; [checklist](../../docs/guides/release-checklist.md).
- Both exact evidence-commit CI runs passed ([review 52452788092](https://github.com/sathvikc/blindsight/actions/runs/52452788092), [evolution 52452954612](https://github.com/sathvikc/blindsight/actions/runs/52452954612)). Hosted workflow covers floating Python 3.10/3.12, pinned reference 3.12.16 and clean installed distribution. Review of package release and evidence branches is distinct from publishing. Floating versions do not prove every oldest dependency combination or non-Linux platform.
- The local documentation audit found all 241 relative non-anchor links across 31 files resolving. The packaged README's pinned changelog still points to the older 0.33.1 snapshot; historical design text describes ASCII too categorically given later experimental indexed-color evidence. These should be reviewed before selecting a release. No docs/package changes were made in this handoff.
- No open GitHub issues were found in both issue search and public repository metadata. There is no separate maintainer roadmap; current design rules prioritize concrete measurement over speculative features.

## Recheck from a clean checkout

With Python 3.12.16, Linux Tesseract and DejaVu test fonts, use the exact reviewed evidence commit and the repository's pinned reference constraints:

```sh
git clone https://github.com/sathvikc/blindsight.git blindsight-review
cd blindsight-review
git checkout b624fe6e9f05b73d792d0db7f579f51c1ed9f997
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -c tools/coverage-py312.txt '.[dev,ocr,codes]' coverage
python -m pip install build
python -m coverage run -m pytest tests -q -ra --junitxml=junit.xml
python -m coverage json -o coverage.json
python tools/check_coverage.py coverage.json --junit junit.xml
python -m unittest discover -s tools/tests
python -m build
repo=$(pwd)
python -m venv /tmp/blindsight-review-wheel
/tmp/blindsight-review-wheel/bin/python -m pip install "$repo"/dist/*.whl
(cd /tmp && /tmp/blindsight-review-wheel/bin/python -I "$repo/tools/check_distribution.py" "$repo/dist")
```

The current technical candidate is independently tested, but PyPI project ownership, publishing credentials and a release workflow have not been verified. There is no publishing job in the current CI. These commands install/test/build only; they do not publish anything.

**Next decision:** choose the release candidate and prioritize a specific supported workflow with an actual measured unresolved user problem. This branch already provides substantial local evidence tools; further generic detectors or automatic fallbacks are not supported by the reviewed evidence.
