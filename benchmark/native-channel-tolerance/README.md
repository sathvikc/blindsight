# Ignore small decoded RGB8 changes only when the caller chooses

![Actual Water.css screenshot and measured masks](proof.png)

A developer comparing the same known viewport can be swamped by codec changes. This is a different question from finding semantic defects, aligning unknown pictures, or comparing exact samples. The proposed optional setting counts a pixel only when the maximum absolute red, green or blue code difference is **greater than** a caller-selected integer (0–254). No default threshold.

## Frozen comparison

[Source and capture freeze](freeze.json) SHA-256 `562eef730820ab2987f9ae7d452d056e73f43ab2d9f6ae27a5f20fedfac79b27`; [60 encoded rasters](encoded-freeze.json) SHA-256 `ec9e4616b7bff60ad4483f17136e43e283fc6ae7fe8cfe7b975fd78ac565acdd`. Three public MIT CSS test sites: [Simple.css](https://github.com/kevquirk/simple.css/tree/3f33398dda1e724ec7a8edd2cb529c01a544e94c), [Water.css](https://github.com/kognise/water.css/tree/d950cbc9f8607521587fae1aa523f85e25f8396f) with the pinned 2.1.1 light distribution CSS, and [Sakura](https://github.com/oxalorg/sakura/tree/1eab9fd871abc74ec74d1a6f18ee56148f5a4b8f). Simple and Sakura have a shared HTML5 test-page lineage, but distinct CSS; this is not three wholly independent application authorship families. MIT notices included for the illustrative derived crop. No full third-party source screenshot, HTML or CSS is redistributed.

All external resources blocked. Native 1000×800 Chrome for Testing 156.0.8078.4 at device scale 1, fresh browser per capture, fixed light scheme and hidden caret. Actual repeat and LCD-disabled variation controls plus locally changed one character, one-pixel strong accent, one-pixel subtle accent and strong fill. The initial capture recorded Water.css computed styles before transitions settled; [initial manifest](capture-freeze-initial.json) retained, recaptured with transitions disabled consistently before the final freeze, no scores measured before final freeze. No live-site change or population accuracy claim.

Each base and edited view exported into JPEG95 4:4:4, JPEG80 4:2:0, WebP90 and WebP70. Compare PNG base to lossy base (no authored edit), PNG base to lossy edited, same codec base to edited, and clean controls. The clean uncompressed difference is the pixel oracle, not a semantic or authored glyph truth. Some incidental render differences lie outside the target box; the supplemental exact crop isolates the declared DOM box. Thresholds 0,1,2,4,8,16,32,64 were frozen before any measurement, not selected as universal recommendations.

## Actual results

126 pairs, 1,008 threshold/geometry comparisons. The existing native exact operation matches threshold zero in every pair. NumPy signed absolute channel-delta maxima match independent ImageMagick max-channel magnitude pixel-for-pixel on the same decoded RGB8 bytes (lossless proxies isolate arithmetic from decoder differences). SciPy independently verifies eight-connected count, all boxes and areas; the existing native component helper matches. [Complete raw receipts and split manifest](results-index.json) retain every mask hash, all component geometry digests, complete returned boxes and exact existing results. [Known target-box alternative](roi-results.json.gz) includes 108 actual exact crops and all thresholds.

### A useful case, not a general noise filter

| Three actual one-character edits | Clean changed pixels captured | Other pixels counted |
| --- | ---: | ---: |
| PNG → JPEG95 edited, exact | 348/349 | 141,008 |
| Same pair, tolerance 8 | 324/349 | 544 |
| Same pair, tolerance 16 | 311/349 | 6 |
| JPEG95 → JPEG95 edited, exact | 346/349 | 345 |
| Same pair, tolerance 8 | 321/349 | 0 |
| PNG → JPEG95, exact known input crop | 344/345 | 5,359 |
| Same crop, tolerance 8 | 324/345 | 12 |

Exact full-view comparisons hit the 128-component cap for all three mixed JPEG95 text edits. Tolerance 16 returns complete bounded boxes on all three; the exact target crop is still noisy. A caller who needs those measured counts and boxes can avoid writing separate local image scripts or manually filtering a full raster via Python, CLI or MCP. Direct NumPy/OpenCV/ImageMagick recipes implement the same math, not an inferior recognition method. No claim of better algorithmic accuracy than direct measurement.

### Real misses and worse cases

The clean one-character edit counts 117/99/133 pixels, including a few incidental differences outside the DOM crop. At tolerance 8 only 326/349 remain, even without compression. The three clean subtle accent lines have 795 changed pixels total: tolerance 1 retains 740, tolerance 2 retains **4**, tolerance 8 retains **zero**. At WebP70 some actual small edits already disappear in the codec; no threshold can recover lost samples. The no-authored-edit Sakura repeat differs in four pixels by one code and Water LCD-disabled differs in 12 pixels by one code; tolerance 1 removes both, while hiding 55 real subtle-line pixels. These are measured raster changes, not verified perceptual judgements.

JPEG80 mixed no-edit sources still contain 9,664–11,870 pixels above 8, and WebP70 mixed 6,848–8,825; no universal noise threshold. Across all126 plans, component caps occur 42 at zero, 41 at8 and30 at16. A threshold can also fragment one component into many; some previously complete results hit the cap. The existing salient comparator answers a different aligned, local-appearance question: 30 representative calls, ten abstain, eighteen compare with no regions, two with regions. No implication that it is inaccurate for its own contract.

## Bounded scratch feasibility

Direct OpenCV unsigned `absdiff`, inclusive `inRange(0..t)`, then invert its mask implements strict `> t`. Scratch checked every threshold 0–255 against all 65,536 unsigned code pairs and 128 tiny, odd and noncontiguous cases; 384 comparisons exact. Runtime intentionally admits only0–254, because255 cannot count any RGB8 pixel. The 0 branch retains existing exact algorithm.

[60 balanced fresh-process mask-only visits](mask-timing-results.json.gz), five per case/method. Same result digest for direct NumPy, Pillow ImageChops/channel maximum and OpenCV. All arrays loaded before timing. Linux Python3.12.16, NumPy2.5.5, OpenCV4.14.0.94, Pillow13.0.0, SciPy1.18.1; OpenCV threads1. Median milliseconds:

| Case | OpenCV | NumPy | Pillow |
| --- | ---: | ---: | ---: |
| Real Water screenshot 1000×800 | 1.16 | 30.81 | 6.17 |
| Actual known input crop | 0.21 | 0.53 | 0.25 |
| 3,998,000 random pixels | 8.40 | 123.51 | 54.63 |
| 4,000,000 mostly equal pixels | 15.14 | 120.72 | 90.38 |

Near-cap matched pre-call VmHWM ~77.4 MiB; post-call 93.84/123.56/123.07 MiB. Solid cap pre ~74.49, post90.93/120.66/120.28 MiB. Tiny crop post66.07/65.14/64.89 MiB (OpenCV higher). These are particular process high-water marks, not incremental allocation, total memory guarantees, or end-to-end speed comparisons. Source decode, component labelling, payload, transport and caller tasks are excluded. A direct OpenCV caller can use the exact same primitive.

## Reproduce

Use the exact current baseline 0.43.0 at [da8ef440](https://github.com/sathvikc/blindsight/tree/da8ef4401fecf97ad5dda24c89e9091817b21e39), the stated local libraries, ImageMagick 7.1.1-43 Q16, Playwright and the stated headless Chrome. Copy the scripts to a scratch `tolerance-study` beside a `literal-text-study/chrome-headless-shell-linux64/chrome-headless-shell` with that exact Chrome. Clone the three pinned sources under `inputs/simple`, `inputs/water`, `inputs/sakura`; fetch the pinned Water CSS from the frozen URL as `inputs/water-light.min.css`. Every source and capture hash is checked or recorded. Use a replay freeze with the same software and font files; changed render hashes mean a new cohort, not an exact historical reproduction.

```sh
python tolerance-study/capture.py
python tolerance-study/encode.py
# Run with 0.43.0 from the exact checkout or an installed wheel and matching evaluation dependencies.
python tolerance-study/measure.py
python tolerance-study/roi.py
python tolerance-study/mask-stress.py
python tolerance-study/mask-timing.py
python tolerance-study/make-proof.py
```

The split full-result files concatenate in manifest order to reconstruct the original JSON array. The feature adds no alignment, decoder formats, alpha fallback, dependencies or default threshold.

## Actual installed 0.44.0

Fresh local wheel, Python3.12.16, NumPy2.6.0, Pillow13.0.0 and OpenCV4.14.0.94. All126 frozen full plans match the older default and every frozen threshold's precise count, fraction, cap and complete box list. Ten calls per plan: omitted, explicit0, seven positive frozen thresholds and extra254. All108 known ROI plans repeat the old exact result and eight threshold counts/provenance. In addition, independent SciPy reconstruction matches full returned payload hashes for every extra254 case and all864 ROI threshold cases (990 extra geometry checks). No old default output changes.

Sixteen actual five-transport plans: eleven from the source study (including exact, explicit0, threshold1/2/8/16/254 and crop), plus five authored cap, alpha, dimension, high-depth refusal and unchanged exact gray16 controls. Python, CLI, modern MCP, strict modern MCP and legacy MCP agree. The other17 MCP tool definitions are identical; only compare_pixel_changes gains the optional argument/property, new method and conditional schema. Malformed options and unrelated usage return errors before opening the missing path, followed by successful ping on all three MCP protocol modes.

[Exact release checks and evidence hashes](release-checks.json) · [actual five-transport receipts](installed-transport-results.json.gz) · [full results Simple](installed-results-simple.json.gz), [Water](installed-results-water.json.gz), [Sakura](installed-results-sakura.json.gz) · [ROI results Simple](installed-crop-results-simple.json.gz), [Water](installed-crop-results-water.json.gz), [Sakura](installed-crop-results-sakura.json.gz) · independent full254+ROI complete geometry digest receipts by the same three source families (see release-checks filenames).

To replay with the exact old and new wheel environments, reconstruct the frozen `results.json` by concatenating the arrays in results-index order and decompress `roi-results.json.gz` into scratch. Verify actual source/codec raster hashes. Then run:

```sh
/path/to/0440/bin/python -I tolerance-study/installed.py /path/to/0430/bin/python
# Independent SciPy evaluation environment (not package dependency):
python tolerance-study/check-installed-geometry.py
```

These receipts prove this discrete sample-count contract on fixed inputs, not a general visual similarity score, automatic threshold selection, or stronger recognition.
