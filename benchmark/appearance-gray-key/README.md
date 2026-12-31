# Low-bit grayscale opacity audit

**Fixed:** appearance occurrence and viewport overlap now use the
existing validated low-bit grayscale PNG key path. No new detector,
format support, alignment method, or change to exact occurrence.

In promoted 0.48.0, Pillow expands the grayscale samples but its generic
RGBA conversion can compare the expanded pixel to the raw transparency
key. A valid 2-bit sample 1 expands to 85; 4-bit sample 1 expands to 17.
Both current and legacy generic conversions treated these pixels as
opaque. Pillow 10.4 also missed a 1-bit sample 1 key. A matching
decoded RGB value is not evidence the source was opaque.

## Actual before and after

Two actual tiny synthetic files with the same stored gray samples:
[2-bit keyed PNG](d2-used.png) and [opaque PNG](d2-opaque.png). The raw
oracle counts 20,000 fully transparent pixels in the keyed 200×200
source. The old installed appearance call returned one perfect match;
viewport returned identical_raster. The new calls refuse both as
nonopaque_image. Identical raster never establishes actual zero scroll.

| Input condition | Old appearance / viewport | New |
|---|---|---|
| 2-/4-bit valid used key1, both orders | match / identical_raster | nonopaque_image |
| 1-bit used key1 on Pillow 10.4 | match / identical_raster | nonopaque_image |
| Valid low-depth key with nonzero unused high bits | match / identical_raster | nonopaque_image |
| One transparent pixel outside unique reference patch | match / identical_raster | nonopaque_image |
| Malformed late tRNS after image data | match / identical_raster | ValueError / CLI/MCP error |
| No key, unused key, ordinary 8-bit controls | original measured/refused behavior | unchanged |
| Exact native occurrence / exact pixel comparison | already validate opacity | unchanged |

The earlier exact native path already refused valid keyed nonopaque
sources, including the outside-ROI pixel. It still does. For malformed
low-depth key files the existing load_visual_source exception path is
used, not a fabricated measured absence. This is not a complete PNG
validator, and other formats, 8-bit/16-bit and general pairwise
appearance conversion are unchanged.

## Exact evidence

- [Fixture freeze](fixture-freeze.json), SHA256
  b8f4e7b59ee0a702ef3472aba4f91594605b0104cbd544bc219bec31ec08f07a.
  Independent raw packed scanline generation; no downloaded images.
- Initial promotion-baseline receipts [current](p2-current-base.json.gz)
  and [legacy](p2-legacy-base.json.gz): 104 API plans and 60 selected
  plans each × five public interface modes. Both stacks reproduce the
  failures. Expanded replay on installed source candidate covers 84
  selected plans per package/stack × Python, CLI, MCP modern structured,
  strict JSON-only and legacy. [Old current](p2-current-old-expanded.json.gz),
  [new current](p2-current-new-expanded.json.gz),
  [old legacy](p2-legacy-old-expanded.json.gz),
  [new legacy](p2-legacy-new-expanded.json.gz). Within every stack and
  package, all five transports agree. All 104 API outcomes are retained.
- 28 intended API output differences in current stack, 32 in legacy.
  All other old/new outputs exact to their own prior stack, including
  ordinary opaque/unused/8-bit and exact-mode controls. Old vs old
  cross-stack 97/104 exact: four legacy 1-bit false measurements and
  three ordinary correlation-number differences. No cross-platform
  float identity claim.
- Eight malformed late-key cases per stack through CLI and each of
  three MCP protocols: [current](late-current-errors.json.gz) and
  [legacy](late-legacy-errors.json.gz). Every error has no structured
  measurement and subsequent ping works.
- Fully decoded low-bit no-key inputs may decode earlier once admitted.
  At the 7,999,488-pixel native reference and 2M-pixel viewport caps,
  both source versions start each raster core decode once, with no
  duplicate core decode. See [matched resource evidence](../../evidence/maintenance/0.48.1/README.md)
  for exact measured memory and mixed timings.
- Source candidate b8fc86463a83180508747148a9ec7e641aed3e31, current full
  2,588 tests passed, legacy 2,568 plus 20 decoder-capability skips;
  coverage regression gates passed with zero exclusions. Final package
  proof in [maintenance record](../../evidence/maintenance/0.48.1/README.md).

Reproduce: run make_png.py into a dedicated fixture directory with a
fixtures/ subdirectory; verify fixture-freeze.json. Use the installed
local package wheel in a clean environment, then run repro-expanded.py
with fixture-root and output path. late_errors.py takes fixtures
directory and output path. Exact dependency versions are in the
receipts. All fixture PNGs used for recorded results are synthetic and
known 8-bit decoded or 1/2/4-bit encoded gray; no semantic claim.
