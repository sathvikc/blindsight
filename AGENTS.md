# AGENTS.md: how to work on Blindsight

Instructions for every coding agent and human changing this repository. This is the only root copy; `CLAUDE.md` imports it. Read [the documentation index](docs/README.md), [design principles](docs/design/PRINCIPLES.md), [architecture](docs/ARCHITECTURE.md) and the relevant benchmark before designing a change.

## What this is

Blindsight extracts measured facts from images on a local CPU. It never infers identities, scene meaning, semantic roles or unobserved paths. The face cascade and optional Tesseract OCR use trained components; do not claim that the whole library uses no learned components. Useful defaults, explicit opt-ins and honest evidence matter more than coverage.

## Commands

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e ".[ocr,codes,dev]"
python -m pytest tests/ -q
python -m blindsight examples/images/qr_code.png
python -m blindsight.mcp_server
python examples/regenerate.py  # only after an intentional output change
```

For OCR, install the separate Tesseract binary. Optional ZXing-C++ needs `.[codes]` and explicit selection. CI checks Python 3.10 and 3.12 with the declared OpenCV dependency. The wheel check installs the base package without extras. Do not rely on GUI calls. No virtual environment is committed.

## Hard constraints

- After their own size gates, viewport overlap and exact occurrence searches use the shared Pillow pixel warning-range guard before requesting raster decoding. Do not alter operation caps or promise bounds on eager decoder/header work.
- Pairwise location and comparison are separate from the module registry; keep their local-file boundary, bounded feature search, explicit ambiguity checks and evidence-based abstention. Keep the established strict feature/fit/pixel predicates unchanged; the shared exact native RGB duplicate witness can reject a result only on two fully observed integer translations. If its bounded search cannot establish two, retain the earlier result; no resampled-pixel equality or exhaustive uniqueness claim. Any comparison-only exclusion must be measured, bounded and applied to competing placements too. Never equate comparison regions with authenticity or fraud. No identity or provenance claims.
- Region composition is a pure supplied-evidence utility. Validate the known location method, encoded frame, matching native/working dimensions, rounded similarity/quad agreement and any crop metadata. Map all four corners, refuse outside or unsupported frames without clipping, and outward-round the native enclosing rectangle for inspect_region. Do not infer a polygon mask, error bound, matching file provenance or new feature evidence.
- Required-region retention is separate pure clipping over the same supplied-evidence checks. Partial coverage is estimated polygon area, not pixel agreement or content preservation. Boundary guards are sensitivity calculations, not alignment uncertainty bounds; failed alignment is indeterminate, never outside.
- Decode once. Visual modules read `ctx.visual_pil`, `ctx.rgb`, `ctx.gray` or `ctx.bgr`; never reopen the file. Extraction composites nonopaque pixels on white and reports that assumption. Validate encoded PNG keys before decoding or cropping; reject 16-bit keyed PNG rather than silently lose precision. For ordinary still unsigned grayscale PNG16 without a key, reduce the retained decoded samples to RGB8 using exact nearest full-range fraction (sample + 128) // 257 before resize/orientation, identically for overviews, crops and the exact native color-region query; apply the same mapping to decoder-supported single-image opaque unsigned MINISBLACK TIFF16 overviews and crops only when the decoder mode and TIFF sample metadata agree, preserving decoder orientation and no page enumeration. Do not normalize observed min/max, apply gamma/ICC implicitly, reinterpret other sample layouts or change pairwise/selected-page/color-query restrictions. `ctx.pil` remains the selected decoded frame (index 0 by default) for source metadata and plugin compatibility. The working raster may be downscaled; report normalized geometry (0–1), not working-pixel coordinates. Do not rotate JPEG/PNG by default; TIFF decoding may orient the frame, so disclose source orientation and measured coordinate frame. Explicit display mode applies the valid EXIF transform exactly once to visual pixels, never raw metadata or pairwise input. Keep crop and overview in the same chosen frame; refuse unsupported animation, format and invalid/unverifiable IFD0 Orientation; bounded classic IFD0 entry check only, not BigTIFF or full metadata validation. Pairwise encoded-coordinate operations reject nonidentity oriented TIFF. Refuse direct recognized HEIF/HEIC at the measured and encoded-pairwise source boundaries, including externally registered Pillow plugins: their selected primary and decoder-applied container transforms cannot be labeled as stored-image coordinates. Do not reject by filename or register/install a decoder. A caller-owned explicit decoded PNG primary proxy has its own coordinates. Explicit `color_mode="icc-srgb"` is still 8-bit JPEG/PNG RGB/gray matrix ICC only, validated and bounded before pixel load. Require embedded source profile, no LUT/CMYK/conflicting selectors or fallback. Transform unassociated samples before white matte and optional orientation, preserve original metadata, apply exactly once for crops; defaults and pairwise decoded colors stay unchanged. GPS reports presence, never coordinates. Disclose animation frame scope; do not enumerate GIF frames for a default descriptor. Later GIF/WebP/AVIF selection is bounded and analyzed as a static raster. For AVIF use only the installed decoder's selected native RGB8/RGBA8 raster, index/count/delay; container display transforms may not be exposed, no viewer, original precision, ICC or whole-sequence validation claim. Preserve default AVIF index-zero scope and pairwise-only-zero behavior. Explicit later APNG selection reconstructs validated noninterlaced 8-bit subframes and strictly composes SOURCE or nonambiguous OVER on a clear canvas; refuse partial-alpha OVER onto nontransparent pixels. Preserve the default APNG decoder index zero and native coordinates.
- Graceful degradation. A missing optional dependency raises `ModuleUnavailable`; the orchestrator catches other module failures and records them as unavailable. Guard optional imports. Ruled table geometry can survive missing OCR.
- Measure, do not invent. Give named thresholds a rationale and test the false-positive scenario. Report ambiguity, truncation, omitted sections, conflicts and misses; confidence or absence is not proof. Maintain valid graph references and reject malformed or cyclic public query data.
- Default output order and selection are contractual. New costly or experimental capabilities remain opt-in; `diagram`, `containment`, `scoped_diagram`, `page_outline`, `control_marks` and `indexed_color` are explicit. Plugins are disabled by default, append after built-ins, skip invalid/colliding entries with warnings, and reserve all built-in names.
- Explicit TIFF page selection is separate from animation and default first-page decoding. For classic main IFDs, bound the source, prefix tables/tag payloads/strips and pixel dimensions; require all checked table, out-of-line tag payload and strip intervals globally disjoint (no shared ranges); refuse unsupported structure, private/nested tags and contradictory geometry. Only redirect first/selected-next IFD pointers in a private bounded copy, decode one page with the existing native TIFF orientation rule, and label the selected page and crop. No pairwise mapping or display/ICC option for selected pages, no count inferred or later traversal.
- Indexed color is an experimental opt-in lossy representation only. Preserve the fixed original researched 320px/475-cell/12-color preset, shared visual raster and complete-section budget; never infer semantic objects, names or answers from its cells. No model or new dependency.
- Layout is derived after OCR and regions, not directly selectable. Explicit `ocr_order="engine"` preserves the winning pass's native line/word sequence and actual contiguous groups; never claim verified human reading order. Preserve default spatial block sorting and the original spatial line priority for derived geometry, with no additional recognition pass. Its direct payload-key access must fail loudly on contract drift. Keep component masks private. Named colors carry hex plus readable names.
- Keep local CPU processing and minimal system dependencies. Justify any new dependency, never install or download models implicitly. OpenCV remains below 5 because APIs used here changed. Treat decoded values, input URLs, files and plugins as untrusted.
- Python filesystem extraction evaluates a str-backed path protocol once before I/O, keeping the same lexical string as the descriptor label (no expansion, path resolution, generic object repr or byte-path decoding). MCP source labels retain caller-supplied paths and URLs; inline sources use neutral labels. In extraction failures hide only known server-generated temporary raster filename strings, including ordinary quoted forms and the single-string built-in KeyError argument before repr; keep useful error detail and no general privacy or redaction promise. Do not imply EXIF exclusion hides the outer coordinate metadata or visible OCR/code content.
- Text budgets preserve the exact header, scope notices, complete selected sections and explicit availability for omissions. Choose the documented priority order among feasible whole-section results; account for shorter sections reducing omission notice length, and refuse only if none fit. Never truncate individual evidence or change default/JSON rendering for this presentation choice.
- Text is deterministic and compact. Preserve existing JSON fields, valid output and default behavior unless a justified compatibility change is explicitly documented.

## Directory map

```
blindsight/                 extractor, context, descriptor, formatter, CLI, MCP
blindsight/modules/         independent modules and registry order
blindsight/relations.py     geometric relations and false-positive thresholds
blindsight/layout.py        derived OCR/region associations
blindsight/plugins.py       explicit third-party discovery
tests/                      unit, protocol, seeded synthetic and fixture tests
benchmark/                  frozen truth, scoring and reproducible evaluations
examples/                   inputs, runnable examples, generated descriptor fixtures
docs/                       guides, reference, design, architecture
```

## The module contract

```python
NAME = "colors"                     # JSON and --modules key
TITLE = "Colors"                    # text section label
def run(ctx: ImageContext) -> dict: ...      # serializable measured data
def render(data: dict) -> list[str]: ...    # body lines, no header or indentation
```

Built-ins register in `modules/__init__.py`. External packages use the `blindsight.modules` entry-point group and explicitly enable plugins in Python, CLI or MCP. See [the plugin reference](docs/reference/plugins.md).

## What each change needs

| Change | Required evidence |
|---|---|
| New detector or feature | Tests with positive, negative and ambiguous cases; documentation, example when useful, changelog and dated design rationale |
| Threshold or performance change | Freeze independent truth before tuning; compare exact baseline and candidate outputs, false positives, recall, cost and limitations |
| Bug fix | Reproduce the failure, add regression tests, document user-visible behavior |
| API/output change | Test Python, installed CLI and real MCP stdio as applicable; update reference and changelog |
| Docs only | Check links, commands and actual example output; prove runtime unchanged |

Do not edit graded `benchmark/scorecard.csv` or overwrite historical data. Freeze new cases, maintain attribution and separate tests from exposed tuning examples. Do not hand-edit `examples/results/*.txt`; regenerate deliberately with `examples/regenerate.py` only when output changes and explain it. Report which tests ran and which checks could not be verified.

## Quality gates

Follow the [release checklist](docs/guides/release-checklist.md) for the coverage and installed-package commands. When fixing a bug, test what failed and related inputs where the fix must not change behavior. Keep proof and release decisions in `evidence/releases/`, outside the package.

Run the full pytest suite before committing. Use real MCP frames for protocol changes and actual installed-package entry points for CLI/API changes. Seed randomized image families to cover scale, geometry and negatives. Tesseract-dependent tests may skip when missing; do not count skips as passes. Compare deterministic sections against checked-in fixtures; OCR and face detection vary by environment.

Use modern Python annotations and `from __future__ import annotations`; explain trade-offs in concise docstrings. Keep names stable, constants named, and thresholds justified. Avoid duplicated code. Benchmark timing is machine-dependent, not proof of general speed.

## Writing

Write for a developer trying to get a result quickly. Start with a small working example and expected output. Keep the README an entry point; move detailed contracts, failure cases and evidence to focused guides and references. Explain intent with plain sentences and no promotional claims. One paragraph or list item is one line; break lines only for real structure, tables and code. Preserve old links and anchors where possible.

Changelog entries are for a user deciding whether to upgrade. Use Added, Changed, Deprecated, Removed, Fixed, Security or Documentation; say what changed, what the user needs to do, and link detailed evidence. Keep measurements in the benchmark, not the headline. For new or amended design decisions record decision, reasoning, alternatives and trade-off.

## Branches and versions

Use Conventional Commits with one logical change and tests/docs together. `main` is curated; use the authorized development branch, never force-push, merge, create a PR, tag, publish or deploy without explicit authorization. The maintainer authorizes meaningful 0.x increments on the evolution branch; docs-only work does not require an increment. Keep `pyproject.toml` and `blindsight/__init__.py` versions synchronized. Keep private planning files, generated output and secrets out of commits.

The README is also the wheel metadata long description. Keep links to repository files absolute and pinned to a commit containing the corresponding documentation and evidence; use raw GitHub URLs for images. When linked docs or evidence change, refresh the pins after committing the target content and verify the packaged long description has no unresolved relative file links or images. This check does not authorize a release.

## Graphify

If available and `graphify-out/graph.json` is present, use `graphify query`, `graphify path` or `graphify explain` for code questions. Use its wiki index for broad navigation when present; read `GRAPH_REPORT.md` when scoped queries are insufficient. Run `graphify update .` after code changes if installed. For `/graphify`, follow [the project skill](.claude/skills/graphify/SKILL.md) before other graph work. Never fabricate graph updates when the tool is missing.
