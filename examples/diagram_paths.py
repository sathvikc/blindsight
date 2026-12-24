"""Draw two original diagrams, change one stroke and query both rasters.

Run with PYTHONPATH=. python examples/diagram_paths.py NEW_DIRECTORY
or from an installed wheel. No OCR, model, Graphviz or download.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw

from blindsight import extract


def draw(path: Path, broken: bool) -> None:
    image = Image.new("RGB", (800, 360), "#ffffff")
    pen = ImageDraw.Draw(image)
    ink = "#172639"
    for i, (x, y) in enumerate([(110, 90), (400, 90), (690, 90), (690, 270)]):
        pen.rounded_rectangle(
            (x - 65, y - 32, x + 65, y + 32),
            radius=8,
            fill="#e5f6ff",
            outline=ink,
            width=3,
        )
        pen.text((x, y), f"Box {i}", anchor="mm", fill=ink)
    # The first and last boxes share a route around the middle box.
    pen.line([(110, 122), (110, 270), (625, 270)], ink, width=3)
    pen.polygon([(625, 270), (605, 261), (605, 279)], ink)
    pen.line([(690, 238), (690, 122)], ink, width=3)
    pen.polygon([(690, 122), (681, 142), (699, 142)], ink)
    if broken:
        pen.rectangle((370, 260, 385, 280), fill="white")
    image.save(path)


def main(root: Path):
    root.mkdir()
    for name in ("whole", "broken"):
        path = root / f"{name}.png"
        draw(path, broken=name == "broken")
        descriptor = extract(str(path), modules=["diagram"])
        print(descriptor.to_text())
        witness = descriptor.diagram_path(0, 2)
        print("Directed route #0 to #2, link indices", witness)
        assert witness == ([0, 1] if name == "whole" else None)
        assert descriptor.diagram_path(2, 0) is None
        assert descriptor.diagram_path(0, 1, directed=False) is None


if __name__ == "__main__":
    main(Path(sys.argv[1]))
