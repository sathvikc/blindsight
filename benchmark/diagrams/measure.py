"""Run from the checkout under test with PYTHONPATH=. and absolute script path."""

from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import cv2
from PIL import Image

import blindsight

HERE = Path(__file__).resolve().parent


def measure(root, split, modules):
    cv2.setNumThreads(1)
    rows = {}
    for name, case in json.loads((HERE / "cases.json").read_text()).items():
        if case["split"] != split:
            continue
        path = root / (name + ".png")
        with Image.open(path) as image:
            assert list(image.size) == case["size"]
            assert (
                hashlib.sha256(image.convert("RGB").tobytes()).hexdigest()
                == case["rgb"]
            )
        reference = blindsight.extract(str(path), modules=modules).to_json()["modules"]
        assert all(m["available"] for m in reference.values())
        times = []
        for _ in range(5):
            start = time.perf_counter_ns()
            d = blindsight.extract(str(path), modules=modules)
            times.append(round((time.perf_counter_ns() - start) / 1e6, 3))
            assert d.to_json()["modules"] == reference
        rows[name] = {"ms": times, "modules": reference}
    return {"version": blindsight.__version__, "split": split, "rows": rows}


if __name__ == "__main__":
    root, split, mode = sys.argv[1:]
    modules = {"before": ["structure", "shapes"], "after": ["diagram"]}[mode]
    assert split in ("dev", "confirm")
    print(json.dumps(measure(Path(root), split, modules), indent=2))
