"""Supplement the frozen resource panel with the winning mask's cost."""
from __future__ import annotations

import json
from pathlib import Path
import resource
import subprocess
import sys
import time

import cv2
import numpy as np

from score import components, read


def profile(root, case):
    start, cpu = time.perf_counter(), time.process_time()
    diff = read(root / (case + ".png")) - read(root / "base.png")
    mean = cv2.blur(cv2.medianBlur(diff, 5).astype(np.float32), (13, 13))
    active = np.abs(mean).max(axis=2) >= 5
    axis = np.concatenate((mean, -mean), axis=2).argmax(axis=2)
    boxes = sum((components(active & (axis == i)) for i in range(6)), [])
    return dict(case=case, count=len(boxes), cpu=time.process_time() - cpu,
                wall=time.perf_counter() - start,
                rssKiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__ == "__main__":
    if len(sys.argv) == 3:
        print(json.dumps(profile(Path(sys.argv[1]), sys.argv[2])))
    else:
        print(json.dumps([json.loads(subprocess.check_output([
            sys.executable, __file__, sys.argv[1], case])) for case in ("patch", "islands")],
            indent=2))
