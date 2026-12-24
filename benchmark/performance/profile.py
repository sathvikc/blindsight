"""Reproducible local extraction timings; no network or image copies required."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time

MODULES = ("stats", "ocr", "tables", "colors", "regions", "structure", "shapes", "codes")
EXAMPLES = ("receipt.png", "price_table.png", "bar_chart.png", "app_ui.png", "qr_code.png", "barcode.png")
FRESH_SEEDS = (438901, 438902, 438903)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def clock():
    self_cpu = resource.getrusage(resource.RUSAGE_SELF)
    child_cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
    return (time.perf_counter(), self_cpu.ru_utime + self_cpu.ru_stime,
            child_cpu.ru_utime + child_cpu.ru_stime)


def diff(start):
    end = clock()
    return dict(zip(("wall_ms", "self_cpu_ms", "child_cpu_ms"),
                    (round((b-a)*1000, 3) for a, b in zip(start, end))))


def cases(repo, photos, scratch):
    """Freeze paths, dimensions and hashes before any measurements."""
    import numpy as np
    from PIL import Image, ImageDraw

    result = []
    for name in EXAMPLES:
        result.append((name.split(".")[0], "showcase", repo / "examples/images" / name))
    sources = json.loads((repo / "benchmark/natural_photos/sources.json").read_text())
    for name in ("rose", "produce"):
        source = next(s for s in sources if s["id"] == name)
        path = photos / (name + ".jpg")
        assert digest(path) == source["sha256"], name
        result.append((name, "public-domain photograph", path))
    # Fresh inputs frozen independently of module output, for visual-stage
    # measurements only; not claims about semantic accuracy or OCR coverage.
    for i, seed in enumerate(FRESH_SEEDS):
        rng = np.random.default_rng(seed)
        w, h = ((1517, 1209), (1703, 1801), (1279, 811))[i]
        a = rng.integers(0, 256, size=(h, w, 3), dtype=np.uint8)
        if i == 1:
            a = np.repeat(a[..., :1], 3, axis=2)
        im = Image.fromarray(a)
        if i == 2:
            d = ImageDraw.Draw(im)
            d.rectangle((20, 30, 600, 390), fill=(112, 89, 205))
            d.ellipse((720, 20, 1100, 530), fill=(36, 41, 81))
        path = scratch / f"fresh-{i}.png"
        im.save(path)
        result.append((f"fresh-{i}", "fresh synthetic", path))
    out = []
    for label, kind, path in result:
        with Image.open(path) as im:
            out.append({"id": label, "category": kind, "path": str(path),
                        "sha256": digest(path), "size": list(im.size)})
    return out


def worker(manifest, mode, runs):
    start_import = clock()
    import cv2
    import numpy as np
    from PIL import __version__ as pillow_version
    import blindsight
    from blindsight import extractor
    import pytesseract
    import importlib.metadata
    import_ms = diff(start_import)
    selected = list(MODULES) if mode == "common" else ([*MODULES[:1], "colors", "regions", "structure", "shapes"] if mode == "visual" else ["colors"])
    stage = {}
    ocr_calls = []
    original_load = extractor.load_context
    original_run_module = extractor._run_module
    original_layout = extractor.layout.build
    original_ocr = pytesseract.image_to_data

    def timed_load(*args, **kw):
        start = clock()
        val = original_load(*args, **kw)
        stage["load_context"] = diff(start)
        return val

    def timed_run(module, ctx):
        start = clock()
        val = original_run_module(module, ctx)
        stage[module.NAME] = diff(start)
        return val

    def timed_layout(*args, **kw):
        start = clock()
        val = original_layout(*args, **kw)
        stage["layout"] = diff(start)
        return val

    def timed_ocr(*args, **kw):
        start = clock()
        try:
            return original_ocr(*args, **kw)
        finally:
            ocr_calls.append(diff(start))

    extractor.load_context = timed_load
    extractor._run_module = timed_run
    extractor.layout.build = timed_layout
    pytesseract.image_to_data = timed_ocr

    rows = []
    for case in manifest:
        if (mode == "common") == (case["category"] == "fresh synthetic"):
            continue
        if mode != "common" and case["category"] != "fresh synthetic":
            continue
        for repeat in range(runs):
            stage.clear()
            ocr_calls.clear()
            start = clock()
            d = blindsight.extract(case["path"], modules=selected)
            extraction = diff(start)
            # Consistent logical source for comparison across local checkouts.
            d.source = case["id"]
            start = clock()
            descriptor = d.to_json()
            json_bytes = json.dumps(descriptor, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
            txt_bytes = d.to_text().encode()
            render = diff(start)
            data = descriptor["modules"]
            # Evidence sizes / availability, not factual accuracy scores.
            rows.append({"id": case["id"], "repeat": repeat,
                         "extract": extraction, "render_both": render, "stages": dict(stage),
                         "tesseract_calls": list(ocr_calls),
                         "json_bytes": len(json_bytes), "text_bytes": len(txt_bytes),
                         "json_sha256": hashlib.sha256(json_bytes).hexdigest(),
                         "text_sha256": hashlib.sha256(txt_bytes).hexdigest(),
                         "reported": {"sections": len(data),
                                      "available_sections": [k for k,v in data.items() if v["available"]],
                                      "ocr_words": data.get("ocr", {}).get("data", {}).get("word_count"),
                                      "ocr_centers": len(data.get("ocr", {}).get("data", {}).get("word_boxes", [])),
                                      "tables": len(data.get("tables", {}).get("data", {}).get("tables", [])),
                                      "codes": len(data.get("codes", {}).get("data", {}).get("codes", [])),
                                      "shapes": len(data.get("shapes", {}).get("data", {}).get("shapes", [])),
                                      "regions": len(data.get("regions", {}).get("data", {}).get("regions", []))}})
    print(json.dumps({"mode": mode, "selected": selected, "version": blindsight.__version__,
                      "import": import_ms, "metadata": {"python": platform.python_version(),
                      "numpy": np.__version__, "pillow": pillow_version,
                      "opencv": cv2.__version__, "opencv_threads": cv2.getNumThreads(),
                      "pytesseract": importlib.metadata.version("pytesseract"),
                      "tesseract": str(pytesseract.get_tesseract_version()),
                      "zxing_cpp": importlib.metadata.version("zxing-cpp") if __import__("importlib.util").util.find_spec("zxingcpp") else None},
                      "rows": rows}, indent=2))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--repo", type=Path)
    p.add_argument("--photos", type=Path)
    p.add_argument("--scratch", type=Path)
    p.add_argument("--freeze", type=Path)
    p.add_argument("--manifest", type=Path)
    p.add_argument("--mode", choices=("common", "visual", "colors"), default="common")
    p.add_argument("--runs", type=int, default=4)
    args = p.parse_args()
    if args.freeze:
        args.scratch.mkdir(exist_ok=True, parents=True)
        manifest = cases(args.repo.resolve(), args.photos.resolve(), args.scratch.resolve())
        args.freeze.write_text(json.dumps(manifest, indent=2) + "\n")
    else:
        manifest = json.loads(args.manifest.read_text())
        for item in manifest:
            assert digest(item["path"]) == item["sha256"], item["id"]
        worker(manifest, args.mode, args.runs)


if __name__ == "__main__":
    main()
