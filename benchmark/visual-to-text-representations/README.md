# What can a text-only model read from an image?

This pilot compares three model-free image encodings with a compact projection of BlindSight 0.27.0 JSON. Four packets are ready for independent text-only judging. A palette grid and palette-plus-JSON are the first candidates to examine because one retains color placement and the other also carries measured geometry. The edge grid is a third candidate for diagrams and high-contrast boundaries. Downstream accuracy was unmeasured when these packets were frozen. See the [first completed blind Astra Medium run](results/astra-6.3-medium/README.md) for the actual results, and [Luna/Terra Medium versus Low](results/luna-terra-efforts/README.md) for cheaper-model replication.

## Run the blind packets

Give each of four fresh sessions one complete packet and only its text. Disable tools, browsing, and attachments, and preserve spaces and newlines. Use the same model, settings, and instructions for the four sessions. Save the JSON responses as `packet-1.json` through `packet-4.json` in a separate scores directory. The files contain their own instructions. Keep this README, the branch link, the answer key, the source images, and examples out of the judge context.

| File | Items | Lines | Exact ASCII bytes |
|---|---:|---:|---:|
| [Packet 1](packets/packet-1.txt) | 16 | 441 | 16,960 |
| [Packet 2](packets/packet-2.txt) | 16 | 419 | 15,962 |
| [Packet 3](packets/packet-3.txt) | 16 | 409 | 16,463 |
| [Packet 4](packets/packet-4.txt) | 16 | 412 | 17,035 |

Fetch one path at a time through GitHub's file connector at the final commit, under `benchmark/visual-to-text-representations/packets/`. Read the full file or join consecutive 1-based line ranges in order with the exact line breaks. Each item is delimited by `---` lines around its evidence. Do not substitute a connector summary for the text.

```sh
python benchmark/visual-to-text-representations/score.py \
  /path/to/scores/packet-{1,2,3,4}.json
```

