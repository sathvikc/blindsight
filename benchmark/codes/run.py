"""Run against an explicit checkout. Inputs and outputs stay local."""
from __future__ import annotations

import hashlib
import json
import os
import resource
import subprocess
import sys
import time
from pathlib import Path

import cv2
import tiktoken

# Full coverage comparison includes every diagnostic and repo control, plus
# document, scene, texture, printed number, random noise and blank negatives.
EXTRA = {"text.png", "coffee.png", "rocket.png", "brick.png",
         "negative-0.png", "negative-29.png", "negative-39.png"}


def measure(checkout, cases, backend, output):
    sys.path.insert(0, str(checkout))
    import blindsight
    assert Path(blindsight.__file__).resolve().is_relative_to(checkout)
    cv2.setNumThreads(1)
    os.chdir(cases)
    cases = (cases / "manifest.json").read_bytes()
    encoder = tiktoken.get_encoding("o200k_base")
    options = {} if backend == "opencv" else {"codes_backend": backend}

    def trial(path, modules):
        start = time.perf_counter_ns()
        desc = blindsight.extract(path, modules=modules, **options)
        text, data = desc.to_text(), desc.to_json()["modules"]
        ms = (time.perf_counter_ns() - start) / 1e6
        return data, len(encoder.encode_ordinary(text)), round(ms, 3)

    def repeat(path, modules):
        trials = [trial(path, modules) for _ in range(3)]
        # Multi-detector order can change across calls. Compare multisets.
        for data, _, _ in trials:
            data["codes"]["data"].get("codes", []).sort(key=lambda c: (c["type"], c["value"]))
        assert all(t[0] == trials[0][0] for t in trials), path
        data, tokens, _ = trials[0]
        return data, dict(tokens=tokens, ms=[t[2] for t in trials])

    rows = {}
    # The second split has fresh payloads and negatives only. Skip the shared
    # regression controls, full comparisons and CLI startup tests on this split.
    confirm = "qr.png" not in json.loads(cases)
    modes = (["codes"],) if confirm else (["codes"], None)
    for modules in modes:
        trial("qr-00.png" if confirm else "qr.png", modules)
        for name, case in json.loads(cases).items():
            if modules is None and case["group"] not in ("diagnostic", "control") and name not in EXTRA:
                continue
            assert hashlib.sha256(Path(name).read_bytes()).hexdigest() == case["sha256"]
            data, times = repeat(name, modules)
            codes = data.pop("codes")
            if modules:
                assert not data
                rows[name] = dict(selected=times, codes=codes)
            else:
                assert codes == rows[name]["codes"], name
                digest = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
                rows[name].update(full=times, other_modules=digest)
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    cold = {}
    for mode, args in [("full", []), ("selected", ["-m", "codes"])]:
        if confirm:
            break
        cmd = [sys.executable, str(checkout / "blindsight.py"), "qr.png", *args]
        if options:
            cmd += ["--codes-backend", backend]
        cold[mode] = []
        for _ in range(5):
            start = time.perf_counter_ns()
            result = subprocess.check_output(cmd)
            cold[mode].append(round((time.perf_counter_ns()-start) / 1e6, 3))
            assert b"FACT-5832" in result
    output.write_text(json.dumps(dict(version=blindsight.__version__, backend=backend,
                                      manifest=hashlib.sha256(cases).hexdigest(),
                                      rss_kib=rss, cold_ms=cold, rows=rows), indent=2) + "\n")


if __name__ == "__main__":
    measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(),
            sys.argv[3], Path(sys.argv[4]).resolve())
