# One selected TIFF page

**Decision:** add explicit bounded classic TIFF main-directory selection. The existing first-page path cannot answer a question about page 151 of a scanned book. Direct Pillow and ImageMagick can already select it; this proposal gives the same observed pixels plus a consistent page identity, bounds and crop contract across Python, CLI and MCP. It is not a new TIFF decoder.

## Results

The [frozen protocol](PROTOCOL.md) precedes implementation; independently selected RGB digests are in [real-frozen.json](real-frozen.json), and literal array/geometry hashes, byte-mutated controls and writer versions are in [controls-frozen.json](controls-frozen.json). Five exact public sources are [pinned with attribution and reuse rights](sources.json). No third-party raster or OCR transcript is distributed.

- Two actual public-domain BnF facsimiles of separately authored 1888 and 1891 books (291 and 242 pages, respectively) supplied ten page queries, including the final directories at indices 290 and 241. Both use Group 4 bilevel strips; they share the same acquisition pipeline and are not independent format families.
- A separately published CC0 generated three-page RGB LZW sample supplied three more reference pages; it is not a naturally scanned document.
- Sixteen controlled independent tifffile-written pages cover both byte orders, mixed dimensions, orientations 1–8, gray/RGB/unassociated RGBA, raw and Deflate strips. Ground truth is literal NumPy array transforms, including the white alpha matte; tifffile supplies an independent raw/Deflate reader for replay.
- The actual Berlin museum TIFF with SubIFD children and a public blank Microsoft-written form with private tags are intentionally refused. The [pre-candidate clarification](PREPARATION.md) records that the form's raw directory tags are sorted despite a publisher warning. These are scope exclusions, not necessarily defective files.

| Frozen inputs | Exact selected pixels | Known crop module parity |
|---|---:|---:|
| Actual archival pages | 10/10 | 10/10 |
| Generated RGB sample pages | 3/3 | 3/3 |
| Literal mixed-format pages | 16/16 | 16/16 |

Ordinary trusted Pillow seek followed by static RGB or white-matte conversion also matched **all 29**. The independent ImageMagick selected-image command and Pillow may share libtiff for compression; this is independent interface and pixel evidence, not a demonstration of independent codecs. Colors, regions and indexed color matched the reference static image on all 29 page descriptors and the corresponding exact integer crops. Three OCR comparisons to the independently selected static image were exactly equivalent: Arène index 50 returned 78 words at 84.4% reported confidence, Chevalier index 40 returned 258 words at 83.8%, sample index 1 returned four words at 95.2%. Confidence is the existing OCR measure, not measured character accuracy. No transcript is included. These comparisons establish selected-page integration, not better OCR or decoding.

