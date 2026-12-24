# Retail-code representation, not product verification

**Keep 0.7.4 unchanged.** The same numeric data can appear in different
EAN/UPC representations; the decoder's recorded type and value are still
important evidence. Do not relabel, repair or merge the raw output.

## What a comparison can establish

- [GS1 General Specifications 26.0, p.327](https://ref.gs1.org/standards/genspecs/#page=327)
  allows a UPC-A reader to return thirteen digits with a leading zero.
  UPC-E carries a full twelve-digit number in a compressed representation;
  its prefix and check digit are implied by parity.
- [GS1 EDI formatting](https://support.gs1.org/support/solutions/articles/43000734355-what-is-the-required-format-of-gtin-in-gs1-edi-standards-)
  and [GS1 retail POS guide](https://ref.gs1.org/guidelines/2d-in-retail/1.1.0/)
  specify zero padding shorter GTINs to 14 digits for fixed-width fields.
  This does **not** mean an EAN/UPC symbol encoded a GTIN-14.
- EAN/UPC also carries [Restricted Circulation Numbers](https://ref.gs1.org/standards/genspecs/?azure-portal=true#page=113).
  Equal comparison strings across databases do not establish global identity;
  a valid check digit is merely a structural check.
  [Verified by GS1](https://support.gs1.org/support/solutions/articles/43000734070/)
  is a separate assignment lookup, not performed here.
- [ZXing-C++ v3.2.2 source](https://github.com/zxing-cpp/zxing-cpp/blob/v3.2.2/core/src/oned/ODMultiUPCEANReader.cpp)
  deliberately converts UPC-E to expanded 13-digit text, and can return
  13-digit text typed UPC-A when EAN-13 is excluded. The current Blindsight
  ZXing selection is QR/EAN-13/Code 128, not every available reader.
  [OpenCV's documentation](https://docs.opencv.org/4.12.0/d6/d25/tutorial_barcode_detect_and_decode.html)
  lists EAN-8/EAN-13/UPC-A/UPC-E; actual detection still depends on the image.

For comparison within a consumer's known identifier context, a *separate*
14-character zero-padded comparison string can be useful for complete,
checksum-valid ASCII digits with exact declared lengths (EAN-8 = 8,
UPC-A = 12, EAN-13 = 13). The small illustrative `key()` in `probe.py`
implements this conservative rule. It rejects unknown type, QR, Code 128,
wrong length, non-ASCII digits, binary payloads, and bad checksums. It
intentionally abstains from UPC-E and unusual type/length combinations.
A consumer must handle those using its specific reader's documented contract.
No missing characters are supplied or repaired; keep strings, not integers.
The rule does not assert assignment, correctness, identity, or that two
physical labels are the same object. Do not deduplicate raw labels by key.

It is not a good default JSON field called `gtin`: restricted/local codes and
unknown assignments make that name overstate what the image proves. The already
published [0.6.1 holdout](../holdout/RESULTS.md) separates 48/50 real UPC-A
representation aliases from zero strict ZXing matches. The remaining
suspected extra on photo 53 has a different value, not merely the same
value prefixed with zero. Neither padding nor checksum verifies that extra.
It is not used for tuning or reclassified in this report. No new distinct
licensed EAN-13 photographs were established in this probe; the previous
real results remain *exposed* evidence.

## Frozen generated cases, actual public entry point

The [protocol](PROTOCOL.md), generator and [manifest](manifest.json) plus
[20 comparison cases](comparison.json) were frozen before reading either
backend. 33 synthetic images include independent direct module encoding
(EAN-8, UPC-A, EAN-13 and UPC-E) using the
[GS1 module and parity definitions](https://ref.gs1.org/standards/genspecs/gscn/2016/GSCN_16-155_Align_HumanReadableInterpretation.pdf#page=10).
The numbers are synthetic strings, not assigned GTIN claims. QR and Code 128
controls use the ZXing writer, so success reading its own symbols is not
independent recognition evidence. No photos or embedded binaries are committed.
Images have no HRI digits; declared typed truth is encoding intent rather than
a physical ability to distinguish UPC-A from leading-zero EAN-13.
Fresh payloads derive from a separate deterministic seed; repeated-label
case intentionally has two copies.

The [actual 66 public extraction rows](results.json) retain raw values,
multiplicity, status, strict match/extra and separate comparison counts.
All four serial calls per case and backend gave identical codes payloads
(including status). One prime, then three timed serial calls; shared host,
OpenCV one thread, OMP and OpenBLAS limited to one. Python 3.12.16,
NumPy 2.3.5, Pillow 13.0.0, OpenCV 4.14.0.94, ZXing-C++ 3.2.2.
Times include decode and public JSON conversion; shared-host variability
and optional decoder differences prohibit broad performance claims.

| Fixture group | Cases / targets | OpenCV strict / comparison | ZXing strict / comparison |
|---|---:|---:|---:|
| UPC-A | 5 / 5 | 0 / 0 | 0 / 5 |
| EAN-13, nonzero-leading | 5 / 5 | 1 / 1 | 5 / 5 |
| EAN-13, zero-leading | 5 / 5 | 0 / 1 | 5 / 5 |
| EAN-8 | 5 / 5 | 0 / 0 | 0 / 0 |
| UPC-E | 4 / 4 | 0 / not scored | 0 / not scored |
| Mixed and repeated labels | 3 / 6 | 0 / 0 | 2 / 4 |
| Numeric QR / Code 128 | 2 / 2 | 1 / not scored | 2 / not scored |
| Wrong-checksum retail / blank | 4 / 0 | no returns | no returns |

A comparison hit is a successful representation match **on the same raw
outputs**, not newly recovered evidence. The five ZXing UPC-A single-label
cases have five strict extras, all aliases; the zero-leading EAN-13 OpenCV
case has one strict extra, alias. In the mixed cases ZXing returns two UPC-A
aliases and two exact EAN-13 values, but misses one EAN-8 and one of two
physically identical UPC-A copies. No comparison extras were observed.
The two numeric nonretail controls are correctly excluded by the comparison
rule. It passed all 20 frozen direct examples, including local/restricted
prefixes as comparison strings only. Zero returns on malformed/blank
controls do not establish general false-positive performance.

## Why not enable every format?

As an explicitly separate, post-probe experiment
([direct results](direct-results.json)), ZXing-C++ with a dedicated
format filter decoded 5/5 EAN-8 and 4/4 UPC-E images. All four UPC-E values
were already expanded into 13-digit text. With UPC-A-only filter it decoded
5/5, but **all five were typed UPC-A with 13-digit text**. Under the actual
Blindsight EAN-13 filter those same UPC-A patterns are EAN-13 text. This
diagnostic demonstrates a capability of the underlying library, not a
Blindsight accuracy improvement or a safe replacement of defaults. The
comparison rule abstains on such unexpected type/length, rather than
silently guessing. A future explicit wider reader selection could help,
but requires a new independently labeled mixed-format and background
negative holdout, with real EAN-8/UPC-E/UPC-A if licensed, and source-version
specific typed output contracts. Do not broaden default detection from this
small synthetic set or add automatic fallback.

## Reproduce

From checkout of the benchmark, use the previously described versions
and local-only optional ZXing package, no model downloads. Generate into
an empty temporary path first; compare exact frozen manifests. Do not
overwrite recorded results when measuring.

```sh
work="$(mktemp -d)"
python benchmark/retail_keys/probe.py prepare "$work/images"
cmp "$work/images/manifest.json" benchmark/retail_keys/manifest.json
cmp "$work/images/comparison.json" benchmark/retail_keys/comparison.json
OMP_THREAD_LIMIT=1 OPENBLAS_NUM_THREADS=1 python benchmark/retail_keys/probe.py measure "$work/images" "$work/results.json"
python benchmark/retail_keys/direct_formats.py "$work/images" "$work/direct.json"
cmp "$work/direct.json" benchmark/retail_keys/direct-results.json
```

Compare the main results excluding shared-host `median_ms` if reproducing.
The freeze order is documented in Git tree history, not independently
timestamped. This report adds no runtime, dependency, public schema, default,
or version change.
