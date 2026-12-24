"""Generate the deskew cases locally. No downloads, EXIF or image distribution."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def fixtures(folder: Path) -> list[dict]:
    folder.mkdir(exist_ok=True, parents=True)
    rows = []
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 36)

    def add(name, image, words=()):
        path = folder / (name + ".png")
        image.save(path)
        rows.append(dict(id=name, size=image.size, mode=image.mode,
                         expected=list(words), sha256=hashlib.sha256(path.read_bytes()).hexdigest()))

    for name, tilt, fg, bg, words in [
        ("dispatch", 11, 8, 246, ("DELIVERY PLAN", "MORNING ROUTE", "BAY 249")),
        ("terminal", -13, 235, 19, ("BUILD STATUS", "TESTS PASSED", "READY 806")),
        ("upright", 0, 4, 255, ("LIBRARY HOURS", "FRIDAY ONLY", "LEVEL 317")),
    ]:
        image = Image.new("L", (847, 386), bg)
        draw = ImageDraw.Draw(image)
        for i, line in enumerate(words):
            draw.text((115, 73 + i * 78), line, font=font, fill=fg)
        if tilt:
            image = image.rotate(tilt, expand=True, fillcolor=bg, resample=Image.Resampling.BICUBIC)
        add(name, image.convert("RGB") if tilt >= 0 else image, words)

    add("blank", Image.new("L", (973, 713), 219))
    # Non-text negative controls. One exceeds the working-side limit.
    y, x = np.ogrid[:984, :1673]
    dusk = np.where((x + 2*y) % 439 < 176, 43, 157)
    add("stripes", Image.fromarray(dusk.astype(np.uint8)))
    rng = np.random.default_rng(6043179)
    y, x = np.ogrid[:883, :1229]
    surface = 115 + 41*np.sin(x/108) + 37*np.cos(y/85) + rng.normal(0, 10, (883, 1229))
    add("texture", Image.fromarray(surface.clip(0, 255).astype(np.uint8)).convert("RGB"))
    return rows


if __name__ == "__main__":
    print(json.dumps(fixtures(Path(sys.argv[1])), indent=2))
