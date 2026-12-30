# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.48.1] — Unreleased

### Fixed

- Optional-reader installation hints now point to this project's checkout or a trusted local wheel, not the unrelated PyPI distribution. OCR still needs the separate Tesseract executable.
- Appearance occurrence and viewport overlap now check original low-bit grayscale PNG transparency keys before reporting opaque matches. Malformed late keys fail instead of silently matching.

## [0.48.0] — Unreleased

### Added

- Opt into literal native RGB8 raster-window counts with `find_occurrences(..., match_mode="exact")`, CLI `--occurrence-match-mode exact`, or the MCP `match_mode` option. Exact counts include overlapping positions and return a preview of the first 128. If verification reaches a work cap, the result explicitly reports only a verified lower bound. Appearance mode remains the default.

## [0.47.1] — Unreleased

### Fixed

- Large native PNG pixel comparisons work with Pillow 10.4. Exit each decoder context before closing its decoded pixels, still releasing the first image before decoding the second.
- Native color connectivity returns complete component boxes on older OpenCV versions and measures matching 1×1 images. Counts, group ordering and eight-neighbor rules remain unchanged.

### Changed

- CI also tests a pinned legacy NumPy, OpenCV and Pillow combination. Older Pillow lacks the AVIF decoder; the existing capability tests report those skips. The current reference coverage gate is unchanged.

## [0.47.0] — Unreleased

### Added

- Measure explicit native color regions and palettes in eligible RGB8 PNG/JPEG originals up to 9 million pixels, with at most 4 million pixels per crop. A larger-source color batch needs an explicit crop in every query and keeps its 8 million aggregate measured-pixel cap. Source metadata and original native crop edges are retained; transparency uses the existing white matte. Full-source, run and connectivity limits remain unchanged.

## [0.46.2] — Unreleased

### Changed

- Copy only the required RGB pixels from a native JPEG or PNG when reading a detected table. The table geometry, cell reader input and results stay the same. Parent-process memory peaks fell on the tested high-resolution table-reader workloads; this is not an accuracy change.

## [0.46.1] — Unreleased

### Changed

- Avoid an unnecessary decoded RGB copy when preparing the working image for built-in JPEG or PNG extraction. Preserve the original image, metadata, coordinate frames and independent working arrays. Measured context and selected-module peaks fell on larger test sources; full-default peak did not materially change on those sources.

## [0.46.0] — Unreleased

### Added

- Skip only the table cell reader with `table_text=False` (Python and MCP `describe_image`/`inspect_region`) or `--no-table-text` (CLI extraction). The existing grid estimates are unchanged. The table data records `cell_text_status: "not_requested"`; detected grids have `cells: null`. General OCR can still run if selected.

## [0.45.0] — Unreleased

### Added

- Compare an explicit region of a matching native RGB8 PNG/JPEG pair whose originals have up to 9,000,000 pixels each (such as a 4K screenshot). The original byte/side and 4,000,000 measured-pixel crop bounds remain. Decode and validate each entire source sequentially, including opacity outside the crop; preserve original pixel provenance without separate exported crops. Full comparisons, gray16, GIF/WebP and other native measurements keep the previous source cap.

## [0.44.0] — Unreleased

### Added

- Same-coordinate RGB8 pixel comparison accepts an explicit integer channel tolerance (`channel_tolerance` in Python/MCP, `--pixel-channel-tolerance` in CLI). Count only pixels with any channel difference greater than the chosen value, preserving native source, crop and component evidence. Exact remains default; positive tolerance can hide real changes and cannot establish equality. Gray16 stays exact.

## [0.43.0] — Unreleased

### Added

- Known-text single and batch queries can request one or two ordered, locally installed Tesseract language codes (`ocr_language` in Python/MCP, `--ocr-language` in the CLI). Explicit results report the requested choice and return unavailable if the engine cannot verify its initialization. No automatic downloads, detection or change to default OCR, descriptors or tables.

## [0.42.1] — Unreleased

### Changed

- Skip unused downscaled RGB and grayscale preparation when only the built-in OCR module runs, including literal text location and batch queries. Keep the full visual image, recovery, results and source metadata unchanged. Mixed selections, tables and plugin contexts retain their complete working arrays; no API or dependency change.

## [0.42.0] — Unreleased

### Added

