# Measured region composition

An existing location transform can map a caller-selected rectangle without another image decode or feature fit. This evaluation checks the utility's geometry and integration, not a new detector. See the [frozen acceptance](PROTOCOL.md), [source/transform manifest](manifest.json), [installed results](verification.json) and [frozen measured outputs](frozen-results.json.gz).

## Real source controls

Four public originals were selected before implementing the utility, disjoint from the previous MCP transport study's four source files. The NPS photos, NASA scientific visualization and CDC PHIL virtual-campus image come from the earlier [licensed input manifest](../exact-placement-ambiguity/manifest.json), with source credits and URLs preserved in this study's manifest. All four downloaded bytes matched the earlier frozen SHA-256. Two previous size fields described normalized evaluation rasters; the actual hash-identical decoded sizes (1423×1012 NPS bear and 1024×1024 NASA chart) were recorded separately and retained at native resolution. No external image is redistributed.

The query rasters are controlled derivatives sampled from the decoded originals with literal pixel-center affine parameters, not independently captured alternate views. There was no fit or threshold adjustment. The baseline 0.25.0 and candidate 0.26.0 both returned exactly the same actual location JSON for all ten positive and negative cases.

| Original and controlled transform | Location outcome | Max fitted corner error against literal geometry (native reference px) |
|---|---|---:|
| NPS bear, unit scale and translated crop | Mapped | 0.097 |
| NPS Chasm Lake, 8° rotation and 1.15× scale | Mapped | 0.088 |
| NASA temperature graphic, −5° and 0.8× | Mapped | 0.106 |
| CDC virtual campus, 6° rotation | Mapped | 0.063 |

These are **existing fitted transforms**. The errors are the observed four supplied-region corner differences from literal controlled placement, not error bounds, a population statistic, or a mapping improvement over correct manual arithmetic. The fitted normalized transform was independently replayed with 50-digit decimal arithmetic and OpenCV transform/inversion. Forward output agreed within 1.11×10⁻¹⁶ normalized units on the six supported samples (four original transforms, a tagged JPEG and an alpha derivative); all tested forward/inverse outputs passed the 10⁻⁸ tolerance. An exact rational oracle confirmed outward integer enclosure of the represented output corners.

The unrelated, blank and duplicate controls retained their location abstentions. An actual mapped GIF carried a decoder frame scope and was refused by the mapper. The tagged JPEG mapped in encoded coordinates; an actual display-coordinate crop was rejected. A transparent derivative retained raw alignment coordinates and an actual crop explicitly reported zero-alpha samples on the white-composited view. The map of one measured comparison region agreed with its independently emitted reference quadrilateral. No extrapolated or clipped crop was returned. For each of six supported location samples, actual `inspect_region` returned exactly the proposed native pixel box; a native query-crop-local rectangle also composed to the same result as its full-source equivalent. Reverse interior rectangles succeeded and reverse exterior controls abstained.

## Installed parity and cost

Actual installed baseline/candidate wheels, Python API, CLI entry points and MCP stdio were used outside the source checkout. Eight [previously frozen 0.25.0 fixtures](prior-replay.json) also reproduced exact archived decoded JSON (receipt, QR, diagram, animation, oriented and crop-display images, viewport positive and identity); seven had exact installed Python/CLI/MCP equivalents, with the region crop being MCP-only. The 35 composed cases (including abstentions, crop-local and reverse geometry) matched installed Python/CLI/MCP exactly. The official MCP Python SDK 1.29.0 validated all 35 output-schema calls, plus a malformed tool error without structured evidence. The final complete suite passed 1,388 tests (33 new mapping tests), no skips or failures. The independent compact-text smoke returned the exact same 618-byte text body from all three negotiated revisions and the CLI; strict JSON-only mode rejected explicit text. Old tool discovery definitions were unchanged apart from adding the new tool. Seventy old reply pairs (ten requests in seven text/JSON and protocol-mode combinations) were identical, after replacing only the expected server version in the capabilities text. The two older protocols carry the same JSON text, and modern structured content decodes to that exact object.

