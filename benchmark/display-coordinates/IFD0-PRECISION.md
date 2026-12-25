# Display IFD0 precision follow-up (0.22.1)

The prior explicit display mode could mistake a decoder-discarded Orientation entry for no orientation. An actual classic little-endian TIFF with valid RGB pixels and tag 274 as SHORT/count 0 or unknown type 99/count 1 reproduced an identity report in 0.22.0. Both malformed entries must be rejected, not treated as evidence of no rotation.

Display mode now reads only classic TIFF IFD0's bounded entry table, either from the opened TIFF or the decoder-exposed embedded JPEG/PNG EXIF bytes. It checks the header, table offset and length, and exactly one SHORT/count 1 Orientation entry if present. It does not follow tag payload offsets or subsequent directories. The raw value (or verified absence) must match the decoder's report. BigTIFF, duplicate Orientation entries, out-of-bounds or unverifiable directories, and invalid/mismatched orientation fail explicitly. Pillow can fail earlier when opening corrupt files. This is not full TIFF/EXIF validation or a compressed-input resource guarantee. Default native extraction and pairwise APIs retain their prior loading behavior.

## Actual comparisons

Six malformed entry variants (zero count, unknown type, LONG, two SHORT values, duplicate equal and duplicate conflicting), two byte orders, three file containers. Eighteen valid controls cover absent, identity and rotation tags. The files carry actual pixels, not decoder mocks.

| Installed Pillow | 0.22.0 malformed accepted, full / crop | 0.22.1 malformed accepted, full / crop | Valid display descriptors unchanged, full / crop | Native descriptors unchanged, full / crop |
|---|---:|---:|---:|---:|
| 13.0.0 | 27/36 · 27/36 | 0/36 · 0/36 | 18/18 · 18/18 | 54/54 · 54/54 |
| 10.4.0 | 27/36 · 27/36 | 0/36 · 0/36 | 18/18 · 18/18 | 54/54 · 54/54 |

The prior accepted cases include discarded tags and malformed values/duplicates that the decoder tolerated. The new check refuses both kinds. The comparison uses actual Stats, Colors and EXIF module payloads, source notices and integer crop boxes. Additional regressions verify exact visual pixels for valid TIFF transforms, cropped coordinates, malformed embedded metadata, BigTIFF and out-of-bounds directories, native parity, classic LZW TIFF and installed CLI/MCP full/crop refusal.

Replay the actual old/new installed comparisons with `ifd0-parity.py` (requires test dependencies for the byte fixture helper), or inspect the [old Pillow 13](ifd0-old-13.jsonl.gz), [new Pillow 13](ifd0-new-13.jsonl.gz), [old Pillow 10](ifd0-old-10.jsonl.gz) and [new Pillow 10](ifd0-new-10.jsonl.gz) output records. The original [0.22.0 frozen display gate](README.md) was not tuned or replaced.

## Final checks

- 1,278 full regression tests passed. 720 installed focused tests passed on each Pillow 13.0.0 and 10.4.0, including actual standalone TIFF directory bounds and CLI/MCP refusal.
- All 40 original frozen sources and controls were restored with their exact manifest hashes. The final installed 0.22.1 [frozen replay](ifd0-frozen-parity.jsonl) is byte-for-byte identical to the prior 0.22.0 final replay: 35/35 full/crop visual payloads, notices and pixel hashes exact; five invalid/unsupported cases refused. No changes to the original gate or grading.
- The actual installed wheel SHA-256 (before README pin): `a5bb90ea6c780f21952889c02d2ff748e43a69910398ff0e2756bdfe0ed0bdcb`. Package retains 41 normalized paths and exact dependency/Python requirements. Changes are strict orientation handling, CLI/MCP help, API docstring and patch version plus distribution metadata.
- Run `python benchmark/display-coordinates/ifd0-verify.py` to reproduce the comparison counts from raw installed logs.
