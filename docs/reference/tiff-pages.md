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

The JSON result has a `source_page` object containing the format, `ifd_index`, whether a next-directory pointer is present, and `coordinate_frame: "page-local-decoder-normalized"`. A nonzero next pointer is not proof another page can be decoded. Crop edges and fractions refer to the selected decoded page, including any orientation that Pillow applies; orientation and the selected page dimensions are reported as usual. Crops also carry `region.page_index` and `coordinate_frame: "crop-local-tiff-page"`. Do not pass those crops to the pairwise mapper. Use the same index for every question about that page.

## Supported subset

- Classic little- or big-endian, strip-based TIFF main directories; 1-bit monochrome or 8-bit gray/RGB/unassociated RGBA. Tested uncompressed, Group 4 fax with the required EOFB strip terminator, LZW, Deflate and PackBits. Only most-significant-bit-first FillOrder is supported. Native decoder orientation 1–8; nonopaque pixels use the normal white matte.
- Explicit index 0–511, at most 32 MiB source bytes, 16 million pixels per visited directory, 512 entries per directory, 32,768 aggregate entries, 8 MiB aggregate tag payload sizes (4 KiB per ASCII field), up to 4,096 strips per directory and 65,536 in the prefix. Only the requested page is decoded. Earlier main-directory headers are inspected for bounded selection; later directories are not followed. All checked directory tables, out-of-line tag payloads and strip byte ranges must be mutually disjoint, including between pages. Shared/aliased ranges are unsupported even if a decoder permits them. The next pointer is checked only against the visited ranges; it does not validate the next directory.
- Unsupported or out-of-range input fails instead of falling back to another page. BigTIFF, SubIFD pyramids, tiled and planar data, nonstandard/private tags, nested metadata, other sample types or compression, scientific axes, independent display/ICC options and later animation frames are out of scope. `coordinate_frame="native"` and `color_mode="decoded"` are required. `frame_index` remains the animation option. Defaults and pairwise operations are unchanged.
- This is a bounded format adapter, not a TIFF validator or a guarantee that an untrusted compressed stream is safe or that unselected pages are valid. It does not certify OCR accuracy or original physical colors. A private in-memory copy redirects only directory pointers for Pillow, so the original file and pixel bytes are not changed. Source-copy memory overhead is additional to image decoding.

[Measured pixel parity, failure cases and performance](../../benchmark/tiff-pages/README.md).
