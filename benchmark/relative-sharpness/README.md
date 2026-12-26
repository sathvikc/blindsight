# Can matched regions reveal blur?

**Decision: no new API.** A standard contrast-normalized gradient measurement ranked the controlled blur edits better than our new candidate. Neither distinguishes blur from resampling and other changes reliably.

## What we tested

Nine licensed real inputs: three photographs (insect, clouds, bark), three document scans (handwriting, newspaper, woodcut), and three actual UI screenshots. Each contributed a fixed center region to three controlled edits: two Gaussian blur strengths and one horizontal motion filter. Every pixel outside that region stayed unchanged. The 27 pairs are interventions on real images, not independent camera captures.

On the same nine inputs we made 81 ambiguity controls, including brightness, contrast, noise, JPEG, resampling and translation. Some change genuine visible detail. They are controls for attributing a direction to blur, not labels that both images have equal sharpness. Three more controls contain a flat region, ramp or unrelated region.

The final two pairs are unresampled patches from photographs by Javier Pérez Montes, whose source captions specify no optical softness versus maximum softness. Matching coordinates were selected before scoring, by approximate visual translation. They are not calibrated local-focus truth. Both failed the preset correspondence test (correlations 0.892 and 0.929, threshold 0.94). An additional EDMF dataset was excluded: its publicly described exposure-varying/registered source pairs have no per-region direction labels in the inspected repository. No EDMF rasters were acquired or scored.

[Source credits, licenses, pinned hashes and author-label evidence](sources.json). The eleven source files had no exact URL, page or hash match in the 873 previously tracked benchmark paths. Only measurements and reconstruction scripts are committed, not the source images. [Protocol](PROTOCOL.md) specifies the fixed scores, thresholds, inputs and decision gate before measurement.

## Results

All scalar comparisons use the same 8px-trimmed interior, and a fixed 1.2 ratio threshold. "Gated" adds the same correlation, texture, brightness, contrast and highpass compatibility checks to each scalar. Counts are pairs, not independent samples.

| Method | Correct blur raw / gated (27) | Confound directions raw / gated (81) | Flat/ramp/unrelated directions raw / gated (3) |
| --- | ---: | ---: | ---: |
| Laplacian variance | 27 / 15 | 39 / 19 | 0 / 0 |
| Tenengrad | 27 / 15 | 34 / 14 | 1 / 0 |
| Brenner | 27 / 15 | 34 / 14 | 1 / 0 |
| Normalized Laplacian | 27 / 15 | 26 / 15 | 1 / 0 |
| Normalized Tenengrad | 27 / 15 | 18 / 8 | 1 / 0 |
| Normalized Brenner | 27 / 15 | 18 / 8 | 1 / 0 |
| Existing Structure edge ratio | 23 / 13 | 23 / 9 | 1 / 0 |
| Candidate fine/coarse gradient + tile agreement | — / 13 | — / 8 | — / 0 |

No method reversed an intervention; the remaining positives abstained. The candidate recovered 3/9 photo, 3/9 document and 7/9 UI pairs, versus 3/9, 3/9 and 9/9 for gated normalized Tenengrad. Across intervention types the candidate recovered 5/9 mild Gaussian, 5/9 stronger Gaussian and 3/9 motion. Twelve positives failed the shared flat-region highpass compatibility check (blur itself changes residuals); two more failed the candidate tile gate. The candidate and gated normalized Tenengrad returned exactly the same eight confound directions: six down/up resizes and two combined blur-plus-noise pairs.

**Protocol erratum (independent review):** The frozen protocol specifies abstention at a zero scalar score, but the implemented ratio returns a direction when exactly one score is zero. Five existing Structure edge-ratio rows are affected: two controlled blur, one blur-plus-noise confound, and both native optical-setting pairs. Applying strict either-zero abstention to the archived scores changes raw/gated correct blur counts from 23/13 to 21/13, confound directions from 23/9 to 22/8, and native directions from 2/0 to 0/0. Flat/ramp/unrelated counts stay 1/0. The table above retains the actual frozen run. The candidate and six continuous scalar methods are unaffected, and the rejection is unchanged. No frozen code, protocol, inputs or results were changed.

The candidate misses the preregistered 80% recall, <=5% ambiguity direction and >=10 percentage-point baseline improvement gates; we also lack the two matched independent native optical source families required for a runtime API. The candidate's median local gate and scoring time was 4.26ms on this machine, excluding acquisition, image decoding, and existing API work; no speed ranking is claimed.

Existing `compare_images` compared all 27 controlled edit pairs and returned no changed regions for 19. It intentionally measures salient residual geometry, not optical sharpness. The current crop, retention and map operations establish coordinates or visibility, not matched acquisition or equal sampling.

## What can be measured today?

When a caller independently knows the patches represent the same native grid, acquisition is controlled, and texture is sufficient, a conventional contrast-normalized gradient-energy comparison can describe relative fine-frequency evidence. This does not need a BlindSight API.

In a separate optional OpenCV/NumPy environment, for example:

```python
def gradient_energy(rgb):
    # Already independently matched RGB samples, with enough texture.
    g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype("float32")[8:-8, 8:-8]
    if g.size == 0 or g.var() < 16:
        return None
    dx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3, scale=0.125)
    dy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3, scale=0.125)
    return float((dx * dx + dy * dy).mean() / g.var())
```

Report both measured values and their ratio if defined; don't treat a ratio as a verdict or confidence. The example variance check is a minimal guard, not the study's full gate. If the patches or acquisition aren't independently known to be comparable, refrain from attributing differences. Noise, sharpening, scaling and compression can change this value; interpolation itself changes measured spatial frequencies. No semantic focus, blur cause, identity, provenance or general quality score follows.

Background: [Pertuz, Puig and Garcia (2013), Analysis of focus measure operators for shape-from-focus](https://doi.org/10.1016/j.patcog.2012.11.011).

## Reproduce

Use the repository's Python environment with optional OpenCV 4.14.0, Pillow 13.0.0 and NumPy 2.3.5. From the repository root:

```sh
cd benchmark/relative-sharpness
python download.py /tmp/sharp-raw
python freeze.py /tmp/sharp-raw /tmp/sharp-fixtures
gzip -dc freeze.json.gz | cmp - freeze.json
python measure.py /tmp/sharp-fixtures results.json
```

The recorded results are in `results.json.gz`, including all scores, decisions, gate reasons and per-case timing. Numerical measurements depend on the pinned environment; elapsed time is not expected to reproduce. See `verification.json` for test, installed transport, archive and wheel parity. No package version, default behavior or runtime dependency changed.
