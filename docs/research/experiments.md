# CPU experiments and replication

[Decisions](README.md) · [Audit](audit.md) · [Raw milliseconds and token counts](timings.csv) · [Harness](probe.py)

These are small **extraction** experiments, with no downstream LLM. All new fixtures are generated and kept in ignored `benchmark/out/probe/`. The only reused pixels were repository-generated synthetic EAN, QR and chart fixtures. The historical recount uses committed text and dimensions. No user images, external image submissions, identity work, GPU or paid inference.

## Task selection is already useful

One untimed warmup per mode followed by three serial runs per fixture, one process per mode. Per-image median wall times then medians across images. Timings start with the local path and include file reads. Full and focus include `extract`, `to_text` and `to_json` dictionary construction. No network, tokenization or JSON string encoding in the timer. Token counts are complete text descriptors including relative paths using o200k_base. Every selected module payload matched its full equivalent. Harness checks equality across the three runs.

| Synthetic family | n | Full ms | Selected ms | Full tokens | Selected tokens | Selection |
|---|---:|---:|---:|---:|---:|---|
| Text | 6 | 313.6 | 158.1 | 292 | 77 | OCR |
| Tables | 4 | 520.4 | 88.2 | 483.5 | 65.5 | Tables only |
| Codes | 7 | 384.6 | 15.8 | 418 | 39 | Codes only |
| Visual and metadata | 7 | 387.4 | 22.6 | 254 | 96 | Regions + shapes, OCR + regions, colors, or EXIF per target |
| Blank, noise and stripes | 3 | 334.7 | 18.6 | 263 | 39 | Codes only |
| All | 27 | 384.6 | 22.2 | 322 | 57 | Task known in advance |

Total descriptor tokens were 9,366 vs 1,857. This is **module selection**, not compression at fixed coverage. Two table cases returned no grid, while full OCR still provided text. Empty results are cheap. The sample mix favors cheap code calls. Full/focus maxima of image medians were 651.6/381.7 ms. Fresh CLI processes on `qr.png` including interpreter startup took 699.6, 681.3, 785.4 ms full vs 211.2, 225.3, 228.9 ms codes only. Favor a running service for repeated short requests.

**Replay check.** A second run in a separate output directory reproduced every non-timing result across 139 individual mode/fixture files and all 72 comparisons in the extension file. Full vs selected medians moved to 409.0 vs 24.6 ms overall and 408.8 vs 20.2 ms on codes. The grid sweep moved to 150.6 vs 165.8 ms. Adaptive OCR varied from 138.0 to 225.7 ms. The CSV records the first run. Prefer the large differences that survived replay over small timing leads.

## Decoder accuracy

The first set contains two QR sizes, EAN horizontal and vertical, Code 128, and the synthetic repository EAN at original scale and 40%. Printed digits are excluded from decoding credit. Scaling was explored first, so the 40% sample is a diagnostic. Exact payloads with consistent type were 2/7 for stock (both QR), 3/7 for typed OpenCV (adds 40% EAN), 7/7 for ZXing-C++. All three returned no code on the three controls. Positive medians were 15.83, 12.55 and 4.25 ms. Both challengers load the same context. Typed mode retains Blindsight QR and uses `detectAndDecodeWithType`. ZXing reads gray. Neither challenger renders the descriptor. Treat the timing as a screening comparison.

On OpenCV 4.14, the scaled example's `detectAndDecode` returned a single string, a NumPy points array of shape (1,4,2), and None. [codes.py](../../blindsight/modules/codes.py) assumes sequences of values and types. Evaluating the array as a boolean raises, the outer catch discards the linear result, and the caller sees “none”. The typed API returned EAN_13 and 5901234123457. Original scale also failed on the typed API, so fixing tuple handling alone is insufficient.

A second sweep varied payloads, bar density (150, 200, 250, 300 dpi), QR box size (2–5) and 0°/90° rotation. Independent generators were python-barcode and qrcode. Output was scored by exact payload list, one timed trial each, alternating method order. Stock uses `extract(..., ["codes"])` without rendering. No wrong nonempty payload was observed.

