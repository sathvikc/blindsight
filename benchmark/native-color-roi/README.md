# Exact native color in a selected region

**Research decision:** keep the runtime unchanged while evaluating a direct region option. The existing full-image query is sufficient when complete components are wholly inside/outside the rectangle, or when a crossing component is provably a solid rectangle. It is not sufficient for arbitrary clipped components or a withheld component list. An explicit safe manual crop is the strong baseline and already provides the exact answer; the remaining potential benefit is a convenient direct request with original-frame bounds, not improved measurement.

## Actual public-source cases

Eleven fixed rectangles across six published chart/map/photo/form/UI sources (four existing color-query sources and two previously examined blank form/browser figures). These are correlated cases, not eleven independent sources. The plot, year range, west-map region, panel patch, colored header and marks group were selected from the visible figures before running the ROI queries. Photo tolerance 0 was first checked as the default; the two tolerance-8 tests then use the exact historical frozen photo benchmark tolerance, not a tuned new one.

| Case | Full matching pixels | ROI matching pixels | Can derive exact count from full result? |
| --- | ---: | ---: | --- |
| CDC navy bars, exclude legend | 37,620 | 37,332 | Yes, three whole components |
| CDC navy bars, horizontal stripe | 37,620 | 15,500 | Yes, crossing boxes are provably solid |
| CDC green line, 2014–2019 portion | 4,245 | 2,101 | No, one irregular component crosses |
| CDC dark navy west-map rectangle | 71,547 | 40,870 | No, two listed irregular components cross |
| NASA panel patch, exact color | 77 | 0 | Yes, no crossing/retained match |
| NASA exact color, min 32 | 77 | 0 | No, small components are omitted from the list |
| FDA cyan form-header segment | 67,291 | 15,421 | No, an irregular component crosses |
| NIST blue UI marks group | 716 | 716 | Yes, complete matching components |
| Absent pink in chart | 0 | 0 | Yes |
| NASA panel patch, tolerance 8 / min 1 | 47,378 | 333 | No, full list withheld (17,662 components); ROI itself has 248 |
| NASA panel patch, tolerance 8 / min 32 | 47,378 | 333 | No, full list omits smaller components; ROI has zero eligible boxes |

All eleven actual installed 0.33.1 manual-exported crop queries agree with an independent RGB channel-mask and SciPy eight-neighbor labeling oracle: exact pixel count, fraction, raw and eligible component counts, complete sorted half-open boxes/pixel counts when available, and full-list cap when necessary. No claim about object counts, physical dust coverage, geographic area or recognition accuracy.

## Scope controls

Thirteen controlled outcomes also reproduced exactly. RGBA white matte (12/42 white, 24/42 blue-matte), indexed transparency (12/42 white), opaque PNG16 nearest-code grayscale (6/30 #808080), decoded ICC-tagged patch (900/900 red and zero display green), and native unrotated JPEG (38,122/55,100 matching pixels) all agree with independent input-pixel oracles. A connected U shape has one component and 64 matching pixels in the full source; its crop has two components and 32 pixels. ROI labels are therefore the components **inside** the ROI, not necessarily a subset of global components.

Existing full-source area/side/byte limits remain essential. A compressed 2,001×2,000 image and a 4,097-pixel-long image both return `input_cap`, while a separately exported 4×4 PNG may be measured normally (16 red pixels). A direct ROI option must retain the original input caps, not silently bypass them via a small region. The >32 MiB source returns `source_bytes_cap`; TIFF remains unsupported and an animated GIF abstains. No display transform, ICC application, new decoder, resampling, or source-size expansion is justified.

## Reproduce

The baseline is installed 0.33.1 from [1a99eab9](https://github.com/sathvikc/blindsight/tree/1a99eab9fa0f602f9065de03b2c3f2c690b846a8). Use Python 3.12.16, Pillow 13.0.0, NumPy 2.5.5, OpenCV 4.14.0.94; SciPy 1.17.0 and PyMuPDF 1.26.6 are **evaluation only**. [Study script](study.py) lists exact upstream files, URLs and SHA-256 digests. Download them under the specified names into the local work directory; it verifies the hashes, renders only the designated blank FDA page and extracts the original NIST figure from page 126. Original public-source images are not redistributed.

```sh
python benchmark/native-color-roi/study.py /tmp/color-roi /path/to/blindsight
```

[Real query receipt](real.json), [control receipt](controls.json). A second installed replay reproduced all 11 public-source and 13 controlled receipts field-for-field, with repository fixture paths normalized. These are measurement results, not a speed benchmark. No runtime, package metadata, version or dependency changed.

If a direct option is justified after review, keep it native decoded coordinates, reuse the existing normalized crop-edge and source-size rules, retain crop-local boxes plus original source dimensions/actual bounds, and define the fraction denominator as the measured ROI. No new detector is needed, and the safe manual export remains valid.


## Direct crop, 0.34.0

The reviewed implementation adds an optional native crop, not a detector. Its results on all 19 measurable cases match the existing manual crop and independent masks **exactly**, and all five abstention controls are unchanged. Default whole-image outputs remain equal. No source caps were widened.

After preparing the frozen sources using the baseline study, install the 0.33.1 and 0.34.0 wheels in separate target directories with the pinned dependencies available to the interpreter. Run:

```sh
python benchmark/native-color-roi/verify_direct.py /tmp/color-roi /path/to/blindsight /tmp/before /tmp/after /tmp/direct.json
```

The script compares actual installed Python, CLI, legacy MCP and both structured MCP modes (including JSON-only schema validation). It checks the old and new whole-image results and the new cropped result against the frozen manual-crop receipts, including exact boxes and denominator. [Complete direct query receipt](direct.json). [Version evidence](../../evidence/releases/0.34.0.md).
