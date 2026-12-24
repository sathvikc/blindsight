"""Audit redacted confirmation reports without invoking either decoder.

Run from any directory with Python 3.10+. The command prints one line per
group plus a paired change log and fails on a frozen confirmation gate.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from measure import compare, sha, summarize

ROOT = Path(__file__).resolve().parent
REVISIONS = {
    "baseline": "e67e432fd54b69eda3867bde75f59a61ff73a08b",
    "candidate": "da005c5e9b26ab2d7526af4d7b909488e587afba",
}


def pairs(row):
    return Counter(map(tuple, row["returned"]))


def audit(label, data, backend, manifest, truth):
    path = ROOT / "results" / f"{label}-{data}-{backend}.json"
    report = json.loads(path.read_text())
    assert report["revision"] == REVISIONS[label] and report["backend"] == backend
    assert report["fixture_manifest_sha256"] == sha(manifest)
    assert report["groups"] == summarize(report["results"])
    for target, row in zip(truth, report["results"], strict=True):
        assert (row["file"], row["group"]) == (target["file"], target["group"])
        assert len(row["times_ms"]) == 3
        # Reconstruct only aliases of declared UPC-A targets by digest.
        # No other unexpected content needs to be recovered or followed.
        aliases = {}
        for kind, value in target["expected"]:
            if kind == "UPC-A":
                alias = "0" + value
                aliases["sha256:" + hashlib.sha256(alias.encode()).hexdigest()] = alias
        observed = [(k, aliases.get(v, v) if k == "EAN-13" else v)
                    for k, v in row["returned"]]
        for key, value in compare(target["expected"], observed).items():
            assert row[key] == value, (path, row["file"], key)
    return report["results"]


def main():
    failures = []
    for data in ("photos", "synthetic"):
        manifest = ROOT / ("photo-manifest.json" if data == "photos" else "synthetic-manifest.json")
        truth = json.loads(manifest.read_text())
        assert len(truth) == (51 if data == "photos" else 180)
        for backend in ("opencv", "zxing"):
            groups = defaultdict(list)
            before, after = [audit(label, data, backend, manifest, truth) for label in REVISIONS]
            for target, old, new in zip(truth, before, after, strict=True):
                expected = Counter(map(tuple, target["expected"]))
                a, b = pairs(old), pairs(new)
                if a != b or old["status"] != new["status"]:
                    print("Changed", backend, target["file"], a, b, old["status"], new["status"])
                broken = any(not row["stable"] or
                             set(row["status"].values()) & {"backend_error", "unavailable", "unsupported"}
                             for row in (old, new))
                if (broken or (expected & a) - b or (b - expected) - (a - expected)
                        or old["exact_multiset"] and not new["exact_multiset"]
                        or old["representation_aliases"] > new["representation_aliases"]):
                    failures.append((backend, target["file"]))
                kind = target["expected"][0][0] if expected else target["file"].split("-")[0]
                groups[(target["group"], kind)].append((old, new))
            print(backend, "group type images expected matched missing exact_images empty "
                  "excess retail alias median_ms p95_ms")
            for group, rows in groups.items():
                for label, series in zip(REVISIONS, zip(*rows)):
                    summary = summarize(series)[group[0]]
                    print(label, *group, *(summary[key] for key in (
                        "images", "expected", "matched", "missing", "exact_target_multiset_images",
                        "empty_images", "excess", "unexpected_retail", "representation_aliases",
                        "median_ms", "p95_ms")))
    if failures:
        raise SystemExit(f"Confirmation gate failed: {failures}")
    print("Confirmation gate passed")


if __name__ == "__main__":
    main()
