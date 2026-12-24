# Graph Report - blindsight  (2026-12-24)

## Corpus Check
- 74 files · ~109,044 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 738 nodes · 1248 edges · 64 communities (43 shown, 21 thin omitted)
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 35 edges (avg confidence: 0.59)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `a0440c62`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Image Context & Geometry
- Descriptor Data Model
- CLI & Extract Entry
- Sample Image Fixtures
- OCR Module
- Color Naming
- Region Segmentation
- MCP Server
- MCP Server Tests
- Benchmark Scoring
- Image Loading & OCR Tests
- Table Reconstruction Tests
- Synthetic Sample Generation
- Showcase
- Capabilities MCP Tool
- Describe Image MCP Tool
- Inspect Region MCP Tool
- test_tables.py
- Release Template
- Blindsight Root
- What You Must Do When Invoked
- tables.py
- CLAUDE.md — agent onboarding for Blindsight
- CLAUDE.md — agent onboarding for Blindsight
- graphify reference: extra exports and benchmark
- region_name
- ModuleUnavailable
- shapes.py
- graphify reference: query, path, explain
- graphify reference: add a URL and watch a folder
- graphify reference: commit hook and native CLAUDE.md integration
- graphify reference: incremental update and cluster-only
- graphify reference: GitHub clone and cross-repo merge
- graphify reference: transcribe video and audio
- CLAUDE.md
- extraction-spec.md
- .github/pull_request_template.md
- __init__.py
- Decoder evaluation · 2026-12-24
- structure.py
- [0.3.0] — 2026-07-18
- Benchmark
- run_benchmark.py
- test_example_fixtures.py
- score.py
- score.py
- 3. Module-by-module walkthrough
- evidence.py
- run.py
- Mobile app Settings screen UI mockup
- Quarterly revenue bar chart (Q1-Q4)
- NYC skyline photo across the river, cloudy sky
- lume.js sun/moon logo with tagline 'ILLUMINATE YOUR UI'
- Coin-operated viewer overlooking hazy city skyline
- Synthetic GAN-generated portrait of a smiling boy
- Ruled price comparison table (Plan/Storage/Price)
- QR code encoding a lume-js GitHub Pages URL
- Blue Cart Market grocery receipt
- Blue wall and table with plant sprig and jar
- benchmark/ground_truth.json
- benchmark/scorecard.csv (graded results)

## God Nodes (most connected - your core abstractions)
1. `extract()` - 53 edges
2. `ImageContext` - 25 edges
3. `_roundtrip()` - 22 edges
4. `ModuleUnavailable` - 20 edges
5. `_call()` - 16 edges
6. `ModuleResult` - 14 edges
7. `region_name()` - 14 edges
8. `run()` - 14 edges
9. `ImageDescriptor` - 13 edges
10. `load_context()` - 12 edges

## Surprising Connections (you probably didn't know these)
- `logo.svg (vector Blindsight logo)` --semantically_similar_to--> `Blindsight eye/binary logo (root asset)`  [AMBIGUOUS] [semantically similar]
  logo.svg → logo.png
- `Blindsight eye/binary logo (root asset)` --semantically_similar_to--> `Blindsight logo: eye dissolving into binary, with tagline`  [AMBIGUOUS] [semantically similar]
  logo.png → examples/images/blindsight_logo.png
- `test_examples_and_actual_typed_ean()` --calls--> `extract()`  [EXTRACTED]
  tests/test_codes.py → blindsight/extractor.py
- `test_invalid_checksum_discarded_binary_preserved()` --calls--> `extract()`  [EXTRACTED]
  tests/test_codes.py → blindsight/extractor.py
- `test_invalid_selection_precedes_loading()` --calls--> `extract()`  [EXTRACTED]
  tests/test_codes.py → blindsight/extractor.py

## Import Cycles
- 1-file cycle: `blindsight/modules/__init__.py -> blindsight/modules/__init__.py`

## Hyperedges (group relationships)
- **Graded benchmark workflow: ground truth -> descriptors -> worksheet -> tally -> cost** — benchmark_ground_truth, benchmark_run_benchmark, benchmark_make_test_sheet, benchmark_score, benchmark_token_savings [EXTRACTED 0.85]

## Communities (64 total, 21 thin omitted)

### Community 0 - "Image Context & Geometry"
Cohesion: 0.05
Nodes (56): ImageContext, ndarray, Shared image context passed to every module.  Loading and colour-space conversio, Pre-decoded views of a single image., OpenCV-ordered (BGR) view of the image., Geometry helpers shared across modules (position and size naming)., Name the 3x3 grid cell a centre point falls in, e.g. ``"top-center"``.      The, Bucket an object's area relative to the image into small/medium/large. (+48 more)