- Locate several known text strings on one OCR extraction with `locate_text_batch` (Python/MCP) and `--locate-texts` (CLI). Return 1–8 ordered single-query results with shared options and a bounded response request; preserve literal matching, repeats, missing geometry and unavailable OCR. No changes to the existing single-query API or recognition.

## [0.41.5] — Unreleased

### Changed

- Compute the existing grayscale luma in bounded row blocks for larger working rasters, with the original single call for small images. The same float-dot truncation and measured bytes are preserved while reducing temporary allocation. No new dependency or change to image decoding, coordinates or API.

## [0.41.4] — Unreleased

### Changed

- Compute the existing dominant color in each grid cell using a bounded OpenCV histogram and exact sample sums. Preserve the same bucket order, ties, representative RGB values and output. This reduces local work for many color-heavy images; no new API or dependency.

## [0.41.3] — Unreleased

### Documentation

- Explain the Linux shared-library prerequisites of the current OpenCV wheel, recommend isolated installs and warn against mixing OpenCV variants.
- Clarify that the PyPI project named `blindsight` is unrelated; install from this checkout until a distribution name is chosen. No dependency or measurement behavior changed.

## [0.41.2] — Unreleased

### Fixed

- MCP URL sources now refuse incomplete or malformed declared HTTP responses before decoding image bytes. Identical repeated lengths are normalized; conflicting or ambiguous transfer framing is rejected. Valid bounded URL and chunked inputs keep their existing measurement results.
- Inline data URIs require a terminal base64 marker. Malformed media-type/parameter token structure is refused instead of interpreting a plain URI payload as base64. Valid base64 data URIs and bare base64 images remain supported.

## [0.41.1] — Unreleased

### Fixed

- MCP startup, capabilities and overview tool descriptions now direct callers to the measurement that answers their question instead of always asking for a full descriptor. Existing measurements, schemas and default output formats do not change.

### Documentation

- Walk through exact color, text and screenshot measurements. Clarify the optional grayscale PNG16 comparison argument and how to explicitly choose a background for transparent snapshots.

## [0.41.0] — Unreleased

### Added

- List actual decoded RGB8 sample colors and exact counts with `measure_color_palette`, CLI `--measure-color-palette` or MCP. Up to 64 colors, descending count with ascending RGB ties, exact distinct and omitted pixel/color counts. Optional native crop down to one pixel. Ordinary approximate palettes are unchanged.

## [0.40.0] — Unreleased

### Added

- Group up to 32 caller-selected native pixels by eight-neighbor matching color with `measure_color_connectivity`, CLI `--measure-color-connectivity` or MCP. Matching seeds return local group IDs; only touched groups have exact counts and boxes. Nonmatching seeds have no group. This does not infer a physical or semantic connection.

## [0.39.0] — Unreleased

### Added

- Measure a selected color's native half-open intervals on up to 32 rows or columns with `measure_color_runs`, CLI `--measure-color-runs` or MCP. One decode, exact counts, up to 128 intervals per strip. Existing color queries are unchanged; the result does not reconstruct chart values or paths.

## [0.38.0] — Unreleased

### Added

- Locate exact observed OCR token sequences with `locate_text`, CLI `--locate-text` or MCP. Return bounded repeated candidates with measured word boxes, confidence, unlocated/truncated evidence and an optional explicit horizontal spacing annotation. This does not change OCR recognition, establish authorship or prove absence.

## [0.37.0] — Unreleased

### Added

- Compare exact unsigned grayscale PNG16 samples with `compare_pixel_changes(..., sample_mode="gray16")`, CLI `--pixel-sample-mode gray16` or the MCP option. Both sources must be supported opaque still grayscale PNG16. This detects changes an 8-bit reduction can erase, without changing default RGB8 behavior. The opt-in validates the bounded PNG container and complete compressed scanlines before accepting samples.

## [0.36.0] — Unreleased

### Added

- Compare exact pixel changes in two equal-size opaque native rasters with `compare_pixel_changes`, CLI `--compare-pixels-to` or MCP. Caller supplies matching coordinates; optional crop, exact change counts and bounded eight-connected component boxes. No alignment, tolerance or silent conversion. Existing salient comparison is unchanged.

## [0.35.0] — Unreleased

### Added

- Measure several exact native color queries from one local image decode with `measure_color_regions_batch`, CLI `--measure-colors` or MCP. Up to eight queries and eight million measured pixels; ordered results match individual queries. Original source limits and the single-query contract are unchanged.

