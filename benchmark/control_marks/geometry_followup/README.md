# Stricter outline geometry (0.14.1)

Independent review found 25 wrong geometry outputs in four five-row scenes: isolated O/Q/D glyphs appeared as marked squares; adjacent grid cells appeared as empty and marked squares. The peer's exact images are reproducible using `prepare.py`. The patch measures all four near corners, rejects continuing corner strokes and buried exterior edges, and rejects circular outlines with variable outer radii. It cannot distinguish geometrically identical glyphs or decorative shapes from controls; it does not determine selection. Crossing marks may obscure the outer boundary and now abstain.

## Fresh frozen evaluation

| Source | Previous correct | Stricter correct | Stricter extra / wrong state |
|---|---:|---:|---:|
| 24 new synthetic positive scenes | 140/144 | 140/144 | 0 / 0 |
| Previously unused NPS blank page section | 16/16 | 16/16 | 0 / 0 |
| Previously unused NRCS blank page section | 6/8 | 6/8 | 0 / 0 |
| 48 new negative scenes | 78 extra in 13 scenes | 0 extra in 0 scenes | 0 / 0 |

The 48 negatives include 16 glyph scenes, 16 shared-border grid scenes, eight rotated-square scenes and eight ellipse scenes. All exact peer reproductions abstain. The positive synthetic result includes four ambiguous states; all 144 geometries were located. Two isolated/horizontal NRCS outlines remain undetected. Both additional public page sections are previously unused crops from the same US public-domain source PDFs used in the original trial, not independent sources or filled records. The original [source hashes and credits](../sources.json) apply, and the new manifest records each raster hash and source-defined truth. The original benchmark is regression only: 276/288 correct (279/288 previously), zero wrong states/extras, no detections across 29 negative scenes. The three previously reported square results on the CC0 genuine checkbox screenshot now abstain; all five squares on that screenshot are missed. The three normal circles in the other public radio screenshot remain correct; two grey circles remain ambiguous. The original synthetic positives retain 149/156. No retuning after new confirmation.

## Reproduce

Use the original trial environment and pinned sources (no source rasters committed). The exact development and confirmation splits, truth, scoring and sources were committed before the patch; the patch was frozen before reading the fresh confirmation results.

```sh
python benchmark/control_marks/geometry_followup/prepare.py --sources /tmp/control-sources --out /tmp/geometry-cases --manifest /tmp/geometry-manifest.json
cmp /tmp/geometry-manifest.json benchmark/control_marks/geometry_followup/manifest.json
python -m benchmark.control_marks.score --manifest benchmark/control_marks/geometry_followup/manifest.json --cases /tmp/geometry-cases --split confirm --out /tmp/geometry-confirm.json
```

Compare candidate payloads and scores (ignoring timing) to [confirm.jsonl](confirm.jsonl), prior implementation [previous.jsonl](previous.jsonl), and original [regression](reg2.jsonl). Baseline payloads are in confirm.jsonl and the original benchmark archive. [First](dev1.jsonl) and [second](dev2.jsonl) development attempts preserve candidate outputs. See [the frozen acceptance gate](PROTOCOL.md), [the manifest](manifest.json) and [the API contract](../../../docs/reference/control-marks.md). The earlier version's exact code is available at commit `2097ac992d4b139dd3f460e93b4ea5337bd7d391`.

Verification: 438 tests pass, including exact peer cases and explicit regressions for two lost crossing-stroke results at original and downscaled sizes. The 62 prior same-path extraction and pairwise outputs remain byte-exact; default module selection and runtime dependencies are unchanged. The generated demo still prints five expected interior-ink states.
