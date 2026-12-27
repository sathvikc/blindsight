# Internal evidence: read_text transparency notice

The text-only MCP `read_text` tool uses the same white transparency composite as the descriptor. In 0.32.4 it omitted this scope notice for ordinary native nonopaque stills, while selected page/frame, display and ICC views already reported it. Version 0.32.5 adds the existing notice once whenever it was missing. The measured text, coordinates, tables, confidence, modules, JSON, schemas and ordinary opaque results do not change.

<img src="read-text-before-after.png" width="720" alt="Actual MCP read_text header before and after the correction: the same image size and OCR confidence are returned, but the white transparency compositing assumption and pixel counts are now explicit.">

This screenshot is an actual terminal header excerpt, not a simulated result. OCR confidence is an engine heuristic; the change is not a recognition-accuracy improvement. This folder is removable evidence only and is not linked or embedded in public docs or the package.

## Frozen evidence

[Protocol](PROTOCOL.md), [input and installed baseline/candidate harness](exercise.py), [exact comparer](compare.py), [compact verification receipt](verification.json). The two source files match the original hashes in the prior [alpha study](../alpha-view/README.md):

- [GNOME Text Editor official published app screenshot](https://apps.gnome.org/TextEditor/), [PNG](https://static.gnome.org/catalog/app-screenshot/org.gnome.TextEditor/image-1_orig.png), GPL project screenshot, not a private document. Hash `77c4bbf8c4f7fa36198d833c2a318cc9c4626fbf19cf1d49a68b0a27c3af5801`. Actual 132 OCR words; 81,108 zero-alpha and 135,716 partial-alpha pixels.
- [Mars transparent edit](https://commons.wikimedia.org/wiki/File:Mars_transparent.png), [PNG](https://upload.wikimedia.org/wikipedia/commons/2/27/Mars_transparent.png), NASA/Hubble public-domain image, transparent edit by PlanetUser. Hash `a346d20a525216e1b9cb846497a9fe06631e3977bd72cabddd4acdbe709ff95d`. Zero OCR words; 90,375 zero-alpha and 2,632 partial-alpha pixels.

No third-party raster or full OCR text is redistributed. The complete raw reply hashes are preserved and the script reproduces the raw baseline/candidate data in caller-owned output files.

On both real and authored inputs, all 18 describe_image replies are exactly unchanged (including errors). Eight ordinary native read_text replies add only the single notice; ten selected/opaque/refusal replies are exactly unchanged. The latter include display, ICC, selected TIFF page, selected WebP and APNG frames, default GIF, opaque alpha/RGB, and invalid page/frame requests. Eight additional real-source read_text calls across 2024-11-05, 2025-03-26, 2025-06-18 normal and 2025-06-18 strict all add the notice, retaining text-only responses. An actual subprocess without Tesseract also adds only the notice beside its unchanged OCR unavailable result. Independent decoded alpha counts verify native still controls.

The six new failing baseline regression cases pass after the correction; all twelve new tests pass. The 65-test focused MCP run passed. The full suite passed 1,679 tests (13 warnings, 219 seconds). [Installed parity receipt](installed.json): eight default CLI JSON/text results, 32 selected MCP replies including invalid/duplicate/unknown modules, four strict schema-valid responses, five exact budget CLI/MCP boundaries each, four Python module-request checks, 236 historical geometry and eight archived descriptor replies unchanged.

## Reproduce

Build baseline 0.32.4 at `c314ad53191073367451a39edf0a4761fd0665f5` and the candidate 0.32.5 in separate Python environments with Pillow 13.0.0, NumPy 2.5.5, OpenCV 4.14.0.94 and pytesseract 0.3.13/Tesseract 5.5.0; jsonschema is only a verification dependency. Download the two exact inputs locally; the script verifies their hashes and never downloads anything. The authored controls use DejaVu Sans and a deterministic generated ICC profile. Run outside the source checkout:

```sh
p=/path/to/checkout/benchmark/read-text-alpha-notice
OMP_THREAD_LIMIT=1 /base/bin/python "$p/exercise.py" /tmp/source-images >/tmp/base.json
OMP_THREAD_LIMIT=1 /candidate/bin/python "$p/exercise.py" /tmp/source-images >/tmp/candidate.json
python "$p/compare.py" /tmp/base.json /tmp/candidate.json /tmp/verification.json
OMP_THREAD_LIMIT=1 /candidate/bin/python "$p/verify_installed.py" /base /candidate /tmp/installed.json
```

[Actual terminal command](read_demo.py), [capture](demo-capture.json), [rendering script](render_demo.py). To replay the terminal image with both isolated installs and Linux DejaVu fonts:

```sh
/candidate/bin/python "$p/render_demo.py" \
  --base /base/bin/python --candidate /candidate/bin/python \
  --source /tmp/source-images/texteditor0.png --out /tmp/notice-demo
```

The PNG and terminal transcript replayed byte-for-byte. For this screenshot the notice adds 151 UTF-8 bytes to the existing read_text body, not an extra decode or OCR pass. No model token count, speed or privacy guarantee is asserted. Both wheels have 49 members, 45 byte-identical; only the MCP server, version module, METADATA and RECORD change. Compressed package size 159,715 → 159,803 bytes.