| Class | Stock exact | ZXing exact | Stock / ZXing median ms |
|---|---:|---:|---:|
| QR | 8/8 | 8/8 | 9.02 / 1.08 |
| EAN-13 | 0/8 | 8/8 | 21.80 / 3.90 |
| Code 128 | 0/8 | 4/8 | 11.88 / 2.58 |

All four Code 128 misses were at the two lowest rendering resolutions in both orientations. Increasing density and payload changed together. The sweep contains 24 images, with the eight strings reused across QR and Code 128. These are related cases, not a population recall estimate.

## OCR and table accuracy

Text was three English lines with a known order number and total. Variants were clean, 10 px type, inverted, 12° tilt, a low-contrast ramp and a second column. Page exact means case-sensitive, whitespace collapsed, **left column then right**. All methods interleaved the column example, which also admits a row-wise reading. “Amount” means the standalone token 47.25 is present, a weaker metric than correct field association. False positives count nonempty text on blank, seeded noise and stripes.

| Path | Exact pages | Amount / 6 | False text / 3 | Median ms |
|---|---|---:|---:|---:|
| Current `ocr` only | clean, inverse | 4 | 0 | 158.1 |
| pytesseract auto, text only | clean, inverse | 3 | 0 | 145.4 |
| Single block (PSM 6) | clean, inverse | 3 | 1 | 152.6 |
| 2× cubic + Gaussian adaptive threshold + PSM 6 | clean, tiny, shaded | 4 | 1 | 138.0 |
| Existing skew estimator and rotation before auto | clean, inverse, tilt | 4 | 0 | 120.9 |
| Warm tesserocr API, auto | clean, inverse | 4 | 0 | 22.7 |

Challengers read the file with Pillow and return plain text. They omit coordinates, layout, confidence and retry logic. Warm tesserocr required another 75.2 ms initialization and used bundled Tesseract 5.5.4/Leptonica 1.87.0 against the same language file as system 5.5.0/1.84.1. It reuses state. No comparable TSV timing or memory-isolation test, so **do not claim a drop-in speedup**. Small differences between subprocess modes could be scheduler noise.

Current OCR produced `41.25` at 76.7% on tilt and `receved` at 91.7% on tiny. The 75 threshold in [ocr.py](../../blindsight/modules/ocr.py) skipped deskew on tilt. Both QR-only images gained spurious low-confidence text, even though the three simpler negatives were clean. A successful decoder should suppress unrelated OCR on its symbol, without deleting printed labels. The adaptive variant damaged inverted text and produced noise text. Test targeted retries with independent negative evidence.

The [table detector](../../blindsight/modules/tables.py) returned a 4×3 grid for both thin and thick lines. All methods missed a 4° grid and rejected the unruled list and the three negatives. Scoring every intended ruled cell including the miss yields 12/36 stock vs 24/36 joint. On the two detected grids only, stock returned 12/12 then 0/12 (all empty). Sequential erasure followed by block OCR scored 0/12 on both because vertical separators survived as pipe characters. Computing both morphological openings from the untouched crop, whitening their union and using PSM 6 scored 12/12 on both. The harness substitutes the crop OCR function only in a research process.

The second sweep used three columns and 3–5 rows, different labels and values, 16–20 px type and lines 1, 2, 4 or 6 px thick. Each thickness contributed 36 cells across three grids. One call per method per grid, alternating order, file through table payload.

| Method | 1 px | 2 px | 4 px | 6 px | Exact cells | Exact grids | Median ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| Stock | 36 | 36 | 0 | 0 | 72/144 | 6/12 | 150.1 |
| Joint masks + PSM 6 | 36 | 36 | 34 | 36 | 142/144 | 10/12 | 167.8 |

Both residual errors added a dot before Oak. This experiment changes preprocessing **and** page segmentation. The small, axis-aligned sweep is useful regression material. It is insufficient for claiming production accuracy.

## Geometry, metadata and entry points

