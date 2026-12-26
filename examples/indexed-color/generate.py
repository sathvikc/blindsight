"""Create the small, authored three-color diagram used in the guide."""
from pathlib import Path
from PIL import Image

out = Path(__file__).with_name("simple.png")
im = Image.new("RGB", (31, 15), "#ffffff")
im.paste("#002b5c", (0, 0, 15, 15))
im.paste("#ff9933", (15, 0, 31, 7))
im.save(out)