## [0.34.0] — Unreleased

### Added

- Measure an explicit color inside a normalized native-image crop from Python, CLI and MCP without exporting a separate image. Counts, fractions and component boxes describe the crop; the result includes its actual source pixel bounds. Original source limits and default whole-image results are unchanged.

## [0.33.1] — Unreleased

### Fixed

- Explicit display-orientation failures now identify the unverified metadata with a typed Python error and stable reason in CLI/MCP diagnostics. When useful, they explain how to try native coordinates and recompute a crop. No automatic fallback or change to valid, native or pairwise measurements.

## [0.33.0] — Unreleased

### Added

- Inspect original-image regions directly with Python `extract(..., crop=(x0, y0, x1, y1))` or CLI `--crop x0 y0 x1 y1`. Both use the existing MCP crop implementation and preserve original source dimensions, crop boundaries, and selected frame or page metadata. Full-image behavior and the MCP tool contract are unchanged.

## [0.32.13] — Unreleased

### Fixed

- Explicit PNG display coordinates now reject duplicate eXIf chunks, eXIf between image-data chunks, and decoder EXIF that does not agree with the source chunk's length and checksum. A single historical late eXIf remains supported; native and pairwise measurements are unchanged.

## [0.32.12] — Unreleased

### Fixed

- The visual reader now rejects duplicate, misplaced and invalid transparency chunks in supported 8-bit grayscale, RGB and indexed PNGs instead of measuring pixels using whichever key the decoder kept. Valid transparency tables and ordinary color conversion are unchanged.

## [0.32.11] — Unreleased

### Fixed

- Low-bit-depth grayscale PNGs now use the original transparency key, masking unused high bits as required by PNG. This prevents incorrect measurements and unnecessary refusals caused by decoder metadata. The key must be a single valid pre-IDAT chunk.

## [0.32.10] — Unreleased

### Fixed

- The MCP stdio server now ignores one-way messages without invoking tools or changing negotiation. It rejects malformed request envelopes, IDs and parameters, and recovers after invalid JSON or UTF-8 without emitting invalid wire JSON. Valid requests and measurement results are unchanged.

## [0.32.9] — Unreleased

### Fixed

- MCP `capabilities` now tells you whether the Python OCR extra is unavailable or its Tesseract executable cannot run. It no longer asks you to install a system binary when the Python package is missing. Table geometry stays available without cell text.

## [0.32.8] — Unreleased

### Fixed

- If the CLI cannot write to `--output`, it now reports a file error and exits with status 1 instead of printing a Python traceback or blaming the measurement. An output error raised while printing to stdout also gets a short diagnostic. Successful reports are unchanged.

## [0.32.7] — Unreleased

### Fixed

- MCP read_text with include_positions now preserves the existing three-decimal OCR line coordinates instead of rounding them a second time. This avoids unnecessary crop shifts or collapsed bounds when passing the positions to inspect_region. JSON, OCR measurements and text without positions are unchanged.

## [0.32.6] — Unreleased

### Fixed

- MCP pairwise image operations now refuse explicit later or invalid frame indices and any explicit TIFF page index instead of silently measuring the default raster. Explicit integer frame index zero and ordinary requests retain their previous behavior.

## [0.32.5] — Unreleased

### Fixed

- The MCP read_text tool now describes the white transparency composite on ordinary native still images as well as selected frame/page, display and ICC views. OCR measurements, JSON, opaque results and existing scope notices are unchanged.

## [0.32.4] — Unreleased

### Fixed

- Viewport overlap and exact image-occurrence searches now honor a caller's stricter Pillow pixel-count warning limit before loading raster pixels, like the other local extraction paths. Existing operation caps, ordinary default outputs and decoder caveats remain unchanged. [Evidence](benchmark/caller-pixel-limit/README.md).

## [0.32.3] — Unreleased

### Fixed

- Python filesystem extraction now serializes string-backed `PathLike` inputs as their exact path strings, including selected frame/page requests. The path protocol is evaluated once, before file I/O; ordinary string labels, CLI/MCP and pairwise behavior are unchanged. Unsupported byte paths and file-like objects now raise TypeError rather than returning a descriptor with a non-serializable source. Pass a string or `pathlib.Path`. [Evidence](benchmark/path-label-serialization/README.md).

