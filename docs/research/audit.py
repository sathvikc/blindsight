"""Recount public *text* artifacts only, without re-grading or opening images."""
from __future__ import annotations

import csv
import io
import json
import math
import random
import re
import subprocess
from collections import defaultdict
from pathlib import Path

import tiktoken

ENC = tiktoken.get_encoding("o200k_base")


def read(rev: str, path: str) -> str:
    return subprocess.check_output(["git", "show", f"{rev}:{path}"]).decode()


def audit_grades(rev: str) -> None:
    truth = json.loads(read(rev, "benchmark/ground_truth.json"))
    rows = list(csv.DictReader(io.StringIO(read(rev, "benchmark/scorecard.csv"))))
    assert len(rows) == sum(len(v) for k, v in truth.items() if not k.startswith("_"))
    by_image = defaultdict(list)
    seen = set()
    for r in rows:
        key = r["image"], int(r["q_index"])
        assert key not in seen
        seen.add(key)
        assert truth[key[0]][key[1] - 1] == dict(
            q=r["question"], a=r["correct_answer"], type=r["type"])
        a, b = float(r["descriptor_grade"]), float(r["image_grade"])
        assert {a, b} <= {0, .5, 1}
        if r["type"] == "factual":
            by_image[r["image"]].append(a - b)
    print("image,paired factual differences", dict(by_image))
    groups = list(by_image.values())

    def delta(sample: list) -> float:
        return 100 * sum(map(sum, sample)) / sum(map(len, sample))

    rng = random.Random(17)
    draws = sorted(delta(rng.choices(groups, k=len(groups))) for _ in range(20000))
    print("paired gap and cluster percentiles in pp", delta(groups), draws[500], draws[19499])
    print("leave one image out", [round(delta(groups[:i] + groups[i+1:]), 2)
                                   for i in range(len(groups))])


def costs(rev: str, names: list[str]) -> None:
    rows = []
    for name in names:
        base = "examples/results/" + Path(name).stem
        desc = read(rev, base + ".descriptor.txt")
        w, h = map(int, re.search(r"(?m)^size: (\d+)x(\d+)", desc).groups())
        # Only 1024 squares shrink under the tile rule (to 768, still 2×2 tiles).
        assert max(w, h) <= 1568 and (min(w, h) <= 768 or w == h == 1024)
        tile = 85 + 170 * math.ceil(w / 512) * math.ceil(h / 512)
        area = math.ceil(w * h / 750)
        patch = math.ceil(math.ceil(w / 32) * math.ceil(h / 32) * 1.2)
        packet = read(rev, base + ".packet.txt")
        row = [len(ENC.encode(desc)), round(len(desc)/4), tile, area,
               min(tile, area), patch, len(ENC.encode(packet))]
        print(name, *row)
        rows.append(row)
    print(rev, len(names), "o200k chars/4 tile area row-min patch packet")
    print(*map(sum, zip(*rows)))


if __name__ == "__main__":
    current = "b1d77c8"
    audit_grades(current)
    graded = [k for k in json.loads(read(current, "benchmark/ground_truth.json"))
              if not k.startswith("_")]
    for version in ("f810ebe", current):
        costs(version, graded)
    costs(current, list(json.loads(read(current, "examples/questions.json"))))
