"""Summarize frozen integer-literal experiment without interpreting text as facts."""
import json
import re
import statistics
from pathlib import Path

HERE = Path(__file__).parent
VALID = re.compile(r"\$?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)\Z")


def norm(s):
    return re.sub(r"\s*,\s*", ",", s.strip())


def summarize(data):
    rows = data["rows"]
    numeric = [r for r in rows if r["expected"]]
    blanks = [r for r in rows if not r["expected"]]
    def value(row, mode):
        return norm(row["readings"][mode]["reading"])
    def valid(s):
        return bool(VALID.fullmatch(s))
    def result(mode):
        scores = [value(r, mode) for r in numeric]
        truth = [r["expected"] for r in numeric]
        return {"exact": sum(s == t for s, t in zip(scores, truth)),
                "wrong_numeric": sum(valid(s) and s != t for s, t in zip(scores, truth)),
                "abstained": sum(not valid(s) for s in scores),
                "blank_numeric": sum(valid(value(r, mode)) for r in blanks),
                "blank_nonempty_raw": sum(bool(value(r, mode)) for r in blanks),
                "median_wall_ms": round(statistics.median(r["readings"][mode]["wall_ms"] for r in rows), 1),
                "median_cpu_ms": round(statistics.median(r["readings"][mode]["cpu_ms"] for r in rows), 1)}
    warnings = []
    wrong_agreements = []
    lost = []
    for r in numeric:
        b, p, a = [value(r, m) for m in ("baseline", "psm7", "psm8")]
        truth = r["expected"]
        if b == truth and p != truth:
            lost.append([r["fixture"], r["target"], truth, p])
        if valid(p) and valid(a) and p != a:
            warnings.append([r["fixture"], r["target"], truth, p, a, p != truth])
        if valid(p) and p == a and p != truth:
            wrong_agreements.append([r["fixture"], r["target"], truth, p])
    return {"numeric_targets": len(numeric), "blank_controls": len(blanks),
            "modes": {m: result(m) for m in rows[0]["readings"]},
            "true_warnings": sum(w[-1] for w in warnings),
            "false_warnings": sum(not w[-1] for w in warnings),
            "warnings": warnings, "wrong_agreements": wrong_agreements,
            "baseline_correct_lost": lost,
            "median_additional_pair_cpu_ms": round(statistics.median(
                r["readings"]["psm7"]["cpu_ms"] + r["readings"]["psm8"]["cpu_ms"] for r in rows), 1),
            "median_additional_pair_wall_ms": round(statistics.median(
                r["readings"]["psm7"]["wall_ms"] + r["readings"]["psm8"]["wall_ms"] for r in rows), 1)}


if __name__ == "__main__":
    print(json.dumps({s: summarize(json.loads((HERE / (s + ".json")).read_text()))
                      for s in ("development", "confirmation")}, indent=2))
