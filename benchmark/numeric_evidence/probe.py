"""Explicit token crops only: no source metadata, no automatic OCR changes."""
import argparse
import hashlib
import json
import os
import re
import resource
import subprocess
import tempfile
import time
from pathlib import Path

from PIL import Image, ImageOps

HERE = Path(__file__).parent
MODES = ("psm7", "psm8", "psm13")
NUMERIC = re.compile(r"\$?[0-9][0-9,.]*\Z")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(m, root):
    root.mkdir(parents=True, exist_ok=True)
    for name, source in m["sources"].items():
        pdf = root / (name + ".pdf")
        if not pdf.exists():
            subprocess.run(["curl", "-fL", source["url"], "-o", str(pdf)], check=True)
        assert sha(pdf) == source["sha256"]
    for f in m["fixtures"]:
        target = root / (f["id"] + ".png")
        temp = root / "render"
        subprocess.run(["pdftoppm", "-f", str(f["page"]), "-l", str(f["page"]),
                        "-r", "160", "-singlefile", "-png",
                        str(root / (f["source"] + ".pdf")), str(temp)], check=True)
        if f["split"] == "confirmation":
            target.write_bytes(temp.with_suffix(".png").read_bytes())
        else:
            with Image.open(temp.with_suffix(".png")) as im:
                if f.get("preexisting_crop"):
                    im = im.crop((125, 716, 1250, 1033))
                im.save(target)
        assert sha(target) == f["sha256"], target


def measure(call):
    def cpu():
        children = resource.getrusage(resource.RUSAGE_CHILDREN)
        return time.process_time() + children.ru_utime + children.ru_stime
    start, c = time.perf_counter(), cpu()
    value = call()
    return {"reading": value.strip(), "wall_ms": round(1000*(time.perf_counter()-start), 1),
            "cpu_ms": round(1000*(cpu()-c), 1)}


def retry(im, mode):
    import pytesseract
    padded = ImageOps.expand(im.convert("L").resize((im.width*3, im.height*3),
                       Image.Resampling.BICUBIC), border=10, fill=255)
    return pytesseract.image_to_string(padded, config="--psm " + mode[3:], timeout=5)


def run(m, root, split, modes):
    import cv2
    import pytesseract
    from blindsight.modules import ocr
    from blindsight.context import load_context
    cv2.setNumThreads(1)
    rows = []
    for f in m["fixtures"]:
        if f["split"] != split:
            continue
        file = root / (f["id"] + ".png")
        assert sha(file) == f["sha256"], file
        with Image.open(file) as im, tempfile.TemporaryDirectory() as td:
            assert list(im.size) == f["size"]
            for i, (expected, *box) in enumerate(f["targets"]):
                crop = im.crop(box)
                assert crop.width <= 150 and crop.height <= 50
                path = Path(td) / "crop.png"
                crop.save(path)
                baseline = measure(lambda: ocr.run(load_context(str(path)))["text"])
                readings = {"baseline": baseline}
                for mode in modes:
                    readings[mode] = measure(lambda: retry(crop, mode))
                rows.append({"fixture": f["id"], "target": i, "expected": expected,
                             "crop": box, "readings": readings})
    return {"tesseract": str(pytesseract.get_tesseract_version()), "split": split,
            "omp_thread_limit": os.environ.get("OMP_THREAD_LIMIT"), "rows": rows}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["prepare", "development", "confirmation"])
    p.add_argument("root", type=Path)
    p.add_argument("output", type=Path, nargs="?")
    p.add_argument("--modes", nargs="+", choices=MODES)
    a = p.parse_args()
    m = json.loads((HERE / "manifest.json").read_text())
    if a.mode == "prepare":
        prepare(m, a.root)
    else:
        if a.mode == "confirmation" and not a.modes:
            p.error("confirmation requires explicit frozen modes")
        result = run(m, a.root, a.mode, a.modes or MODES)
        a.output.write_text(json.dumps(result, indent=2) + "\n")
