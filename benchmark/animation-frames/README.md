# Measure one animation frame

BlindSight 0.20.0 silently measured decoder frame zero. 0.21.0 identifies the analyzed frame and permits explicit bounded later-frame selection for GIF and WebP. APNG later frames are refused; its default/fallback image is still measured and identified.

| Frozen evaluation | Cases | Exact independent white pixels |
|---|---:|---:|
| All default frames (published, controlled and still) | 22 | 22 |
| Always-frame-zero baseline vs later references | 33 | 2 |
| Explicit GIF/WebP later-frame selection | 33 | 33 |

All 55 candidate cases have exact independent white RGB hashes, selected visual modules and actual crop modules. All selected delay/loop fields agree with the benchmark's independent raw-container parser. Default visual data and availability are unchanged; 21/22 complete module envelopes are byte-exact. In the remaining GIF (orbit), both versions' OCR is unavailable with identical empty data and error type. The error note includes a random Tesseract temporary filename, so its raw hash differs; repeated masked diagnostic receipts establish the same result rather than hiding a recognition error.

The first-frame baseline happens to match two repeated/static later rasters; 31 of 33 selected later rasters are genuinely different. No claim of motion recognition, full timeline extraction or OCR accuracy. Actual GIF/WebP frame2 of the frozen document animation contains `FRAME-ONLY-2468`: both code backends return zero on frame0 and the exact payload on frame2. This predeclared witness is a separate supplemental case, not included in the 55-frame sampling matrix. [Run the example](../../examples/animation-frames/README.md).

## Why APNG later frames are unsupported

A published APNG fixture's index2 differed between Pillow and FFmpeg (2.85% of pixels, max channel error176). A valid independently encoded partial-alpha OVER control at the overlap pixel gives Pillow RGBA (127,128,0,128), FFmpeg (84,170,0,192); source-over math rounds to (85,170,0,192). That alpha error changes visible pixels. We don't guess which frame is correct or advertise later APNG decoding. `apng-limit.py` and its receipt reproduce this negative finding. APNG fallback/poster at decoder index zero is labeled as a fallback, not an animation frame.

## Scope and reproducibility

The input families include public authored GIFs (ball, orbit, loading UI, walk cycle), two APNGs (ball and icon), and an authored WebP sample, plus one published fixture animation repeated across GIF/PNG/WebP (correlated). Controlled source images and exact author/license/URL/hash receipts are listed in `manifest.json`. All tested frames were inspected for non-sensitive content. No third-party animation binaries are redistributed. The generated document control is available in examples.

The [frozen protocol](PROTOCOL.md) predates implementation. FFmpeg independently decoded GIF/APNG frames; ImageMagick coalesced WebP (both WebP frontends share libwebp, so exact known lossless authored controls independently confirm the pixels). Raw metadata was parsed separately as GIF GCE/Netscape, APNG fcTL/acTL, or WebP ANMF/ANIM; delay is decoder-reported timing, not actual playback. GIF total count is unknown by design; no full-frame enumeration. Later-index cap31, cumulative canvas32M pixels and source16MiB limit; default GIF header probe capped4MiB.

Retrieve public source files with `acquire.py /path/to/fixtures` (checks hashes), regenerate controls/references using `prepare.py /path/to/fixtures`; compare the frozen manifest. `measure.py` runs actual old/new extraction and crop receipts. Run `verify.py benchmark/animation-frames` to compare the compressed installed receipts; supplemental diagnostic/QR checks and APNG disagreement are archived separately. The package does not depend on FFmpeg or ImageMagick; they were independent benchmark references only.
