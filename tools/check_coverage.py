"""CI tripwire for the full Python package, not an accuracy or readiness score."""
import json
import sys
from pathlib import Path


def main(report: str) -> int:
    data = json.loads(Path(report).read_text())
    root = Path(__file__).resolve().parents[1]
    expected = {p.relative_to(root).as_posix() for p in (root / "blindsight").rglob("*.py")}
    actual = set(data["files"])
    if expected != actual or not data["meta"]["branch_coverage"]:
        raise SystemExit(f"Expected branch coverage for the entire package: {expected ^ actual}")
    totals = data["totals"]
    if totals["excluded_lines"]:
        raise SystemExit(f"Expected no excluded lines, got {totals['excluded_lines']}.")
    success = True
    for name, covered, total, baseline_hits, baseline_total in [
        ("statements", totals["covered_lines"], totals["num_statements"], 5258, 5739),
        ("branch exits", totals["covered_branches"], totals["num_branches"], 2056, 2424),
    ]:
        if not total:
            raise SystemExit(f"No measured {name}.")
        print(f"{name}: {covered}/{total} = {100 * covered / total:.2f}% (baseline: {baseline_hits}/{baseline_total})")
        success &= covered * baseline_total >= total * baseline_hits
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
