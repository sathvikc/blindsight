# Does JSON plus the indexed-color grid help?

This study tests the shipped 0.31.3 behavior, not an experimental replacement encoder. The default JSON is the complete measured descriptor (compact serialization, neutral source label); indexed color is its existing opt-in module's exact text body. The combined arm concatenates these two unchanged outputs. The question-only arm supplies no measurements. See [protocol](PROTOCOL.md).

## Result: do not send both by default

**The predeclared gate failed on the complete Luna run. Terra is incomplete.** Combining evidence did not improve the observed answers enough to justify the extra bytes. Keep JSON as the default; offer indexed color separately when a coarse color/shape grid could help. Do not claim combined evidence is more accurate or make it an automatic output.

Four fresh GPT-6 Luna Low and four GPT-6.1 Terra Low native sessions ran in order, one at a time, with the same fixed four-arm rotation. All four Luna finals and three Terra finals contained 20 valid responses each. Terra's fourth judge explicitly returned "Transport output was truncated, so the full packet was not available." The raw failure is retained; no retry, substitution, repaired responses, or partial reconstruction. Complete matched Luna is the confirmatory result. Terra's observations below are descriptive only; each arm misses a different four real cases, so the 12-case counts are not an equal-source head-to-head comparison. The pairwise Terra comparisons each share only eight real cases.

| Format | Luna correct / 16 (attempted precision) | Terra observed correct / 12 (attempted precision; incomplete) |
| --- | ---: | ---: |
| Question only | 0 (0 attempts) | 0 (0 attempts) |
| Default JSON | 5 (5/5) | 4 (4/4) |
| Indexed | 4 (4/5) | 3 (3/3) |
| Combined | 4 (4/5) | 4 (4/4) |

On Luna, combined gained three cases over JSON and lost four; against indexed alone it gained one and lost one. JSON answered 5 of 16, all correctly; indexed and combined answered 5 each, with one error each. All remaining real responses abstained. Question-only never attempted an answer under the explicit no-guess instruction; it measures answerability in this prompt, not forced-choice guessing from prior knowledge.

| Category | Luna correct JSON / indexed / combined (4 per arm) | Terra observed JSON / indexed / combined (3 per arm, incomplete) |
| --- | ---: | ---: |
| Diagram/chart | 3 / 0 / 1 | 2 / 1 / 2 |
| Layout | 1 / 1 / 1 | 1 / 1 / 1 |
| Object | 0 / 2 / 2 | 0 / 0 / 0 |
| Spatial artwork | 1 / 1 / 0 | 1 / 1 / 1 |

For Luna, indexed recovered two object-shape questions that JSON did not answer; the combined arm recovered the same two but lost some diagram/spatial answers. There is no evidence that adding the grid preserves all JSON answers or that one successful case establishes a general advantage. No arm had a high-confidence wrong real **attempted** answer; confidence on abstentions is recorded separately and the small self-report bins are not probability calibration.

Terra's eight shared real cases had combined vs JSON 1 win / 2 losses; combined vs indexed 1 win / 0 losses. These are incomplete descriptive pairs and are not used to certify the gate. Luna controls: question-only 2/4, JSON 4/4, indexed 4/4, combined 3/4. Both unknowable controls were scored as explicit abstention or the designated not-discernible choice in each Luna arm. The remaining observed Terra controls were 2/3, 3/3, 3/3, 3/3 respectively, but control availability differs by arm. See [complete score and same-case IDs](results/summary.json), [transport configuration](results/transports.json), and [raw finals](results/).

The combined format adds a median 728.5 bytes per case over JSON (indexed body plus two newlines). Its median total is 18.4% larger than JSON and 6.34 times the indexed body median. The complete Luna result is one fewer correct case than JSON and identical to indexed; this does not meet the pre-frozen requirement of at least two net gains over both single-format arms on both models, spread over categories. No automatic combined format is warranted. The smaller indexed body may be a cheaper targeted diagnostic for shape/color placement, but functionality and evidence quality vary by question; actual model-token costs remain unknown.

## Inputs and cost

Sixteen distinct real published images: four diagram/chart images, four screen layouts, four actual museum photographs of objects, and four still-life artworks for spatial relations. Two visible authored controls and two deliberately unknowable controls are separate from the real denominator. We asked visible, specific questions after inspecting source/canonical images—not based on descriptors. Inputs are public Commons CC0/CC BY/CC BY-SA files or CC0 Cleveland Museum of Art Open Access images, with exact credits, rights metadata, and source/raster hashes in [cases.json](cases.json). Sources and canonical hashes differ from the earlier studies; some organizations and image families repeat. The convenience sample is small; four vessel photographs and four still-life artworks are not a representative object/scene benchmark. No raw source image bytes are redistributed. Source artwork metadata and the gold key were withheld during judging. Text present in the raster may be measured by OCR; the actual source filename/path is not included. We excluded unrelated/private-looking screenshot material, sources without a clear visible question, and redundant or indistinct candidates before rendering evidence.

The Commons search index was unavailable (cirrussearch-too-busy-error); direct category listings supplied diagrams and screens. Museum Open Access records supplied the two other strata with explicit CC0 fields. Canonical images are EXIF-display-oriented, flattened on white, metadata-free, still RGB PNGs with a maximum 640px long side. This does not measure all native-size image behavior.

| Format | Real-case median UTF-8 bytes |
| --- | ---: |
| Question only | 0 |
| Default JSON | 3,889 |
| Indexed-color body | 726.5 |
| Combined | 4,603.5 |

Actual relevant tokenizer counts are unavailable. These are visual-payload bytes only, excluding the matched question/choice and delivery wrapper. JSON is much larger than the previous compact research projection; results across studies are not directly comparable. Per-case exact bytes and SHA256 are in [measurements.json](measurements.json). No token-cost or general recognition claim follows.

## Reproduce

Install the exact trusted evolution commit 4e4a0aa609e7b9daabd50ecfc1be99fcdbac3be9 (0.31.3) separately from this research checkout. Use the recorded versions: Pillow 13.0.0, NumPy 2.5.5, OpenCV 4.14.0, pytesseract 0.3.13, Tesseract 5.5.0. No product change or new mandatory dependency. From this research directory:

```sh
python download.py /tmp/combined-source
python generate.py /tmp/combined-source /tmp/combined-work /tmp/combined-replay
for p in packets/packet-*.txt; do cmp "$p" "/tmp/combined-replay/${p##*/}"; done
for f in answer-key.json assignments.json measurements.json versions.json; do
    cmp "$f" "/tmp/combined-replay/$f"
done
python score.py
```

The pre-judge commit 570ccdcf1134289ca106ca63b77f94775ed33447 and [seal](seal.json) contain the frozen anonymous packets and hashes but not materialized source/answer labels. No model result is claimed by that checkpoint. All eleven sealed artifacts were validated after the final judge and before scoring. A fresh full 20-case generation reproduced all four packets, assignments, gold, measurements and version JSON byte-for-byte. Model prompts and raw finals are kept separately. Independent transport verification proves the designated GitHub packet fragments matched the local bytes; collaboration does not expose an independent judge tool-history attestation.

**Regression check:** the unchanged research-branch source and original pilot suite passed 1,435 tests (1 skipped, 13 warnings; 90.52 seconds). This commit adds only files in this study folder; the approved 0.31.3 evolution runtime used for evidence is untouched, and all earlier research artifacts retain their original bytes.
