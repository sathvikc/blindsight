# Working on Blindsight

Blindsight measures what an image shows. It does not infer identity, scene meaning, semantic roles or paths hidden from view. The face cascade and optional Tesseract OCR use trained components; do not describe the library as entirely model-free. Useful defaults, explicit opt-ins and honest evidence matter more than coverage.

This is the only authoritative root maintainer guide for people and coding agents. `CLAUDE.md` imports it; do not keep a second copy of the rules. Before changing behavior, read the [docs](docs/README.md), [design principles](docs/design/PRINCIPLES.md), [architecture](docs/ARCHITECTURE.md) and benchmark for that feature.

## Run it locally

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev,ocr,codes]'
python -m pytest tests/ -q
python -m blindsight examples/images/qr_code.png
python -m blindsight.mcp_server
```

OCR needs the separate Tesseract executable. ZXing needs the codes extra **and** explicit selection. CI checks Python 3.10 and 3.12 with current dependencies, a pinned older NumPy/OpenCV/Pillow stack on Python 3.12, and an installed wheel with no optional packages. Keep dependencies minimal: local CPU, no desktop session, no implicit installs or model downloads. The current OpenCV distribution is GUI-capable and can require Linux shared libraries such as libGL; do not silently substitute a second OpenCV distribution. Justify new dependencies. OpenCV must stay below 5 because the library uses APIs changed in 5.

## Before a push

| What changed? | What to verify |
| --- | --- |
| Bug fix | Reproduce the failure. Add a regression, a nearby failure case and an ordinary success where relevant. Explain what users will notice. |
| Detector or feature | Test positive, negative and ambiguous cases. Document the limit, add a useful example and record the dated design decision and changelog entry. |
| Threshold or performance | Freeze independent truth before tuning. Compare exact baseline and candidate outputs, recall, false positives, cost and misses. A timing on one machine is not a general speed claim. |
| API or output | Exercise the affected Python API, installed CLI and real MCP stdio. Update the reference and changelog. |
| Docs or maintenance | Check links, commands and example output. Verify which package files or metadata actually changed. |

Run the **full suite before committing**. Check deterministic sections against fixtures; OCR and face detection vary by host. Seed randomized image families for scale, geometry and negatives. Report what passed, skipped or could not be checked; a missing optional reader is not a passing test.

Follow the [release checklist](docs/guides/release-checklist.md) for coverage and installed-package checks. Store version decisions and proof under `evidence/releases/`, outside the package.

Never overwrite historical measurements or edit the graded `benchmark/scorecard.csv`. Freeze and attribute new cases; keep evaluation inputs separate from exposed tuning examples. Never hand-edit `examples/results/*.txt`. Regenerate them with `python examples/regenerate.py` only after an intentional output change. Explain the difference.

## Where code belongs

- `blindsight/`: shared context, extraction, descriptors, formatting, CLI and MCP. `blindsight/modules/`: independent modules, registered in default order in `__init__.py`.
- `relations.py`: geometry and false-positive thresholds. `layout.py`: derived OCR and region associations. `plugins.py`: explicit third-party discovery. All three are under `blindsight/`.
- `tests/`: unit, protocol, fixture and seeded tests. `benchmark/`: frozen truth and scoring. `examples/`: inputs and runnable examples. `docs/`: user guides, references, design and architecture.

## The module contract

A module takes shared image context and returns serializable measurements. Its renderer returns body lines without a header or indentation.

```python
NAME = "colors"  # JSON key and --modules name
TITLE = "Colors"  # text heading
def run(ctx: ImageContext) -> dict: ...
def render(data: dict) -> list[str]: ...
```

Keep names stable. Use modern annotations, `from __future__ import annotations`, named constants and brief docstrings for decisions that need explanation. Share code instead of copying it.

## Results and optional modules

- Keep output deterministic. Preserve JSON fields, valid results, default modules and ordering unless a compatibility change is justified and documented. Report ambiguity, truncation, omitted sections, conflicts and misses; absence and confidence are not proof. Explain thresholds and test false positives. Keep graph references valid; reject malformed or cyclic public query data.
- Expensive or experimental features are opt-in. That includes `diagram`, `containment`, `scoped_diagram`, `page_outline`, `control_marks` and `indexed_color`. The experimental indexed grid is lossy: fixed 320px/475-cell/12-color preset, shared raster, whole-section budget. No extra dependency, model, object names or inferred answers.
- Guard optional imports. Report a missing dependency with `ModuleUnavailable`; the orchestrator records other module failures as unavailable. A ruled table's geometry can still work without OCR. `table_text=False` only skips the built-in cell reader; keep the same grid estimates, explicit `not_requested` status and independent general OCR behavior.
- External [plugins](docs/reference/plugins.md) register under `blindsight.modules`. They are off unless enabled in Python, CLI or MCP. Append after built-ins, reserve every built-in name and warn when skipping invalid or colliding entries.
- Derive layout after OCR and regions; users cannot request it separately. Preserve default spatial block sorting and spatial line priority for geometry. `ocr_order="engine"` exposes the winning pass's original line/word sequence and contiguous groups, not verified human reading order. Do not add a recognition pass.
- Exact observed-text localization projects the existing engine-order OCR transcript. Match whitespace-normalized literal tokens within one observed line, preserve all observed counts and unlocated/truncated evidence, never infer authored phrases or hide candidates through spacing policy. Return only requested OCR text; do not echo unrelated OCR exception text. The batch validates 1–8 literal strings and at most 1,024 requested word slots before source work; use one existing OCR extraction, preserve independent ordered single-query result shapes and no cross-call cache.
- Read required payload keys directly so contract drift fails loudly. Component masks are private; named colors include a hex value and a readable name.
- Text budgets never truncate individual evidence. Preserve the header, scope notices, whole selected sections and availability of omitted ones. A short section can shrink the omission notice; choose the documented priority among feasible results and refuse only when none fits. Budgets do not change default or JSON rendering.

## Which pixels are we measuring?

**Shared raster.** Decode once. Visual modules read `ctx.visual_pil`, `ctx.rgb`, `ctx.gray` or `ctx.bgr`; never reopen the file. Composite nonopaque pixels on white and say so. Keep `ctx.pil` as the selected decoded frame (default 0) for metadata and plugins. The working raster can be downscaled; report geometry in normalized coordinates (0–1), not working pixels. An already loaded native RGB JPEG/PNG may be the transient working-array source; keep the original PIL view and independent byte snapshots, and preserve conversion for other decoder classes and pairwise loading.

**Transparency and precision.** Validate encoded PNG transparency keys before decoding or cropping. Refuse keyed PNG16 rather than discarding precision.

- Still unsigned grayscale PNG16 without a key: map retained samples to RGB8 with `(sample + 128) // 257` before resize or orientation. Apply the same rule for overview, crop and native color-region queries.
- Decoder-supported single-image, opaque unsigned MINISBLACK TIFF16: use the mapping for overview and crop only if the decoder mode and TIFF sample metadata agree. Preserve decoder orientation; do not enumerate pages.
- Do not normalize observed min/max, apply gamma/ICC implicitly, reinterpret other layouts or widen pairwise, selected-page or color-query support.

**Orientation.** Do not rotate JPEG or PNG by default. TIFF decoders can orient pixels; report the source orientation and measured frame. Explicit display mode applies valid EXIF orientation exactly once to visual pixels, not metadata or pairwise input.

Crop and overview must agree. Refuse unsupported animation/format and invalid or unverifiable IFD0 orientation. The bounded classic IFD0 check is not BigTIFF support or full metadata validation. Pairwise encoded-coordinate operations refuse nonidentity oriented TIFF.

**HEIF/HEIC.** Refuse recognized sources at both measured and encoded-pairwise boundaries, including externally registered Pillow plugins. A decoder's selected primary or transformed pixels may not match stored coordinates. Never reject by filename, register a decoder or install one. An explicitly exported caller-owned PNG primary has its own coordinates.

**ICC color.** Opt-in `color_mode="icc-srgb"` supports only still 8-bit JPEG/PNG with an embedded RGB/gray matrix profile. Validate the bounded input before loading pixels. Refuse LUT, CMYK, conflicting selectors and unsupported conversions; no fallback. Convert unassociated samples before white matte or optional orientation. Preserve source metadata, apply once to crops and leave default and pairwise colors unchanged.

**Animation.** Disclose which frame was measured. Do not enumerate GIF frames for a default descriptor. Treat bounded later GIF, WebP or AVIF frames as static rasters.

For AVIF, report only the installed decoder's selected RGB8/RGBA8 raster, index, count and delay. Container display transforms may not be exposed. No claims about viewer parity, original precision, ICC or the whole sequence. Preserve default index-zero scope and pairwise-only-zero behavior.

**APNG.** For an explicit later frame, reconstruct validated noninterlaced 8-bit subframes on a clear canvas. Accept SOURCE or unambiguous OVER. Refuse partial-alpha OVER on nontransparent pixels. Preserve the default APNG decoder's index zero and native coordinates.

**TIFF pages.** [Page selection](docs/reference/tiff-pages.md) is separate from animation and default first-image decoding. Bound file size, geometry, and the visited classic main-IFD tables, tag payloads and strips. All checked tables, external tag values and strips must be mutually disjoint. Refuse private/nested tags, unsupported structures and contradictory geometry.

In a bounded private copy, redirect only the first/selected-next pointers. Decode one page using native TIFF orientation and label its page and crops. No inferred count, later traversal, pairwise mapping or display/ICC option.

## Native color measurements

- Region, batch, palette and run queries share one decoded RGB8 color policy. Only explicit region/palette crops or all-explicit region batches on standard still RGB8 JPEG/PNG may admit up to 9M original pixels; each ROI is at most 4M, requested batch visits at most 8M including duplicates, existing side/byte limits and old ≤4M behavior unchanged. Validate source and ROI before pixel loads, composite cropped pixels on white after full-source metadata validation, retain bounded distinct crop arrays and explicitly close the decoded source before measurement. Full queries, runs and connectivity keep the 4M original cap. For runs, preflight all 1–32 ordered row or column indices and half-open span against the open source header before decoding. Count all matching pixels and runs; withhold only interval geometry on strips above the 128-run cap. Keep coordinates absolute and retain duplicates. Do not infer paths, interpolate or treat matching color as a semantic object.

- Connectivity queries use the same eight-neighbor label mask and full native raster. Group only caller-supplied matching points in first-seen order, with null for nonmatching seeds. Compute exact count and box only for touched labels with a reused byte mask, never expose full label maps or allocate per-component statistics. No graph, source object identity or physical connection is implied.

- Exact palettes use actual native RGB8 pixels, not quantized representative RGB values. The explicit count limit is 1–64, descending exact frequency then ascending packed RGB ties. Always retain complete distinct and omitted pixel/color counts. Bound cutoff-tie index work by chunks; no inferred background removal, perception, semantic color or contrast claim.

## Comparing images and mapping regions

- Location and comparison are local-file operations outside the module registry. Preserve bounded search, the established feature/fit/pixel predicates, explicit ambiguity and abstention. The exact-RGB duplicate check may reject only when it observes two complete integer translations. Otherwise retain the earlier result. Explicit occurrence exact mode measures opaque native PNG/JPEG RGB8 integer windows, including overlaps; keep appearance default unchanged, complete counts separate from truncated previews, and incomplete counts as verified lower bounds only. Bound both source files, raster sizes, anchor allocation and full-window work; do not infer object identity. Resampled equality is not evidence; a bounded search cannot prove uniqueness.
- Comparison exclusions must be measured, bounded and applied to competing placements too. Difference regions do not establish authenticity, fraud, identity or provenance. The exact pixel comparison defaults to decoded RGB8; explicit `sample_mode="gray16"` compares both retained native unsigned grayscale PNG16 rasters only, with no implicit widening, alpha matte, or TIFF support. Gray16 additionally checks a bounded PNG container and complete scanline stream; preserve the old RGB8 decoder contract and do not claim validation of unrelated ancillary semantics. For viewport overlap and occurrence searches, run the shared Pillow pixel warning-range guard **after** operation-size gates and **before** requesting raster decoding. Do not change the caps or promise bounds on eager decoder/header work.
- Region mapping uses supplied evidence only. Validate the known location method, encoded frame, native/working dimensions, rounded similarity/quad agreement and crop metadata. Map all four corners; refuse outside or unsupported frames rather than clipping. Round the enclosing native rectangle outward for `inspect_region`. This is not a polygon mask, error bound, provenance check or new feature match.
- Retention is a separate clipping operation using those checks. Partial retention estimates polygon area, not pixel agreement or preserved content. Boundary guards measure sensitivity, not alignment uncertainty. Failed alignment means **indeterminate**, not outside.

## Source labels and privacy

Treat files, URLs, decoded values and plugins as untrusted. Python extraction evaluates the string-backed filesystem path protocol once before I/O; retain that lexical string as the label. Do not expand, resolve, decode byte paths or substitute a generic object repr. MCP preserves supplied path/URL labels and uses neutral labels for inline sources.

Hide known server-generated temporary raster filenames in extraction errors, including ordinary quoted forms and a built-in `KeyError` with one string argument before repr. Keep useful diagnostics; this is not general redaction. Report only the presence of GPS, never coordinates. Hiding EXIF does not hide outer coordinate metadata or visible OCR/barcode content.

## Writing, branches and versions

- Start with a working example and expected output. Keep the README short; move detailed contracts, limitations and evidence into focused pages. Use plain sentences, no promotional claims and one paragraph/list item per source line. Preserve old links and anchors when possible.
- In the changelog, say what changed and whether users need to act. Use Added, Changed, Deprecated, Removed, Fixed, Security or Documentation. Link evidence rather than heading with benchmark numbers. For design decisions record the reason, alternatives and trade-off.
- Make one logical change per Conventional Commit, with its tests/docs. Use the authorized development branch. Do not force-push, merge, open a PR, tag, publish or deploy without explicit authorization; `main` is curated.
- Use meaningful 0.x increments on the evolution branch; docs-only changes need none. Keep `pyproject.toml` and `blindsight/__init__.py` versions synchronized. Do not commit secrets, private planning files, unneeded generated output or virtual environments.
- The README is the wheel's long description. Pin repository links to commits containing their targets; use raw GitHub image URLs. Refresh pins **after** committing changed targets. Verify the packaged README has no unresolved relative file links or images. This does not authorize publishing.

## Graphify

If installed and `graphify-out/graph.json` exists, use `graphify query`, `graphify path` or `graphify explain`. Start with the wiki index for broad navigation; use `GRAPH_REPORT.md` if scoped queries are insufficient. Run `graphify update .` after code changes if installed. Follow [the project skill](.claude/skills/graphify/SKILL.md) before other `/graphify` work. Report when the tool is unavailable; never claim a graph update you did not run.
