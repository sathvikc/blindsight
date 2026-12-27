"""Show the actual working RGB8 proxy and a selected descriptor value."""
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
from blindsight import extract, __version__
from blindsight.context import load_context

image = Path("ldem_4_uint.tif")
assert hashlib.sha256(image.read_bytes()).hexdigest() == (
    "e6668bec27fc9b8fbb02d198c7ddfb08eedeeb790167b494f95e6b34201da05e"
)
ctx = load_context(str(image), composite_alpha=True)
try:
    rgb = ctx.rgb
    assert rgb.shape == (720, 1440, 3)
    assert np.array_equal(rgb[..., 0], rgb[..., 1])
    assert np.array_equal(rgb[..., 0], rgb[..., 2])
    Image.fromarray(rgb).save("measured.png")
    print(f"Blindsight {__version__}")
    print(f"Gray levels: {len(np.unique(rgb[..., 0]))}")
    print(f"White pixels: {np.all(rgb == 255, axis=2).sum():,}")
finally:
    ctx.pil.close()
descriptor = extract(image.name, modules=["stats"])
stats = descriptor.get("stats").data
print("Brightness: " + stats["brightness"])
Path("descriptor.json").write_text(json.dumps(descriptor.to_json(), indent=2) + "\n")
