"""Run the frozen alternatives on decoded pairs and score all boxes."""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
from itertools import permutations
import json
from pathlib import Path
import subprocess
import time

import cv2
import numpy as np
from PIL import Image

from prepare import HERE, digest, read


def components(mask):
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    return [[int(x), int(y), int(x + w), int(y + h)] for x, y, w, h, count in stats[1:n]
            if count >= max(256, .0015 * mask.size)]


def masks(q, r, node_path):
    diff = q - r
    absolute = np.abs(diff).max(axis=2)
    for threshold in (1, 5, 8):
        yield f"rgb{threshold}", components(absolute >= threshold)
    for median in (False, True):
        values = cv2.medianBlur(diff, 5) if median else diff
        mean = cv2.blur(values.astype(np.float32), (13, 13))
        magnitude = np.abs(mean).max(axis=2)
        if median:
            active = magnitude >= 5
            yield "median5", components(active)
            axis = np.concatenate((mean, -mean), axis=2).argmax(axis=2)
            yield "axis5", sum((components(active & (axis == i)) for i in range(6)), [])
        else:
            for threshold in (5, 7):
                yield f"blur{threshold}", components(magnitude >= threshold)

    result, timing = pixelmatch(q, r, node_path)
    for mask, data in zip(result, timing, strict=True):
        assert mask.sum() == data["count"]
        yield f"pm{data['threshold']}", components(mask)


def pixelmatch(q, r, node_path):
    h, w = q.shape[:2]
    data = b"".join(Image.fromarray(a.astype(np.uint8)).convert("RGBA").tobytes()
                    for a in (q, r))
    run = subprocess.run(["node", HERE / "pixelmatch.mjs", node_path, str(w), str(h)],
                         input=data, capture_output=True, check=True)
    return (np.frombuffer(run.stdout, np.uint8).reshape(3, h, w),
            [json.loads(line) for line in run.stderr.splitlines()])


def old(qp, rp):
    from blindsight import compare_images
    result = compare_images(qp, rp)
    with Image.open(qp) as image:
        scale = image.size * 2
    boxes = [[round(x * s) for x, s in zip(region["query_bbox"], scale)]
             for region in result.get("regions", [])]
    return boxes, result.get("reason")


def iou(a, b):
    def area(box):
        return max(0, box[2] - box[0]) * max(0, box[3] - box[1])
    shared = area([max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])])
    return shared / (area(a) + area(b) - shared)


def grade(case, diff, boxes, reason=None):
    predictions = []
    for x, y, u, v in boxes:
        mean = diff[y:v, x:u].mean((0, 1)).round(5).tolist()
        predictions.append(dict(box=[x, y, u, v], mean=mean))
    record = dict(predictions=predictions, abstain=reason)
    if case["kind"] == "challenge":
        return record
    truth = case["truth"]
    # Truth contains at most two disjoint rectangles. Only overlapping
    # predictions can participate in a match, with a distinct null per target.
    indices = [i for i, p in enumerate(predictions)
               if any(iou(p["box"], t["box"]) >= .35 for t in truth)]
    options = permutations(indices + [-1, -2], len(truth))

    def matches(option):
        return [(iou(predictions[i]["box"], t["box"]),
                 max(abs(x - y) for x, y in zip(predictions[i]["mean"], t["mean"])))
                if i >= 0 else (0, None) for i, t in zip(option, truth)]

    def rank(pairs):
        return (sum(x >= .35 for x, _ in pairs), sum(x for x, _ in pairs))

    best = max(map(matches, options), key=rank)
    success = len(boxes) == len(truth) and all(x >= .65 and err <= 3 for x, err in best)
    return dict(**record, complete=success and not reason,
                matched=[(round(x, 6), round(err, 5) if err is not None else None)
                         for x, err in best],
                extra=len(boxes) - rank(best)[0],
                wrong=sum(x >= .65 and err > 3 for x, err in best))


def run(root, case, selection):
    paths = [root / "cases" / case[k] for k in ("query", "reference")]
    for k, path in zip(("query", "reference"), paths):
        assert digest(path) == case[k + "_sha256"]
    q, r = map(read, paths)
    diff = q - r
    result = {}
    if selection in ("baselines", "all"):
        boxes, reason = old(*paths)
        result["legacy"] = grade(case, diff, boxes, reason)
        for name, boxes in masks(q, r, root / "node_modules/pixelmatch/index.js"):
            result[name] = grade(case, diff, boxes)
    if selection in ("candidate", "all"):
        from candidate import measure
        start = time.perf_counter()
        data = measure(*paths)
        elapsed = time.perf_counter() - start
        assert data == measure(*paths), case["id"]
        boxes = [region["box"] for region in data["regions"]]
        entry = grade(case, diff, boxes, data.get("reason"))
        for region, expected in zip(data["regions"], entry["predictions"]):
            assert region["mean"] == expected["mean"]
        result["candidate"] = dict(**entry, evidence=data, seconds=round(elapsed, 6))
    return result


def summary(rows, output):
    for method in next(iter(output.values())):
        stats = Counter()
        for case in rows:
            score = output[case["id"]][method]
            kind, group = case["kind"], case["group"]
            if kind == "challenge":
                continue
            if group == "synthetic":
                stats["synthetic"] += int(score["complete"])
                continue
            if score["abstain"]:
                stats["abstain_" + kind] += 1
            if kind == "negative":
                stats["false"] += int(bool(score["predictions"]))
                continue
            stats["extra"] += score["extra"]
            stats["wrong"] += score["wrong"]
            if score["complete"]:
                stats["success"] += 1
                stats[group] += 1
                if case["query"].endswith(".jpg"):
                    stats["jpeg"] += 1
            elif method == "candidate":
                print(case["id"], score["matched"], score["extra"], score["abstain"])
        print(method, dict(stats))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("split", choices=["dev", "holdout"])
    parser.add_argument("selection", choices=["baselines", "candidate", "all"])
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows = [r for r in json.loads((HERE / "manifest.json").read_text())
            if r["split"] == args.split]
    results = {r["id"]: run(args.root.resolve(), r, args.selection) for r in rows}
    args.output.write_bytes(gzip.compress(json.dumps(results, sort_keys=True).encode(), mtime=0))
    summary(rows, results)
