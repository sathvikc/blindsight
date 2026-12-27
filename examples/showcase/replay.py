"""Recreate the small licensed previews and actual descriptor excerpts for SHOWCASE.md.

Run against the installed 0.31.3 package, from outside this source checkout.
Supply the exact originals named in SOURCES.md; this script never downloads.
"""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
from tempfile import TemporaryDirectory

import cv2
import numpy as np
from PIL import Image, ImageOps
import PIL
from blindsight import __version__, compare_images, locate_image, measure_region_retention
from blindsight.modules.indexed_color import render

HERE = Path(__file__).resolve().parent
BENCH = HERE.parent.parent / "benchmark"
SOURCE = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
OUT.mkdir(parents=True, exist_ok=True)
CLI = Path(sys.executable).with_name("blindsight")
assert __version__ == "0.31.3"


def read_json(path):
    return json.loads(path.read_text())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def original(name, expected):
    path = SOURCE / name
    assert sha(path.read_bytes()) == expected, name
    return path


def descriptor(path, *args):
    return json.loads(subprocess.check_output([str(CLI), str(path), *args, "-f", "json"]))


def preview(image, name):
    image = image.convert("RGB")
    image.thumbnail((360, 300), Image.Resampling.LANCZOS)
    image.save(OUT / name, "JPEG", quality=84, optimize=True)


def color_grid(data, name):
    palette = {item["code"]: item["hex"] for item in data["palette"]}
    grid = Image.new("RGB", (data["width"], data["height"]))
    grid.putdata([tuple(bytes.fromhex(palette[c][1:])) for row in data["grid"] for c in row])
    grid.resize((grid.width * 10, grid.height * 10), Image.Resampling.NEAREST).save(OUT / name)


receipt = {"runtime": __version__, "versions": {"Pillow": PIL.__version__, "numpy": np.__version__,
            "OpenCV": cv2.__version__}, "cases": {}}
results = receipt["cases"]

# Both grids use exact shipped module output.
simple = HERE.parent / "indexed-color" / "simple.png"
indexed = read_json(BENCH / "indexed-color" / "manifest.json")
umbrella_source = next(r["source"] for r in indexed["cases"] if r["source"]["id"] == "q18")
umbrella = original("umbrellas.jpg", umbrella_source["source_sha256"])
for name, path, args in (("simple", simple, ()), ("umbrellas", umbrella, ("--coordinate-frame", "display"))):
    doc = descriptor(path, "-m", "indexed_color", *args)
    data = doc["modules"]["indexed_color"]["data"]
    assert doc["modules"]["indexed_color"]["available"]
    body = "\n".join(render(data))
    results[name] = {"source_sha256": sha(path.read_bytes()), "size": [doc["width"], doc["height"]],
                     "module": data, "body": body}
    if name == "umbrellas":
        with Image.open(path) as image:
            preview(ImageOps.exif_transpose(image), "umbrellas.jpg")
        color_grid(data, "umbrellas-grid.png")

