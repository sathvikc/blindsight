"""Freeze deterministic synthetic ambiguity/limit controls before measuring."""
import hashlib
import json
from pathlib import Path
import sys
from PIL import Image, ImageDraw

out = Path(sys.argv[1])
out.mkdir(exist_ok=True, parents=True)
sizes = [24, 40, 72, 104]

def save(im, name):
    f = out / (name + ".png")
    im.save(f)
    return {"file": f.name, "sha256": hashlib.sha256(f.read_bytes()).hexdigest()}

def centered(n):
    im = Image.new("RGB", (n, n), "white")
    d = ImageDraw.Draw(im)
    x = n // 2 - 7
    d.rectangle((x, x, x + 5, x + 13), fill="#1a5485")
    d.rectangle((x + 5, x + 4, x + 13, x + 7), fill="#a52c1a")
    d.rectangle((x + 10, x + 8, x + 13, x + 13), fill="#222222")
    return im

def stripes(n):
    im = Image.new("RGB", (n, n), "white")
    d = ImageDraw.Draw(im)
    for x in range(0, n, 8):
        d.rectangle((x, 0, x + 3, n - 1), fill="black")
    return im

records = []
for case, ns, maker, ref, expectation in [
    ("flat", sizes, lambda n: Image.new("RGB", (n, n), "white"),
     Image.new("RGB", (640, 420), "white"), "abstain"),
    ("stripes", sizes, stripes, stripes(640).crop((0, 0, 640, 420)), "abstain"),
    ("tiny", [6], centered, Image.new("RGB", (100, 100), "white"), "abstain"),
    ("nested", sizes, centered, Image.new("RGB", (640, 420), "white"), "abstain"),
]:
    if case == "tiny":
        ref.paste(maker(6), (30, 30))
    elif case == "nested":
        # Four calibrated templates have exactly the same center artwork
        # and successively larger white margins. Their valid footprints
        # overlap; neither cross-size witness should be chosen arbitrarily.
        ref.paste(maker(104), (100, 100))
    templates = {n: save(maker(n), f"control-{case}-{n}") for n in ns}
    records.append({"id": "control-" + case, "kind": "control",
                    "sizes": ns, "templates": templates,
                    "query_size": 72 if 72 in ns else 6,
                    "reference": save(ref, "control-" + case + "-reference"),
                    "expectation": expectation})
(out / "control-freeze.json").write_text(json.dumps(records, indent=2) + "\n")
