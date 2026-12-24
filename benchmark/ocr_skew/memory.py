"""Run each estimator in a fresh process and include import costs in peak RSS."""
from __future__ import annotations

import json
import resource
import subprocess
import sys
import time

import numpy as np

from blindsight.modules import ocr
from verify import baseline


def worker(prior, kind, version):
    before = baseline(prior)
    estimate = before if version == "old" else ocr._estimate_skew
    gray = np.full((2000, 3000), 255, np.uint8)
    if kind == "dense":
        gray[:, :1450] = 0
    elif kind == "sparse":
        gray[100:-100:40, 150:2650] = 0
    else:
        raise ValueError(kind)
    times = []
    for i in range(4):
        start = time.perf_counter(), time.process_time()
        angle = estimate(gray)
        elapsed = time.perf_counter() - start[0], time.process_time() - start[1]
        assert angle is None
        times.append([round(1000 * t, 3) for t in elapsed])
    print(json.dumps(dict(kind=kind, version=version, times=times,
                          peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)))


if __name__ == "__main__":
    if len(sys.argv) == 4:
        worker(*sys.argv[1:])
    else:
        for kind in ("dense", "sparse"):
            for version in ("old", "new", "new", "old"):
                subprocess.run([sys.executable, __file__, sys.argv[1], kind, version], check=True)
