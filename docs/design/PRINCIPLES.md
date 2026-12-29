# Design principles

## Design notes

- **Graceful degradation.** A missing dependency or a failing module never aborts extraction; it is reported as `unavailable` with a reason.
- **Few system dependencies.** QR decoding uses OpenCV's built-in detector rather than zbar. Dominant colours use Pillow's quantiser rather than an extra library. Tesseract is the optional system binary for OCR; ZXing-C++ is an explicitly selected optional Python extra.
- **Named colours.** Every colour ships with both a hex code and a human-readable name, so callers can choose a name or exact value.
- **Adaptive thresholds.** Edge detection derives its thresholds from each image's own intensity, so it adapts to dark and bright images alike.
- **Recovery passes, gated by evidence.** Hard text images get targeted extra OCR passes — binarised for small/faint text, inverted for light-on-dark (slides, terminals), deskewed for tilted scans. A pass only wins by scoring strictly higher on total word confidence, and a pass that starts from *zero* first-pass words must clear a stronger bar (several words at solid confidence), reducing (not eliminating) false text on empty or noisy images. When overlapping numeric words disagree between passes, the descriptor marks the reading uncertain; verify the digits on the image. Each Tesseract call has a 10-second timeout, not a whole-request deadline.
- **Ruled tables, reconstructed — aligned columns, left alone.** Tables carry the densest facts an image can hold, and flat OCR destroys exactly the row/column associations they depend on. The `tables` module finds ruling lines morphologically, rebuilds the cell grid, removes verified horizontal and vertical rule masks together, and buckets one block-OCR pass's words into cells — but only when the grid is *drawn*: at least three lines each way, spanning, actually crossing, with text-sized cells. Whitespace-only column alignment is deliberately not inferred; inventing an invisible grid is the kind of unmeasured structure this project refuses to emit.
- **Measured geometry by default.** A character grid can be useful for selected spatial questions, but its cost and readability depend on the grid and model. The optional indexed-color study found mixed results, so the grid remains opt-in ([evidence](../../benchmark/indexed-color/README.md)). The default `regions` module instead segments the image and reports measured facts (region colours, positions, full-width bands, repeated row stacks, elements sharing a baseline with their heights). On a bar chart it emits `baseline: 4 elements aligned at y=86% — left→right: blue h=29%, orange h=48%, green h=39%, red h=66%`, which supplies measured heights without a chart-specific parser. The caller must check that the detected regions correspond to the actual bars; a label-to-value pairing is not guaranteed. The module supplies the measured regions; interpreting a blue band as sky requires other evidence.

## What it deliberately won't do

- Interpret scene meaning, mood, or narrative ("a man running from a dog").
- Identify specific people, brands (beyond OCR), or landmarks.
- Reliably read handwriting or heavily stylised fonts.
- Detect non-frontal faces consistently (Haar cascades miss many profiles).

These are the signals that the descriptor is *insufficient* and the real image should be sent instead.

## Documentation organization

