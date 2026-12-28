"""Draw stored, expected and actual pixel arrays for the example refusal."""
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from blindsight import extract
from generate import arrays, oriented


def draw(path, out):
    expected = oriented(arrays()["gray16"], 6)
    with Image.open(path / "gray16-raw-6.tif") as image:
        actual = np.asarray(image).copy()
    assert not np.array_equal(actual, expected), "use the documented Pillow 13.0.0 build"
    try:
        extract(path / "gray16-raw-6.tif", modules=["stats"])
    except ValueError as refusal:
        assert "cannot verify decoder-applied TIFF orientation" in str(refusal)
    else:
        raise AssertionError("the descriptor did not refuse the unverified frame")
    canvas = Image.new("RGB", (660, 300), "white")
    pen = ImageDraw.Draw(canvas)
    title = ImageFont.truetype("DejaVuSans.ttf", 19)
    font = ImageFont.truetype("DejaVuSans.ttf", 14)
    pen.text((16, 12), "Same TIFF: a 90° turn changes which pixel is at a coordinate", font=title, fill="black")
    for x, label, a in zip(
        (16, 238, 455), ("Stored samples", "Expected orientation", "Pillow 13 decoded"),
        (arrays()["gray16"], expected, actual),
    ):
        pen.text((x, 56), label, font=font, fill="black")
        gray = ((a.astype("uint32") + 128) // 257).astype("uint8")
        im = Image.fromarray(gray)
        im = im.resize((im.width * 9, im.height * 9), Image.Resampling.NEAREST)
        canvas.paste(im, (x, 88))
        pen.rectangle((x - 1, 87, x + im.width, 88 + im.height), outline="#888888")
        pen.text((x, 242), f"{a.shape[1]} × {a.shape[0]} pixels", font=font, fill="black")
    pen.text((16, 274), "Blindsight refused this decoded frame. It did not return a measurement.", font=font, fill="#222222")
    canvas.save(out)


if __name__ == "__main__":
    draw(Path(sys.argv[1]), Path(sys.argv[2]))
