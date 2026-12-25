# Reading a known small label or line

**Decision: do not ship.** The two-scale OCR agreement rule reduced wrong
readings but did not meet the frozen real-image exactness and coverage gate.
BlindSight stays at 0.16.1. No new default, library option, model, language
download or runtime dependency.

This tested a caller-selected single-line crop, not automatic recognition of
all text in a scene. Eight unrelated public source images provide 52 positive
and eight text-free crops. Twelve controlled positive strings and four
negative controls are reported separately. Original byte hashes, exact crop
coordinates, licenses and literal annotations are in [freeze.json](freeze.json).
The [protocol](PROTOCOL.md) was committed before any OCR method ran.

## Real crop results

| Method | Exact / 52 | Wrong nonempty | Empty | False text / 8 negatives | Character error rate |
|---|---:|---:|---:|---:|---:|
| Current BlindSight OCR | 31 | 10 | 11 | 0 | 19.02% |
| Raw single-line PSM7 | 30 | 22 | 0 | 4 | 7.70% |
| Padded, unscaled PSM7 | 31 | 20 | 1 | 6 | 11.31% |
| 2x grayscale PSM7 | 36 | 15 | 1 | 5 | 8.03% |
| 3x grayscale PSM7 | 37 | 14 | 1 | 6 | 9.67% |
| Exact two-scale agreement, confidence gate | 33 | 3 | 16 | 0 | 34.10% |

Character error rate counts missing strings as deletions, not as correct.
For example, a one-character typo on a long label needs fewer edits than
abstaining, even though the complete returned label is wrong. The agreement
rule accepted 36/52 positive crops; 33/36 accepted strings were exactly
correct. This is selective precision, not 92% all-crop recognition accuracy.

| Source | Exact current / agreement / truth |
|---|---:|
| LibreOffice Writer screenshot | 6 / 5 / 7 |
| GIMP screenshot | 3 / 3 / 7 |
| Inkscape screenshot | 6 / 6 / 7 |
| NOAA chart | 6 / 8 / 8 |
| 1909 newspaper scan | 4 / 3 / 7 |
| Photographed nutrition facts | 0 / 1 / 7 |
| NPS painted sign | 6 / 7 / 8 |
| Faded postcard caption | 0 / 0 / 1 |

Six actual strings were newly exact, four previously exact strings became
abstentions or errors. Chart '1.2', label '94%' and sign 'ESTABLISHED' were
recovered. But both scales agreed on '289,' for visible '28g' (native
confidence 79/87) and '59' for visible '5g' (93/94); both also inserted a
space in 'PLEASE!'. Confidence and repeated agreement do not prove truth.
The faint postcard remained unreadable.

The candidate improved just two net exact strings (required five), produced
three wrong nonempty real positives (maximum two), and reached 63.46%
exact across all real positives (required 75%). These are three independent
failed release conditions. It reduced wrong outputs versus raw and padded
PSM7; zero false text on eight real negatives is encouraging but not a
general false-positive guarantee.

## Controlled cases and cost

| Method | Exact / 12 | Wrong nonempty | Empty | False text / 4 negatives | CER |
|---|---:|---:|---:|---:|---:|
| Current | 9 | 2 | 1 | 0 | 9.09% |
| Raw PSM7 | 7 | 5 | 0 | 2 | 10.10% |
| Padded PSM7 | 4 | 8 | 0 | 2 | 23.23% |
| 2x | 9 | 3 | 0 | 2 | 6.06% |
| 3x | 9 | 3 | 0 | 3 | 4.04% |
| Agreement | 8 | 1 | 3 | 0 | 24.24% |

Real current OCR median / p95 / max: 0.328 / 0.828 / 1.522 s (conditional
native passes). Two-scale agreement: 0.476 / 1.075 / 1.423 s (two calls,
5s timeout each; timing here sums native calls and excludes preprocessing,
not total end-to-end latency). Raw PSM7 median 0.187 s. This single machine
run is not a performance certification.

Environment: Python 3.12.16, OpenCV 4.14.0, Pillow 13.0.0, NumPy 2.3.5,
pytesseract 0.3.13, Tesseract 5.5.0, Linux. Each grader output records actual
native text, per-word confidence and pass-coordinate bounds; native pass
boxes are not transferred into the original image here.

## Reproduce

In a temporary source folder, run [download.py](download.py), which records
the original Wikimedia filenames and licenses. Then, from the repository:

```sh
python benchmark/ocr-line/freeze.py /tmp/sources /tmp/crops
git diff --exit-code -- benchmark/ocr-line/freeze.json
PYTHONPATH=. python benchmark/ocr-line/measure.py /tmp/crops /tmp/results.jsonl
```

Use the recorded original bytes, not newer images with the same name.
The freeze script must reproduce existing hashes; measurement rejects any
changed crop bytes. Full raw results are in
[part 1](results-1.jsonl), [part 2](results-2.jsonl),
[part 3](results-3.jsonl) and [part 4](results-4.jsonl).
