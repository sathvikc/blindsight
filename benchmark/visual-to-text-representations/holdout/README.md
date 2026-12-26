# Visual-to-text holdout

Research only. **Frozen before model evaluation.** See the [completed Luna/Terra Low holdout result](results/luna-terra-low/README.md). Nothing here changes BlindSight's package, API, defaults or version. This tests whether a small text model really gains information from a compact visual representation rather than guessing from the question alone.

## Design

Twenty new public images, four per category: animals; objects; human poses; published diagrams; color/spatial relations. Four separate synthetic controls test blank evidence, random tiles, occlusion, and two colored disks. The questions describe visible facts only. No identity, actual emotion, provenance, OCR or general scene-understanding claims.

The original source hashes do not overlap the earlier pilot; neither do the individual images. Agency/collection families overlap (including USGS, NASA, USFWS, Met), and eight images come from separate USGS publications. This is source-image-disjoint, not a source-institution-disjoint or random population sample. Single visual annotator, deliberately bounded common-sense questions, no independent annotation agreement study. Several distractors are easier to eliminate than others; the no-evidence arm measures this directly. Sources are convenience sampled for lawful access, not representative of all photos or charts.

Every real image is tested with five independent evidence arms:

| Arm | Actual median evidence bytes, 20 real images |
| --- | ---: |
| Question and choices only | 0 |
| Original compact measured JSON | 726 |
| Original grayscale ASCII | 825 |
| Original indexed RGB palette grid | 729 |
| New named color grid | 803 |

The none arm includes a fixed no-evidence marker; its evidence byte count is zero, not the entire prompt size. Five packets (19,996–21,180 ASCII bytes each) use a seeded matched rotation: one question per source per packet, four real cases per arm, six correct options per letter overall, A-D each once within each real arm in each packet. Each case sees every arm exactly once in five separate fresh contexts. Choice distractors are shuffled; the correct position rotates, with one repeat across five packets. Confidence is self-reported low/medium/high; no numeric calibration is assumed. These are exact byte counts, not tokenizer estimates. Variance from model reasoning settings and packet order still matters.

## Why the new grid

The earlier pilot saw uneven small-model performance with indexed colors and other text representations. This is one interpretable hypothesis, not an alternate answer generator: use mnemonic color symbols, a perceptually fitted palette and a short summary of large connected same-color patches.

The code uses OpenCV's [CIE Lab conversion](https://docs.opencv.org/4.x/de/d25/imgproc_color_conversions.html) and [connected component statistics](https://docs.opencv.org/4.x/d3/dc0/group__imgproc__shape.html). Seed colors by median cut; deterministic Lloyd refinement in Lab for up to 12 iterations, then match area-sampled cells to the actual rounded RGB palette. Emit at most 420 cells, 12 colors, four 4-connected patches and 920 ASCII bytes. The patch coordinates are half-open cell edges and area in cells, not pixel or object bounding boxes. Color labels are nearest anchor approximations, not precise color names; fallback symbols preserve distinct colors mapped to the same anchor. No OCR, model, semantic captions, path names or source labels enter the payload.

Before inspecting the new source images, the algorithm was frozen at SHA-256 `3ed876fcb425fd2e1242052c4c70565b92f9af6e213a8e13ce7e04ae79e2e085`, after development on the old pilot only. Old real-case median metrics in `development.json`:

| Metric | Named grid | Same-size original quantizer | Original full palette |
| --- | ---: | ---: | ---: |
| Mean CIE76 error (lower better) | 2.161 | 2.231 | 2.241 |
| RGB MAE (lower better) | 4.275 | 3.938 | 3.772 |
| Strong neighbor-edge F1 (higher better) | .850 | .873 | .862 |
| Evidence bytes | 808 | not serialized | 731 |

The new grid improves one perceptual error metric but loses on RGB and edges. The original palette has more cells. Text comprehension is the untested hypothesis, not a demonstrated visual fidelity win. No tuning against the holdout labels or arms.

## Sources and reproduction

`sources.json` carries the source page, exact download URL, SHA-256, dimensions, rights metadata and available creator credit. Only CC0 or public-domain assets were selected, including U.S. government images and Met open access. USGS sources explicitly say Public Domain; NASA sources are NASA-owned under its [media usage guidance](https://www.nasa.gov/nasa-brand-center/images-and-media/). No third-party noncommercial benchmark assets were used. Source images are not redistributed in this folder: use the exact listed bytes from their rights-verified origin (some services may rate-limit, restrict download or change renditions; stop rather than retry through alternative hosts, and verify hashes). Official source materials are credited, not endorsements. Public photographs are evaluated only for visible pose, not identity; no face recognition.

`labels.json` and `sources.json` were fixed from visual inspection of downloaded sources only, before arm rendering. `frozen.json` also records the canonical PNG and RGB hashes and hashes for the representation implementations/normalizer. No extraneous image metadata survives canonicalization. PNG/JPEG or still GIF sources are display-oriented, composited onto white, downscaled to at most 320px and saved metadata-free. Source images are never reconstructed from the text.

From the repository root, using Pillow 13.0.0, NumPy 2.5.5, OpenCV 4.14.0 and installed BlindSight dependencies:

```sh
holdout=benchmark/visual-to-text-representations/holdout
# Place the exact approved source downloads in /tmp/raw as h01.src ... h20.src.
PYTHONPATH=. python "$holdout/prepare_holdout.py" /tmp/raw /tmp/holdout-images
PYTHONPATH=. python "$holdout/generate_holdout.py" --inputs /tmp/holdout-images --out /tmp/holdout-replay
PYTHONPATH=.:benchmark/visual-to-text-representations python "$holdout/development.py"
PYTHONPATH=. python -m pytest "$holdout/test_holdout.py" benchmark/visual-to-text-representations/test_pilot.py -q
```

The reproducible answer key, examples, measurements and packets were byte-identical on a second replay, as were the old pilot generation outputs. Full existing package suite: 1,430 passed, 13 existing warnings, plus 8 original/new pilot tests. The answer key must remain out of the evaluation context, as must this README, source metadata and examples.

## Evaluate

Send only each packet to a separate fresh model session, using the same model and effort for a five-packet run. Collect the untouched output JSON at `responses/<run>/packet-1.json` through `packet-5.json`. No labels, code, tools, internet, prior outputs, filenames, source URLs, other runs, or corrections. Do not rerun wrong answers. Record failed or malformed responses separately; do not silently impute or patch them. Score a complete run:

```sh
python "$holdout/score_holdout.py" responses/<run> --out /tmp/scores.json
```

The scorer rejects duplicate keys, missing/extra answers and invalid confidence/choices. Report raw per-arm counts on the 20 core cases, category counts (only four each), all control counts separately, confidence within each arm, and same-case wins/losses vs question only. It reports exact paired two-sided p-values descriptively; those are not the result of a preregistered multiplicity-adjusted significance test. One run per model/effort and 20 images cannot establish generalization. A useful next result must outperform no-evidence on multiple real categories and the strongest existing visual arm, not merely on controls or a subset; a weak/mixed signal warrants more research or rejection, not API integration.
