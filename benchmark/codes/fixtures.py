"""Generate deterministic decoder challenges. Never generate truth from a reader.

The extension and diagnostic cases reproduce the code subset of this project's
docs/research/probe.py at abcc147d6a7e43ae78adc7976231c76423435992.
"""
from __future__ import annotations

import hashlib
import json
import random
import sys
from pathlib import Path

import barcode
import cv2
import numpy as np
import qrcode
from barcode.writer import ImageWriter
from PIL import Image, ImageDraw, ImageFilter, ImageFont

EXAMPLES = Path(__file__).resolve().parents[2] / "examples/images"
KINDS = ("QR", "EAN-13", "Code 128")
# Change seed only for a *new* evaluation. Avoid leading zero (UPC-A ambiguity)
# and 978/979 (ISBN). Vary characters, lengths, check digits and aspect ratios.
SEEDS = {"first": 714942, "confirm": 839216}
PUBLIC = ("brick.png", "grass.png", "gravel.png", "coffee.png", "chelsea.png",
          "clock_motion.png", "rocket.jpg", "hubble_deep_field.jpg", "text.png", "horse.png")


def symbol(kind, value, size, tight=False):
    if kind == "QR":
        qr = qrcode.QRCode(box_size=size, border=0 if tight else 4)
        qr.add_data(value)
        return qr.make_image().convert("RGB"), (kind, value)
    obj = barcode.get("ean13" if kind == "EAN-13" else "code128",
                      value, writer=ImageWriter())
    spec = {"write_text": False, "dpi": size}
    if tight:
        spec["quiet_zone"] = .1
    return obj.render(spec), (kind, obj.get_fullcode())


def generate(root, assets, split):
    root.mkdir(parents=True, exist_ok=True)
    rows = {}
    rng = random.Random(SEEDS[split])
    noise = np.random.default_rng(SEEDS[split])

    def save(group, name, image, *labels):
        path = root / f"{name}.png"
        assert path.name not in rows
        image.save(path)
        rows[path.name] = dict(group=group, expected=labels,
                               sha256=hashlib.sha256(path.read_bytes()).hexdigest())

    def fresh(kind, size, tight=False):
        if kind == "EAN-13":
            value = str(rng.randrange(100000000000, 900000000000))
        else:
            n = rng.randint(4, 13 if kind == "Code 128" else 38)
            value = "".join(rng.choices("ABCDEFGHJKLMNPQRSTUVWXYZ0123456789-/", k=n))
        return symbol(kind, value, size, tight)

    for kind in KINDS:
        tag = kind.lower().replace(" ", "")
        for i in range(60):
            variant, density = divmod(i, 6)
            size = ([2, 3, 4, 5, 7, 10] if kind == "QR" else
                    [150, 200, 250, 300, 400, 600])[density]
            im, label = fresh(kind, size, variant == 5)
            if variant in (1, 2, 3):
                im = im.rotate([0, 90, 180, 12][variant], expand=True, fillcolor="white",
                               resample=Image.Resampling.BICUBIC)
            if variant == 4:
                im = im.filter(ImageFilter.GaussianBlur(1.25))
            if variant == 6:
                noisy = np.asarray(im) + noise.normal(0, 38, (im.height, im.width, 1))
                im = Image.fromarray(noisy.clip(0, 255).astype("uint8"))
            if variant in (7, 8):
                scale = .48 if variant == 7 else 1.65
                im = im.resize(tuple(round(x * scale) for x in im.size), Image.Resampling.LANCZOS)
            if variant == 9:
                im = im.crop((im.width // 4, 0, im.width, im.height))
            save("single", f"{tag}-{i:02}", im, label)
        for i in range(4):
            def make(fmt):
                return fresh(fmt, 6 if fmt == "QR" else 350)
            a, first = make(kind)
            b, second = (a, first) if i == 0 else make(kind if i == 1 else KINDS[(KINDS.index(kind)+i-1) % 3])
            im = Image.new("RGB", (max(a.width, b.width)+40, a.height+b.height+80), "white")
            im.paste(a, (20, 20))
            im.paste(b, (20, a.height+60))
            save("multi", f"pair-{tag}-{i}", im, first, second)

    truths = [r["expected"][0][1] for r in rows.values() if r["group"] == "single"]
    assert len(set(truths)) == 180
    for i in range(40):
        im = Image.new("L", (510, 210), 255)
        draw = ImageDraw.Draw(im)
        if i < 16:
            font = ImageFont.truetype("DejaVuSans.ttf", 16 + i)
            draw.text((10, 50), f"EAN {fresh('EAN-13', 200)[1][1]}\nQR | I1l O0  [Codes]", font=font, fill=0)
        elif i < 26:
            for x in range(0, 500, i-12):
                draw.line((x, 0, x, 200), fill=0, width=rng.randint(1, 4))
        elif i < 35:
            im = Image.fromarray(noise.integers(0, 256, (210, 510), dtype="uint8"))
        elif i < 39:
            for x in range(0, 500, 8):
                for y in range(0, 200, 8):
                    if rng.random() < .5:
                        draw.rectangle((x, y, x+7, y+7), fill=0)
        save("negative", f"negative-{i}", im)
    if split == "confirm":
        (root / "manifest.json").write_text(json.dumps(rows, indent=2) + "\n")
        return
    for name in PUBLIC:
        with Image.open(assets / name) as im:
            save("public", Path(name).stem, im)
    for kind in KINDS:
        for i in range(8):
            value = str(731000000000 + 937*i) if kind == "EAN-13" else f"SYN-{611+13*i}"
            im, label = symbol(kind, value, 2+i%4 if kind == "QR" else 150+50*(i%4))
            if i >= 4:
                im = im.transpose(Image.Transpose.ROTATE_90)
            save("extension", f"ext-{kind.replace(' ', '')}-{i}", im, label)
    for name, kind, value, size in (("qr", "QR", "FACT-5832", 7), ("smallqr", "QR", "FACT-5832", 2),
                                    ("ean", "EAN-13", "590123412345", 300), ("code128", "Code 128", "FACT-5832", 300)):
        im, label = symbol(kind, value, size)
        save("diagnostic", name, im, label)
        if name == "ean":
            save("diagnostic", "ean90", im.transpose(Image.Transpose.ROTATE_90), label)
    original = cv2.imread(str(EXAMPLES / "barcode.png"))
    for name, scale in (("sample", 1.), ("sample40", .4)):
        im = cv2.resize(original, None, fx=scale, fy=scale)
        save("diagnostic", name, Image.fromarray(cv2.cvtColor(im, cv2.COLOR_BGR2RGB)), ("EAN-13", "5901234123457"))
    for name in ("bar_chart", "price_table", "receipt", "app_ui"):
        save("control", name, Image.open(EXAMPLES / f"{name}.png"))
    save("control", "qr_code", Image.open(EXAMPLES / "qr_code.png"), ("QR", "https://sathvikc.github.io/lume-js/"))
    (root / "manifest.json").write_text(json.dumps(rows, indent=2) + "\n")


if __name__ == "__main__":
    generate(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
