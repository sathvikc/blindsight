"""Prepare fresh blank US government form renders and independent synthetics."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from PIL import Image, ImageDraw, ImageFont
import numpy as np

SOURCES = {
    "1040": ("https://www.irs.gov/pub/irs-prior/f1040--2025.pdf",
              "3d31c226df0d189ced80e039d01cf0f8820c1019681a0f0ca6264de277b7e982"),
    "1040sa": ("https://www.irs.gov/pub/irs-prior/f1040sa--2025.pdf",
                "c14acf3478f4c33f27ac6e8ecd9f94b6fb25b16745b341728bd27847d2ef56bb"),
}

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def prepare(folder):
    folder.mkdir(exist_ok=True, parents=True)
    rows = []
    def add(name, image, source, printed):
        path = folder / (name + ".png")
        image.save(path)
        rows.append(dict(id=name, size=list(image.size), mode=image.mode,
                         sha256=sha(path), source=source, printed=printed))
    for key, (url, digest) in SOURCES.items():
        pdf = folder / (key + ".pdf")
        if not pdf.exists():
            subprocess.run(["curl", "-fLsS", url, "-o", str(pdf)], check=True)
        assert sha(pdf) == digest, key
        prefix = folder / (key + "-render")
        subprocess.run(["pdftoppm", "-f", "1", "-l", "1", "-r", "130", "-singlefile", "-png", str(pdf), str(prefix)], check=True)
        with Image.open(prefix.with_suffix(".png")) as im:
            image = im.convert("RGB")
        words = ["1040", "2025"] if key == "1040" else ["SCHEDULE A", "Itemized Deductions"]
        add(key, image, dict(url=url, pdf_sha256=digest, page=1, dpi=130,
                             credit="United States Internal Revenue Service, blank 2025 federal tax form"), words)
        if key == "1040sa":
            add("1040sa-tilted", image.rotate(8, expand=True, fillcolor="white",
                 resample=Image.Resampling.BICUBIC), dict(parent=key, rotation=8), words)
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 46)
    for name, size, tilt, fg, bg, words in [
        ("rotated-light", (1660, 1073), 12, 14, 237,
         ["ARCHIVE INDEX", "BOX ALPHA", "PAGE 654"]),
        ("rotated-dark", (1453, 982), -11, 232, 24,
         ["SERVICE LOG", "QUEUE READY", "TASK 719"]),
        ("upright", (761, 477), 0, 2, 255, ["LAB RECORD", "REFERENCE 381"]),
    ]:
        image = Image.new("L", size, bg)
        draw = ImageDraw.Draw(image)
        for i, line in enumerate(words):
            draw.text((size[0] // 6, size[1] // 4 + i * 105), line, font=font, fill=fg)
        if tilt:
            image = image.rotate(tilt, expand=True, fillcolor=bg, resample=Image.Resampling.BICUBIC)
        add(name, image, dict(synthetic=True, angle=tilt), words)
    # A featureless negative; no private or downloaded photos.
    add("blank", Image.new("L", (853, 569), 241), dict(synthetic=True), [])
    # A ruled layout with no input from the prior performance set.
    image = Image.new("RGB", (900, 602), "white")
    d = ImageDraw.Draw(image)
    for x in (40, 450, 860):
        d.line((x, 40, x, 560), fill="black", width=4)
    for y in (40, 300, 560):
        d.line((40, y, 860, y), fill="black", width=4)
    words = ["ITEM", "COUNT", "PAPER", "257"]
    for (x, y), word in zip(((90, 100), (505, 100), (90, 360), (505, 360)), words):
        d.text((x, y), word, fill="black", font=font)
    add("ruled", image, dict(synthetic=True), words)
    return rows

if __name__ == "__main__":
    print(json.dumps(prepare(Path(sys.argv[1])), indent=2))