| 35 mapping replies (JSON-RPC frame bytes including newline) | Total | Largest |
|---|---:|---:|
| Each legacy negotiated revision | 30,808 | 1,367 |
| Modern native JSON or modern strict JSON-only | 50,647 | 2,281 |

The pure in-process mapper took 21.64 µs median per call versus 2.44 µs for the correct manual forward corner multiplication and float bounding-box arithmetic (seven batches of 3,000 repetitions). It adds roughly 19 µs for fixed-shape validation, frame/dimension checks, exact outward rounding and a ready-to-use result. The manual baseline does not do those checks or allocate the evidence object. The mapper avoids a second image decode or feature fit; it is **not** a claim of faster extraction or better geometric estimation. Default text remains compact and does not acquire a full duplicate native object. No new runtime dependency, inference, source access or image detector is added.

The advantage is a single operation with explicit frame/edge/error semantics, rather than ad hoc arithmetic that may invert the wrong transform, confuse crop-local with source coordinates, drop rotated corners or round inward. The enclosing crop may include outside-polygon pixels and does not bound alignment uncertainty. The caller must still use the same measured raster.

## Reproduce

Python 3.12, Pillow 13.0.0, NumPy 2.3.5, OpenCV headless 4.14.0.94, Tesseract 5.5.0 and pytesseract 0.3.13. JSON Schema and MCP SDK are test/client dependencies only. The runner fixes Tesseract's OpenMP limit to one for parity; it does not change runtime defaults. Retrieve the four source files from the manifest as `wildlife-bear.jpg`, `chasm-lake.jpg`, `record-temperature.jpg` and `virtual-campus.jpg`. The runner refuses hash mismatches and does not download them. Install the 0.25.0 baseline and 0.26.0 candidate wheels separately; for the candidate use a `pip --target` directory with generated console scripts and set `PYTHONPATH` to it.

```sh
PYTHONPATH=/path/to/candidate python /checkout/benchmark/region-composition/verify.py \
  --assets /path/to/inputs --baseline-bin /path/to/baseline/bin \
  --candidate-bin /path/to/candidate/bin --candidate-target /path/to/candidate \
  --out /path/to/report
```

Use the same environments and `replay_prior.py` to compare checked-in prior fixture JSON without new external images:

```sh
PYTHONPATH=/path/to/candidate python /checkout/benchmark/region-composition/replay_prior.py \
  --baseline-bin /path/to/baseline/bin --candidate-bin /path/to/candidate/bin \
  --candidate-target /path/to/candidate --out /path/to/prior-replay.json
```

The scripts use existing real-source and historical fixture data; their archived summaries are not general image-accuracy or resource-bound guarantees.


## Native orientation and package-pin correction

An independent review identified that a full native crop descriptor could carry contradictory source orientation dimensions or display-only application fields while retaining its encoded coordinate flag. The mapper now checks actual source dimensions and coherent native tag metadata whenever that optional orientation object exists. Bare native region metadata and untagged native descriptors still work; native EXIF tags are not applied. The [correction replay](verify_orientation_fix.py) compared the exact reviewed 0.26.0 wheel at 02bf7f961ff11242de034c7ec1834d4109463787 against the corrected wheel on the actual tagged NPS public-photo crop. All five review mutations incorrectly mapped before correction; all 15 supplied contradictions or incomplete/malformed variants refused in installed Python, CLI, the three negotiated MCP revisions (including modern strict mode), and the official strict SDK. The native tagged and bare-region valid controls returned identical mapping results, the untagged native control mapped, and the actual display crop refused. [Recorded results](orientation-correction.json). The corrected full suite passed 1,399 tests, including 11 additional orientation tests. A fresh full 35-case installed replay was exactly equal to the archived case JSON, with the same derived hashes, old tool parity and wire-byte counts. The previous eight prior fixture and compact-text replay report also matched exactly. The packaged README's pinned repository links are resolved by [check_readme_pins.py](check_readme_pins.py) against the built wheel METADATA as well as the source README. No detector, measurement, output schema or published version changes.
