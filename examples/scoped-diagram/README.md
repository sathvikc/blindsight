# Follow a route inside a frame

These are the exact synthetic rasters produced by [scoped_diagram_paths.py](../scoped_diagram_paths.py). The same image is used twice: one uninterrupted path, then a gap in the first connecting stroke.

| Whole | Cut |
|---|---|
| ![Three outlined boxes linked by two arrows inside two rectangular frames](whole.png) | ![Same diagram with a small gap in the first connecting stroke](cut.png) |

From the checkout with the package installed:

```bash
python examples/scoped_diagram_paths.py demo-scopes
```

Use a new output directory. The script extracts both images and prints the actual route results. The generated rasters are 760×360 and contain no text, OCR, or learned detector input.

```text
whole
first to last: {'frames': [0, 1], 'links': [0, 1]}
second to last: {'frames': [0, 1], 'links': [1]}

cut
first to last: None
second to last: {'frames': [0, 1], 'links': [0]}
```

These are selected lines from the actual run of the example on 0.10.1; each image's full descriptor is printed in between. Link indices are local to each measured graph, so the remaining connection changes index after the cut.

The detector recovers visible stroke routes, not what the boxes mean. It is experimental: [frozen results](../../benchmark/scoped_diagrams/README.md) improved from 0/15 to 14/15 synthetic positive route answers, while recovering no additional positive answer on public sources. See [the geometry reference](../../docs/reference/geometry.md#follow-a-route-inside-a-frame-experimental) for coordinate and query contracts.