- **Regions and colors.** The baseline had four elements in the right order. Height fractions 0.280, 0.526, 0.396, 0.688 vs nominal 100, 200, 140, 250 divided by 360 give correct rank with maximum absolute deviation under 0.03. Blue was an accent. Quantization moved pure green #008000 to #46A149 in the palette. A transparent red background with one blue patch yielded 98% red. Hidden RGB is not a visible background.
- **Layout.** No SAVE text on a solid blue button in full extraction. MCP `inspect_region` at (0.24, 0.36, 0.76, 0.64) returned SAVE at 96%. A hollow blue frame enclosing black text on white gave a blue region link. The bounding box encloses the text, but cannot prove fill. OCR already sees original pixels. Cropping changes segmentation and context.
- **Shapes.** A separated rectangle and circle gave two correct classes. Touching them gave zero. Color components (4 bins/channel, >1% area, skipping white) recovered two in both and four bars. Existing regions already separated the touching colors. On flat/noise/stripes the shape counts were 0/1/12 and the component counts 0/0/45. The noise rectangle is spurious and the stripe count hits the shape cap. Components can describe marks without asserting object identity.
- **EXIF.** The generated portrait carried orientation 1, nested original date 2023-01-02 and modification 2024-07-08. [exif.py](../../blindsight/modules/exif.py) reported landscape, the latter date and the correct synthetic make. [context.py](../../blindsight/context.py) intentionally keeps encoded pixels. Rotation codes alone do not determine aspect.
- **Behavior.** `smoke` checked exact JSON parity for a QR through API, script, module and installed command. Tested both stdio server commands via initialize, initialized notification, listing and all four tools. Verified the price, crop and unknown-module error. CLI rejects a typo with exit 2 but the API silently returns no results. With PATH empty, OCR is unavailable while tables return geometry and null cells. The README currently suggests both become unavailable. The architecture guide still describes older OCR recovery and references an absent audit directory.
- **Boundaries.** Local 1×1 white input retained stats but disabled colors due to empty grid cells. A 4000×1 input rounded its working height to zero and failed before module isolation. Source review also found an unconditional OpenCV import in OCR (OpenCV is required in packaging), plugin render outside the run guard and an unbounded OCR subprocess timeout. URL handling currently has a 30 MiB cap and 30 s fetch timeout. Inline data, decoded pixel workload and OCR need separate bounds. No live URL or adversarial network tests.

## Reproduce

Debian 13.7 x86-64 KVM, AMD EPYC 9V74, three visible logical CPUs, cgroup quota 200000/100000, 8 GiB RAM. Timed probes pinned to CPU 0, OpenCV one thread, OpenMP and OpenBLAS capped at one. Python 3.12.14, pip 25.0.1, [exact environment pins](requirements.txt). Debian packages `tesseract-ocr=5.5.0-1+b1`, `tesseract-ocr-eng=1:4.1.0-2`, `fonts-dejavu-core=2.37-8`. English SHA-256 `7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2`. No project dependency changes. From this branch at repository root, with the listed system packages present, use Bash.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r docs/research/requirements.txt
python -m pip install -e '.[ocr,dev]'
export OMP_THREAD_LIMIT=1 OPENBLAS_NUM_THREADS=1
python -m pytest tests/ -q
python benchmark/score.py
for mode in generate full focus typed zxing auto block adaptive native skew strip component joint extension; do
  taskset -c 0 python docs/research/probe.py "$mode" || exit 1
