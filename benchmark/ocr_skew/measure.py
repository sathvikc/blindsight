"""Public extract comparison. Pass a pristine 0.7.2 checkout and fixture directory."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import resource
import sys
import time
from unittest.mock import patch

import pytesseract

from blindsight import extract
from blindsight.modules import ocr
from verify import baseline


MODULES = ["stats", "ocr", "tables", "colors", "regions", "structure", "shapes", "codes"]


def clock():
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.perf_counter(), time.process_time(), child.ru_utime + child.ru_stime


def elapsed(start):
    return [round(1000 * (b - a), 3) for a, b in zip(start, clock())]


def run(case, path, estimate):
    skew, calls = [], []
    read = pytesseract.image_to_data

    def timed(gray):
        start = clock()
        angle = estimate(gray)
        skew.append((angle, elapsed(start)))
        return angle

    def observed(*args, **kwargs):
        calls.append(kwargs.get("config", ""))
        return read(*args, **kwargs)

    with patch.object(ocr, "_estimate_skew", timed), patch.object(pytesseract, "image_to_data", observed):
        start = clock()
        d = extract(str(path), modules=MODULES)
        total = elapsed(start)
    d.source = case["id"]
    assert all(r.available for r in d.results), d.to_text()
    raw = json.dumps(d.to_json(), ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    text = d.to_text().encode()
    data = d.get("ocr").data
    evidence = dict(words=data["text"], selected=data["pass"], calls=calls,
                    angles=[a for a, _ in skew], text_bytes=len(text), json_bytes=len(raw),
                    text_sha256=hashlib.sha256(text).hexdigest(), json_sha256=hashlib.sha256(raw).hexdigest())
    return evidence, dict(total=total, skew=[t for _, t in skew])


def main():
    methods = [("old", baseline(sys.argv[1])), ("new", ocr._estimate_skew)]
    cases = json.loads(Path(__file__).with_name("cases.json").read_text())
    for case in cases:
        path = Path(sys.argv[2]) / (case["id"] + ".png")
        assert hashlib.sha256(path.read_bytes()).hexdigest() == case["sha256"]
        expected = None
        for repeat in range(-1, 6):
            pair = {}
            for label, fn in methods if repeat < 0 or repeat % 2 == 0 else methods[::-1]:
                evidence, pair[label] = run(case, path, fn)
                if expected is None:
                    expected = evidence
                assert evidence == expected, (case["id"], expected, evidence)
            print(json.dumps(dict(id=case["id"], pair=repeat, evidence=evidence, times=pair)), flush=True)


if __name__ == "__main__":
    main()