### Community 1 - "Descriptor Data Model"
Cohesion: 0.08
Nodes (33): ImageDescriptor, ModuleResult, Any, Core data model for an extracted image description.  A descriptor is an ordered, Outcome of a single extraction module.      Attributes:         name: Stable mac, Render this section, including its ``[Title]`` header., Full descriptor for one image., Return the result for a module by machine name, if present. (+25 more)

### Community 2 - "CLI & Extract Entry"
Cohesion: 0.11
Nodes (18): banded_image(), bar_chart_image(), gradient_image(), hbar_image(), Tests for the regions module: segmentation, bands, stacks, baselines.  Images ar, A smooth vertical gradient from warm orange to dark blue., Four solid bars of different heights sharing a baseline on white., Sky-over-ground composition: blue top 40%, green bottom 60%. (+10 more)

### Community 3 - "Sample Image Fixtures"
Cohesion: 0.50
Nodes (3): Blindsight logo: eye dissolving into binary, with tagline, Blindsight eye/binary logo (root asset), logo.svg (vector Blindsight logo)

### Community 4 - "OCR Module"
Cohesion: 0.11
Nodes (37): _beats(), _binarized_pass(), _candidates(), _conf_mass(), _deskew_pass(), _estimate_skew(), _extract_words(), _map_words() (+29 more)

