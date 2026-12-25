"""Use separate processes so each peak includes imports, decode and work."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import resource
import subprocess
import sys
import time

import numpy as np
from PIL import Image


def make(root):
    rng = np.random.default_rng(88741)
    a = rng.integers(0, 256, (1080, 1920, 3), np.uint8)
    Image.fromarray(a).save(root / "base.png")
    b = a.astype(np.int16)
    b[383:537, 111:386] += [-10, 4, -8]
    Image.fromarray(b.clip(0, 255).astype(np.uint8)).save(root / "patch.png")
    # Many separate shifted islands, rather than one uniform change.
    b = a.astype(np.int16)
    y, x = np.ogrid[:1080, :1920]
    b[(x % 32 < 12) & (y % 32 < 12)] += [10, -11, 4]
    Image.fromarray(b.clip(0, 255).astype(np.uint8)).save(root / "islands.png")


def measure(root, name, method):
    q, r = root / (name + ".png"), root / "base.png"
    if method == "candidate":
        from candidate import measure as detect
    else:
        from score import old, components, pixelmatch, read, cv2
    start = time.perf_counter()
    cpu = time.process_time()
    if method == "candidate":
        result = detect(q, r)
    elif method == "legacy":
        boxes, reason = old(q, r)
        result = dict(count=len(boxes), reason=reason)
    else:
        a, b = read(q), read(r)
        if method == "pixelmatch":
            masks, times = pixelmatch(a, b, root / "node_modules/pixelmatch/index.js")
            result = dict(boxes=[len(components(m)) for m in masks], node=times)
        else:
            diff = a - b
            if method == "median5":
                diff = cv2.blur(cv2.medianBlur(diff, 5).astype(np.float32), (13, 13))
            result = dict(count=len(components(np.abs(diff).max(axis=2) >=
                                               (1 if method == "exact" else 5))))
    return dict(case=name, method=method, cpu=time.process_time() - cpu,
                wall=time.perf_counter() - start,
                rssKiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, result=result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--child", nargs=2)
    args = parser.parse_args()
    if args.child:
        print(json.dumps(measure(args.root, *args.child)))
    else:
        make(args.root)
        results = [json.loads(subprocess.check_output([
            sys.executable, __file__, args.root, "--child", case, method]))
            for method in ("candidate", "exact", "median5", "pixelmatch", "legacy")
            for case in ("patch", "islands")]
        print(json.dumps(results, indent=2))