# The previews are the declared sample-mapped proxy, not color-managed originals.
gray_frozen = read_json(BENCH / "gray16-samples" / "frozen.json")
gray_old = read_json(BENCH / "gray16-samples" / "candidate.json")
for name in ("dirt", "rock_path"):
    file = name + ".png"
    src = next(row for row in gray_frozen if row["file"] == file)
    path = original(file, src["sha256"])
    d = descriptor(path, "-m", "stats")
    with Image.open(path) as im:
        a = np.asarray(im, dtype=np.uint32)
    gray = ((a + 128) // 257).astype(np.uint8)
    proxy = Image.fromarray(gray).convert("RGB")
    old = next(row for row in gray_old if row["file"] == file)
    assert sha(proxy.tobytes()) == old["full_rgb_sha256"]
    assert d["modules"]["stats"]["data"] == old["stats"]
    preview(proxy, name + "-proxy.jpg")
    results[name] = {"source_sha256": src["sha256"], "proxy_rgb_sha256": sha(proxy.tobytes()),
                     "stats": d["modules"]["stats"]["data"]}

# Independent trusted page selection is for the preview only. The runtime
# command separately performs its own bounded selected-directory extraction.
tiffs = read_json(BENCH / "tiff-pages" / "sources.json")
pages = read_json(BENCH / "tiff-pages" / "real-frozen.json")
for name, index in (("arene", 50), ("chevalier", 40)):
    src = next(row for row in tiffs if row["id"] == name)
    path = original(name + ".tif", src["sha256"])
    doc = descriptor(path, "--page-index", str(index), "-m", "stats,ocr")
    with Image.open(path) as im:
        im.seek(index)
        rgb = im.convert("RGB")
    frozen = next(row for row in pages if row["id"] == name and row["index"] == index)
    assert sha(rgb.tobytes()) == frozen["reference_rgb_sha256"]
    assert [doc["width"], doc["height"]] == list(rgb.size)
    preview(rgb, name + "-page.jpg")
    ocr = doc["modules"]["ocr"]["data"]
    assert doc["modules"]["ocr"]["available"]
    results[name] = {"source_sha256": src["sha256"], "page_rgb_sha256": sha(rgb.tobytes()),
                     "size": [doc["width"], doc["height"]], "source_page": doc["source_page"],
                     "ocr": {key: ocr[key] for key in ("word_count", "confidence", "word_boxes_count", "word_boxes_truncated")}}

# Replay literal frozen source/derivative pairs. No map raster is redistributed.
retention = read_json(BENCH / "region-retention" / "manifest.json")
retained = read_json(BENCH / "region-retention" / "verification.json")["cases"]
def region_source(name):
    row = next(r for r in retention["sources"] if r["id"] == name)
    return original(name + ".jpg", row["source_sha256"])


reference, query = region_source("loc-window"), region_source("loc-published-crop")
photo = region_source("yellowstone")
with Image.open(photo) as image:
    rgb = np.asarray(image.convert("RGB")).copy()
mat = cv2.getRotationMatrix2D((0, 0), 11, 1.10)
mat[:, 2] = [300, 155]
q = cv2.warpAffine(rgb, mat, (410, 310), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
q[310//2-18:310//2+18, 410//2-22:410//2+22] = [220, 24, 75]
with TemporaryDirectory(prefix="blindsight-showcase-") as tmp:
    master, edit = Path(tmp) / "r01.png", Path(tmp) / "q04.png"
    Image.fromarray(rgb).save(master)
    Image.fromarray(q).save(edit)
    pair = next(p for p in retention["pairs"] if p["id"] == "pair-02")
    assert sha(master.read_bytes()) == pair["reference_hash"] and sha(edit.read_bytes()) == pair["query_hash"]
    preview(Image.fromarray(rgb), "waterfall-master.jpg")
    preview(Image.fromarray(q), "waterfall-edited.jpg")
    for pair_id, region_id, procedure, derivative, original_image in (
        ("pair-00", "partial_right", locate_image, query, reference),
        ("pair-02", "full_interior", compare_images, edit, master),
    ):
        case = next(p for p in retention["pairs"] if p["id"] == pair_id)
        box = next(r for r in case["regions"] if r["id"] == region_id)["reference_box_pixels"]
        w, h = case["reference_size"]
        normalized = [box[0]/w, box[1]/h, box[2]/w, box[3]/h]
        location = procedure(derivative, original_image)
        result = measure_region_retention(location, normalized)
        old = next(r["result"] for r in retained if r["pair"] == pair_id and r["region"] == region_id)
        assert result == old
        results[pair_id] = {"reference_sha256": sha(original_image.read_bytes()),
                            "derivative_sha256": sha(derivative.read_bytes()), "box_pixels": box,
                            "reference_bbox": normalized, "alignment_status": location["status"],
                            "retention": result}

(OUT / "receipts.json").write_text(json.dumps(receipt, indent=2) + "\n")
print("Captured eight actual cases; previous grayscale, page-pixel and retention receipts match.")
