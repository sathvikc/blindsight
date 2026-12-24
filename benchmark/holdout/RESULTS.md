# Retail decoder checks • 0.6.1

**Keep the bounded fix on the development branch.** It removed the two known wrong outputs without losing any observed correct labels. On the independent 231 cases the patch changed **zero** outputs or statuses. This meets the [precommitted gate](DECISION.md) for a targeted regression fix. There is no measured improvement on the fresh suite. It has no nonzero-leading real EAN-13 photographs, and one suspected wrong ZXing extra remains.

## Exposed diagnostics

**OpenCV abstained on one wrong label.** On `4005696301642_1.jpg`, 0.6.0 returned UPC-A `045696301642`. The candidate returns no payload and marks the linear candidate `unreadable`. This still misses the true EAN-13 `4005696301642`.

**ZXing kept the correct label and dropped one wrong extra.** On `4052700093079_3.jpg`, both runs returned `4052700093079`. Only the baseline also returned `0052742093079`. The status stayed `partial`. The separate real QR on `3260890000499_1.jpg` survived in both readers. Verifying the printed label matters even when the check digit passes.

The [prior diagnostic and image credits](../photos/README.md) cover 169 difficult photos by Open Food Facts contributors mirrored by Dynamsoft. These are development results. The first group uses exact EAN-13 value and type against inferred labels. The second uses literal filename values only. “Extra” includes all items outside a single target, even legitimate or equivalent representations. “Only” means exactly one return, matching that target.

| Group | Reader | Version | Hit | Only | Empty | Extra | p50 / p95 ms |
|---|---|---|---:|---:|---:|---:|---:|
| EAN-13 (148) | OpenCV | 0.6.0 | 52 | 52 | 94 | 2 | 212.79 / 715.35 |
| | | 0.6.1 | 52 | 52 | 95 | 1 | 236.29 / 717.07 |
| | ZXing | 0.6.0 | 91 | 89 | 57 | 2 | 78.79 / 538.96 |
| | | 0.6.1 | 91 | 90 | 57 | 1 | 70.38 / 536.53 |
| Literal (21) | OpenCV | 0.6.0 | 3 | 3 | 8 | 10 | 241.49 / 680.91 |
| | | 0.6.1 | 3 | 3 | 8 | 10 | 316.50 / 622.26 |
| | ZXing | 0.6.0 | 14 | 14 | 6 | 1 | 92.82 / 565.97 |
| | | 0.6.1 | 14 | 14 | 6 | 1 | 71.16 / 369.83 |

All other outputs and statuses matched, including all 21 ambiguous filenames. The historical [first and confirm suites](../codes/README.md) reproduced their original manifest hashes. One public codes-only call per reader, revision and fixture matched archived label multisets and statuses on all 278 + 232 cases. Separately, 2,000 UPC-A run-check calls accepted intact patterns from python-barcode 0.16.1 (1,000 bodies from Python `Random(503).randrange(10**11)` padded to 11 digits, both orientations, 1–4 pixels/module, all 120 digit-position combinations covered). This last check supplies corners and value directly, so it says nothing about end-to-end detection recall.

## Frozen confirmation

All 462 baseline/candidate comparisons (231 images × two readers) had identical returned multisets and detector statuses. All 924 recorded revision/reader/image rows were stable over three trials. No unavailable, unsupported or failed reader was observed. No exact pair, exact multiset or alias was lost. No new excess appeared.

The following counts apply to **each** revision. A pair requires exact text and symbology. Missing counts target items. Exact images require the entire expected multiset, including multiplicity. Empty counts images with no output, which is correct on the malformed-only negatives. Extra counts items outside the target multiset. Retail is the retail subset of Extra, and Alias is the subset differing only by UPC-A versus zero-prefixed EAN-13 representation. The final columns are p50 / p95 milliseconds.

### Keetly product photos

| Class | Reader | Pairs | Missing | Exact images | Empty | Extra | Retail | Alias | 0.6.0 ms | 0.6.1 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Photo UPC-A | OpenCV | 29/50 | 21 | 26/50 | 20 | 4 | 0 | 0 | 941.70 / 1273.11 | 956.76 / 1426.00 |
|  | ZXing | 0/50 | 50 | 0/50 | 2 | 55 | 49 | 48 | 846.81 / 1093.14 | 762.75 / 966.62 |
| Photo UPC-E | OpenCV | 0/1 | 1 | 0/1 | 1 | 0 | 0 | 0 | 988.67 / 988.67 | 858.41 / 858.41 |
|  | ZXing | 0/1 | 1 | 0/1 | 1 | 0 | 0 | 0 | 909.95 / 909.95 | 958.07 / 958.07 |

