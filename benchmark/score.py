#!/usr/bin/env python3
"""Tally a filled-in scorecard into the benchmark's headline numbers.

Reads ``scorecard.csv`` (produced by make_test_sheet.py and graded by you) and
reports the measured scores separately for factual and perceptual questions.
The counts are per condition: a missing grade is not a wrong answer and does
not establish a paired comparison. Costs are a separate measurement.

Grades per cell: 1 (correct), 0 (wrong), 0.5 (partial). Blank cells are ungraded.
Unknown categories and invalid nonblank grades cause the entire tally to fail.

Usage:
    python benchmark/score.py                       # reads benchmark/scorecard.csv
    python benchmark/score.py --scorecard path.csv
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path
from decimal import Decimal, InvalidOperation


def _parse_grade(raw: str):
    raw = raw.strip()
    if raw == "":
        return None
    try:
        val = Decimal(raw)
    except InvalidOperation:
        raise ValueError("expected 0, 0.5, 1 or a blank cell") from None
    if not val.is_finite() or val not in (Decimal(0), Decimal("0.5"), Decimal(1)):
        raise ValueError("expected 0, 0.5, 1 or a blank cell")
    return float(val)


def _pct(num: float, den: float) -> str:
    return f"{num / den:.0%}" if den else "  -"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--scorecard", default="benchmark/scorecard.csv")
    args = parser.parse_args(argv)

    path = Path(args.scorecard)
    if not path.is_file():
        print(f"error: no scorecard at {path}", file=sys.stderr)
        print("Run make_test_sheet.py first, then grade it.", file=sys.stderr)
        return 1

    # buckets[type][condition] = [graded_count, score_sum]
    buckets = {
        "factual": {"descriptor": [0, 0.0], "image": [0, 0.0]},
        "perceptual": {"descriptor": [0, 0.0], "image": [0, 0.0]},
    }
    ungraded = {"descriptor": 0, "image": 0}
    total_rows = 0

    try:
        with path.open(newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh, strict=True)
            required = {"type", "descriptor_grade", "image_grade"}
            fields = reader.fieldnames or []
            if not required.issubset(fields) or len(set(fields)) != len(fields):
                raise ValueError("missing or duplicate scorecard columns")
            for row in reader:
                total_rows += 1
                if None in row or any(value is None for value in row.values()):
                    raise ValueError(f"CSV line {reader.line_num}: wrong number of cells")
                qtype = row["type"].strip()
                if qtype not in buckets:
                    raise ValueError(f"CSV line {reader.line_num}: unknown question type {qtype!r}")
                for cond, col in (("descriptor", "descriptor_grade"),
                                  ("image", "image_grade")):
                    try:
                        grade = _parse_grade(row[col])
                    except ValueError as exc:
                        raise ValueError(f"CSV line {reader.line_num}, {col}: {exc}") from None
                    if grade is None:
                        ungraded[cond] += 1
                        continue
                    buckets[qtype][cond][0] += 1
                    buckets[qtype][cond][1] += grade
    except (OSError, csv.Error, ValueError) as exc:
        print(f"error: {path}: {exc}", file=sys.stderr)
        return 1

    def line(label: str, cond: str) -> str:
        cells = []
        for qtype in ("factual", "perceptual"):
            cnt, ssum = buckets[qtype][cond]
            cells.append(f"{_pct(ssum, cnt):>10} ({int(cnt)})")
        # overall
        cnt = sum(buckets[t][cond][0] for t in buckets)
        ssum = sum(buckets[t][cond][1] for t in buckets)
        cells.append(f"{_pct(ssum, cnt):>10} ({int(cnt)})")
        return f"{label:<20}" + "".join(f"{c:>18}" for c in cells)

    print()
    print(f"{'':<20}{'factual':>18}{'perceptual':>18}{'overall':>18}")
    print("-" * 74)
    print(line("descriptor (text)", "descriptor"))
    print(line("image (control)", "image"))
    print("-" * 74)
    print("cells show mean score (n graded). 1=correct, 0.5=partial, 0=wrong.")

    if ungraded["descriptor"] or ungraded["image"]:
        print()
        print(f"ungraded cells — descriptor: {ungraded['descriptor']}, "
              f"image: {ungraded['image']} (of {total_rows} questions each). "
              f"Fill them in scorecard.csv for a complete tally.")

    print("Counts are per condition, not necessarily paired. "
          "Token estimates are separate (token_savings.py).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
