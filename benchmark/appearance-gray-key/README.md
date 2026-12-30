# Low-bit grayscale opacity audit (validation draft)

Exact promoted 0.48.0 ef46364d could treat a valid PNG transparency key as
opaque in appearance occurrence or viewport overlap. Independent bit-packed
raw grayscale fixtures establish the actual transparent sample count.
Both installed dependency stacks reproduced the wrong results:
2/4-bit used key1 (including high unused bits) had 20,000 transparent
pixels and returned a perfect apparent match and identical_raster;
a single transparent pixel outside a unique reference patch was missed.
Pillow 10.4 also missed the 1-bit key1, whereas Pillow 13 refused it.
The exact native occurrence and exact pixel comparison paths already
refused the corresponding nonopaque sources.

The proposed correction is deliberately restricted to native 1/2/4-bit
grayscale PNG, including no upfront key so the validated path refuses
late tRNS. Other modes keep their existing conversion. A low-bit source
may decode earlier during the admitted opacity check; no header gate
was moved or widened. No new decoder or parsing path is added.

[Fixture freeze](fixture-freeze.json), exact source raw [current
stack](p2-current-base.json.gz) and [legacy stack](p2-legacy-base.json.gz)
before results: 104 API plans each, 60 selected plans per stack across
Python, CLI, modern/strict/legacy MCP; all five transport results matched
within each stack. Four one-bit legacy wrong states and ordinary tiny
correlation numerical differences account for seven cross-stack API
differences. No candidate full tests, package checks or peer GO claimed
yet; this commit is a draft checkpoint.
