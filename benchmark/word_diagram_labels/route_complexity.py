"""Replay a constructed route with one ambiguous word spanning all middle nodes."""
from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import time

from blindsight import ImageDescriptor, ModuleResult, __version__


def word(text, box):
    l, t, r, b = box
    return {"text": text, "bbox": box, "quad": [[l,t],[r,t],[r,b],[l,b]], "within_image": True}


def chain(count):
    boxes = [[.05,.05,.2,.3]] + [[.4,.4,.6,.6]] * (count-2) + [[.8,.7,.95,.95]]
    words = [word("A", [.08,.08,.15,.15]), word("overlap", [.45,.45,.55,.55]),
             word("B", [.82,.75,.92,.85])]
    ocr = {"word_extents": words, "word_count": 3, "word_boxes_count": 3, "word_boxes_truncated": False}
    graph = {"nodes": [{"id": i, "box": box} for i, box in enumerate(boxes)],
             "links": [{"ends": [i,i+1], "heads": [i+1]} for i in range(count-1)]}
    return ImageDescriptor("constructed",1000,1000,[
        ModuleResult("ocr","OCR",True,ocr), ModuleResult("diagram","Diagram",True,graph)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sizes", nargs="+", type=int)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    for count in args.sizes:
        if not 3 <= count <= 83_334:
            parser.error("size must be 3 to 83,334 (the first rejected pair-cap size)")
        d = chain(count)
        times = []
        for _ in range(args.repeats):
            start = time.perf_counter()
            result = d.diagram_word_path(["A"], ["B"])
            times.append(time.perf_counter()-start)
            if count == 83_334:
                assert result is None
                continue
            assert len(result["nodes"]) == count
            assert result["links"] == list(range(count-1))
            assert all(n["ambiguous_words"] == [1] for n in result["nodes"][1:-1])
        digest = hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()
        print(json.dumps({"version": __version__, "nodes": count, "pairs": count*3,
                          "seconds_median": round(statistics.median(times), 6),
                          "result_sha256": digest}))


if __name__ == "__main__":
    main()
