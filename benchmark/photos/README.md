# Product barcode photos · 2026-12-24

This follow-up to the [synthetic barcode evaluation](../codes/README.md) tests actual photographs, not generated graphics. No runtime change or version bump was made in this benchmark. No hosted inference, image upload or image redistribution was used.

## Source and labels

- [Dynamsoft's existing dataset at the pinned revision](https://github.com/Dynamsoft/datasets-from-dynamsoft/tree/20116d3295d4f8a13b50c5271222a8c24c718d41/zxing-zbar/existing_dataset). Its [README](https://github.com/Dynamsoft/datasets-from-dynamsoft/blob/20116d3295d4f8a13b50c5271222a8c24c718d41/README.md) attributes 170 photos to Open Food Facts and describes the filename as the barcode content. The project links to [Open Food Facts' original labeling discussion](https://github.com/openfoodfacts/openfoodfacts-ai/issues/15), which specifically sought difficult photos; it is not an ordinary random sample of retail scans.
- Credit: Open Food Facts contributors, through Dynamsoft's curated dataset. Open Food Facts' [product-image license guidance](https://openfoodfacts.github.io/documentation/docs/Product-Opener/api/tutorials/license-be-on-the-legal-side/) identifies CC BY-SA for the photos, with separate rights possible in printed package artwork. Dynamsoft's [repository license](https://github.com/Dynamsoft/datasets-from-dynamsoft/blob/20116d3295d4f8a13b50c5271222a8c24c718d41/LICENSE) grants CC BY 4.0 only to material it is authorized to license and expressly preserves third-party terms. We do not relicense source photos, include copies, or assume Dynamsoft can change the original terms. Individual photographer names are not supplied in the mirrored filenames. Only source product-code identifiers, byte hashes and measurements are recorded here.
- We inspected contact sheets of all 170 product-package photos before measuring. One visibly contains two labeled bottles (`4250665325581_3.jpg`); excluded before reading. The original labels are not exhaustive: later full-size review revealed an additional QR next to the expected barcode on `3260890000499_1.jpg`, and another package in the background of `0011210009585_1.jpg`. We retain the original frozen denominator instead of removing such cases after reading.
- [Frozen manifest](manifest.csv), SHA-256 `7a412acc45b8e5a1cd3848d85d5773de534c7abe53eaef46b0138525f3cf6528` (LF after normalizing only line endings for Git; original frozen CRLF SHA-256 `0a2068a3a7e3c5924dec51850f6ab24aac92b87f0ef9a37c60d7b21eef685922`): 170 distinct JPEG byte hashes, 149 distinct filename payloads; 169 evaluated photos. The **primary** denominator is 148 photos/130 distinct values with valid, non-zero-leading 13-digit labels (EAN-13 inferred from digits and checksum, not independently annotated). The **value-only** denominator is 21 photos with shorter or leading-zero labels. No automatic padding/canonicalization and no assigned symbology in this second group. The 21 excluded from the primary score are still reported.
- An eight-photo spot check selected positions 0, 23, 47, 71, 95, 119, 143 and 167 in sorted filenames. The seven primary samples' printed digits agree exactly. The remaining photo prints 12 UPC digits where its filename has one extra leading zero. This visual check is not a full independent annotation. We also ran ZBar on all 169 photos separately. It can corroborate a label or expose disagreement, but does not define or change the reference labels; it is a decoder and can be wrong.

## Method

We measured exact main [v0.3.0](https://github.com/sathvikc/blindsight/tree/b1d77c8895b145d71b052fdd1d9476ca1639ae5b), then unchanged [v0.6.0](https://github.com/sathvikc/blindsight/tree/e67e432fd54b69eda3867bde75f59a61ff73a08b) with its default OpenCV reader and explicit optional ZXing-C++ reader. Each uses the same public Python extraction entry point, selecting only `codes`, with ordinary input decoding and the existing 1600-pixel working-side cap. Data are not cropped, resized outside the extractor, rectified, or adjusted for either reader. The same input order is used in each mode.

We ran three warm serial trials per photo per Blindsight mode (after a warmup), timing image read, descriptor extraction, text rendering and JSON dictionary construction. Record the first output plus the three times and check stability of returned value/type multiset and statuses. Timings are medians of three calls per photo, summarized as group median and nearest-rank 95th percentile. ZBar independently reads original-resolution grayscale, once per image using all its native formats. Its timing is not comparable to Blindsight's capped descriptor path. It issued one native DataBar decoder assertion warning but the process completed.

Linux x86-64, kernel 6.18.64, AMD EPYC 9V74; 9 CPUs visible, cgroup quota not available. CPython 3.12.16, OpenCV 4.14.0.94, NumPy 2.5.5, Pillow 13.0.0, ZXing-C++ 3.2.2, pyzbar 0.1.9 with system `libzbar.so.0.3.0`. OpenCV limited to one thread, OMP/OpenBLAS limited to one; timing is a shared-machine observation, not a production latency guarantee. Nothing here measures language-model token savings, downstream answer quality or monetary cost.

**Scoring:** a primary hit requires at least one exact value-and-type pair. The stricter exact-single metric also requires exactly one returned item; the data source does not fully annotate extras, so this is not a claim that one physical barcode exists or that extras are necessarily false. A value-only hit requires literal filename equality, regardless of reader type. Empty outputs are separate misses. Nonmatching or excess returned items are counted against the supplied label (one expected item per evaluated row), not blindly called phantom codes. We do not open or publish unexpected QR payloads; per-photo evidence records the reader's type and hashes unexpected text. The hashed text is not an assertion that it describes a legitimate product label.

## Results

**Recommendation:** prefer the opt-in ZXing reader when a verified EAN-13 product-label read matters, but treat both readers as fallible. These photos expose two repeatable wrong labels that the earlier synthetic confirmation did not catch. No reader should be used as an unattended authority for product identity, billing or inventory.

### Primary: 148 photos with inferred EAN-13 labels

| Reader | Exact value | Correct type | Joint hit | Exact single | Empty output | Nonmatching / excess items | Returned items |
|---|---:|---:|---:|---:|---:|---:|---:|
| main OpenCV | 0 | 0 | 0 (0.0%) | 0 | 147 | 1 | 1 |
| 0.6 OpenCV | 52 | 52 | 52 (35.1%) | 52 | 94 | 2 | 54 |
| 0.6 ZXing | 91 | 91 | 91 (61.5%) | 89 | 57 | 2 | 93 |
| independent ZBar | 96 | 97 | 96 (64.9%) | 95 | 50 | 5 | 101 |

The primary misses (no correct pair, even if something else was returned) number 148, 96, 57 and 52 respectively. The frozen source labels are not exhaustive; nonmatching/excess items do not constitute a false-positive rate. All three Blindsight repeated trials agreed for all evaluated photos. ZBar is single-trial only, and its use of original-resolution pixels prevents a like-for-like speed or accuracy leaderboard claim.

Compared with current OpenCV, ZXing gained 45 exact primary reads but lost 6; both matched 46. The observed union is 97 of 148, not a measured automatic fallback policy. Current OpenCV and ZBar had 47 primary hits in common (OpenCV 5 unique, ZBar 49 unique); ZXing and ZBar shared 82 (ZXing 9 unique, ZBar 14 unique). There is no single reliable universal reader here.

### Secondary: 21 short or leading-zero labels, literal filename only

| Reader | Literal hit | Exact single | Empty output | Nonmatching / excess items | Returned items |
|---|---:|---:|---:|---:|---:|
| main OpenCV | 0 | 0 | 21 | 0 | 0 |
| 0.6 OpenCV | 3 | 3 | 8 | 10 | 13 |
| 0.6 ZXing | 14 | 14 | 6 | 1 | 15 |
| independent ZBar | 19 | 19 | 1 | 2 | 21 |

All ten secondary OpenCV nonmatches are UPC-A values that exactly equal their 13-digit source label with the leading zero removed. The one ZXing nonmatch is a 13-digit EAN with one zero added to the 12-digit source label. ZBar also produced that same padded value and one other value on that photo. These are label-representation disagreements, not necessarily decoder errors; no silent normalization was applied to the score. In a retail application a separately documented GTIN normalization policy may be appropriate.

### Verify the contradictions, not just the misses

- **Confirmed OpenCV wrong label:** [4005696301642_1.jpg](https://github.com/Dynamsoft/datasets-from-dynamsoft/blob/20116d3295d4f8a13b50c5271222a8c24c718d41/zxing-zbar/existing_dataset/4005696301642_1.jpg) clearly prints EAN-13 `4005696301642`. OpenCV instead returned `045696301642` as UPC-A with status decoded, consistently in all three trials; ZXing did not decode it. Both numeric strings pass the usual check-digit algorithm and the incorrect OpenCV result passed our bar-count check. A valid checksum alone does not prove a correct read.
- **Confirmed ZXing wrong extra label:** [4052700093079_3.jpg](https://github.com/Dynamsoft/datasets-from-dynamsoft/blob/20116d3295d4f8a13b50c5271222a8c24c718d41/zxing-zbar/existing_dataset/4052700093079_3.jpg) visibly presents one printed EAN-13 `4052700093079`. Both candidate modes read the correct value. ZXing also returned `0052742093079` as a valid EAN-13 from a narrow 5-pixel band, despite the 2-pixel span rejection and checksum verification. It reported partial because another invalid candidate was discarded, not because the wrong valid item was flagged. In practice a caller cannot safely assume that every decoded item is correct.
- **Real extra QR, not a proven false alarm:** [3260890000499_1.jpg](https://github.com/Dynamsoft/datasets-from-dynamsoft/blob/20116d3295d4f8a13b50c5271222a8c24c718d41/zxing-zbar/existing_dataset/3260890000499_1.jpg) has a QR visibly next to the primary linear barcode. All four readers returned the same QR text digest; only ZXing returned the expected EAN as well. This is why the nonmatching/excess column is not called false positives. ZBar returned unexplained extra labels on two other primary photos; their truth is not independently adjudicated. We retained every observed result.

### Time to a codes-only descriptor

| Reader | Primary p50 / p95 (ms) | Secondary p50 / p95 (ms) |
|---|---:|---:|
| main OpenCV | 129.96 / 527.31 | 138.69 / 441.46 |
| 0.6 OpenCV | 184.23 / 702.35 | 227.71 / 574.41 |
| 0.6 ZXing | 70.84 / 459.79 | 75.45 / 354.91 |

OpenCV's linear recovery comes with a higher observed latency. ZXing had both higher recall and lower measured median than current default in this set, but its primary recall is still only 61.5%. Both are well above our earlier synthetic 25 ms target on these photos. This is a product-label sample, not QR or Code 128 coverage, a latency SLO, or an accuracy claim for arbitrary images.

**Next experiment:** preserve this now-observed dataset as diagnostic evidence; before changing rejection thresholds or geometry rules, obtain another pinned product-photo holdout and freeze a fresh synthetic set with independent EAN parity/check-digit labels. Explore the confirmed false-positive cases first, including robust independent scanline evidence and geometry-near duplicate disagreement, rather than tuning solely to these two examples. Do not infer missing values, remove an honest wrong-answer row from a score, or add an implicit automatically selected decoder without comparative evidence. No runtime change is included here.

The [new precommitted confirmation set](../holdout/README.md) adds a distinct CC0 UPC-focused photo source and independently generated EAN/UPC stress fixtures. No decoder results were run during its preparation.

## Reproduce

Only benchmark tools are required. No vendor SDK or API key. Install the matching system library for the optional independent ZBar check (e.g. Debian `libzbar0`). No third-party photos are bundled. Use an isolated directory and the pinned sparse checkout rather than retrieving unrelated datasets.

```bash
script="$PWD/benchmark/photos"
work="$(mktemp -d)"
git clone --filter=blob:none --no-checkout https://github.com/Dynamsoft/datasets-from-dynamsoft.git "$work/dataset"
git -C "$work/dataset" sparse-checkout set zxing-zbar/existing_dataset
git -C "$work/dataset" checkout --detach 20116d3295d4f8a13b50c5271222a8c24c718d41
git worktree add --detach "$work/base" b1d77c8895b145d71b052fdd1d9476ca1639ae5b
git worktree add --detach "$work/current" e67e432fd54b69eda3867bde75f59a61ff73a08b
python3.12 -m venv "$work/env"
py="$work/env/bin/python"
"$py" -m pip install numpy==2.5.5 opencv-python==4.14.0.94 pillow==13.0.0 zxing-cpp==3.2.2 pyzbar==0.1.9
export OMP_THREAD_LIMIT=1 OPENBLAS_NUM_THREADS=1
"$py" "$script/run.py" "$work/dataset" "$work/manifest.csv" --mode freeze
cmp "$work/manifest.csv" "$script/manifest.csv"
for mode in zbar main opencv zxing; do
    checkout="$work/current"
    [ "$mode" != main ] || checkout="$work/base"
    "$py" "$script/run.py" "$work/dataset" "$work/manifest.csv" --mode "$mode" --checkout "$checkout" --output "$work/$mode.csv"
done
cp "$script/score.py" "$work/"
"$py" "$work/score.py"
```

The committed [per-photo baseline](main.csv), [OpenCV](opencv.csv), [ZXing](zxing.csv) and [ZBar](zbar.csv) results remain available for independent recount via `python benchmark/photos/score.py`. A repeat on other machines can vary in timings; the checksums lock the fixtures, not the decoder outputs or system environment.
