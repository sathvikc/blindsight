"""Publish a text-readable view of the measured markers and generated grids."""

import json
from pathlib import Path
import sys
from xml.sax.saxutils import escape

r = json.loads(Path(sys.argv[1]).read_text())["cases"]
parts = [
    '<svg xmlns="http://www.w3.org/2000/svg" width="600" height="236" viewBox="0 0 600 236" role="img" aria-labelledby="title desc">',
    '<title id="title">Two different grids; same reported geometry</title><desc id="desc">The right grid has a missing divider between the first two cells of the top row. Both produce the same four by four geometry and approximate outside box.</desc>',
    '<rect width="600" height="236" fill="white"/>',
    '<g font-family="system-ui,sans-serif" fill="#182235"><text x="20" y="24" font-size="17" font-weight="bold">A missing divider does not change the grid count</text>',
]
for i, k in enumerate(("intact", "merged-control")):
    item = r[k]["installations"]["base"]["geometry"][0]
    x = 18 if i == 0 else 318
    parts.append(
        f'<g transform="translate({x},51)"><text x="0" y="0" font-size="14">{escape("Complete" if i == 0 else "Top-left cells joined")}</text>'
    )
    for xx in (20, 70, 120, 170, 220):
        start = 50 if k == "merged-control" and xx == 70 else 20
        parts.append(f'<path d="M {xx} {start} V 140" stroke="#111" fill="none"/>')
    for yy in (20, 50, 80, 110, 140):
        parts.append(f'<path d="M 20 {yy} H 220" stroke="#111" fill="none"/>')
    x0, y0, x1, y1 = [n * s for n, s in zip(item["bbox"], (240, 160, 240, 160))]
    parts.append(
        f'<rect x="{x0:.2f}" y="{y0:.2f}" width="{x1 - x0:.2f}" height="{y1 - y0:.2f}" fill="none" stroke="#3c728d" stroke-dasharray="4 3"/>'
    )
    parts.append(
        f'<text x="20" y="166" font-size="13">Returned: {item["rows"]} rows × {item["cols"]} columns</text></g>'
    )
parts.extend(["</g>", "</svg>"])
Path(sys.argv[2]).write_text("\n".join(parts) + "\n")
