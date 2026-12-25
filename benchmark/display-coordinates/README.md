# Display coordinates: exact pixel evidence

A photo viewer can be upright while the encoded raster is sideways. This is an explicit coordinate-frame feature, not a new detector. Native extraction remains the default.

## Results

| Input set | Native full / crop equal to display reference | Explicit display full / crop |
|---|---:|---:|
| Six real nonidentity camera JPEGs, six contributors | 0/6 · 0/6 | 6/6 · 6/6 |
| Eight inverse-encoded JPEGs | 1/8 · 1/8 | 8/8 · 8/8 |
| Eight inverse-encoded alpha PNGs | 1/8 · 1/8 | 8/8 · 8/8 |
| Eight inverse-encoded TIFFs | 8/8 · 8/8 | 8/8 · 8/8 |
| Missing tag and four grayscale key controls | 1/5 · 1/5 | 5/5 · 5/5 |
| Invalid-tag/animated controls | not evaluated for display | 5/5 refused |

35/35 valid inputs matched exact full and crop RGB hashes, sizes, crop boxes, notices, source metadata and actual visual module payloads against independently transformed static references. Native full and crop descriptors remained exactly equal to 0.21.0 on all 35; native crop pixel hashes also matched. All source RGB hidden by the transparency mask remained absent from the visual descriptors. Four grayscale controls include an unused 8-bit key. See [per-case results](results.json).

Real outcomes were exact for the independently sourced flower, architectural art, Flatiron building, public Japanese sign, memorial sign and crochet photo. Their EXIF tags were 6 or 8; the eight-direction tests are controlled variants, not eight naturally occurring phone orientations. Every real source was a different author. No natural recognition improvement or generalized camera distribution claim follows from this set. Source photographs are not redistributed.

The synthetic document's visible text includes ORDER 7391 and Total 82.15. Exact substring recovery was 2/8 native → 8/8 display for both JPEG and PNG, and 8/8 → 8/8 for TIFF (already decoder-oriented). QR value recovery was 24/24 both modes. These are correlated variants of one synthetic document; OCR still output stray words and punctuation. The [example](../../examples/display-coordinates/README.md) shows the actual text, not an idealized reconstruction.

Serial measured full extraction of the six large originals (all modules) had median 9.07 s native versus 11.84 s display (1.30×), within the frozen 2× gate. Other test processes were running for some samples; these are machine-specific illustrative timings, not a general speed benchmark. Display is an explicit extra full-resolution raster and can cost more memory. An isolated run on the 20 MP Japanese sign measured 10.11 s / 473,704 KiB Python-process peak RSS in native 0.21 and 15.22 s / 560,176 KiB in the display candidate (subprocess memory excluded). These are one-sample measurements, not a general speed or resource bound. The existing pixel and decoder caps still apply.

After the evaluator, a corrupt EXIF cache case was found: Pillow can emit a warning on opening a malformed JPEG but later return no tag. Display mode reparses raw JPEG/PNG EXIF metadata when available and refuses parser failures rather than declare an identity display. Valid frozen sources and their outputs were rechecked with the final implementation. The explicit static visual PIL copy drops source metadata after transforming pixels; the original decoded PIL object retains metadata. Region extraction releases the transformed full raster once the crop is taken.

## Replay

See [frozen protocol](PROTOCOL.md), [source inventory and hashes](manifest.json), [baseline raw output](baseline.jsonl.gz) and [candidate raw output](candidate.jsonl.gz). The raw module outputs include native recognition errors rather than substituting oracle text. The reference calculation uses integer mirror/transpose/rotation operations on decoded encoded pixels; JPEG reference construction strips only the EXIF segment without re-encoding.

In a separate working directory, install the baseline 0.21.0 and candidate wheels with the same dependencies and Tesseract; use Pillow 13.0.0, Python 3.12, OpenCV 4.14.0.94 and NumPy 2.5.5 for these receipts. Fetch the licensed original JPEGs and generate reference/control rasters:

```sh
python benchmark/display-coordinates/fetch.py /tmp/display-fixtures
python benchmark/display-coordinates/prepare.py /tmp/display-fixtures
OMP_THREAD_LIMIT=1 OPENBLAS_NUM_THREADS=1 python benchmark/display-coordinates/measure.py /tmp/display-fixtures baseline > /tmp/display-fixtures/baseline.jsonl
# switch to candidate environment, then:
OMP_THREAD_LIMIT=1 OPENBLAS_NUM_THREADS=1 python benchmark/display-coordinates/measure.py /tmp/display-fixtures candidate > /tmp/display-fixtures/candidate.jsonl
python benchmark/display-coordinates/verify.py /tmp/display-fixtures
```

The predeclared gate required exact real and controlled pixel/crop results, actual module parity, correct refusals and no default regressions. It passes. The generated evidence is not a recognition-accuracy benchmark. The supported 0.22.0 scope was still JPEG, PNG and single-page TIFF; later animation frames and other formats are refused when display coordinates are requested. See [0.22.1 IFD0 precision follow-up](IFD0-PRECISION.md) for explicit malformed metadata and BigTIFF refusals.