- OpenCV produced one QR-only miss (04) and three exact UPC-A reads with a QR. ZXing returned 48 zero-prefixed EAN-13 aliases, including all 29 OpenCV exact UPC-A hits. With the explicit EAN-13 format selection, ZXing earns **zero** strict UPC-A hits. UPC-A and zero-prefixed EAN-13 share a bit pattern. The software did not rewrite any prefix. Both readers abstained on the lone UPC-E, too small a sample for a general claim.
- Local review found QR symbols on 04, 10, 14 and 40 (both readers) and 13 and 27 (ZXing). The QR payloads were neither opened nor independently verified. On 53, both ZXing revisions returned the target alias **and a different EAN-13** with status `decoded`. One linear label is clearly visible. A closer look at the shelf did not establish a second one. We count the unmatched retail item as a suspected wrong extra and leave its payload hashed. The secondary labels lack exhaustive annotations, so these observations cannot establish a false-positive rate.

### Synthetic stress cases

| Class | Reader | Pairs | Missing | Exact images | Empty | Extra | Retail | Alias | 0.6.0 ms | 0.6.1 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Thin EAN-13 | OpenCV | 0/18 | 18 | 0/18 | 18 | 0 | 0 | 0 | 95.19 / 223.34 | 90.83 / 229.57 |
|  | ZXing | 15/18 | 3 | 15/18 | 3 | 0 | 0 | 0 | 0.83 / 1.77 | 0.76 / 1.23 |
| Single EAN-13 | OpenCV | 4/24 | 20 | 4/24 | 20 | 0 | 0 | 0 | 79.80 / 123.64 | 60.89 / 117.75 |
|  | ZXing | 23/24 | 1 | 23/24 | 1 | 0 | 0 | 0 | 1.67 / 4.90 | 1.98 / 10.49 |
| Damaged secondary EAN-13 | OpenCV | 2/20 | 18 | 2/20 | 18 | 0 | 0 | 0 | 39.99 / 87.93 | 46.26 / 75.21 |
|  | ZXing | 20/20 | 0 | 20/20 | 0 | 0 | 0 | 0 | 2.71 / 4.17 | 2.27 / 5.08 |
| Two EAN-13 | OpenCV | 1/24 | 23 | 0/12 | 11 | 0 | 0 | 0 | 65.81 / 156.69 | 53.13 / 111.92 |
|  | ZXing | 24/24 | 0 | 12/12 | 0 | 0 | 0 | 0 | 3.27 / 5.93 | 2.94 / 8.06 |
| Malformed only EAN-13 | OpenCV | — | 0 | 16/16 | 16 | 0 | 0 | 0 | 86.92 / 106.76 | 86.38 / 113.46 |
|  | ZXing | — | 0 | 16/16 | 16 | 0 | 0 | 0 | 0.75 / 2.86 | 1.77 / 3.44 |
| Thin UPC-A | OpenCV | 0/18 | 18 | 0/18 | 18 | 0 | 0 | 0 | 95.70 / 201.17 | 98.49 / 209.17 |
|  | ZXing | 0/18 | 18 | 0/18 | 3 | 15 | 15 | 15 | 0.68 / 1.82 | 0.95 / 2.15 |
| Single UPC-A | OpenCV | 5/24 | 19 | 5/24 | 19 | 0 | 0 | 0 | 65.19 / 104.87 | 69.38 / 117.99 |
|  | ZXing | 0/24 | 24 | 0/24 | 1 | 23 | 23 | 23 | 1.52 / 3.74 | 2.62 / 6.78 |
| Damaged secondary UPC-A | OpenCV | 2/20 | 18 | 2/20 | 18 | 0 | 0 | 0 | 65.24 / 80.67 | 68.06 / 95.24 |
|  | ZXing | 0/20 | 20 | 0/20 | 0 | 20 | 20 | 20 | 1.82 / 2.85 | 2.17 / 3.10 |
| Two UPC-A | OpenCV | 3/24 | 21 | 1/12 | 10 | 0 | 0 | 0 | 66.23 / 93.34 | 62.53 / 91.11 |
|  | ZXing | 0/24 | 24 | 0/12 | 0 | 24 | 24 | 24 | 2.46 / 7.52 | 2.49 / 6.47 |
| Malformed only UPC-A | OpenCV | — | 0 | 16/16 | 16 | 0 | 0 | 0 | 79.52 / 125.02 | 82.33 / 99.97 |
|  | ZXing | — | 0 | 16/16 | 16 | 0 | 0 | 0 | 0.74 / 2.64 | 0.67 / 2.31 |