### Community 5 - "Color Naming"
Cohesion: 0.10
Nodes (33): accent_name(), nearest_name(), Map an RGB triple to the nearest human-readable colour name.  A named colour ("n, Return the closest palette colour name by Euclidean distance in RGB., Format an RGB triple as ``#RRGGBB``., Return (hue 0-360, saturation 0-1, value 0-1) for an RGB triple., Name a colour by its hue, robust to low saturation.      Unlike :func:`nearest_n, _rgb_to_hsv() (+25 more)

### Community 6 - "Region Segmentation"
Cohesion: 0.11
Nodes (31): _aspect(), _components(), _pct(), Any, Image, ndarray, Region segmentation: describe the image as coloured regions plus relations.  Thi, Quantise a downscaled copy and return (labels, small_rgb, small_gray). (+23 more)

### Community 7 - "MCP Server"
Cohesion: 0.06
Nodes (61): ArgumentParser, _build_parser(), Command-line interface for Blindsight., check_image_size(), ModuleUnavailable, Exception, Image, Raised by a module when an optional dependency or resource is missing.      The (+53 more)

### Community 8 - "MCP Server Tests"
Cohesion: 0.15
Nodes (27): _call(), MCP server: the JSON-RPC surface a text-only model's client talks to.  Tests dri, Feed JSON-RPC messages through serve() and decode the responses., The loop the server is designed around: overview misses tiny text,     inspect_r, A simple scene: white page, blue rectangle, red circle., _roundtrip(), scene_path(), test_capabilities_lists_every_module() (+19 more)

### Community 9 - "Benchmark Scoring"
Cohesion: 0.31
Nodes (9): _anthropic_image_tokens(), _count_tokens(), _descriptor_for(), main(), _openai_image_tokens(), Path, Token count via tiktoken if present, else a ~4-chars/token estimate., OpenAI 'high detail' image token cost.      Resize to fit within 2048x2048, then (+1 more)

### Community 10 - "Image Loading & OCR Tests"
Cohesion: 0.12
Nodes (29): load_context(), Load an image into an :class:`ImageContext`.      Large images are downscaled so, test_working_copy_bound_and_pixel_limit(), _font(), Image, OCR candidate passes on hard images: inverted, tilted, and text-free.  These tes, _run(), test_dark_noise_image_stays_text_free() (+21 more)

### Community 11 - "Table Reconstruction Tests"
Cohesion: 0.14
Nodes (26): load_registry(), Return the modules to run: the built-in ``REGISTRY``, plus any     third-party p, discover(), PluginLoadWarning, Any, Third-party extraction modules, discovered via Python entry points.  Blindsight', A plugin entry point failed to load or violated the module contract., Return a reason ``obj`` doesn't satisfy the module contract, or None. (+18 more)

### Community 12 - "Synthetic Sample Generation"
Cohesion: 0.35
Nodes (11): app_ui(), bar_chart(), barcode_img(), font(), logo(), main(), price_table(), qr_code() (+3 more)

### Community 13 - "Showcase"
Cohesion: 0.11
Nodes (18): `app_ui.png` — app screenshot, `bar_chart.png` — data viz, `barcode.png` — code the detector missed, OCR caught, `blindsight_logo.png` — clean wordmark (the project's own logo), How to read the verdicts, `landscape.jpg` — outdoor scene (city skyline), `logo.png` — clean wordmark, brand colour recovered from a thin accent (the `lume.js` logo), `photo_square.jpg` — embossed text in a photo (+10 more)

### Community 16 - "Describe Image MCP Tool"
Cohesion: 0.11
Nodes (12): main(), Match actual OpenCV return shapes without depending on one wheel's detectors., test_cli_and_api_select_registry_order(), test_examples_and_actual_typed_ean(), test_invalid_checksum_discarded_binary_preserved(), test_invalid_selection_precedes_loading(), test_multi_partial_keeps_both_copies(), test_single_qr_fallback_survives_broken_linear() (+4 more)

### Community 18 - "test_tables.py"
Cohesion: 0.21
Nodes (13): extract(), Extract a structured descriptor from the image at ``path``.      Args:         p, Tests for the extraction pipeline.  Images are synthesised in-memory so the suit, A white canvas with a black rectangle and a solid red circle., shapes_image(), test_extract_reports_all_modules(), test_grayscale_detection(), test_json_output_structure() (+5 more)

### Community 19 - "Release Template"
Cohesion: 0.17
Nodes (11): Benchmark, Blindsight vX.Y.Z — YYYY-MM-DD, Breaking Changes, Bug Fixes, Deprecations, Full Changelog, Highlights, Install (+3 more)

### Community 21 - "What You Must Do When Invoked"
Cohesion: 0.08
Nodes (24): For /graphify add and --watch, For /graphify query, For the commit hook and native CLAUDE.md integration, For --update and --cluster-only, /graphify, Honesty Rules, Interpreter guard for subcommands, Part A - Structural extraction for code files (+16 more)

### Community 22 - "tables.py"
Cohesion: 0.15
Nodes (12): app_ui.png, bar_chart.png, barcode.png, Benchmark test sheet, blindsight_logo.png, landscape.jpg, logo.png, photo_square.jpg (+4 more)

### Community 23 - "CLAUDE.md — agent onboarding for Blindsight"
Cohesion: 0.17
Nodes (12): Architecture in one paragraph, CLAUDE.md — agent onboarding for Blindsight, Commands, Conventions to match, Gotchas, graphify, Layout, Plugins (+4 more)

### Community 24 - "CLAUDE.md — agent onboarding for Blindsight"
Cohesion: 0.10
Nodes (21): Benchmark, Blindsight, Command line, Design notes, Editable install (working on Blindsight itself), Full descriptor example, Install, Library (+13 more)

### Community 25 - "graphify reference: extra exports and benchmark"
Cohesion: 0.22
Nodes (8): graphify reference: extra exports and benchmark, Step 6b - Wiki (only if --wiki flag), Step 7 - Neo4j export (only if --neo4j or --neo4j-push flag), Step 7a - FalkorDB export (only if --falkordb or --falkordb-push flag), Step 7b - SVG export (only if --svg flag), Step 7c - GraphML export (only if --graphml flag), Step 7d - MCP server (only if --mcp flag), Step 8 - Token reduction benchmark (only if total_words > 5000)

### Community 26 - "region_name"
Cohesion: 0.31
Nodes (9): .github/workflows/ci.yml, _ranks(), Property-based tests: randomly generated images with known ground truth.  The sh, _regions_data(), test_random_featureless_images_invent_no_structure(), test_random_gradient_is_gradient_not_rows(), test_random_horizontal_bars_recover_order_and_proportions(), test_random_ui_rows_collapse_into_stack() (+1 more)

### Community 27 - "ModuleUnavailable"
Cohesion: 0.25
Nodes (8): 1. The problem it solves, 2. System architecture, 4. Public API surface, 5. Dependency rationale, 6. Extension points, 7. How the benchmark works, 8. Test suite shape (90 tests, ~15 s), Blindsight — Architecture

### Community 28 - "shapes.py"
Cohesion: 0.25
Nodes (6): Commands, Conventions to match, Honest constraints (don't "fix" these — they're intentional), Layout, Testing conventions, The module contract

### Community 29 - "graphify reference: query, path, explain"
Cohesion: 0.33
Nodes (5): For /graphify explain, For /graphify path, graphify reference: query, path, explain, Step 0 — Constrained query expansion (REQUIRED before traversal), Step 1 — Traversal

### Community 30 - "graphify reference: add a URL and watch a folder"
Cohesion: 0.50
Nodes (3): For /graphify add, For --watch, graphify reference: add a URL and watch a folder

### Community 31 - "graphify reference: commit hook and native CLAUDE.md integration"
Cohesion: 0.50
Nodes (3): For git commit hook, For native CLAUDE.md integration, graphify reference: commit hook and native CLAUDE.md integration

### Community 32 - "graphify reference: incremental update and cluster-only"
Cohesion: 0.50
Nodes (3): For --cluster-only, For --update (incremental re-extraction), graphify reference: incremental update and cluster-only

### Community 37 - ".github/pull_request_template.md"
Cohesion: 0.29
Nodes (6): Breaking changes, Changes, Pre-merge checklist, Summary, Test plan, Type of change

### Community 38 - "__init__.py"
Cohesion: 0.38
Nodes (4): generate(), Generate deterministic decoder challenges. Never generate truth from a reader., symbol(), EAN-13 barcode, digits 5901234123457

### Community 39 - "Decoder evaluation · 2026-12-24"
Cohesion: 0.40
Nodes (5): Confirmation set, Cost and scope, Decoder evaluation · 2026-12-24, First set and decisions, Fixtures and reproduction

### Community 40 - "structure.py"
Cohesion: 0.67
Nodes (6): _descriptor_text(), _load_ground_truth(), main(), Path, _write_scorecard(), _write_test_sheet()

### Community 41 - "[0.3.0] — 2026-07-18"
Cohesion: 0.25
Nodes (7): [0.2.0] — Previous release, [0.3.0] — 2026-07-18, [0.4.0] — Unreleased, Added, Changed, Changelog, Internal

### Community 43 - "Benchmark"
Cohesion: 0.40
Nodes (4): Accuracy — the graded loop, Benchmark, Cost — run it now, Files

### Community 44 - "run_benchmark.py"
Cohesion: 0.70
Nodes (4): _format_questions(), _iter_images(), main(), Path

### Community 45 - "test_example_fixtures.py"
Cohesion: 0.25
Nodes (5): Run from the first fixture directory using a clean wheel environment., Guard the committed example fixtures against silent drift.  examples/results/*.t, Parse descriptor text into {section title: body lines}., _sections(), test_committed_descriptor_matches_current_output()

### Community 47 - "score.py"
Cohesion: 0.67
Nodes (3): Pair on image hash. Count physical labels with multiplicity, independent of orde, score(), summarize()

### Community 48 - "score.py"
Cohesion: 0.83
Nodes (3): main(), _parse_grade(), _pct()

### Community 49 - "3. Module-by-module walkthrough"
Cohesion: 0.50
Nodes (4): 3. Module-by-module walkthrough, Core plumbing (`blindsight/`), Data flow end-to-end (text path), Extraction modules (`blindsight/modules/`) — the contract

## Ambiguous Edges - Review These
- `logo.svg (vector Blindsight logo)` → `Blindsight eye/binary logo (root asset)`  [AMBIGUOUS]
  logo.svg · relation: semantically_similar_to
- `Blindsight eye/binary logo (root asset)` → `Blindsight logo: eye dissolving into binary, with tagline`  [AMBIGUOUS]
  logo.png · relation: semantically_similar_to

## Knowledge Gaps
- **144 isolated node(s):** `blindsight`, `graphify`, `Usage`, `What graphify is for`, `Step 0 - GitHub repos and multi-path merge (only if a URL or several paths)` (+139 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **21 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **What is the exact relationship between `logo.svg (vector Blindsight logo)` and `Blindsight eye/binary logo (root asset)`?**
  _Edge tagged AMBIGUOUS (relation: semantically_similar_to) - confidence is low._
- **What is the exact relationship between `Blindsight eye/binary logo (root asset)` and `Blindsight logo: eye dissolving into binary, with tagline`?**
  _Edge tagged AMBIGUOUS (relation: semantically_similar_to) - confidence is low._
- **Why does `extract()` connect `test_tables.py` to `Descriptor Data Model`, `CLI & Extract Entry`, `Color Naming`, `MCP Server`, `Benchmark Scoring`, `Image Loading & OCR Tests`, `Table Reconstruction Tests`, `run_benchmark.py`, `test_example_fixtures.py`, `Describe Image MCP Tool`, `region_name`?**
  _High betweenness centrality (0.094) - this node is a cross-community bridge._
- **Why does `ImageContext` connect `Image Context & Geometry` to `OCR Module`, `Color Naming`, `Region Segmentation`, `MCP Server`, `Image Loading & OCR Tests`?**
  _High betweenness centrality (0.036) - this node is a cross-community bridge._
- **Why does `ModuleUnavailable` connect `MCP Server` to `Image Context & Geometry`, `OCR Module`, `Region Segmentation`?**
  _High betweenness centrality (0.035) - this node is a cross-community bridge._
- **What connects `blindsight`, `graphify`, `Usage` to the rest of the system?**
  _144 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Image Context & Geometry` be split into smaller, more focused modules?**
  _Cohesion score 0.053613053613053616 - nodes in this community are weakly interconnected._