- Decision: lead with one runnable example and a short installation path. Split the old README into installation, usage, MCP, geometry, reading, module, plugin, benchmark and design references. Keep existing entry anchors.
- Reasoning: developers need a quick way to try the tool before deciding which detailed contracts apply. Lume.js at [d1cb63c7](https://github.com/sathvikc/lume-js/tree/d1cb63c7f87ffd583a1b8b721a8ca17cc2271cfd) demonstrates this organization, along with one canonical AGENTS file and user-facing writing rules.
- Alternatives: keep a full manual in the README, or remove detailed evidence. The first hides onboarding; the second loses essential caveats and reproducibility.
- Trade-off: more files and links to maintain, but a smaller first page. Preserve benchmark results and licensing as-is; the new images are exact synthetic outputs of an existing demo, not performance evidence beyond its stated case. No code, version or dependency change.

## Pairwise crop location (0.11.0)

- **Decision:** keep two-image location separate from single-image extraction. Use the existing classical OpenCV SIFT features, constrained similarity fit, spread checks, local appearance agreement and bounded competitor check. Emit measured coordinates and correspondence witnesses only on adequate evidence.
- **Reason:** a transformed snippet can be mapped to a known image without a vision-model call. A global hash has no spatial map; matching a handful of local features without pixel checks can vouch for an unrelated layout or logo.
- **Alternatives:** whole-image perceptual hashes, arbitrary homographies, exhaustive template search and learned retrieval. The first cannot localize a crop. Unrestricted transforms can fit coincidences; exhaustive search is expensive and still not proof of uniqueness; learned retrieval is outside this feature.
- **Trade-off:** narrow transformation model, bounded search and conservative abstention favor precision over recall. Actual charts were only 9/14 on confirmation. No extra dependency or changes to default extraction. See [frozen evidence](../../benchmark/image_relation/README.md).

## Local appearance comparison (0.12.0)

- **Decision:** separate the strict whole-image locator from a bounded comparison. Use the same geometric fit, but allow only observed, spatially confined disagreements to explain a rejected pixel check if retained evidence and alternative-placement checks pass. Report local smoothed, neighborhood-tolerant RGB residual regions, not pixel-exact masks.
- **Reason:** a strong small change can correctly cause the strict locator to reject a crop. Allowing a separately named, limited comparison avoids weakening that API or mistaking JPEG and interpolation artifacts for widespread changes.
- **Alternatives:** require strict agreement first (0/14 opaque development cases reached comparison), naive absolute RGB thresholds (19 benign alarms on 29 aligned confirmation controls), unconstrained alignment, learned fraud classifiers. The latter two do not provide the bounded evidence contract or are out of scope.
- **Trade-off:** conservative noise suppression intentionally misses all 16 mild tint challenges and some sparse/poorly aligned images. No new dependencies, default module changes, semantic/identity or authenticity claims. See [measured evidence and failures](../../benchmark/aligned_changes/README.md).

## Photographed page outline (0.13.0)

- **Decision:** provide separate opt-in quad evidence requiring sampled bright-inward steps on all four edges and compact interior marks, with explicit ambiguous/abstain states. Do not alter OCR.
- **Reason:** a skew angle alone cannot locate an oblique page. Largest-contour detection can confidently select a decorative frame, texture, or ambiguous sheet.
- **Alternatives:** largest contour with no evidence, guessed edges without contrast support, automatic rectification everywhere, trained page classifier.
- **Trade-off:** narrow supported geometry; deliberately reject low contrast, blank, and unsupported ambiguity, and never distinguish visually identical paper/screens. Small gaps or corner cuts can still pass; the rectified aspect ratio and text orientation are not known. [Frozen evidence](../../benchmark/page_geometry/README.md).

## Small outlined marks (0.14.0)

- **Decision:** a separate opt-in measures repeated small bright-background outlines with local rim and interior-ink evidence, no OCR association or control semantics.
- **Reason:** generic shape analysis discards many small regions and cannot distinguish interior ink from an outline. Group and nearby-stroke evidence help avoid isolated contours and text glyphs.
- **Alternatives:** classify all squares or circles, infer values from OCR, or train a form/UI recognizer. These would make unmeasured assumptions or broaden the task beyond local evidence.
- **Trade-off:** limited vertical groups, misses small/dark/obscured controls or unsupported fill styles, and cannot distinguish visually identical decorative geometry from a control. No new dependencies. [Frozen evidence](../../benchmark/control_marks/README.md).

## Observed diagram word queries (0.16.0)

- **Decision:** compose the already selected native OCR word extents and graph in an explicit Python descriptor query. A group is only consecutive definitely contained tokens. Query uniqueness is among observed groups, not semantic names; report ambiguous indices separately.
- **Reason:** the line-based experiment attached too few full paths. A center alone cannot show that a measured word crosses an edge. The new, largely source-disjoint freeze passed the predefined gate, but only two public paths were recovered.
- **Alternatives:** nearest-node or whole-line assignment, inferred label reconstruction, or another OCR pass. All either discard measured boundary evidence, infer unobserved text, or change the cost and recognition contract.
- **Trade-off:** no query for duplicate definite groups, truncated/unlocated OCR, split endpoint groups or unsupported paths. Scope-local queries never cross frames. Defaults, dependency set and recognition are unchanged. See [results](../../benchmark/word_diagram_labels/README.md).


## Explicit EXIF display coordinates (0.22.0)

- **Decision:** preserve native coordinates by default. Offer `coordinate_frame="display"` for supported still single-image users. Keep the source decoder image for metadata and plugin compatibility; transform only the shared visual view and source-relative crop.
- **Reason:** the browser/photo-viewer position of an asymmetrically encoded JPEG or PNG differs from native coordinates. Users should be able to ask for that coordinate frame rather than manually rotate or map each returned box.
- **Alternatives:** always rotate (breaks existing coordinates), transform only returned bounding boxes (different OCR and image segmentation inputs), or require callers to write a new image (loses source metadata and costs an extra tool step).
- **Trade-off:** explicit frame choice and an extra full-raster copy; no new dependency. Reject invalid/unverifiable IFD0 Orientation, later/animated frames, BigTIFF and unsupported formats. TIFF decoder transforms are not duplicated. Pairwise operations retain their existing contract. See [the frozen evidence](../../benchmark/display-coordinates/README.md).


## Explicit engine OCR order (0.23.0)

- **Decision:** retain existing spatial block sorting by default. Offer the actual winning OCR pass's engine sequence as an explicit choice, including real block/paragraph line ranges. Do not invent reading order or article structure.
- **Reason:** independent human PAGE order and actual published multi-column pages found that we were reordering correctly sequenced native engine blocks. The default word center/extent stream already retains raw engine order; emitted text and line/paragraph boxes did not.
- **Alternatives:** automatic XY-cut or Docstrum-like segmentation (additional evidence and ambiguous semantics), or unconditional default reorder (compatibility break and engine order can also be wrong).
- **Trade-off:** extra linear grouping work and optional metadata, no extra OCR call. Keep derived layout's original spatial line priority. Engine order is not a human-order guarantee; missing or wrong recognized words remain. [Frozen evaluation](../../benchmark/ocr-engine-order/README.md).


## Exact native duplicate placement (0.24.1)

- **Decision:** after the existing strict location and competing-placement checks pass, reject only when a bounded exact RGB row search independently verifies two distinct native integer translations. Return both native reference boxes. The comparison shares this check.
- **Reason:** feature ranking and a single bounded competing-fit path missed two byte-identical repeated UI panels. Matching a placement with subpixel accuracy is not evidence of a unique placement.
- **Alternatives:** change feature thresholds, search arbitrary transformations exhaustively, or reuse approximate correlation scores as equality. These would change the established accuracy/resource contract or infer unobserved equality. Full-row exact matching is a necessary condition; full raster equality confirms it.
- **Trade-off:** only native-size rasters, existing raw decoder RGB/frame scope, explicit search caps; if no second exact copy is witnessed, the previous bounded result is retained. No universal uniqueness or provenance guarantee. [Evidence](../../benchmark/exact-placement-ambiguity/README.md).


## Native MCP evidence (0.25.0)

- **Decision:** after MCP 2025-06-18 negotiation, return the existing JSON payload natively as well as in its original text block on explicit JSON requests. Offer discoverable schemas through a JSON-only server opt-in; never advertise a schema on a mixed-output tool that can return an ordinary successful text response.
- **Reason:** programmatic clients can directly access the object. The versioned [MCP specification](https://modelcontextprotocol.io/specification/2025-06-18/server/tools) requires structured results when an output schema is declared; the official Python client validates this on every successful call. Default compact text should not silently acquire all module data.
- **Alternatives:** duplicate tool names for JSON and text; attach an additional full descriptor to every text result; or declare a permissive schema that text results cannot satisfy. These increase discovery overhead, context size or incompatibility.
- **Trade-off:** explicit JSON duplicates its payload for compatibility; schema validation covers evidence structure, not visual correctness. Module data remains extensible. No extra image processing or runtime dependencies; older revisions retain their previous wire shape. [Transport verification](../../benchmark/mcp-structured-evidence/README.md).


## Region composition (0.26.0)

- **Decision:** expose a pure supplied-rectangle mapper for measured location/comparison JSON, with forward/inverse encoded-frame mapping, optional native crop metadata and outward-rounded enclosing pixel edges ready for inspect_region. Refuse unsupported frames, inconsistent measured geometry and target corners outside the image.
- **Reason:** manual matrix multiplication works mathematically but callers must preserve axis dimensions, the source or crop coordinate frame, inverse direction, all four estimated corners and safe native crop edges. The helper makes that contract executable across Python, CLI and MCP.
- **Alternatives:** re-run location for every selected subregion (extra decoding, different evidence, and may fail on untextured subregions), silently clip transformed corners (conceals missing coverage), or return only a bounding rectangle (loses rotation). None provides the same explicit composition.
- **Trade-off:** pure mapping has input validation cost and preserves the original fit uncertainty; the pixel envelope may include pixels outside the estimated polygon. It does not establish provenance or verify the caller uses the same raster. No new detector or runtime dependency. [Frozen evidence](../../benchmark/region-composition/README.md).

## Required-region retention (0.27.0)

- **Decision:** add an explicit pure reference-region coverage query over the same validated location or comparison evidence, using exact rational clipping of the represented similarity, with a residual-based boundary sensitivity guard and separate unmeasured region pixel agreement. Keep `map_region`'s outside refusal unchanged.
- **Reason:** a crop QA caller needs to distinguish partially clipped content, disjoint geometry and lack of registration. A reverse mapper alone refuses all three. A rectangle's envelope can overstate coverage when rotated.
- **Alternatives:** independent OpenCV registration and polygon intersection, or existing verified alignment with caller-written clipping and guard. These work and are essential baselines: the new utility supplies a consistent validated result rather than better registration. We deliberately do not infer correspondence of every pixel from a fitted transform.
- **Trade-off:** rational arithmetic is more expensive than float32 clipping; a guard deliberately leaves edge-near cases indeterminate and is not an accuracy bound. The frozen pilot includes existing locator misses. No change to default extraction, fit predicates or runtime dependencies. [Evidence](../../benchmark/region-retention/README.md).


## Explicit embedded ICC sRGB view (0.29.0)

- **Decision:** default decoded colors stay as they were. An opt-in bounded, still JPEG/8-bit PNG RGB/gray matrix ICC path converts unassociated samples to 8-bit sRGB using relative colorimetric intent before white alpha compositing and optional EXIF orientation. The same full-resolution view supplies overview and crops; the original metadata stays separate.
- **Reason:** actual P3, Adobe RGB and eciRGB photographs/graphics have different raw codes and display sRGB values. The eight observed supported sources agreed with the browser within one sampled channel code after conversion, while decoded values could be materially different.
- **Alternatives:** always convert (breaks decoded color facts and exact-color/pairwise workflows), assume sRGB on untagged files (unverified), or accept all ICC transforms. The actual CMYK fixture and controlled CMYK patch did not meet the independently frozen browser gate despite agreement with ImageMagick, so printer/LUT profiles are deliberately out of scope.
- **Trade-off:** explicit profile/decode bounds, extra local transform and full-raster memory; refuse rather than silently substitute unsupported colors. The independent browser comparison covers sampled code values, not every ICC profile, HDR, display device or file safety. [Evidence](../../benchmark/icc-display/README.md).

## Experimental indexed color (0.30.0)

- **Decision:** retain the original indexed RGB grid as an explicitly selected experimental module. It reuses the shared bounded visual RGB view, then applies the fixed researched 320px/475-cell/12-color preset. No inferred interpretation, new default or model dependency.
- **Reason:** some diagram and spatial questions benefit from spatial evidence beyond a measured summary; the lower-model studies were mixed, so neither a default nor a general vision claim is justified.
- **Alternative:** a separate standalone format or a more elaborate named grid would introduce extra presentation plumbing or change the studied representation. The existing module/whole-section budget contract already handles text and JSON.
- **Trade-off:** samples average and quantize colors; the normal 1600px working cap makes some large original-file bodies differ from direct research normalization. Exact canonical body parity, differences and limits are recorded in [integration evidence](../../benchmark/indexed-color/README.md).

## Explicit TIFF main-directory selection (0.31.0)

- **Decision:** add a separate zero-based page option, with a bounded classic main-directory prefix and one selected Pillow decoder image. Keep page-local metadata/crop identity and default first-image behavior.
- **Reason:** real archived Group 4 books contain hundreds of pages; selecting a known page should require neither unpacking a full volume nor conflating it with animation.
- **Alternatives:** a caller can select and save a static page via Pillow or ImageMagick. Those methods supply the same pixel evidence; this change adds a consistent guarded Python/CLI/MCP contract, not a more accurate decoder.
- **Trade-off:** strict supported subset and bounded extra copy cost; unknown/pyramidal/private layouts and all checked-prefix data aliases refuse. No whole-file validation or scientific-axis inference. [Evidence](../../benchmark/tiff-pages/README.md).


## 2026-12-27: Reduce opaque still grayscale PNG16 samples before measurement

- **Problem:** Pillow's generic integer-to-RGB conversion clips values above 255. Three independently authored photographed surface displacement maps and a film scan became almost completely white.
- **Decision:** the existing decoded-image mode maps retained unsigned grayscale PNG16 samples from the full 0–65535 range to the nearest 8-bit value, before the shared raster is resized or explicitly oriented. Preserve the original decoder image and make crop and overview agree.
- **Alternatives:** requiring a caller-owned 8-bit copy adds accidental fidelity failure and extra file work; per-image min/max normalization changes relative meaning. A second PNG decoder or profile-management expansion would add complexity unrelated to this bug.
- **Limits:** current modules still measure an 8-bit proxy, not scientific sample values or color-managed appearance. Keyed PNG16 remains refused; RGB/alpha PNG, APNG, TIFF, explicit ICC and legacy pairwise decoding keep their prior behavior. See the frozen [benchmark](../../benchmark/gray16-samples/README.md).


## 2026-12-27: Keep HEIF primary conversion explicit

- **Problem:** third-party Pillow HEIF decoders may transform pixels and select a nonzero primary before BlindSight sees them. The old generic path described seven transformed controls as encoded-coordinate identity and omitted the selected primary for collections.
- **Decision:** refuse recognized HEIF/HEIC direct inputs at measured and encoded-pairwise boundaries; retain prior unsupported-format color queries. No filename test, mandatory decoder, container parser or new source schema. Ordinary installations already cannot open HEIF.
- **Alternative:** a supported direct HEIF view would need explicitly different primary/geometry contracts, not another EXIF rotation or calling the primary index zero. A verified caller-owned PNG proxy preserves this decoder's 8-bit pixels and makes its coordinate frame explicit.
- **Limits:** proxy conversion does not preserve HDR, profiles, original sample depth, auxiliary images or whole-container meaning. Direct callers who manually registered a decoder now get an actionable refusal. [Benchmark and recipe](../../benchmark/heif-primary/README.md).


## Opaque still grayscale TIFF16 (0.32.2)

- **Decision:** share the existing full-range grayscale sample proxy with decoder-supported single-image opaque unsigned MINISBLACK TIFF16, checking the retained unsigned mode and declared sample layout. Leave the strict selected-page adapter and TIFF color-query refusal alone.
- **Reason:** an actual NASA unsigned TIFF displacement map was described entirely white even though the decoder retained varied 16-bit data. Generic integer-to-RGB conversion clips those samples, so use the same explicit nearest-code rule as PNG16.
- **Trade-off:** a decoded RGB8 proxy, not scientific sample interpretation or color-managed appearance. Preserve the existing coordinate frame, format limits and all other sample layouts. No new decoder or dependency. [Frozen evidence](../../benchmark/gray16-tiff/README.md).


## Local original-pixel regions (0.33.0)

- **Decision:** use the existing MCP crop implementation for local Python and CLI extraction, with a normalized four-edge option. Preserve the analyzed source frame, crop rectangle, and source metadata. MCP alone resolves URLs and inline images.
- **Reason:** saving a manual crop can lose source geometry and selected-frame provenance; decoded and displayed coordinates can refer to different pixels. The original-pixel crop also helps when overview resampling loses detail.
- **Alternatives:** require a saved crop or a running MCP server. Both can work, but the saved crop alone does not carry the original evidence scope.
- **Limits:** identical crop validation and measurements, not a new detector or universal OCR improvement. No automatic crop or display fallback, no pairwise crop option, no additional dependency.


## Orientation diagnostic recovery (0.33.1)

- **Decision:** retain strict explicit display validation and identify known optional orientation metadata failures with a typed error and stable reason. For JPEG/PNG, tell the caller when a new native-pixel request may help; never substitute it.
- **Reason:** conflicting orientation metadata can make display geometry unknowable even when the decoded pixels remain usable. Returning coordinates in a different frame silently would make subsequent crops misleading.
- **Limits:** an explicit retry can still fail if the decoder cannot read the image; TIFF may already be transformed by the decoder. Other raster, profile and transparency failures retain their existing diagnostics. No partial success, repair or additional decode probe.

## Identical color-grid buckets with less local work (0.41.4)

- **Decision:** use the existing OpenCV histogram, mask and integer sample sums for each grid cell. The 8×8×8 RGB buckets, tie order and floor of the representative mean are unchanged. The bounded working raster makes histogram counts exactly representable.
- **Reason:** actual document/UI color queries spent substantial time constructing repeated integer key arrays and selected RGB copies.
- **Alternatives:** NumPy packed keys reduce some scratch use but did not improve measured end-to-end time. Changing the quantizer or representative samples would change evidence.
- **Trade-off:** native histogram/mask work uses the existing dependency. It speeds many color-heavy queries, not every photo, default OCR workload or total process memory. [Measured evidence](../../benchmark/color-grid-performance/README.md).

## Bound grayscale scratch without changing its values (0.41.5)

- **Decision:** apply the original float dot and uint8 truncation in row blocks of at most approximately 256 Ki pixels on the normal working raster. Small rasters retain the single call.
- **Reason:** the full float64 conversion of RGB working pixels dominated native peak memory on larger actual document and photo queries.
- **Alternatives:** direct per-channel float arithmetic and fixed-point integer floor changed some colors near exact integer-luma boundaries. Do not substitute those or OpenCV rounding.
- **Trade-off:** bounded scratch reduces context/selected-extraction memory; it does not reduce every default OCR peak or the pre-existing full-resolution decoder allocation. [Exhaustive and real-workflow evidence](../../benchmark/context-gray-memory/README.md).


## Several known text queries (0.42.0)

- **Decision:** add a bounded batch of 1–8 literal strings with the same single-query options and ordered result shapes. Total requested slots (query token counts × match limit) must be ≤1,024. Validate every query before source I/O. Use one existing OCR extraction and copy mutable result metadata so nested caller edits cannot cross queries.
- **Reason:** existing clients repeatedly decoded and ran OCR to check multiple labels, or requested all OCR geometry and reconstructed exact token evidence themselves. The real workflow benchmark shows the same result can be obtained from one transcript without returning unrelated text.
- **Alternatives:** a global cache would introduce lifetime and source-staleness risks; returning a full descriptor with a manual caller matcher is equally accurate and remains useful when all text is needed.
- **Trade-off:** bounded response size, no new OCR behavior or recognition accuracy gain. Tiny pages can produce a larger batch payload than one full descriptor. [Measured evidence](../../benchmark/text-query-batch/README.md).