- Of 86 EAN-13 targets, OpenCV matched 7 and ZXing 82, including all 7 OpenCV hits. Of 86 UPC-A targets, OpenCV matched 10 and ZXing returned 82 aliases with zero strict hits. Across both formats that is 17/172 and 82/172 strict pairs. Exact positive images were 14/148 and 70/148. Of those 148 positives, 132 and 8 respectively were empty.
- The thin group uses 4–12 pixel bars. On two-label images, ZXing kept both labels in all 12 EAN-13 cases and both aliases in all 12 UPC-A cases, including all six thin second symbols per format. OpenCV matched both targets on just one UPC-A image and neither thin second subset. Neither reader introduced any non-alias excess on the malformed-secondary images, or returned any value on the 32 negatives. ZXing marked eight negatives unreadable. An empty detector result does not certify absence.
- Any further work informed by these outcomes, especially the extra on photo 53, needs **fresh confirmation**. Obtain independently labeled real EAN-13 failures and nearby genuine symbols. Keep aliases, mixed scenes and repeated payloads visible in the score.

## How to verify

The [decision record](DECISION.md) and runtime were committed together at `da005c5e9b26ab2d7526af4d7b909488e587afba` before either reader ran on the holdout. Its parent `844e457f9d4a53430ca7b63306f12c1a936d47a3` froze the [protocol, source credits and preparation](README.md). The baseline is its specified `e67e432fd54b69eda3867bde75f59a61ff73a08b` with identical runtime to the parent. No holdout variants or retuning. Only public packages and generated symbols were used. The Keetly CC0 photographs were measured as full metadata-free RGB PNGs in encoded orientation. All selection and manifest comparisons, 231 image hashes and non-overlap checks passed. No source images are included. Unexpected payloads are hashed.

- Run `python benchmark/holdout/recount.py` to check the [stored reports](results/) without an image or decoder. It recounts strict pair multisets, checks alias digests, prints per-format and per-group metrics for each revision and flags paired losses, new excess and unstable or broken runs.
- To replicate from inputs, follow the linked preparation and measurement commands with two clean detached worktrees at those exact revisions and the candidate SHA above. The unchanged `measure.py` uses the public API selecting only `codes`, default OpenCV or explicit ZXing, one warmup then three serial calls per image. The first call supplies labels and status. Stability covers all three. Times include loading, extraction, text rendering and JSON dictionary construction. Each image contributes its median. Tables give group medians and nearest-rank p95.
- For the exposed photos, follow the [original recipe](../photos/README.md) in its own directory. Use `run.py` with its default CURRENT for baseline, then a local copy replacing only CURRENT with the frozen candidate SHA for that worktree. Compare the four CSVs in [results](results/) against the same manifest. For the older synthetic suites use the pinned [fixture generator](../codes/fixtures.py) and compare sorted type/value pairs and detector statuses with the respective CSVs.

Linux 6.18.64 x86-64, AMD EPYC 9V74, nine visible CPUs, no visible quota, CPython 3.12.16, NumPy 2.5.5, Pillow 13.0.0, opencv-python 4.14.0.94, zxing-cpp 3.2.2. OpenCV, OMP_THREAD_LIMIT and OPENBLAS_NUM_THREADS set to one. Shared host and fixed order, with other setup and test work overlapping the diagnostic phase. Do not compare JPEG and PNG times across corpora or infer speedups, production latency, downstream accuracy, token usage or cost.

### Reproducing the local commit ID

The GitHub connector created [d2b7b60](https://github.com/sathvikc/blindsight/commit/d2b7b6089e0541ef36ef3e4e021db4913671e566) with new commit metadata. Its parent and full tree match the local pre-measurement commit. The recorded reports use the original local SHA. From a clone with this history, verify that tree and recreate the original commit object for the clean-revision check without moving any ref.

```bash
git rev-parse d2b7b6089e0541ef36ef3e4e021db4913671e566^{tree}
# 9db544745f2046d6ba5aea1a4548c0550b9ddcbe
git hash-object -t commit -w benchmark/holdout/results/frozen-commit.txt
# da005c5e9b26ab2d7526af4d7b909488e587afba
```
