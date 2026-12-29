"""Verify the captured source, vector geometry and raster hashes before scoring."""
import hashlib
import json
from pathlib import Path

freeze = json.loads(Path("freeze.json").read_text())
checks = freeze["source_sha256"] | freeze["vector_sha256"] | {p: v["sha256"] for p, v in freeze["rasters"].items()}
# Only these synthetic controls are generated here; preserve the frozen plans.
from PIL import Image
im = Image.new("RGB", (320, 1), "white")
for x in range(0,320,2):
    im.putpixel((x,0),(0,0,255))
im.save("rasters/alternating.png")
Image.new("RGB",(1,1),(0,0,255)).save("rasters/single.png")
for filename, expected in checks.items():
    actual = hashlib.sha256(Path(filename).read_bytes()).hexdigest()
    if actual != expected:
        raise SystemExit(f"Frozen input changed: {filename}: {actual}; declare a fresh benchmark instead.")
print(f"Verified {len(checks)} frozen sources, raster and geometry files")
