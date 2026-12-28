# Select a TIFF page

A multi-page TIFF may contain a whole scanned book. By default Blindsight keeps the existing first-image behavior. To inspect a particular directory, select its zero-based index:

```sh
blindsight book.tif --page-index 150 -m ocr,regions
```

For example, on the [public BnF scan of La Chèvre d'or](https://commons.wikimedia.org/wiki/File:Ar%C3%A8ne_-_La_Ch%C3%A8vre_d%E2%80%99or.tif), index 150 measures one 2592×3508 page. The descriptor includes:

```text
source page: TIFF main-directory index 150 (zero-based); only this page analyzed; total page count not measured
```

The index is the position in the main TIFF directory chain. It is not a printed page number, PDF page label, animation frame, scientific channel or Z slice.

Python:

```python
from blindsight import extract

d = extract("book.tif", page_index=150, modules=["ocr", "regions"])
print(d.to_text())
```

MCP `describe_image`, `read_text` and `inspect_region` accept the same `page_index`. To inspect a smaller area of that page, call `inspect_region` with:

```json
{"source":"book.tif","page_index":150,"x0":0.2,"y0":0.2,"x1":0.8,"y1":0.8,"modules":["ocr"]}
```

## What the answer means

`source_page.ifd_index` identifies the directory you selected. Its coordinates
refer to that decoded page, after any orientation adjustment Pillow applied.
Crops identify the same page in `region.page_index` and use crop-local
coordinates. Use the same index for follow-up questions. The pairwise mapper
does not accept page-local crops.

`next_ifd_present: true` means a pointer follows this directory. It does **not**
mean Blindsight counted the remaining pages or can read the next one.

## Can I select this page?

| Page in a classic TIFF | Explicit page selection |
| --- | --- |
| 1-bit monochrome, 8-bit gray or RGB, or 8-bit RGB with unassociated alpha | Supported with the strip layouts below. Partially transparent RGB is measured on white. |
| A normal document page using the TIFF page flag | Supported; the flag does not change its pixels. |
| Group 3 fax, gray + alpha, floating-point samples, or a reduced-resolution image flagged as such | Not supported, even if your image viewer opens it. |

Blindsight checks directory headers from the first page through the one you
request. Only the requested page is decoded. For example, you can select a
supported first page followed by a Group 3 fax. Reverse the order and
selecting the second page fails: the first directory is outside the supported
subset. Blindsight never silently gives you a different page. If you need an
unsupported page, export it explicitly with a trusted TIFF reader first;
measurements then describe the exported file.

## Format and size limits

- Classic little- or big-endian TIFF with strips, most-significant-bit-first
  fill order, and orientations 1–8. Supported compression: none, Group 4 fax
  with the required EOFB strip terminator, LZW, Deflate and PackBits.
- Index 0–511; file up to 32 MiB; up to 16 million pixels in each visited
  directory. Limits on the visited prefix: 512 entries per directory, 32,768
  entries total, 8 MiB of tag values, 4 KiB per ASCII field, 4,096 strips per
  directory and 65,536 strips total.
- Directory tables, external tag values and strips in that prefix must not
  overlap. Unvisited directories are not validated. BigTIFF, SubIFD pyramids,
  tiles, planar samples, nested metadata and nonstandard/private tags are not
  supported.
- Keep `coordinate_frame="native"` and `color_mode="decoded"`. Animation
  frame selection and pairwise operations are separate.

Blindsight redirects directory pointers in an in-memory copy; it does not
modify your file. Budget for that copy as well as image decoding. These checks
are not a full TIFF validator, a safety guarantee for compressed inputs, or
proof of OCR accuracy or original physical colors.

[Pixel checks and performance on published scans](../../benchmark/tiff-pages/README.md).
