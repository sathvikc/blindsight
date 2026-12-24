"""Recount from saved public results. No computer vision or images needed."""

from __future__ import annotations

import itertools
import json
import sys
from collections import Counter
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent


def alignment(nodes):
    links = []
    for node in nodes:
        for axis in [0, 1]:
            other = 1 - axis
            box = node["box"]
            choices = []
            for target in nodes:
                rect = target["box"]
                gap = rect[axis] - box[axis + 2]
                overlap = min(rect[other + 2], box[other + 2]) - max(
                    rect[other], box[other]
                )
                if gap >= 0 and overlap > 0:
                    choices.append((gap, target["id"]))
            if choices:
                dest = min(choices)[1]
                links.append({"ends": [node["id"], dest], "heads": [dest]})
    return links


def iou(a, b):
    def area(r):
        return (r[2] - r[0]) * (r[3] - r[1])

    shared = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(
        0, min(a[3], b[3]) - max(a[1], b[1])
    )
    return shared / (area(a) + area(b) - shared)


def match(nodes, case):
    truth = [
        [v / case["size"][i % 2] for i, v in enumerate(box)] for box in case["boxes"]
    ]
    pairs = [
        (iou(node["box"], box), node["id"], i)
        for node in nodes
        for i, box in enumerate(truth)
    ]
    lookup = {}
    for quality, node, i in sorted(pairs, reverse=True):
        if quality >= 0.75 and node not in lookup and i not in lookup.values():
            lookup[node] = i
    return lookup


def complete(link, nodes, size):
    boxes = {n["id"]: n["box"] for n in nodes}
    a, b = link["ends"]
    route = link["path"]
    if a == b or not set(link["heads"]) <= {a, b} or len(route) < 2:
        return False
    if any(not 0 <= v <= 1 for point in route for v in point):
        return False
    if any((x == u) == (y == v) for (x, y), (u, v) in itertools.pairwise(route)):
        return False
    w, h = size
    for node, (x, y) in [(a, route[0]), (b, route[-1])]:
        if node not in boxes:
            return False
        l, t, r, s = boxes[node]
        if max(w * (l - x), w * (x - r), h * (t - y), h * (y - s)) > 0.01 * max(size):
            return False
    return True


def score(case, nodes, links):
    lookup = match(nodes, case)
    expected, directed, pairs, arrows = [], [], [], []
    for a, op, b in case["links"]:
        a, b = int(a), int(b)
        expected.append(tuple(sorted((a, b))))
        if op in ">=":
            directed.append((a, b))
        if op == "=":
            directed.append((b, a))
    for link in links:
        a, b = link["ends"]
        u, v = lookup.get(a, -1), lookup.get(b, -1)
        pairs.append(tuple(sorted((u, v))))
        if b in link["heads"]:
            arrows.append((u, v))
        if a in link["heads"]:
            arrows.append((v, u))
    totals = Counter(
        cases=1,
        silent=int(not pairs),
        control_fp=0 if expected else len(pairs),
        complete=sum(
            complete(link, nodes, case["size"]) for link in links if "path" in link
        ),
    )
    exact = True
    for metric, observed, actual in [
        ("box", [lookup.get(n["id"], -1) for n in nodes], range(len(case["boxes"]))),
        ("pair", pairs, expected),
        ("arrow", arrows, directed),
    ]:
        tp = sum((Counter(observed) & Counter(actual)).values())
        totals[metric + "_tp"] = tp
        totals[metric + "_fp"] = len(observed) - tp
        totals[metric + "_fn"] = len(actual) - tp
        exact &= len(observed) == tp == len(actual)
    totals["exact"] = int(exact)
    return totals


def summarize(root, split):
    before, after = [
        json.loads((root / f"{split}-{mode}.json").read_text())["rows"]
        for mode in ("before", "after")
    ]
    cases = {
        k: v
        for k, v in json.loads((HERE / "cases.json").read_text()).items()
        if v["split"] == split
    }
    assert cases.keys() == before.keys() == after.keys()
    result = {}
    for name, case in cases.items():
        graph = after[name]["modules"]["diagram"]["data"]
        nodes = graph["nodes"]
        result[name] = {
            "before": score(case, [], []),
            "alignment": score(case, nodes, alignment(nodes)),
            "after": score(case, nodes, graph["links"]),
        }
    print(split, "case : diagram counts TP/FP/FN for boxes, pairs and arrows")
    for name, methods in result.items():
        print(name, *counts(methods["after"]))
    for group in ["synthetic", "public", "all"]:
        names = [
            k
            for k, v in cases.items()
            if group == "all" or (v["group"] == "public") == (group == "public")
        ]
        for mode in ["before", "alignment", "after"]:
            total = sum((result[name][mode] for name in names), Counter())
            ms = (
                "-"
                if mode == "alignment"
                else round(
                    median(
                        median((before if mode == "before" else after)[name]["ms"])
                        for name in names
                    ),
                    2,
                )
            )
            print(
                group,
                mode,
                *counts(total),
                f"exact {total['exact']}/{len(names)} silent {total['silent']} control_fp {total['control_fp']} complete {total['complete']} ms {ms}",
            )


def counts(stats):
    for metric in ["box", "pair", "arrow"]:
        yield "/".join(str(stats[metric + "_" + key]) for key in ["tp", "fp", "fn"])


if __name__ == "__main__":
    for split in sys.argv[1:] or ["dev", "confirm"]:
        summarize(HERE, split)