## [0.32.2] — Unreleased

### Fixed

- Ordinary overviews and crops of decoder-supported opaque, single-image unsigned MINISBLACK TIFF16 now use the full-range nearest 8-bit sample mapping rather than clipping to white. Existing results for these sources intentionally change; regenerate descriptors if you rely on them. Native decoder orientation, explicit ICC and selected-page refusals, other TIFF layouts, exact color-region queries and pairwise behavior are unchanged. [Evidence](benchmark/gray16-tiff/README.md).

## [0.32.1] — Unreleased

### Fixed

- Exact native color-region queries no longer clip ordinary opaque still grayscale PNG16 to white. They use the same full-range 8-bit sample mapping as overviews and crops. Other formats, keyed PNG refusals, native coordinate and pairwise behavior are unchanged. [Evidence](benchmark/gray16-color-query/README.md).

## [0.32.0] — Unreleased

### Added

- Inspect a later AVIF decoder frame using the existing bounded `frame_index` option on compatible Pillow builds. The native decoded 8-bit raster, selected index, reported count and delay are measured; no display transform, ICC conversion, original sample precision or playback guarantee. Invalid or corrupt selected frames fail. Default frame zero and pairwise behavior remain unchanged. [Evidence and limitations](benchmark/avif-later-selection/README.md).

## [0.31.5] — Unreleased

### Fixed