The [administrator's key](answer-key.json) maps local item numbers to case, arm, stratum, and correct letter. The scorer accepts any subset of packets, rejects duplicate or missing IDs, and reports counts and rates overall, by arm, stratum, and packet. It also reports same-case differences for JSON plus palette against each of its constituents, and scores the two negative controls separately. Each arm contributes 11 or 12 primary observations across all four packets. Four-choice uniform guessing would average 25 percent. Distractor plausibility and learned priors can differ from that reference. An overall winner on this pilot would still need confirmation on a larger, independent holdout.

Each session sees the same 16 case identities in a different order, once per session. A seeded stratified rotation gives each primary case four different arms out of five. Each packet has two or three items per primary arm. Distractors are shuffled, every packet has four correct answers at each letter, and each case uses every correct-letter position once. The same-case comparisons still span sessions. Report the model revision and per-arm counts alongside any results. Direct-image performance can be examined separately with the canonical rasters in a fresh vision session for context. This pilot contains no direct-image scores.

## Frozen inputs

The set contains 12 distinct published sources (10 photographs and two diagrams), two original drawings with controlled visible mouth shapes, a blank white raster, and a shuffled two-tone texture. Cases cover animals, objects, an actual visible human expression, visible human pose or clothing, mechanisms, and color. The mouth questions concern visible geometry and teeth. The public photographs include widely circulated images and the pool is small and intentionally curated. Results could reflect training familiarity, choice wording, prior knowledge, and the mix of subjects. The two synthetic drawings share a template and are a separate reporting stratum.

[Source attribution and rights](sources.json) gives the public page, exact downloaded URL, license, original hash and encoded dimensions, and selected crops. The alligator page credits its author as “Me” and its file history names the uploader as “Tartarus is a n00b.” In original-fixture preparation we use explicit display orientation, composite alpha on white, select the first JPEG rendition of the hash-pinned bicycle MPO, apply any recorded crop in display coordinates, limit the long side to 320 pixels, and serialize a metadata-free RGB PNG. The USDA photo's crop removes border text. The historical pulley illustration retains single-letter marks that do not name mechanisms. The [frozen record](frozen.json) fixes original and case metadata indirectly through manifest hashes and directly fixes canonical PNG and decoded RGB hashes. [Questions and labels](labels.json) were frozen with the assets before rendering. The freeze record SHA-256 is `34d986679a9f99e5af0bbc3a69c7b929391405673bfa2f0827735f08f1e2b054`.

The pilot uses non-OCR questions. The build only uses pixels for the three grid encoders. The JSON arm selects existing visual modules, excludes the source pathname and metadata, and uses neither OCR nor derived OCR layout, code decoding, or the Haar face detector. Existing OCR and layout would be appropriate comparators on a separately labeled reading task. Packet filenames and text carry no source filenames, URLs, captions, or correctness marks.

## Encodings and measured fidelity

| Arm | What it preserves | Payload bytes min / median / max |
|---|---|---:|
| Luminance ASCII | Box-sampled 8-bit luma in ten shades, with dark `@` and light space. Bars mark the row boundaries. | 822 / 855 / 889 |
| Canny edge grid | Gaussian smoothing, fixed 45/110 Canny thresholds, and a cell marked when at least two of its eight working samples are edge pixels. | 791 / 816 / 836 |
| Indexed RGB | Area-sampled square cells, at most 12 colors, Pillow median cut with two k-means refinement steps, and dithering off. One letter per cell. | 531 / 727 / 761 |
| BlindSight JSON | Existing stats, colors, regions, structure, and shapes in a compact projection with measured counts, named colors and bounded whole region records. | 426 / 688 / 776 |
| JSON plus indexed RGB | The identical JSON and RGB payloads concatenated. | 958 / 1,399 / 1,515 |

Both ASCII and edges assume a monospaced cell twice as tall as it is wide, so columns ÷ (2 × rows) approximates image width ÷ height. Indexed RGB uses logical square pixels, a dark-to-light letter assignment, exact sRGB hex values, and approximate color names from BlindSight. Each arm uses a fixed sample cap across its cases, under a shared 1,650-byte payload ceiling. Payload sizes are deliberately variable. The combined arm uses roughly twice the median bytes of palette or JSON alone, so report both the accuracy change and added cost if the blind trials favor it. The unprojected selected-module JSON has a median of 2,932 bytes without the source field. Byte counts include each representation's legend, with questions and options counted only in the packet totals. A generic bytes ÷ 4 heuristic gives roughly 4,000–4,260 tokens per packet, but repeated ASCII, palette runs and punctuation can tokenize very differently. No local model tokenizer supplied a measured count.

The indexed text decoded exactly to the 16 quantized RGB rasters. Median absolute channel error was 3.482 out of 255 against each area-sampled color grid before quantization. The ASCII ramp had a median decoded luma error of 6.648 out of 255 against its own area-sampled luma. Those errors exclude resolution loss. The edge pooling retained a median 94.73% of Canny-marked pixels on the 15 working rasters with any detected edges, including the shuffled control. A typical edge grid marked about 28% of its cells. Textures and weak or chroma-only boundaries remain difficult. A row-coordinate run encoding of the same binary mask used a median 285 bytes before its legend. This is a useful follow-up if the edge arm shows signal. It trades the immediate spatial layout for a list of coordinates and adds no new image evidence. Coordinate or vector contours merit a separate diagram-only comparison if simplified paths would answer specific geometry questions.

The [generated examples](examples.txt) show all three grids on the same three inputs. These are the first four generated body rows from one ASCII example.

```text
|------------------------------------------------|
|-------------------::--::::::::::---------------|
|-------------::::::::::::::::::::-:-------------|
|----------:::::::::::::::::::--======--+=-------|
```

Median time across the 16 cases in a single local pass on one CPU thread was about 2.03 ms to decode a canonical PNG, 0.32 ms for ASCII, 0.73 ms for edges, and 1.07 ms for indexed RGB. BlindSight extraction and the JSON projection took 41.34 ms including a separate native decode. These timings and [per-case fidelity](measurements.json) measure representation construction and transfer, with no human or model recognition scores. [Machine timing record](timings.json).

## Prior work and comparisons

- At this base, BlindSight already ships a 3×3 modal color grid, named regions and relationships, aggregate Canny statistics, measured contours, and opt-in diagrams. OCR supplies word boxes, and layout associates recognized text with regions. The existing design notes discuss token cost and alignment as reasons to favor symbolic geometry. The three prototypes preserve denser ordered raster evidence and reuse the library's visual measurements as a comparator. [Architecture at the pilot base](https://github.com/sathvikc/blindsight/blob/9008ee14ff5a614bba8c8083ad93ba74897b8838/docs/ARCHITECTURE.md) · [Design principles at the pilot base](https://github.com/sathvikc/blindsight/blob/9008ee14ff5a614bba8c8083ad93ba74897b8838/docs/design/PRINCIPLES.md).
- Chafa does glyph matching and terminal colors. At the same row and column dimensions on all 16 frozen rasters, Chafa 1.14.5 emitted median payloads of 760 UTF-8 bytes for ASCII, 2,241 for Braille, and 8,990 for 256-color half-blocks, of which 6,781 median bytes were terminal controls. These counts exclude pilot legends. ANSI encodes meaningful color in controls interpreted by a terminal, so those bytes are a transport cost for plain text. Braille carries subcell shape at a byte cost. The ASCII comparator uses a simpler tone ramp with explicit polarity. The sibling `ascii-image-converter` also ships grayscale ASCII, ANSI color and Braille, with font-dependent rendering. [Chafa](https://hpjansson.org/chafa/) · [Measured Chafa output](terminal-measurements.json) · [Chafa ASCII and Braille samples](terminal-examples.txt) · [ascii-image-converter](https://github.com/TheZoraiz/ascii-image-converter).
- Median cut with refinement and OpenCV Canny give practical classical baselines here. The original Pixelated Image Abstraction paper shows cases where superpixel and palette optimization preserve more detail than resize plus median cut. PixelBench also uses a separate SLIC and area-weighted clustering variant. Those are stronger baselines for a follow-up if the indexed grid shows downstream signal. Neither PIA implementation was run in this pilot. [Pillow quantization](https://pillow.readthedocs.io/en/stable/reference/Image.html#PIL.Image.Image.quantize) · [OpenCV Canny](https://docs.opencv.org/4.x/da/d22/tutorial_py_canny.html) · [Original PIA project](https://gfx.cs.princeton.edu/pubs/Gerstner_2012_PIA/index.php).
- ASCIIEval at ICLR 2026 evaluates four-choice recognition of curated, predominantly handmade ASCII art. Its leaderboard reports GPT-5 at 55.90% for text and 87.81% for rendered image input on those tasks. The dataset has a CC BY-NC 4.0 license. The pilot contains independently sourced photos and drawings. [ICLR proceedings](https://proceedings.iclr.cc/paper_files/paper/2026/hash/63f5c95b1e6364c42075f913d84ccb73-Abstract-Conference.html) · [Leaderboard and dataset terms](https://github.com/JiaQiSJTU/VisionInText).
- PixelBench gives text-only readers a palette and index grid with ten choices (10% chance). Its project reports 57.3% for GPT-6 Astra on the classical PIA-reduced source and 77.7% on Astra-reconstructed grids. GPT-5.6 Sol scored 32.3% on the classical source. These figures reflect the model, tasks and inputs of that experiment. [PixelBench project](https://haoquanzhang.github.io/pixelbench/).

## Reproduce

Use a checkout of this branch and the existing BlindSight dependencies. Evidence was generated with Python 3.12, Pillow 13.0.0, OpenCV headless 4.14.0.94 and NumPy 2.5.5. The prototype is CPU-only and runs offline against the checked-in inputs. The optional Chafa command uses an already provisioned 1.14.5 binary. Face detection and OCR remain outside the pilot. The runtime package, default registry and version were outside the change.

```sh
pilot=benchmark/visual-to-text-representations
PYTHONPATH=. python "$pilot/generate.py" --out /tmp/blindsight-text-pilot
diff -r "$pilot/packets" /tmp/blindsight-text-pilot/packets
diff "$pilot/answer-key.json" /tmp/blindsight-text-pilot/answer-key.json
diff "$pilot/measurements.json" /tmp/blindsight-text-pilot/measurements.json

# Optional. Download the original URLs from sources.json as <id>.src first.
PYTHONPATH=. python "$pilot/prepare.py" /path/to/originals /tmp/blindsight-text-inputs
PYTHONPATH=. python "$pilot/terminal_baseline.py" --out /tmp/blindsight-text-terminal

python -m pytest tests/ -q
PYTHONPATH=. python -m pytest "$pilot/test_pilot.py" -q
```

Proof on the reference environment covered orientation plus transparency, flat-color palette reconstruction, terminal-cell aspect ratio, blanks, source hashes, deterministic representations, packet balance and scoring validation. The 12 independently downloaded and verified original rasters regenerated the 16 canonical inputs and all artifacts byte for byte, excluding machine timing. The existing suite passed 1,430 tests with 13 warnings. The pilot suite passed six checks. Graphify was unavailable in this checkout.
