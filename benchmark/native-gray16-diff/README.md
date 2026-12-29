# Exact gray16 comparison on real displacement maps

The same-coordinate RGB8 comparison in 0.36.0 refuses all PNG16 inputs. That remains the default. The explicit `gray16` mode instead compares the retained unsigned samples of two opaque grayscale PNG16 rasters without reducing either file.

Real graphics assets often include displacement maps. A visually unchanged 8-bit export can lose the low-order codes that a downstream height or material pipeline uses. This is not an estimate of physical height or image quality. ImageMagick Q16 and OpenCV unchanged-depth decoding already support exact pixel arithmetic; the value here is returning the bounded count, positions, and crop provenance directly in the same Python, CLI and MCP contract, not a novel comparison algorithm or superiority claim. [ImageMagick AE metric](https://imagemagick.org/compare/), [OpenCV depth flags](https://docs.opencv.org/4.5.5/d8/d6a/group__imgcodecs__flags.html).

![Actual example of unchanged 8-bit preview and exact change mask](proof.png)

## Frozen comparison

Four previously unseen 1K CC0 Poly Haven assets were fetched, using their API-provided file URL and MD5. The two opaque grayscale maps are positives; the two gray-alpha maps are deliberate unsupported negatives, not omitted cases. The [manifest](sources.json) pins original bytes by SHA-256. No source originals are redistributed. The proof is a labelled crop from the CC0 source, not a generated image.

An independent oracle reads the original and each written raster as big-endian 16-bit values with ImageMagick Q16, checks these against OpenCV unchanged-depth arrays, and uses SciPy eight-neighbor masks and half-open component boxes. Three deterministic derivatives of each real opaque source were defined before the implementation: a lossless rewrite, an 8-bit nearest-code roundtrip saved in PNG16, and a one-code 16×16 local edit that preserves every 8-bit proxy value. Full and 16×16 crop comparisons were measured. The edits are controlled transformations, not historical revisions from Poly Haven.

| Published source | Lossless rewrite changes | 8-bit roundtrip changes | Local one-code edit |
| --- | ---: | ---: | ---: |
| [Wood Floor](https://polyhaven.com/a/wood_floor) | 0 | 1,044,527 | 256 |
| [Wood Floor Worn](https://polyhaven.com/a/wood_floor_worn) | 0 | 1,044,454 | 256 |

Both original rasters contain 1,048,576 pixels. The local edit gives one component, exact box [30,20,46,36] at full resolution, and [0,0,16,16] in the crop. The 8-bit proxy reports identical decoded pixels for that edit. The quantization result is an example of actual sample loss, not a claim that the result looks worse.

0.36.0 abstains on all 12 positive requests. The candidate returns 12/12 exact counts and components/boxes; both gray-alpha negatives continue to abstain. The default RGB8 path is unchanged. See [baseline](base.json) and [candidate](candidate.json).

## Replay

Use Python with NumPy, OpenCV, Pillow, SciPy and the tested ImageMagick Q16 command. Source and candidate must use separate installed wheels or source checkouts:

```sh
python benchmark/native-gray16-diff/acquire.py /tmp/gray16
/base/bin/python benchmark/native-gray16-diff/measure.py /tmp/gray16 base
/candidate/bin/python benchmark/native-gray16-diff/measure.py /tmp/gray16 candidate
python benchmark/native-gray16-diff/proof.py /tmp/gray16 /tmp/proof.png
```

Source images are CC0. The raw test files remain outside the repository and package. No color management, physical units, inferred alignment or TIFF support. PNG16 alpha, tRNS, different depth or dimensions, animation and malformed decoder inputs remain unsupported or error; no silent fallback. Independent review found corrupt containers accepted by the first prototype. Strict validation now checks all bounded chunk CRCs and structure, complete zlib stream, exact scanlines and legal filter codes, including Adam7. Unknown ancillary chunks with valid CRCs are allowed, but their semantic content is not certified. [Installed corrupt-file proof](malformed.json).

The [installed verification script](verify_installed.py) takes the generated raster directory and two absolute or working-directory-relative virtual-environment Python paths (0.36.0, 0.37.0), and requires jsonschema in the driver environment. Its [receipt](installed.json) verifies all 14 cases through installed Python, CLI and MCP structured/strict/legacy responses and 14 unchanged default responses.

The [timing driver](cost.py) compares the initial permissive source checkpoint and the final strict source using the same Python/dependencies, separate fresh processes and the same first CC0 source plus a bounded 4M tiled derivative. Supply the generated raster directory and two source checkout paths. [Raw measurements](cost.json); the validity checks have real cost and no speedup claim.