- Text character budgets now account for the characters used by omission notices. A valid whole-section result can sometimes fit only when another short section is included; earlier versions could refuse such a budget or omit earlier-priority evidence unnecessarily. Budgeted text may include different complete sections. Full text, JSON and measured module data are unchanged. [Budget contract and evidence](docs/guides/usage.md#output-budgets-and-crop-coordinates).

## [0.31.4] — Unreleased

### Fixed

- MCP image-processing errors no longer echo a known server-generated temporary image filename when an inline image cannot be decoded. Caller-supplied labels, existing error details and successful descriptors are unchanged; this is not general error redaction. [Model handoff guide and limits](docs/guides/model-handoff.md).

## [0.31.3] — Unreleased

### Fixed

- Direct HEIF/HEIC input now refuses even when a caller registers a third-party Pillow decoder. Such decoders can select a nonzero primary item and apply container transforms before returning pixels; reporting the resulting coordinates as encoded-frame identity is misleading. Default installations still do not load an HEIF decoder. Convert a deliberately selected primary to a local decoded PNG proxy instead. [Recipe and evidence](benchmark/heif-primary/README.md).

## [0.31.2] — Unreleased

### Fixed

- Report decoder frame zero for animated AVIF on Pillow builds that can decode it. The descriptor, MCP crops and legacy locate/compare identify the single measured frame. [Usage and limits](docs/reference/reading-images.md#animated-raster-frames).

## [0.31.1] — Unreleased

### Fixed

- Still 16-bit opaque grayscale PNG overviews and crops now scale the full stored sample range to 8-bit values instead of clipping almost every nonzero sample to white. The default decoded sample view changes for this narrow format; no color-management, alpha, TIFF, animation or pairwise support is added. [Scope and evidence](benchmark/gray16-samples/README.md).

## [0.31.0] — Unreleased

### Added

- Select one bounded classic TIFF main directory with `page_index` (Python/MCP) or `--page-index` (CLI). Page-specific metadata and crops remain local to the selected decoded page; unsupported input refuses. The existing default first-page and animation behavior stay unchanged. [Usage and limits](docs/reference/tiff-pages.md).

### Fixed

- In the unpublished TIFF page option, reject overlapping directory, out-of-line tag and strip byte ranges throughout the checked prefix before decoding or pointer redirection. No change to first-page/default extraction or version.

## [0.30.0] — Unreleased

### Added

- Experimental opt-in `indexed_color` module: a small lossy letter grid and its RGB legend, available through existing Python, CLI and MCP descriptor selection. No scene interpretation; default descriptor unchanged. [Example and limits](docs/reference/indexed-color.md).

## [0.29.0] — Unreleased

### Added

- Opt into embedded RGB/gray matrix ICC conversion to 8-bit sRGB with `color_mode="icc-srgb"` (Python), `--color-mode icc-srgb` (CLI), or the same MCP argument for overview, text and crops. The source profile is validated; color channels are transformed before any white alpha matte. Unsupported, untagged, CMYK, LUT and malformed profiles refuse rather than silently falling back. The default decoded color view and all pairwise operations remain unchanged. [Usage and limits](docs/reference/reading-images.md#profile-managed-colors).

## [0.28.0] — Unreleased

### Added

- Select later frames from supported 8-bit non-interlaced APNGs via the existing `frame_index` (Python, CLI and MCP including crops). Decode validated subframes as still PNGs and compose exact supported SOURCE/OVER/disposal operations. Refuse partial-alpha OVER onto nontransparent pixels and malformed/out-of-scope inputs. Existing index-zero pixels and JSON unchanged; the outdated APNG text notice and frame-index help now describe the restricted support. [Limits and evidence](docs/reference/reading-images.md#animated-raster-frames).

## [0.27.0] — Unreleased

### Added

- Estimate whether a caller-selected master rectangle is geometrically fully retained, partly visible, outside or indeterminate in a located derivative with `measure_region_retention` (Python, saved-JSON CLI, and MCP). Returns a clipped estimated polygon and visible area fraction, with a boundary-sensitivity guard. Does not measure required-region pixel agreement, change the alignment detector, or alter existing mapping behavior. [Usage and limits](docs/reference/region-retention.md).

## [0.26.0] — Unreleased

### Added

- Compose a supplied normalized measured rectangle through existing location or successful comparison JSON with `map_region` (Python, saved-JSON CLI and MCP). Supports forward/inverse encoded coordinates and explicit native crop metadata, returning the estimated polygon and safely enclosing native pixel edges for a follow-up crop. Refuses unsupported/outside geometry; no image decoding, new detector or accuracy claim. [Usage and limits](docs/reference/region-mapping.md).

### Fixed

- Reject contradictory or incomplete source orientation metadata in full native crop descriptors supplied to region composition. Preserve untagged native crops and valid unapplied EXIF tags; the unpublished 0.26.0 runtime and package documentation pins were corrected before release.

## [0.25.0] — Unreleased

### Added

- MCP clients negotiating 2025-06-18 can read native JSON evidence from `structuredContent` on all seven JSON tools. The previous JSON text remains available; text calls, older MCP revisions, Python and CLI output are unchanged. Opt in to JSON-only tool schemas with `BLINDSIGHT_MCP_JSON_ONLY=1` when your client validates every successful tool result. [Usage and limitations](docs/guides/mcp.md#machine-readable-results).

## [0.24.1] — Unreleased

### Fixed

- Locate and compare now refuse a mapped query when a bounded exact native RGB search witnesses two distinct integer translations. The refusal includes both native reference pixel boxes. Resampled images and unestablished alternatives retain the prior bounded behavior; this is not an exhaustive uniqueness check. [Evidence](benchmark/exact-placement-ambiguity/README.md).

## [0.24.0] — Unreleased

### Added

- Measure pixels and connected regions of a caller-specified RGB color at native resolution, opt-in via Python, CLI and MCP. Exact counts, explicit tolerance and minimum component size; no partial spatial list when the result cap is reached. White canvas for transparency; no chart values, labels or semantic object counts. [Contract and example](docs/reference/color-regions.md).

## [0.23.2] — Unreleased

### Fixed

- Use each rectangle's own width and height for the early ring witness, matching the unchanged geometry test. Preserve valid non-square circular outlines that the 0.23.1 prefilter could incorrectly reject. [Independent counterexample and replay](benchmark/control-proposal-only/RECTANGULAR-WITNESS.md).

## [0.23.1] — Unreleased

### Fixed

- Reduce premature proposal-limit refusals in opt-in `control_marks`: index locally possible strip pairs and reject impossible perimeter witnesses before expensive geometry. Outline-kind and state tests are unchanged. Independent blank-form evaluation recovered 63 additional correctly measured outlines across two agency families; remaining false matches and misses are documented. [Results](benchmark/control-proposal-only/README.md).

## [0.23.0] — Unreleased

### Added

- Opt in to original Tesseract sequence with `ocr_order="engine"` using Python, CLI or MCP (including crops). Emitted text, lines, paragraphs and line boxes follow the winning OCR pass's actual sequence; JSON includes native block/paragraph line ranges, explicitly not verified human order. No extra OCR call, default change or geometry-module reordering. [Example and limits](examples/ocr-engine-order/README.md).

## [0.22.1] — Unreleased

### Fixed

- Explicit display coordinates require a verifiable classic IFD0 Orientation entry if present, and agreement with the decoder. Refuse malformed or duplicate entries, unreadable/out-of-bounds tables and BigTIFF instead of silently declaring identity after a decoder discards a tag. Native and pairwise loading are unchanged. [Precision follow-up](benchmark/display-coordinates/IFD0-PRECISION.md).

## [0.22.0] — Unreleased

### Added

- Opt in to EXIF display coordinates with `coordinate_frame="display"` (Python, CLI and MCP). Still JPEG, PNG and single-page TIFF only; valid transforms apply exactly once to visual pixels and region coordinates, source metadata is preserved, invalid or unsupported sources fail explicitly. Native extraction and pairwise coordinate contracts are unchanged. [Example and limitations](examples/display-coordinates/README.md).

## [0.21.0] — Unreleased

### Added

- Report decoded frame scope, decoder delay and raw format-specific loop field for animated GIF, APNG and WebP. APNG fallback images are labeled separately. Select one bounded later GIF/WebP decoder frame with `frame_index` (Python, CLI, MCP including region crops); APNG later indices are explicitly unsupported. Default frame-zero pixels remain unchanged. GIF metadata probing never enumerates all frames; still-only pairwise searches abstain on unknown GIF animation status, while legacy locator/comparator disclose their frame-zero scope.

## [0.20.0] — Unreleased

### Fixed

- Report source EXIF orientation, encoded/display/decoded sizes and the actual coordinate frame independently of selected modules. Preserve encoded JPEG/PNG and existing decoder-oriented TIFF pixels; TIFF crop metadata now correctly marks display coordinates. EXIF aspect labels use display dimensions, not the orientation number. Pairwise operations refuse nonidentity TIFF orientation instead of mislabeling decoder-rotated coordinates.

## [0.19.2] — Unreleased

### Fixed

- Normalize 1-bit grayscale PNG transparency keys across supported Pillow versions, including a white key reported as source value 1 on Pillow 10.4.0 and decoded value 255 on Pillow 13.0.0. Full image and crop use the same measured mask.

## [0.19.1] — Unreleased

### Fixed

- Preserve 2/4-bit grayscale PNG transparency keys when samples expand to 8 bits, and support associated grayscale TIFF alpha. Reject 16-bit keyed PNG before decoding or cropping, because the original key may be lost during 8-bit conversion. Clear error instead of incorrectly treating hidden pixels as visible.

## [0.19.0] — Unreleased

### Fixed

- Built-in extraction consistently measures transparency on a declared white canvas, including full-resolution OCR, colors, regions and table cells. Text/JSON report the rendering assumption and alpha counts when nonopaque; opaque output is unchanged. MCP region inspection preserves transparency. Raw EXIF and legacy pairwise loading remain unchanged.

## [0.18.0] — Unreleased

### Added

- Explicit `measure_viewport_overlap(first, second)`, CLI `--overlap-with` and local-file MCP `measure_viewport_overlap` measure signed integer vertical displacement between equal-size viewport rasters using moving RGB tile witnesses. Geometric overlap is not complete pixel equality or proof of actual scrolling. Existing extraction and pairwise operations are unchanged. [Usage](docs/reference/viewport-overlap.md); [frozen real browser results](benchmark/viewport-overlap/README.md).

## [0.17.0] — Unreleased

### Added

- Explicit `find_occurrences(query, reference)`, CLI `--find-occurrences-in` and local-file MCP `find_occurrences` list witnessed same-scale raster patches, with measured full-color pixel checks. Ambiguity and caps abstain rather than returning a partial list. The strict single-image locator and extraction defaults are unchanged. [Usage](docs/reference/image-occurrences.md); [frozen results and misses](benchmark/local-occurrences/README.md).

## [0.16.1] — Unreleased

### Fixed

- Index observed word groups and ambiguous candidates once along diagram routes, avoiding quadratic work on long graphs. Reject malformed OCR counts, non-dictionary payloads and overflowing quadrilateral arithmetic as value errors.

## [0.16.0] — Unreleased

### Added

- Python descriptors can associate selected OCR word extents with measured diagram boxes and query witnessed paths between unique observed word sequences. Optional scoped queries remain frame-local. No new extraction or OCR calls. [Usage](docs/reference/geometry.md#find-a-route-between-observed-words-python); [evidence and misses](benchmark/word_diagram_labels/README.md).

## [0.15.0] — Unreleased

### Added

- Optional `ocr_word_extents` reports Tesseract word quadrilaterals, enclosing boxes and native confidence from the chosen OCR pass. The existing word centers, text and derived layout are unchanged. [Usage](docs/reference/reading-images.md#measure-word-bounds); [evidence](benchmark/ocr-extents/README.md).

## [0.14.1] — Unreleased

### Fixed

- Reject small square proposals without four near corners, continuing grid edges, and circular proposals with variable outer radius. Independent review found that 0.14.0 could mistake repeated glyphs and shared grid edges for marks; the fresh follow-up rejects all 48 negative scenes. Some previously recovered crossing marks now abstain. [Follow-up evidence](benchmark/control_marks/geometry_followup/README.md).

## [0.14.0] — Unreleased

### Added

- Explicit `control_marks` finds repeated small outlined squares or circles with adjacent strokes and reports measured interior ink. Includes bounding boxes, sampled outline support and ambiguous states; does not infer selection, consent or text. Default extraction is unchanged. [Usage and limitations](docs/reference/control-marks.md); [frozen evidence](benchmark/control_marks/README.md).

## [0.13.0] — Unreleased

### Added

- Explicit `page_outline` module estimates four boundary corners from sampled edge contrast of a brighter marked plane or abstains. Reports inward step witnesses and a perspective preview size hint; no OCR behavior changes. [Usage and limits](docs/reference/page-outline.md); [frozen evidence](benchmark/page_geometry/README.md).

## [0.12.0] — Unreleased

### Added

- Explicit `compare_images(query, reference)`, CLI `--compare-to` and local-file MCP `compare_images` report localized salient appearance differences after supported comparison alignment. The strict locator and ordinary extraction are unchanged. Comparison can miss faint/small changes; it is not an authenticity or equality check. [Usage and limits](docs/reference/image-changes.md); [frozen evidence](benchmark/aligned_changes/README.md).

## [0.11.0] — Unreleased

### Added

- Explicit `locate_image(query, reference)`, CLI `--locate-in` and local-file MCP `locate_image`: map a textured whole crop, resized or rotated image to normalized reference coordinates, or abstain. Returns geometric and pixel evidence, not identity or provenance. No change to ordinary extraction or dependencies. [Usage and limits](docs/reference/image-location.md); [frozen trial](benchmark/image_relation/README.md).

## [0.10.1] — Unreleased

### Fixed

- **Scoped diagram queries and text rendering reject invalid frame or graph references** (including cycles) with `ValueError`, rather than hanging or displaying false results. Valid output is unchanged.

### Documentation

- **Shorter README and focused guides** with a real before/after route example, installation, usage, references and the original benchmark evidence.

## [0.10.0] — Unreleased

- Select `scoped_diagram` to trace existing box connections inside independently measured rectangular frames, with original-image coordinates and local frame/graph IDs. `scoped_diagram_path()` returns frame ancestry and link indices. The mode is experimental and opt-in; it does not infer cross-frame links or labels. It reserves the built-in plugin name `scoped_diagram`. [Evidence and limitations](benchmark/scoped_diagrams/README.md).

## [0.9.1] — Unreleased

- Reject malformed available diagram and containment query data with `ValueError`. Parent cycles no longer hang containment queries. The detectors, valid query results and default extraction are unchanged.

## [0.9.0] — Unreleased

- Select `containment` to measure independently outlined rectangles, nearest observed enclosures and inspectable four-side pixel witnesses. Query with `ImageDescriptor.containment_path()` and `containment_children()`. It uses local geometry only; no labels or semantic roles are inferred. Default extraction and the existing diagram payload are unchanged. The built-in reserves the plugin name `containment`. [Measured coverage and limitations](benchmark/containment/README.md).

## [0.8.0] — Unreleased

- Select `diagram` in Python, CLI or MCP to trace orthogonal box connections and arrowheads. Query a route with `ImageDescriptor.diagram_path()`. Default extraction stays unchanged. The new built-in reserves the plugin name `diagram`. [Measured coverage and errors](benchmark/diagrams/README.md).

## [0.7.4] — Unreleased

- Keep color analysis available on tiny images and thin downscaled images by using up to three nonempty grid cells per axis. JSON grids can now have one to three rows and columns; the text labels describe whole axes, halves or thirds without inventing cells. Normal 3×3 output is unchanged. [Regression evidence](benchmark/tiny_colors/README.md).

## [0.7.3] — Unreleased

- Bound OCR skew estimation to at most twice the image height in points for the rectangle fit. The [paired comparison](benchmark/ocr_skew/README.md) shows lower stage cost on dense inputs and mixed whole-request timings. All recognition passes and thresholds are preserved.

## [0.7.2] — Unreleased

- Faster grayscale detection by comparing the three uint8 channels directly, with exactly the same channel-spread threshold. [Local performance measurements](benchmark/performance/README.md) cover repeated paired timings, all RGB triplets and unchanged descriptor output; OCR still dominates many requests.

## [0.7.1] — Unreleased

- Suppress extremely elongated contours classified as blobs. This precision-biased filter can also omit genuine thin filled bars; it does not determine whether a contour represents a closed object. See the [natural photograph and diagram benchmark](benchmark/natural_photos/README.md) for the narrowly measured gains and limits.

## [0.7.0] — Unreleased

- Report omitted OCR word centers explicitly and optionally return up to 2000 centers in JSON through Python, CLI and MCP (including region inspection). The default cap, recognition and derived layout are unchanged. See the [word-location evaluation](benchmark/ocr_locations/README.md).

## [0.6.3] — Unreleased

- Reject full alignment runs whose edge span exceeds the existing tolerance even when all neighboring edges are close. See the [rendered chart evidence benchmark](benchmark/charts/README.md).

## [0.6.2] — Unreleased

- Layout checks local connected-component support for large sparse frame-like regions before emitting associations. The new [connected-surface UI benchmark](benchmark/ui-occupancy/README.md) records six removed false links without observed loss of verified valid associations.

## [0.6.1] — Unreleased

- OpenCV can abstain on a UPC-A contradicted by repeated bar-width measurements. ZXing can discard a conflicting weak EAN-13 on the same continuous bars. No reader or dependency is enabled automatically.

## [0.6.0] — Unreleased

- Optional text character budget in Python, CLI and MCP. Whole sections only, with explicit omitted-module availability; full output remains default.
- MCP region inspection now returns JSON and records actual rounded source pixel bounds, crop-local coordinate frame, original size and EXIF policy.
- Crops no longer carry source EXIF metadata into the temporary RGB image.
- Added an [evidence presentation evaluation](benchmark/evidence/README.md).

## [0.5.0] — Unreleased

- Ruled tables remove verified horizontal and vertical ruling lines together before block OCR, preserving cell association.
- Each Tesseract subprocess has a 10-second timeout; table geometry survives missing or failed OCR.
- Report overlapping numeric disagreements between OCR passes as uncertain, without treating confidence as proof.
- Added reproducible synthetic document tests and a [document evaluation](benchmark/documents/README.md); rotated and borderless grids remain unsupported.

## [0.4.0] — Unreleased

- Added explicit ZXing-C++ selection through the optional `codes` extra and per-reader JSON status. OpenCV remains the default.
- Fixed typed and untyped OpenCV results and single QR recovery. Reject contradictory retail scans and very thin ZXing linear reads.
- Unified module selection across Python, CLI and MCP. Empty or unknown selections now fail before reading an image.
- Bounded MCP frames and inline images, rejected images above Pillow's pixel warning threshold, and preserved a one-pixel minimum when resizing thin strips.
- Added a reproducible [decoder evaluation](benchmark/codes/README.md) and separated historical question answering from extraction measurements.

## [0.3.0] — 2026-07-18

### Added

- **Plugin system**: Third-party packages can now register extraction modules via Python entry points (`blindsight.modules` group). Plugins are opt-in and append after built-in modules, enabling extensibility without modifying core code.
- **Installation path documentation**: Added pipx-based install option as the lead method for running Blindsight from any directory.

### Changed

- **Documentation**: Clarified README install/MCP setup sections to better distinguish setup paths.

### Internal

- Added release and PR templates for contribution workflow.
- Set up Graphify knowledge graph for codebase navigation (474 nodes, 21 communities).

## [0.2.0] — Previous release

Initial stable release with core extraction modules and CLI/MCP server support.
