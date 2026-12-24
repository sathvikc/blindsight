"""Pair on image hash. Count physical labels with multiplicity, independent of order."""
from __future__ import annotations

import hashlib
import json
import statistics
import sys
from collections import Counter
from pathlib import Path

import numpy as np


def score(expected, observed):
    # Normalize only known spelling variants. No numeric conversion or UPC padding.
    aliases = {"EAN_13": "EAN-13", "QR Code": "QR", "Code128": "Code 128"}
    actual = [(aliases.get(c["type"], c["type"]), c["value"]) for c in observed]

    def matches(key):
        return (Counter(map(key, expected)) & Counter(map(key, actual))).total()

    value = matches(lambda c: c[1])
    both = matches(tuple)
    return Counter(images=1, labels=len(expected), returned=len(actual), value=value,
                   kind=matches(lambda c: c[0]), both=both, miss=len(expected)-both,
                   exact=int(both == len(expected) == len(actual)),
                   empty=int(bool(expected) and not actual),
                   unmatched=len(actual)-value, false_image=int(not expected and bool(actual)),
                   unknown=sum(k in ("barcode", "unknown") for k, _ in actual))


def summarize(manifest, report):
    totals, failures, states = {}, {}, Counter()
    for name, case in manifest.items():
        row = report["rows"][name]["codes"]
        observed = row["data"].get("codes", [])
        states.update(row["data"].get("status", {}).values())
        if not row["available"]:
            states["unavailable"] += 1
        counts = score(case["expected"], observed)
        key = case["group"]
        if key == "single":
            key += "-" + case["expected"][0][0]
        totals.setdefault(key, Counter()).update(counts)
        if not counts["exact"]:
            failures[name] = [case["expected"], observed, row["data"].get("status", row["note"])]
    print("states", states)
    for name, counts in totals.items():
        print(name, dict(counts))
    print("failure names", *failures)
    for name, (_, observed, _) in failures.items():
        if observed:
            print("partial or wrong", name, failures[name])
    print("RSS KiB", report["rss_kib"], "cold ms", report["cold_ms"])
    rows = report["rows"]
    for label, group in (("single", [rows[n] for n, c in manifest.items() if c["group"] == "single"]),
                         ("paired", [r for r in rows.values() if "full" in r])):
        for mode in ("selected", "full"):
            samples = [r[mode] for r in group if mode in r]
            if samples:
                print(label, mode, len(samples), "ms p50/p95", np.percentile(
                    [statistics.median(r["ms"]) for r in samples], [50, 95]),
                    "tokens p50/p95", np.percentile([r["tokens"] for r in samples], [50, 95]))
    return set(failures)


if __name__ == "__main__":
    manifest = Path(sys.argv[1]).read_bytes()
    base = None
    for arg in sys.argv[2:]:
        data = json.loads(Path(arg).read_text())
        assert hashlib.sha256(manifest).hexdigest() == data["manifest"]
        print(arg, data["version"], data["backend"])
        failed = summarize(json.loads(manifest), data)
        other = {k: r["other_modules"] for k, r in data["rows"].items() if "full" in r}
        if base is None:
            base, reference = failed, other
        else:
            print("new misses", sorted(failed - base), "new exact", len(base - failed))
            print("changed non-code results", sorted(k for k in reference if reference[k] != other[k]))