done
python docs/research/probe.py smoke
export TIKTOKEN_CACHE_DIR="$PWD/benchmark/out/enc"
python docs/research/probe.py summary
python docs/research/audit.py
python benchmark/token_savings.py --images examples/images --results examples/results
```

Use a full Git clone with tags for the historical checks. The first install here used `pip install -e '.[ocr,dev]' zxing-cpp qrcode tiktoken tesserocr` then `pip install python-barcode==0.16.1`. The pin file captures the resolved set. Use a permitted CPU index if 0 is unavailable. Individual outputs and a regenerated timings CSV stay under `benchmark/out/probe`. Extension rows have only ms1. The [token vocabulary](https://github.com/openai/tiktoken/blob/main/tiktoken_ext/openai_public.py) is normally cached on first use. If the first tokenizer lookup fails, run the block below and repeat the last three counting commands. The direct vocabulary host was inaccessible here. This equivalent setup used the npm distribution and verified the exact hash expected by Python before local counting. No vocabulary is committed.

```bash
export TIKTOKEN_CACHE_DIR="$PWD/benchmark/out/enc"
mkdir -p "$TIKTOKEN_CACHE_DIR"
(
  cd "$TIKTOKEN_CACHE_DIR" || exit 1
  npm pack tiktoken@1.0.22 --ignore-scripts --cache ./npm
  tar -xzf tiktoken-1.0.22.tgz package/encoders/o200k_base.json
  python - <<'PY'
import hashlib, json, pathlib
lines = json.loads(pathlib.Path("package/encoders/o200k_base.json").read_text())["bpe_ranks"].splitlines()
raw = "".join(f"{b} {i}\n" for line in lines
              for i,b in enumerate(line.split()[2:], int(line.split()[1]))).encode()
assert hashlib.sha256(raw).hexdigest() == "446a9538cb6c348e3516120d7c08b09f57c36495e2acfffe59a5bf8b0cfb1a2d"
key = hashlib.sha1(b"https://openaipublic.blob.core.windows.net/encodings/o200k_base.tiktoken").hexdigest()
pathlib.Path(key).write_bytes(raw)
PY
)
```

Historical checks, CLI and edge probes used these commands with the same environment. The earlier tag suites ran from extracted source trees to keep main untouched. The tag directories can be anywhere outside the working tree.

```bash
for rev in v0.1.0 v0.2.0; do
  dest=$(mktemp -d)
  git archive "$rev" -- tests blindsight blindsight.py examples/results/{qr_code,bar_chart}.descriptor.txt examples/images/{qr_code,bar_chart}.png | tar -x -C "$dest"
  (cd "$dest" && python -c 'import blindsight; print(blindsight.__file__)' && python -m pytest tests/ -q)
done
taskset -c 0 python - <<'PY'
import time, subprocess
for opts in ([], ["-m", "codes"]):
    for i in range(3):
        t = time.perf_counter()
        subprocess.run(["blindsight", "benchmark/out/probe/qr.png", *opts],
                       stdout=subprocess.DEVNULL, check=True)
        print(opts, round(1000*(time.perf_counter()-t), 1))
PY
python - <<'PY'
from PIL import Image
from blindsight import extract
import cv2
for size in [(1,1), (4000,1)]:
    Image.new("RGB", size, "white").save("benchmark/out/edge.png")
    try:
        d = extract("benchmark/out/edge.png", modules=["colors", "stats"])
        print(size, [(r.name,r.available,r.note) for r in d.results])
    except ValueError as exc:
        print(size, exc)
x = cv2.imread("benchmark/out/probe/sample40.png")
decoder = cv2.barcode.BarcodeDetector()
print(decoder.detectAndDecode(x), decoder.detectAndDecodeWithType(x)[:3])
PY
```

Linux `getrusage` peak RSS in KiB per separate mode, including imports, warmup, retained results and harness overhead. Child high-water marks can include pre-exec memory and are **not additive**. These are process observations, not total simultaneous memory or production limits.

| Mode | Self | Child |
|---|---:|---:|
| full | 122024 | 122024 |
| focus | 106688 | 106032 |
| typed | 99228 | 0 |
| zxing | 84260 | 0 |
| auto | 72148 | 72148 |
| block | 75060 | 75060 |
| adaptive | 88144 | 88144 |
| native | 97736 | 0 |
| skew | 82888 | 82888 |
| strip | 90868 | 89332 |
| joint | 88224 | 88096 |
| component | 89376 | 0 |

No tail-latency claim from three repeats. Fixed order, VM noise, caches and version differences limit comparisons. No measurements of other OSes, ARM, concurrency, large camera scans, multilingual documents, performance under load, paid APIs or real application clients. The extension is exploratory and follows inspection of the first results. Keep a genuine held-out set for release decisions.
