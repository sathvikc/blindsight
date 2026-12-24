# Decoder evaluation · 2026-12-24

Compared [main v0.3.0](https://github.com/sathvikc/blindsight/tree/b1d77c8895b145d71b052fdd1d9476ca1639ae5b) and the 0.4.0 candidate in this tree. This measures extraction only. No hosted inference, image uploads, URL visits from payloads or private image sets. The historical question scorecard played no role.

**Recommendation.** Keep OpenCV as the compatible default. It recovered some EAN-13s and preserved the baseline QR successes, with a latency penalty. Choose the optional ZXing-C++ reader explicitly for linear or mixed work. It recovered many more labels here but missed a QR that main read. Neither reader is dependable for exact physical counts. No camera-label test set was used in this experiment; see the subsequent [product-photo follow-up](../photos/README.md).

## Confirmation set

[Per-image results](confirm.csv) contain hashes, expected and returned labels, statuses, individual milliseconds and descriptor token counts. Each row below has 60 unique single-symbol images. Each cell in the three match columns counts matches out of 60. **Both** requires exactly the right value and format on the same returned item. Precision is both / returned. Recall is both / expected. The last column partitions empty results. Main provides no candidate state, so its misses are unclassified.

| Reader | Format | Value | Type | Both | Precision | Recall | Empty | Of which unreadable / no evidence |
|---|---|---:|---:|---:|---:|---:|---:|---|
| main | QR | 37 | 37 | 37 | 37/37 | 61.7% | 23 | unknown |
| main | EAN-13 | 0 | 0 | 0 | undefined | 0% | 60 | unknown |
| main | Code 128 | 0 | 0 | 0 | undefined | 0% | 60 | unknown |
| OpenCV | QR | 38 | 38 | 38 | 38/38 | 63.3% | 22 | 7 / 15 |
| OpenCV | EAN-13 | 12 | 12 | 12 | 12/12 | 20% | 48 | 10 / 38 |
| OpenCV | Code 128 | 0 | 0 | 0 | undefined | 0% | 60 | 34 / 26 |
| ZXing | QR | 51 | 51 | 51 | 51/51 | 85% | 9 | 1 / 8 |
| ZXing | EAN-13 | 47 | 47 | 47 | 47/47 | 78.3% | 13 | 1 / 12 |
| ZXing | Code 128 | 29 | 29 | 29 | 29/29 | 48.3% | 31 | 3 / 28 |

No unknown types, wrong nonempty values, extra labels or detector errors in these final runs. On 40 synthetic negatives no reader emitted a code. OpenCV signaled an unreadable candidate on five of them. A candidate is weak evidence. Zero observed errors does not establish zero risk. Payloads are independent across the two sets of single labels, but templates, distortions and generators repeat. These fractions describe these images only.

- **Paired change.** OpenCV gained one QR and 12 EAN-13s without losing a previously exact single. ZXing gained 15 QR, 47 EAN-13 and 29 Code 128, losing the noisy QR `qr-41.png` (`M07UPDF6`). Keep both readers available. A caller can retry explicitly.
- **Two-label images.** Exact multisets on 12 images were 2, 2 and 10 respectively. Matching physical labels were 6, 7 and 22 out of 24. Both candidate readers kept both copies of the duplicate QR. ZXing returned just one instance each on the duplicate EAN and duplicate Code 128. We do not infer a second label. Do not interpret a successful read as an inventory count.
- **Scoring.** [score.py](score.py) intersects multisets separately for exact case-sensitive payloads, normalized type names and pairs. No trimming, UPC padding, OCR credit or forgiving substitutions. An extra copy fails exact image credit. Empty output is an abstention on a positive. Unsupported format cannot be inferred from an empty scan. OpenCV's Code 128 results here illustrate that boundary.

## First set and decisions

The [first set](first.csv) was generated and hashed before changing the decoder. It became development evidence when two failures prompted safeguards. The confirmation split was frozen with a fresh seed before implementing those safeguards. No tuning followed its scores.

- First pass on `code128-49.png` produced **6722818922940** as EAN-13 for **0DFSCM43X** in Code 128. Even a rotated repeat agreed on the wrong value. The reported area had 37 dark bars across its center. EAN-13 has 30. The default now checks the bar count where OpenCV supplies retail corners. It abstains on that image. Damage or surrounding clutter can also cost a valid read.
- On `code128-27.png` ZXing emitted **9UMDJCNKBN** twice for one blurred label. Each read covered just three scanlines at opposite edges. The optional reader now rejects such thin linear results, losing the value on that image. It also discards invalid checksums even when a text field is populated. Restricting the optional reader to the three tested families limits exposure to unrelated matches.
- We prefer typed OpenCV results. The untyped single-string API supplies points instead of a format list. Treat that result as an unknown barcode. Never split the string into characters or evaluate a points array as a boolean. The QR single retry only runs after an unsuccessful multi pass. It costs time on non-QR images.

Final first-set results are below. For all single-label rows exact value, independent type and joint matches coincided. All nonempty labels matched after the safeguards. All other positive singles were misses.

| Group | main | OpenCV | ZXing |
|---|---:|---:|---:|
| QR / 60 | 35 | 37 | 52 |
| EAN-13 / 60 | 0 | 10 | 47 |
| Code 128 / 60 | 0 | 0 | 28 |
| Exact two-label images / 12 | 2 | 2 | 10 |
| Labels on two-label images / 24 | 8 | 8 | 22 |
| Research extension / 24 | 8 | 8 | 20 |
| Research diagnostics / 7 | 2 | 3 | 7 |
| False outputs on 40 generated negatives | 0 | 0 | 0 |
| False outputs on 10 licensed public controls | 0 | 0 | 0 |

OpenCV flagged four synthetic negatives as unreadable. Outside the scored sample, it also flagged both repository logos as unreadable QR candidates without emitting a payload. Their regenerated example descriptors show why a candidate alone cannot prove presence. Both QR diagnostic sizes passed. At 40% scale the repo EAN returned `EAN-13` and `5901234123457` with the fix. Original scale still failed with OpenCV. ZXing missed the four 150/200 dpi Code 128 extension cases. Full extraction on the chart, receipt, ruled price table, app UI and QR examples gave the expected codes results. All non-code module JSON matched main across 19 paired inputs for both readers, including text and scene controls. Equality is a regression check only. We did not grade the OCR or chart facts.

## Cost and scope

Linux x86-64 Debian 13, kernel 6.18.64, AMD EPYC 9V74, 3 visible CPUs, cgroup quota 2 CPUs and 8 GiB RAM. CPython 3.12.14, OpenCV 4.14.0.94, NumPy 2.5.5, Pillow 13.0.0, Tesseract 5.5.0, ZXing-C++ 3.2.2. [Benchmark pins](requirements.txt). A shared VM and serial runs allow drift. Do not rank close timings.

| Reader | Confirmation singles, warm ms p50 / p95 | Text tokens p50 / p95 | Peak RSS MiB |
|---|---:|---:|---:|
| main | 15.49 / 39.69 | 39 / 56.05 | 211.6 |
| OpenCV | 27.40 / 77.96 | 40 / 56.05 | 212.0 |
| ZXing | 1.94 / 16.93 | 47 / 58 | 197.1 |

The default missed the proposed 25 ms median target on both splits. First-set single-label medians were 15.57, 25.58 and 2.04 ms. The short diagnostic QR used 39 text tokens in each selected mode. Empty results tend to be short.

| Reader | 19 selected / full warm medians, ms | Selected / full median tokens | Cold CLI QR selected / full medians, ms |
|---|---:|---:|---:|
| main | 19.72 / 410.27 | 35 / 414 | 252 / 672 |
| OpenCV | 29.33 / 410.98 | 35 / 414 | 236 / 753 |
| ZXing | 4.12 / 374.29 | 36 / 416 | 196 / 643 |

The paired subset includes seven diagnostics, five repo controls and seven public or generated negatives listed in [run.py](run.py). Selecting codes omitted OCR, tables, faces and other modules. Each selected codes payload matched its full equivalent. These token differences measure reduced coverage. No pricing or downstream answer quality follows from them.

One warmup per mode, three sequential path-to-descriptor trials per input, OpenCV one thread. We timed file read, extraction, text rendering and JSON dictionary construction. We checked repeated results after sorting labels and report percentiles over per-input medians. Token counts use the first complete text descriptor with a relative filename and o200k_base outside the timer. Peak RSS includes the Python process and tokenizer, excludes children. Cold CLI used five fresh processes on `qr.png` including imports, with ordinary OS file caching and default OpenCV threads.

## Fixtures and reproduction

[fixtures.py](fixtures.py) uses qrcode and python-barcode independently of the readers. Indices 00–59 cycle six densities per condition (QR box sizes 2, 3, 4, 5, 7, 10 and linear 150, 200, 250, 300, 400, 600 dpi). The ten conditions are original, 90°, 180°, 12°, Gaussian blur, damaged quiet zone, noise, downscale, upscale and a quarter cropped away. Each has fresh payloads. Negative cases include printed check digits and lookalikes, stripes, random pixels, block patterns and blank. The blank repeats across splits. There are 509 distinct image hashes across 510 cases. The seven diagnostics and 24 extension cases adapt only code generation from the [original research probe](https://github.com/sathvikc/blindsight/blob/abcc147d6a7e43ae78adc7976231c76423435992/docs/research/probe.py). The extension reuses eight strings across formats.

Public negative fixtures come from the scikit-image 0.25.2 wheel, re-encoded locally as PNGs. See [the package's provenance notes](https://github.com/scikit-image/scikit-image/blob/v0.25.2/skimage/data/_fetchers.py). CC0 covers brick and gravel (CC0Textures), grass (linolafett), coffee (Rachel Michetti), Chelsea the cat (Stefan van der Walt) and horse (Andreas Preuss). The package lists the clock (Stefan van der Walt), rocket (SpaceX), Hubble field (NASA) and Corner text (Wikipedia) as public domain. Only local picture files are read. No camera barcode images were sourced. No images or token vocabularies are committed.

From this checkout with DejaVu Sans and English Tesseract installed, choose a fresh sibling work directory. Install benchmark tooling separately from Blindsight. Pre-cache the tokenizer explicitly. If the vocabulary host is unavailable, the [research replication instructions](https://github.com/sathvikc/blindsight/blob/abcc147d6a7e43ae78adc7976231c76423435992/docs/research/experiments.md) explain how to reconstruct the hash-verified vocabulary from the npm package, as used here.

```bash
work="$(mktemp -d)"
git worktree add --detach "$work/base" b1d77c8895b145d71b052fdd1d9476ca1639ae5b
python3.12 -m venv "$work/env"
source "$work/env/bin/activate"
python -m pip install -r benchmark/codes/requirements.txt
python -m pip install --only-binary :all: --no-deps --target "$work/assets" scikit-image==0.25.2
export OMP_THREAD_LIMIT=1 OPENBLAS_NUM_THREADS=1 TIKTOKEN_CACHE_DIR="$work/tokens"
python -c 'import tiktoken; tiktoken.get_encoding("o200k_base")'
for split in first confirm; do
  out="$work/$split"
  python benchmark/codes/fixtures.py "$out" "$work/assets/skimage/data" "$split"
  sha256sum "$out/manifest.json"
  python benchmark/codes/run.py "$work/base" "$out" opencv "$out/main.json"
  python benchmark/codes/run.py . "$out" opencv "$out/opencv.json"
  python benchmark/codes/run.py . "$out" zxing "$out/zxing.json"
  python benchmark/codes/score.py "$out"/{manifest,main,opencv,zxing}.json
  python benchmark/codes/evidence.py "$out"/{manifest,main,opencv,zxing}.json > "$out/results.csv"
done
```

The first manifest was `4533e737a868a261e630c016f028bd658cfd893f1d8db3e944cf05990cb14b56`. The confirmation manifest was `e7af1b890c3739d8cdf13d04b6bb9db17d145f6829b7ed47803ebe60d0d01c75`. Check the per-file hashes for font or platform differences.

To verify the installed entry points with the same fixture directory on Linux, run the following from the repo root.

```bash
python -m pip wheel --no-deps . -w "$work/dist"
python3.12 -m venv "$work/installed"
py="$work/installed/bin/python"
wheel="$work/dist/blindsight-0.4.0-py3-none-any.whl"
smoke="$PWD/benchmark/codes/wheel_smoke.py"
"$py" -m pip install "$wheel"
(cd "$work/first" && "$py" "$smoke")
"$py" -m pip install "$wheel[codes]"
(cd "$work/first" && "$py" "$smoke")
```

**Next milestone.** Evaluate OCR and ruled tables separately with new templates, checked monetary fields, thin and broken rules, rotated grids and blank cells. Preserve original crops, compare a single bounded retry, measure wrong digits and abstentions, and defer compact evidence until those checks pass.
