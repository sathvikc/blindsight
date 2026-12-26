# Known-size patch search in browser screenshots

**Decision: use the current API with calibrated templates. Do not add a multiscale detector.** A UI or asset QA tool can check the same rendered appearance at several known sizes without changing Blindsight. Resizing one screenshot crop is not equivalent to rendering the original asset at that size.

The older [transformed-occurrence study](../transformed-occurrences/README.md) failed on open-ended scale and quarter-turn recovery. This narrower study uses four **known** square pixel sizes (24, 40, 72 and 104). It asks whether a developer who possesses the original asset can reliably find its raster appearances in a browser capture, not whether a detector can recognize arbitrary objects.

## Measured results

Six independent visual-asset families, five complete placements per family (30 total, 24 not at the 72px query size), in actual Chrome 156.0.8078.4 renders of researcher-controlled pages. Six additional negative pages, six cross-family negatives, and six JPEG q92 renders of the exact same positive layouts. This is **controlled placement of real authored assets**, not naturally occurring third-party site screenshots. There are three color illustrations, two UI icons and one diagram-style symbol, not a corpus of natural diagrams or photographs.

| Method | Lossless non-72px / 24 | All lossless / 30 | JPEG non-72px / 24 | All JPEG / 30 | Unmatched non-control returns |
|---|---:|---:|---:|---:|---:|
| Existing same-scale | 0 | 6 | 0 | 5 | 0 |
| Strict single locator | 0 | 1 | 0 | 0 | 0 |
| Pillow-resized query + existing finder | 12 | 18 | 7 | 12 | 0 |
| OpenCV-resized query + independent RGB SQDIFF | 15 | 21 | 8 | 13 | 0 |
| Calibrated templates + existing finder | 24 | 30 | 19 | 24 | 0 |
| Calibrated templates + independent RGB SQDIFF | 24 | 30 | 19 | 24 | 0 |

The existing same-scale and strict locator solve different problems; this is not a claim that they fail at their own tasks. The strict locator's only successful map was also within 0.5px of the lossless Noto 72px box (full normalized quadrilateral preserved). All other methods are graded at exact half-open pixel edges.

| Source | Existing + resized / 5 | Independent + resized / 5 | Either calibrated lossless / 5 | Either calibrated JPEG / 5 |
|---|---:|---:|---:|---:|
| Twemoji palette | 5 | 5 | 5 | 4 |
| Noto rocket | 4 | 4 | 5 | 0 |
| OpenMoji butterfly | 3 | 3 | 5 | 5 |
| Bootstrap cloud | 1 | 2 | 5 | 5 |
| Material settings | 4 | 4 | 5 | 5 |
| Tabler hierarchy | 1 | 3 | 5 | 5 |

All five Noto JPEG appearances were missed; the smallest Twemoji appearance was also missed. Neither calibrated method returned extra boxes on the 12 real-asset negative/cross-family pages or on the six positive JPEG pages. The separately placed 58px source instances were deliberately outside the requested sizes; no method returned them. A source identity or absence claim does not follow: changed backgrounds, subpixel placement, compressed pixels and unsupported sizes can all invalidate an appearance witness.

Both calibrated compositions refused all four synthetic controls: flat, dense repeating stripes, below-minimum 6px template, and overlapping calibrated footprints at different sizes. The last uses deliberately distinct white margins around the same central artwork, not a true scaled rendering; standalone same-scale and Pillow-resized search returned one valid 72px candidate, which is not a false object detection. Cross-size overlap is a list ambiguity, not a reason to invalidate standalone evidence.

Median / maximum wall-clock times across 24 non-control requests, one host, OpenCV one thread: same-scale 51/131ms; strict locator 75/189ms; Pillow resize/public 162/248ms; OpenCV resize/SQDIFF 115/230ms; calibrated/public 159/192ms; calibrated/SQDIFF 111/131ms. These include template/reference decode and temporary resized image writes when applicable, but **exclude template preparation, browser startup/rendering, input acquisition and scoring**. The calibrated independent baseline is faster on this input set and exactly equal on measured outcomes. We do not claim a new search or speed improvement. One capture per layout, source-correlated outcomes, no randomized population inference.

