"""Prevent a coverage win in one module from hiding a regression in another."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASELINE = Path(__file__).with_name("coverage-baseline.json")


def changed_lines(base: str, path: str) -> set[int]:
    if not re.fullmatch(r"[0-9a-f]{40}", base):
        raise ValueError("Expected an exact 40-character baseline commit.")
    diff = subprocess.check_output(
        ["git", "diff", "--no-ext-diff", "--no-color", "--unified=0", base, "HEAD", "--", path],
        cwd=ROOT, text=True,
    )
    result = set()
    for start, count in re.findall(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", diff, re.M):
        result.update(range(int(start), int(start) + int(count or 1)))
    return result


def suite_errors(path: Path) -> list[str]:
    root = ET.parse(path).getroot()
    cases = list(root.iter("testcase"))
    if not cases:
        return ["No test cases in the pinned-run JUnit report."]
    return [f"{case.get('classname')}.{case.get('name')}: {node.tag} ({node.get('message', '')})"
            for case in cases for node in case if node.tag in {"skipped", "error", "failure"}]


def evaluate(report, baseline, expected, changes):
    errors = []
    if set(report["files"]) != expected or not report["meta"]["branch_coverage"]:
        errors.append("Expected branch coverage for the entire shipped Python package.")
    totals = report["totals"]
    if totals["excluded_lines"]:
        errors.append(f"{totals['excluded_lines']} source lines excluded.")
    floors = baseline["totals"]
    for name, hits, total, past_hits, past_total in [
        ("statements", totals["covered_lines"], totals["num_statements"], floors["covered_statements"], floors["statements"]),
        ("branch exits", totals["covered_branches"], totals["num_branches"], floors["covered_branch_exits"], floors["branch_exits"]),
    ]:
        print(f"{name}: {hits}/{total} (reference {past_hits}/{past_total})")
        if not total or hits * past_total < total * past_hits:
            errors.append(f"{name} fell below the recorded ratio.")
    for name, measured in sorted(report["files"].items()):
        missing = measured["missing_lines"]
        branches = measured["missing_branches"]
        prior = baseline["files"].get(name, [0, 0])
        if len(missing) > prior[0] or len(branches) > prior[1]:
            errors.append(f"{name}: missed {len(missing)} statements/{len(branches)} branch exits; caps {prior}.")
        added = changes.get(name, set())
        gaps = sorted(added.intersection(missing))
        arcs = [b for b in branches if b[0] in added or b[1] in added]
        if gaps or arcs:
            errors.append(f"{name}: changed untested lines {gaps}, branch exits {arcs}.")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--junit", type=Path, required=True)
    parser.add_argument("--base", help="base commit to check new and edited lines")
    args = parser.parse_args()
    expected = {p.relative_to(ROOT).as_posix() for p in (ROOT / "blindsight").rglob("*.py")}
    changes = {p: changed_lines(args.base, p) for p in expected} if args.base else {}
    if not args.base:
        print("No predecessor supplied: file caps and total floors apply; no diff check.")
    errors = evaluate(json.loads(args.report.read_text()), json.loads(BASELINE.read_text()), expected, changes)
    errors.extend(suite_errors(args.junit))
    if errors:
        raise SystemExit("\n".join(errors))


if __name__ == "__main__":
    main()
