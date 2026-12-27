# Internal evidence: preserve OCR line coordinates for crop handoff

The MCP text-only `read_text(include_positions=true)` response previously rounded the existing three-decimal JSON `line_boxes` to two decimals. In 0.32.7 it prints those same measured coordinates at their original three-decimal precision. This does not change OCR, line geometry, JSON, default text, crop rounding or minimum size.

<img src="line-crop-before-after.png" width="720" alt="Actual read_text and inspect_region commands: a CDC line had equal rounded vertical edges and the crop refused in 0.32.6; 0.32.7 preserves its three-decimal edges and returns pixel box 201,1558,532,1573.">

This is an actual terminal excerpt, not a mock. It is removable internal evidence, not linked in public documentation.

## Actual public inputs, frozen before the candidate

See [source URLs, rights and SHA-256](sources.json): CDC Data Brief 570 rendered page 2 (public government data), NIST SP800-61r3 rendered page 11 (NIST's US copyright statement), GNOME System Monitor's published GPL-2.0 screenshot. These exact sources were not used in earlier studies. Local Poppler 25.03.0 renders both PDFs at 200 dpi (1700×2200); the GNOME screenshot is 968×682. No third-party raster or full OCR text is redistributed. The existing repository UI and authored native/display/engine order/selected-page/selected-frame/blank controls are correlated control requests, not additional independent public sources.

The oracle is the pre-existing JSON line rectangle, converted to the same nearest integer source pixel edges used by inspect_region. Its intrinsic three-decimal coordinates are already approximate. A line's exact raw word extents, glyph containment, unseen text and OCR accuracy are not established by the oracle.

| Public input | Returned/eligible lines | Old exact crops | Old refused | Old accepted crops clipping JSON rectangle | Corrected exact crops |
| --- | ---: | ---: | ---: | ---: | ---: |
| CDC | 22 | 0 | 2 | 18 | 22 |
| NIST | 37 | 0 | 0 | 37 | 37 |
| GNOME | 167 | 0 | 0 | 129 | 167 |
| Total | 226 | 0 | 2 | 184 | 226 |

The other 40 accepted old real boxes were enlarged without clipping the oracle (not exact either). Maximum per-edge differences on accepted real crops were 11 pixels (CDC/NIST) and 5 (GNOME). All 20 control line positions now equal their original JSON values; the blank returned none. All ten descriptor, no-position read_text and non-position body hashes are unchanged. Unavailable OCR and text-only semantics across four older/modern normal/strict modes remain unchanged.

[Actual crop receipts](collapsed.json): both previously collapsed CDC lines now produce exact JSON-oracle pixel boxes. Line 15 (zero-based), old `[0.12,0.71,0.31,0.71]` → `[0.118,0.708,0.313,0.715]` → `[201,1558,532,1573]`. Line 16, old `[0.12,0.72,0.68,0.72]` → `[0.118,0.719,0.684,0.725]` → `[201,1582,1163,1595]`. Both old MCP requests actually refused as empty. The accepted source rectangles contain respectively 962 and 2,807 grayscale pixels below 128; these are only dark-pixel witnesses in the measured rectangles, not verified glyph pixels.

The frozen runner makes actual follow-up Stats-only requests for ten selected sources/lines; supplementary replay covers both collapsed lines (one repeated), eleven distinct follow-up cases in total. All corrected crop metadata, including native/display/page/frame context, matches the existing source rectangle contract. No fake padding or clamping: an intrinsically too-small or out-of-image JSON box may still refuse.

## Cost and verification

Precisely four UTF-8 bytes per reported line are added. Actual complete read_text response-body sizes: CDC 3,210→3,298, NIST 6,608→6,756, GNOME 7,079→7,747 bytes. Total real increase 904 bytes; no new OCR call or token-count claim. Both wheel manifests have 49 members, 45 byte-identical (server, version, METADATA and RECORD change). Before guide-pin refresh, wheel 159,941→159,997 bytes. No added dependency.

Five focused new tests and full suite **1,736 passed** (13 warnings), including a rounded-number control, intrinsically out-of-image coordinate preservation and actual crop round trip. [Installed verification](installed.json) confirms Python/CLI/MCP defaults, 32 selected/invalid MCP replies, four strict schema validations, five CLI and five MCP budget boundaries, eight ordinary CLI results, four Python module selections, 236 historical geometry and eight archived descriptors exact.

## Reproduce

[Frozen protocol](PROTOCOL.md), [sources](sources.json), [actual installed runner](exercise.py), [comparison](compare.py), [verification](verification.json), [baseline](base.json.gz) and [candidate](candidate.json.gz) (lossless compressed receipts; contain only geometry and text/output hashes). Base 0.32.6 exact commit `54493cc9704a0aaacd5034ba06cf40e99f0bd479`, candidate 0.32.7, Python 3.12.16, Pillow 13.0, NumPy 2.5.5, OpenCV 4.14.0.94, pytesseract 0.3.13 and Tesseract 5.5.0; DejaVu font for local authored controls. Verify the published PDF/image hashes, render exact pages at 200 dpi as listed, then run from outside the checkout:

```sh
p=/path/to/blindsight/benchmark/read-text-line-coords
OMP_THREAD_LIMIT=1 /base/bin/python "$p/exercise.py" /tmp/source-images >/tmp/base.json
OMP_THREAD_LIMIT=1 /candidate/bin/python "$p/exercise.py" /tmp/source-images >/tmp/candidate.json
python "$p/compare.py" /tmp/base.json /tmp/candidate.json /tmp/verification.json
/candidate/bin/python "$p/collapsed.py" --base /base/bin/python --candidate /candidate/bin/python --base-json /tmp/base.json --candidate-json /tmp/candidate.json --source /tmp/source-images/cdc570.png --out /tmp/collapsed.json
OMP_THREAD_LIMIT=1 /candidate/bin/python "$p/verify_installed.py" /base /candidate /tmp/installed.json
```

[Demo command](line_demo.py), [real captured stdout](demo-capture.json), [render script](render_demo.py). The screenshot and transcript reproduce byte-for-byte with the two installed wheels and Linux DejaVu fonts. No source network calls by the runner and no model downloads.
