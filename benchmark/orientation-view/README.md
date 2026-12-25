# EXIF orientation: label the raster actually measured

A descriptor's coordinates must refer to the same raster as its crop tool. BlindSight 0.19.2 measured the stored JPEG/PNG and the decoder-oriented TIFF correctly, but sometimes described them incorrectly. 0.20.0 retains measured pixels and adds the explicit source orientation/coordinate frame.

| Frozen input group | Cases | Old wrong display aspect / missing orientation | New wrong |
|---|---:|---:|---:|
| Published EXIF orientation photos (two correlated photo families) | 16 | 8 | 0 |
| Independent camera/phone sample files (four source families) | 5 | 0 | 0 |
| Controlled JPEG/PNG/TIFF (all eight codes) | 24 | 7 | 0 |
| Absent/invalid orientation controls | 3 | 1 invalid tag falsely labeled portrait | 0 |

**48/48** full decoded pixel hashes and actual crop modules equal independent reference pixels; all original visual module hashes (OCR, codes, and all optional geometry on the frozen subset) match 0.19.2. The fix is metadata/coordinate accuracy, not improved OCR or different photos. Original GPS-presence/date/device results are unchanged; no additional location details are emitted. No-tag output was byte-exact.

The eight mislabels came from four variants of each published landscape and portrait photo. The five native sample files had correct aspect labels, but the old output omitted exact code and display versus measured frame. The two Nokia samples share a source family; one genuinely recorded tag 6. Other orientation values are deterministic variants, not claims about natural camera frequency.

## Actual coordinate discrepancy

The encoded 640×400 TIFF control with tag 6 already decoded to 400×640. Old crop results gave the right numeric box in that display frame but called it encoded and set `exif_applied: false`; the tag vanished from the EXIF module. New source orientation reports the encoded 640×400, tag 6, the 400×640 display and decoded dimensions, and the decoder-applied flag. The crop's box is still exactly [40,128,240,512], now correctly labeled display-relative. JPEG/PNG remain in their encoded orientation; no implicit rotation was added.

Separate, file-backed oriented-TIFF controls previously gave a mapped locator, compared image, exact local occurrence [66,55,186,145], and aligned vertical overlap of 140 px while claiming no orientation was applied. The explicit pairwise operations now reject nonidentity oriented TIFF before claiming encoded geometry. Give those operations an explicitly oriented raster instead. Ordinary TIFF remains accepted, subject to each operation's normal matching rules.

## Sources and evidence

The real-photo fixtures are from [recurser/exif-orientation-examples](https://github.com/recurser/exif-orientation-examples/tree/219294e144531b0c01247913cb58b6f5531b5081) (Pierre Bouillot and John Salvino; MIT) and [ianare/exif-samples](https://github.com/ianare/exif-samples/tree/5332a9cf0220e9c6c93f88a187daa90808051e10) (credits and licenses per input in `manifest.json`). Camera frog and bus are reduced public Wikimedia examples; the three mobile samples use the repository's CC BY-SA 4.0 contribution license. Original photo bytes are not redistributed; no exact GPS values were retained in benchmark results. The unavailable feather/portrait source-license pages were excluded before freeze.

Acquire the two repositories at the exact revisions above into a directory as `recurser/` and `ianare/`, then run `prepare.py /path/to/fixtures` with the pinned dependencies (DejaVuSans font for the document control). Compare generated manifest hashes. Run `measure.py /path/to/fixtures baseline.jsonl` with 0.19.2 and the same with `candidate.jsonl` using 0.20.0. Run `verify.py benchmark/orientation-view` to replay the archived compressed receipt checks. `pairwise-check.py` reproduces the separate targeted pairwise controls. No claims of perfect EXIF parsing, semantic vision, recognition accuracy or a security guarantee.
