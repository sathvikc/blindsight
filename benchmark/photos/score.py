"""Aggregate per-image evidence; no forgiving text/UPC normalization."""
from __future__ import annotations

import csv
import math
import statistics
from pathlib import Path

ROOT = Path(__file__).parent
MODES = ("main", "opencv", "zxing", "zbar")


def read(file):
    with (ROOT / file).open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    result = {r["file"]: r for r in rows}
    if len(rows) != len(result):
        raise ValueError("Duplicate filename")
    return result


def p95(values):
    return sorted(values)[math.ceil(0.95 * len(values)) - 1]


def summarize(rows, group):
    nums = lambda key: [int(r[key]) for r in rows]
    counts, literals = nums("returned"), nums("literal")
    joint = nums("joint") if group == "primary" else literals
    times = [statistics.median(float(v) for v in r["times_ms"].split(";"))
             for r in rows]
    result = dict(
        n=len(rows),
        hits=sum(v > 0 for v in joint),
        exact_single=sum(v == 1 and c == 1 for v, c in zip(joint, counts)),
        literal_hits=sum(v > 0 for v in literals),
        typed_hits=sum(v > 0 for v in nums("typed")) if group == "primary" else None,
        empty=sum(c == 0 for c in counts),
        nonmatching_returned=sum(c - min(v, 1) for c, v in zip(counts, joint)),
        returned_total=sum(counts),
        unstable=sum(r["stable"] != "True" for r in rows),
        p50_ms=round(statistics.median(times), 3),
        p95_ms=round(p95(times), 3),
    )
    return result


def main():
    manifest = read("manifest.csv")
    tested = {k for k, r in manifest.items() if not r["group"].startswith("excluded")}
    modes = {}
    for mode in MODES:
        rows = read(f"{mode}.csv")
        assert set(rows) == tested
        modes[mode] = rows
        print(mode)
        for group in ("primary", "value_only"):
            print(group, summarize([rows[k] for k in sorted(tested)
                                    if manifest[k]["group"] == group], group))
    primary = {k for k in tested if manifest[k]["group"] == "primary"}
    hit_sets = {mode: {k for k in primary if int(rows[k]["joint"]) > 0}
                for mode, rows in modes.items()}
    for a, b in (("main", "opencv"), ("opencv", "zxing"), ("main", "zxing"),
                 ("zbar", "opencv"), ("zbar", "zxing")):
        print(f"{a} -> {b}: gained {len(hit_sets[b]-hit_sets[a])}; "
              f"lost {len(hit_sets[a]-hit_sets[b])}; common {len(hit_sets[a]&hit_sets[b])}")


if __name__ == "__main__":
    main()
