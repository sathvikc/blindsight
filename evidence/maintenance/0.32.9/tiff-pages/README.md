# When a viewer opens a TIFF but page selection refuses it

A viewer can show the second page of all six scans below. The narrower question
for Blindsight is whether it can verify that page's layout and coordinates.
Each scan starts with the same 11 × 9 RGB page; the second is 18 × 13.

| Second page | Installed CLI and MCP |
| --- | --- |
| RGB with alpha 128 | Accepted. Source (100, 50, 40) on white measured (177, 152, 147). |
| Document page, gray value 120 | Accepted; measured (120, 120, 120). |
| Group 3 fax | Refused: unsupported compression. |
| Gray with alpha | Refused: unsupported samples per pixel. |
| Floating-point gray, value 0.25 | Refused: unsupported sample layout. |
| Page flagged as a reduced-resolution image | Refused: unsupported page layout. |

Pillow read a known source pixel on every second page. ImageMagick selected
each second page at its expected size. These readers are independent interfaces,
not necessarily independent TIFF codecs. On the four refusals, the CLI returned
status 1 and no output payload; MCP returned a tool error, not measurements
from the first page. Selecting the first page still worked. A seventh case in
the test suite reversed the order: an unsupported Group 3 first page prevented
verified selection of an otherwise ordinary RGB second page.

## Reproduce

From the repo root, install the test dependencies. For the second command,
also install ImageMagick and pass the CLI and MCP commands from a separate
0.32.9 wheel install.

```sh
python -m pytest -q tests/test_tiff_mixed_page_contract.py
python evidence/maintenance/0.32.9/tiff-pages/replay.py \
  /path/to/wheel-env/bin/blindsight /path/to/wheel-env/bin/blindsight-mcp
```

[Six file-by-file results](results.json) · [Page selection guide](../../../../docs/reference/tiff-pages.md).
Measured with Python 3.12.16, Pillow 13.0.0 and ImageMagick 7.1.1-43 Q16.
The full suite passed 1,801 tests with no skips. Uncovered statements and
branch exits in the TIFF page module fell from 20/19 to 17/16. Package totals:
5,312/5,742 statements, 2,077/2,420 branch exits, zero excluded lines.
No benchmark timing, new format support, runtime change or version bump.