All fourteen frozen malformed/out-of-range controls and the two public unsupported source cases refused. A supplementary mutation then exposed a concrete decoder limitation: on an actual Group 4 page, changing its first strip length to one byte led the original candidate/libtiff to silently return a raster. An equivalent Deflate mutation already raised a decoder error. [TIFF 6.0 §11](https://www.itu.int/itudoc/itu-t/com16/tiff-fx/docs/tiff6.pdf) and [RFC 2306 §3.8.6](https://datatracker.ietf.org/doc/html/rfc2306#section-3.8.6) require the 24-bit T.6 EOFB marker with zero padding; the selected-strip boundary check now refuses this truncated Group 4 control. All 533 strip tails in the two actual archives contained this terminator. The full frozen pixel/results replay remained identical except timing and process RSS after the correction. [Supplementary controls](compressed-controls.json) and [reproduction](probe_compressed.py) retain source/mutation hashes and final errors. This checks a specific required boundary, not full compressed-stream validity. Only the selected compressed page is decoded; other pages are not certified.

## Cost

Existing plain Pillow seek is a simpler approach for trusted files. The bounded copy adds cost, not decoder speed. For the ten 9.09 MP real archival pages, selected context preparation (including full decode, color conversion, working resize and gray view) median 0.263 s; real selected visual-descriptor time median 0.495 s, with the OCR cases taking longer. Plain Pillow seek and static RGB conversion alone took median 0.033 s (less work). Independent ImageMagick selected-page export across the 13 public reference pages took median 0.704 s, including process startup and PNG writing.

The [separate cold-process comparison](cost.json) for the last Arène page, using the same 1600×1182 response working raster and grayscale preparation, found direct trusted seek median 0.350 s/227,532 KiB peak RSS vs bounded selection median 0.441 s/239,896 KiB (three runs per method). This is a local cost observation, not a production speed or memory guarantee. The full multi-source comparison process reached 375,196 KiB, including repeated full rasters and independent references. No token, model, decoding-quality or broad format support claims.

## Reproduce

Python 3.12, Pillow 13.0.0, OpenCV 4.14.0.94, NumPy 2.3.5, Tesseract/pytesseract, benchmark-only tifffile 2026.12.12 and ImageMagick 7.1.1.43 (Q16). Retrieve only the exact source URLs into a directory named by source ID plus `.tif`. The reference script verifies source hashes. Rebuild literal fixtures with the same writer version. The selected RGB hash, not PNG encoder metadata or elapsed time, is the independent truth.

```sh
p=benchmark/tiff-pages
python "$p/freeze_real.py" /tmp/originals /tmp/reference /tmp/real-frozen.json
python "$p/freeze_controls.py" /tmp/controls /tmp/controls-frozen.json
cmp "$p/controls-frozen.json" /tmp/controls-frozen.json
OMP_THREAD_LIMIT=1 python "$p/measure.py" /tmp/originals /tmp/reference /tmp/controls /tmp/results.json
python "$p/probe_compressed.py" /tmp/originals /tmp/controls /tmp/compressed.json
python "$p/cost.py" selected /tmp/originals/arene.tif 290
```

[Raw page measurements](results.json), [usage](../../docs/reference/tiff-pages.md). No assets are installed or exported automatically by the runtime. The optional package dependency list and defaults are unchanged. The strict scope excludes BigTIFF, pyramids, nested/unknown/private metadata, other sample layouts and unverified color or scientific axes.

## Package and checks

All 1,524 tests passed with no skips, including the 21 new focused checks on both Pillow 13 and 10.4. All 29 frozen exact pixel hashes and 18 frozen/supplementary refusals also passed on both versions. Fresh installed Python/CLI returned exact matching text/JSON for 29 selected pages and refused all 18 negative inputs. Normal and strict MCP gave 116 equivalent JSON results, 58 strict schema validations, 58 text results, four older-protocol JSON-text replies, 108 explicit negative replies across all three page tools, and an actual archival read_text page notice. Ten existing default image descriptors matched the baseline through Python/CLI/MCP; 236 historical geometry and eight descriptor results remained exact, and the previous 74 alpha archive receipt comparator passed without re-decoding. The fresh wheel adds one module, changes only the explicit selection/format/transport/guard paths plus version and package metadata; required dependencies remain identical. [Verification receipt](verification.json).

## Independent-review correction: checked-prefix byte ranges

The independent reviewer found an alias not prevented by the original per-directory guard: the second page's strip offset could point inside the first IFD table, and Pillow treated the metadata bytes as the second page's pixel samples. The follow-up [literal mutants](prefix-alias-controls.json) reproduce this behavior and ten related cases. On the previous candidate, the selected raw 4×4 page expected sixteen pixels of value 99; the mutated strip returned `[12,0,0,1,4,0,1,0,0,0,8,0,0,0,1,1]` instead. Ten of eleven alias mutations were accepted, including one that returned the previous page's value 55, despite no valid independent selected-page byte ranges.

The correction collects every checked main directory table, out-of-line tag value and strip as bounded half-open byte intervals, sorts once and rejects adjacent overlaps before passing the selected copy to Pillow. Inline values are part of their directory. Shared tags/strips are deliberately outside this first-version subset, even if a file format permits aliasing; neither actual 533-page BnF pair nor the three-page sample needed shared ranges. A selected next-directory pointer is also rejected if its two-byte count boundary overlaps a checked prior range. Later IFDs are not traversed when selecting an earlier page; a next pointer alone still does not establish validity or absence of overlap in unvisited directory contents.

All eleven supplementary alias cases now refuse through selected Python overview and crop, installed CLI and all three normal/strict MCP tools. No frozen source, label, result or timing was rewritten. [Probe script](probe_prefix_aliases.py), [correction verification](prefix-alias-verification.json). This is an unpublished 0.31.0 correction, not a general TIFF validator.
