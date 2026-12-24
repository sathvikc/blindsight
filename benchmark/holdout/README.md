# Retail-code confirmation holdout · 2026-12-24

A [paired measurement report](RESULTS.md) now records the frozen run. These inputs are now exposed. Preserve the protocol below as it stood before scoring.

A new confirmation set prepared before measuring or changing the reader. The two known wrong outputs in the [169-photo diagnostic](../photos/README.md) were already observed; that set is not a fresh holdout. This set is **precommitted**, not secret. Its labels and construction are reproducible, and neither Blindsight nor another reader was run on these new inputs while preparing them. Do not run candidate variants against these cases and then describe the last variant's result as untouched confirmation.

## Real product photos: separate source and representation

[Keetly Product Dataset, pinned revision](https://github.com/kritikachugh/keetly_datasets/tree/34cea82c9810d1be15ccfb01126a36ae146587e9) documents 65 products its authors photographed and transcribed themselves in a US grocery setting. The [data license](https://github.com/kritikachugh/keetly_datasets/blob/34cea82c9810d1be15ccfb01126a36ae146587e9/LICENSE-DATA.md) explicitly dedicates their own photography and `keetly_core_65.csv` under CC0 1.0. Credit: the Keetly dataset authors. We use **only** these own-photography rows, not their separate Open Food Facts derivative. Printed package artwork may have third-party rights; no original images or derivatives are redistributed here.

Before evaluating any decoder, selected all 54 files with `barcode` in the filename and a matching own-photography product folder, across 51 product IDs. Fourteen of the 65 source product rows have no such file and are outside this selection; we did not infer from other photos or decoder output. Viewed all 54 numbered contact-sheet images, enlarged several difficult printed labels as needed, and retained the first lexicographic readable target view per product. Three duplicate product views were excluded (one partly blurred). All 51 selected targets' printed digits match the author's transcription. Fifty use the printed 12-digit UPC-A convention; one uses UPC-E. There are no nonzero-leading EAN-13 positive photographs here. This is an independently authored, non-overlapping *UPC-focused* real-photo set, not proof of general EAN-13 real-photo performance.

Other candidates were not used: [BarBeR](https://ditto.ing.unimore.it/barber/) requires an account for download, and the public dataset page does not give explicit reuse terms; we did not register or assume a license. The [Muenster BarcodeDB](https://www.uni-muenster.de/PRIA/en/forschung/index.shtml) and [ArTe-Lab collection](https://artelab.dista.uninsubria.it/downloads/datasets/barcode/medium_barcode_1d/medium_barcode_1d.html) invite research/citation but we did not establish an explicit reuse license for this work. [ZXing’s own black-box tests](https://github.com/zxing/zxing/tree/5c99cfafcd2969632355731fc1c29e9de383b862/core/src/test/resources/blackbox) are useful regression fixtures but would not be independent of the ZXing decoder family. No photographs from those sources were downloaded.

No two selected product payloads overlap each other or the prior photo or synthetic benchmark after zero-padding, and the UPC-E row's expanded UPC-A is checked too. All 54 original byte hashes are distinct from the previous photo corpus and each other. Selected decoded RGB pixel hashes are distinct. This does not prove perceptual independence of similarly packaged products. Images are ordinary photographed packages, shelving, glare, curvature, crumpling, background codes and some incidental hands; no identifiable people or private documents were retained.

**Privacy and exact images.** All 54 source images have the EXIF GPS *tag* present; its coordinates were neither read nor recorded. Each selected evaluation image is a locally generated RGB PNG, **not the original JPEG**, produced by `Image.open(...).convert('RGB')` in the encoded orientation followed by `Image.frombytes`, with no crop, resize, enhancement, rotation or metadata transfer. This follows the current `ImageContext` pixel conversion rather than applying EXIF auto-rotation. Reopening each derivative confirmed identical RGB pixel bytes, dimensions, mode and empty Pillow metadata. The source JPEG and derived PNG SHA-256 hashes plus RGB pixel hash freeze the input; only these hashes and public product identifiers/source paths appear in the manifest, never metadata values. Do not measure the source JPEG or expose its EXIF fields. Time-to-read PNG and JPEG are not comparable across these datasets.

The source documentation is not exhaustive ground truth for other symbols in the frame. Some shelves and packages have distinguishable additional linear, QR or Data Matrix symbols, and several are marked `extra_symbol_noticed`. That flag is a note from contact sheets, not a full secondary annotation. Exact value+type of the named product label is the primary metric; missing it is counted even if other symbols appear. “Excess” means relative to the specified target, **not** a confirmed false positive. Inspect unmatched returns locally before classifying a wrong read. Never open a payload link. The UPC-E row is a separate small group, and the UPC-A versus EAN-13-with-one-zero representation distinction is reported separately; the strict score is never normalized to improve results.

## Frozen synthetic cases

A separate 180-image set is generated with direct 95-module EAN/UPC patterns, first-digit parity and check digits, not a decoder-derived label or the prior generator. The 84 single-label cases span seven bar heights (4, 7, 12, 24, 48, 96, 160 pixels), three module widths, rotations, slight skew and blur, with distinct payloads. Other groups:

- 40 images with a valid main code and a malformed nearby narrow strip (4–16 pixels high): bad checksum, invalid first-half parity, missing middle guard or truncation.
- 24 images with **two genuinely valid, distinct** codes, including thin second symbols. A blanket suppression rule for narrow bands must not be called correct simply because it removes real labels.
- 32 malformed-retail-only negatives. No valid full retail code was intentionally encoded. If a reader returns a different symbol, inspect before establishing a concrete false positive; a generated partial pattern is not an exhaustive proof against every possible alternate symbol.

The two symbologies are split evenly between nonzero-leading EAN-13 and UPC-A. As [GS1 General Specifications](https://ref.gs1.org/standards/genspecs/19.0.0/#page=236) explain, UPC-A can be decoded in a 13-digit representation with an implied leading zero. A UPC-A bit pattern is the same as a zero-leading EAN-13 pattern; generated typed truth follows the declared representation and the scorer reports that alias separately. This tests convention and safety, not an ability to distinguish physically identical patterns. The synthetic cases are **not real photos**. There are no QR/Code128 safety claims from this narrowly targeted supplement. All positive payloads are nonoverlapping, including with prior fixtures, and are artificial strings, not asserted assigned GTINs.

## Reproduce the frozen inputs

Frozen before any decoder measurements, 2026-12-24 UTC:

| Manifest | SHA-256 |
|---|---|
| `photo-selection.json` (54 reviewed source views) | `61b2b4d4ef96fc13d22ce8e8c072802cbde64e44a0631214e4bea81cc29156ce` |
| `photo-manifest.json` (51 sanitized inputs) | `0cb7878331fa8913c989afcf6fc2771b0c3733bafa0c39d54b64605fc147824b` |
| `synthetic-manifest.json` (180 inputs) | `83ee070712cb5eeada9a3835fb8c6dc859c07d1907dba65f25fa1d612c62f6d2` |

The synthetic manifest reproduced byte-for-byte on a second generation. All 231 frozen image hashes were rechecked after creation, and the two new sets have no common canonical numeric payloads. Pillow reports zlib 1.3.1 and JPEG 6.2 in this environment. The 51 photo targets include 27 with additional visible, unannotated symbols noted during screening; no false-positive rate can be derived from that observation alone.

Use CPython 3.12.16, Pillow 13.0.0 (matching generator), and an isolated working directory. No runtime dependencies or APIs were added to Blindsight. The source checkout is partial; only explicitly licensed product paths are requested, never unrelated data or third-party source code execution.

```bash
script="$PWD/benchmark/holdout"
work="$(mktemp -d)"
python3.12 -m venv "$work/env"
py="$work/env/bin/python"
"$py" -m pip install pillow==13.0.0

git clone --filter=blob:none --no-checkout --depth=1 https://github.com/kritikachugh/keetly_datasets.git "$work/keetly"
# If the repository HEAD has moved, fetch the pinned revision without checking
# out unrelated data, then set the local HEAD to that revision before preparing.
# The prepare script validates the exact pin and hashes of every source blob.
# For exact retrieval independently of HEAD, use the paths in photo-selection.json:
"$py" - "$script/photo-selection.json" "$work/keetly" <<'PY'
import json, subprocess, sys
paths = [r['source_file'] for r in json.load(open(sys.argv[1]))]
repo = sys.argv[2]
pin = '34cea82c9810d1be15ccfb01126a36ae146587e9'
if subprocess.check_output(['git','-C',repo,'rev-parse','HEAD'],text=True).strip()!=pin:
    subprocess.run(['git','-C',repo,'fetch','--depth=1','origin',pin],check=True)
    subprocess.run(['git','-C',repo,'update-ref','--no-deref','HEAD',pin],check=True)
subprocess.run(['git','-C',repo,'checkout',pin,'--',*paths],check=True)
PY
"$py" "$script/prepare_photos.py" "$work/keetly" "$work/photos"
cmp "$script/photo-manifest.json" "$work/photos/manifest.json"
cmp "$script/photo-selection.json" "$work/photos/selection.json"
"$py" "$script/synthetic.py" "$work/synthetic"
cmp "$script/synthetic-manifest.json" "$work/synthetic/manifest.json"
```

Neither image set is bundled. If bytes differ, stop rather than silently changing the manifest; exact PNG hashes can be affected by a different Pillow/zlib build, so the RGB digest is a second diagnostic. The retained input images must match the committed fixtures to qualify as this exact holdout.

## Confirmation protocol (before seeing results)

1. Diagnose and choose a candidate using the previously observed [photo set](../photos/README.md) and existing synthetic suites, not these new holdout outputs. Record bug cause, evidence and a frozen candidate commit before confirmation. The already-observed two erroneous reads must be shown separately rather than merged into a rounded score.
2. Run both the pre-change **0.6.0** runtime (`e67e432fd54b69eda3867bde75f59a61ff73a08b`) and the chosen committed candidate on the same frozen inputs and environment, through public `extract(..., modules=['codes'])`, both default OpenCV and opt-in ZXing. Install matching dependency versions and constrain native threads in both; record OS, runtime, library versions and shared-host limits. The source photo set is sanitized PNG, so compare within it, not earlier JPEG timing. Avoid interpreting a lower time as overall production latency or model token/cost savings.
3. `measure.py` verifies all image hashes, exact clean tracked checkout, emits one result per case, and repeats three warm serial trials with first output, statuses, stability and times. It hashes unexpected payloads (no following URLs). For the synthetic grouping report joint and exact multiset, missing, excess, unexpected retail outputs, aliases separately, and empty/unstable/backend-unavailable counts; keep real UPC-A and UPC-E separate. For real extra symbols or unexpected values, review the source image only as needed locally without exposing private metadata; do not count every extra as false blindly. Note why any label equivalence is not the strict score.
4. Do not silently reduce denominator, substitute outputs, or tune on this set then describe it as untouched. If a fix reduces wrong returns while missing more genuine labels, quantify that tradeoff. Report per-group totals and overlap, median/p95 timing with protocol, and keep all observed failures. If follow-up changes use these results, obtain another genuinely fresh set before claiming new confirmation.

Example invocation after installing dependency versions in the same environment (for 0.6.0: OpenCV 4.14.0.94, NumPy 2.5.5, Pillow 13.0.0, ZXing-C++ 3.2.2):

```bash
export OMP_THREAD_LIMIT=1 OPENBLAS_NUM_THREADS=1
for data in photos synthetic; do
  for backend in opencv zxing; do
    "$py" "$script/measure.py" "$work/$data/manifest.json" "$work/$data" \
      "$work/baseline-$data-$backend.json" --checkout /path/to/baseline \
      --revision e67e432fd54b69eda3867bde75f59a61ff73a08b --mode "$backend"
    "$py" "$script/measure.py" "$work/$data/manifest.json" "$work/$data" \
      "$work/candidate-$data-$backend.json" --checkout /path/to/candidate \
      --revision "$candidate_sha" --mode "$backend"
  done
done
```

At preparation time only the generator and score arithmetic had run. The subsequent [paired measurement](RESULTS.md) is separate from that freeze.