## Practical recipe

Capture or render separate opaque templates of the icon at each known pixel size, using the same background and rendering conditions as the screenshot. Use the original asset, not a resized screenshot crop. Each template must independently meet the current same-scale contract. The extra preparation is a real requirement and the source asset may not be available.

```python
from blindsight import find_occurrences

candidates = []
for size in (24, 40, 72, 104):
    result = find_occurrences(f"template-{size}.png", "screen.png")
    if result["status"] == "abstain":
        raise ValueError(f"{size}px: {result['reason']}")
    for match in result["matches"]:
        x0, y0, x1, y1 = match["box_pixels"]
        if any(min(x1, b[2]) > max(x0, b[0]) and
               min(y1, b[3]) > max(y0, b[1]) for b in candidates):
            raise ValueError("overlapping size witnesses")
        candidates.append([x0, y0, x1, y1])
        if len(candidates) > 128:
            raise ValueError("combined result cap")
print(candidates)
```

Use the same bounded size list each time. Any detected cross-size overlap or constituent abstention invalidates the aggregate, not the independent match. Empty output is not proof that an icon is absent; this is a practical composition of measured local appearances. The ordinary Python, CLI and MCP interfaces are unchanged. An API that only glues together these existing calls would add surface without improving evidence.

## Reproduce

Pinned source URLs, rights, credits, hashes, screenshot/template hashes and DOM box truth are in [sources.json](sources.json) and [freeze.json](freeze.json). No third-party originals or screenshots are redistributed, including modified OpenMoji graphics (CC-BY-SA-4.0). See the source-specific license paths in the manifest: Twemoji graphics CC-BY-4.0, Noto SVG Apache-2.0, OpenMoji graphics CC-BY-SA-4.0, Bootstrap MIT, Material Apache-2.0, Tabler MIT. The two Noto assets come from an earlier pinned release with an explicit SVG image license. This study does not use fonts or flag artwork.

[Protocol](PROTOCOL.md) and scripts were hashed before running the first matcher. No threshold or case was changed after measurement. Python 3.12.16, Pillow 13.0.0, NumPy 2.5.5, OpenCV 4.14.0; native Chrome for Testing headless shell 156.0.8078.4, Playwright 1.64.1; viewport 640×420 DPR1, sandboxed browser with network requests blocked during capture. Install the repository's existing dependencies and use an explicitly installed browser/Playwright (research only).

```sh
python benchmark/explicit-scale-occurrences/download.py /tmp/assets
node benchmark/explicit-scale-occurrences/capture.cjs /tmp/assets /tmp/rasters /path/to/playwright /path/to/chrome-headless-shell
python benchmark/explicit-scale-occurrences/controls.py /tmp/rasters
python benchmark/explicit-scale-occurrences/measure.py /tmp/rasters /tmp/results.jsonl
```

The matcher rejects any template/reference hash mismatch against the pre-measurement frozen manifest. Do not silently regenerate truth if your browser or source differs. Raw observations (including per-size candidates, abstentions, all errors, timing and locator evidence): [1](results-1.jsonl), [2](results-2.jsonl), [3](results-3.jsonl), [4](results-4.jsonl), [5](results-5.jsonl), [6](results-6.jsonl), [7](results-7.jsonl).

No runtime, package version or default behavior change.

The capture manifest reproduced byte-for-byte in a fresh browser run. All 1,434 existing tests passed (13 existing warnings); all 46 baseline/research wheel members, including 40 runtime records, are byte-identical. The freshly installed package returned identical Python/CLI results for 52 selected frozen template/reference pairs and identical MCP JSON/structured results for 104 actual stdio calls (52 strict schema validations). See [verification](verification.json) and [installed check](verify_installed.py). The original runtime, defaults, historical fixtures, and prior benchmark archives were not edited.
