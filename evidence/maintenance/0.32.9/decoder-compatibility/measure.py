"""Read the same files on each host. Install the wheel in that interpreter."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import warnings

import numpy as np
import PIL
from PIL import Image, features

import blindsight
from blindsight import extract
from blindsight.context import load_context
from generate import arrays, oriented


def measure(folder, temp):
    records = []
    original = arrays()
    modules = ["stats", "colors", "indexed_color"]
    for name, mode, compression, code in json.loads((folder / "files.json").read_text()):
        path = folder / name
        target = oriented(original[mode], code)
        with Image.open(path) as decoder:
            before = decoder.size
            with warnings.catch_warnings(record=True):
                decoder.load()
                after = decoder.size
                retained = decoder.getexif().get(274)
                decoder_exact = np.array_equal(np.asarray(decoder), target)
        rgb = target
        if mode == "gray16":
            gray = ((target.astype("uint32") + 128) // 257).astype("uint8")
            rgb = np.repeat(gray[:, :, None], 3, axis=-1)
        proxy = temp / "literal-expected.png"
        with Image.fromarray(rgb) as im:
            im.save(proxy)
        expected = extract(proxy, modules=modules).to_json()["modules"]
        outputs = {}
        for frame in ("native", "display"):
            try:
                ctx = load_context(path, composite_alpha=True, coordinate_frame=frame)
                with ctx.pil:
                    pixels_match = np.array_equal(ctx.rgb, rgb)
                desc = extract(path, modules=modules, coordinate_frame=frame).to_json()
                outputs[frame] = "exact" if pixels_match and desc["modules"] == expected else "returned-mismatch"
            except ValueError as exc:
                outputs[frame] = "refused: " + str(exc)
        records.append({
            "file": name, "mode": mode, "compression": compression, "orientation": code,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "before": before, "after": after, "decoder_postload_tag": retained,
            "decoder_pixels_exact": bool(decoder_exact), "public_outputs": outputs,
        })
    palettes = {}
    for depth in (2, 4):
        path = folder / f"palette-{depth}.png"
        with Image.open(path) as image:
            image.seek(1)
            sample = image.convert("RGBA").getpixel((14, 8))
        try:
            extract(path, modules=["stats"], frame_index=1)
            outcome = "unexpectedly accepted"
        except ValueError as exc:
            outcome = str(exc)
        palettes[depth] = {
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "seed_pixel": sample, "result": outcome,
        }
    return {
        "python": sys.version.split()[0], "pillow": PIL.__version__,
        "libtiff": features.version("libtiff"), "blindsight": blindsight.__version__,
        "files": records, "apng": palettes,
    }


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        print(json.dumps(measure(Path(sys.argv[1]), Path(temp)), indent=2))
