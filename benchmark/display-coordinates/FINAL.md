# Final installed verification

The accepted evaluator was run on a candidate wheel before the final corrupt-EXIF and static-visual metadata safeguards. The final package was then independently replayed against the exact saved candidate record, not just the geometric oracle.

- Final installed 0.22.0 wheel (before README pin update): SHA-256 `a4a940f9f0be6da1128d51c4eccaf0965b9594c27c4e18c49a65e5eaa68abc5e`. 41 paths, same normalized paths and dependencies as 0.21.0, seven intended Python source files changed plus distribution metadata and RECORD.
- [Final parity log](final-parity.jsonl): all 35 valid display full and crop module payloads, source and crop notices and exact pixel hashes match the original candidate; all five invalid/unsupported controls refused. Run `final-parity.py /tmp/display-fixtures` with the installed wheel to reproduce.
- Full local regression suite: 1208 passed. Installed focused suite: 650 passed each against Pillow 13.0.0 and 10.4.0, including real subprocess CLI and MCP stdio, all eight transforms, all 278 grayscale keys, palette depths, keyed 16-bit refusal, malformed EXIF, unsupported still/animated formats, multi-page TIFF, pixel cap and raw metadata separation.
- Python 3.12, local Tesseract, OpenCV and ZXing. No dependency or default pixel contract changes. No new packages, models, cloud calls or published release.

The README pin commit only changes documentation and packaged README metadata; no runtime bytes are altered.
