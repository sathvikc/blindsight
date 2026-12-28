"""Run isolated benchmark CLI checks; never write to historic evidence."""
from pathlib import Path
import csv
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
BM = ROOT / "benchmark"
HISTORICAL = ("scorecard.csv", "ground_truth.json", "test_sheet.md")
digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()

def run(script, *args, cwd=ROOT):
    return subprocess.run([sys.executable, str(BM / script), *map(str, args)],
                          cwd=cwd, text=True, capture_output=True)

def main():
    before = {name: digest(BM / name) for name in HISTORICAL}
    historical = run("score.py")
    assert historical.returncode == 0
    assert "93% (27)" in historical.stdout and "94% (27)" in historical.stdout
    assert "11% (9)" in historical.stdout and "100% (9)" in historical.stdout
    assert "half the token cost" not in historical.stdout
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "benchmark").mkdir()
        (tmp / "examples/results").mkdir(parents=True)
        for name in HISTORICAL:
            shutil.copyfile(BM / name, tmp / "benchmark" / name)
        default = run("make_test_sheet.py", cwd=tmp)
        assert default.returncode == 0, default.stderr
        out = tmp / "benchmark/out"
        with (out / "scorecard.csv").open(newline="") as f:
            rows = list(csv.DictReader(f))
        assert len(rows) == 36 and all(not r["descriptor_grade"] and not r["image_grade"] for r in rows)
        assert str(Path("benchmark/out/scorecard.csv")) in default.stdout
        assert {name: digest(tmp / "benchmark" / name) for name in HISTORICAL} == before
        immutable = {p.name: digest(p) for p in out.iterdir()}
        assert run("make_test_sheet.py", cwd=tmp).returncode == 1
        assert {p.name: digest(p) for p in out.iterdir()} == immutable
        assert run("make_test_sheet.py", "--out", "benchmark", cwd=tmp).returncode == 1
        assert {name: digest(tmp / "benchmark" / name) for name in HISTORICAL} == before
        for name in ("test_sheet.md", "scorecard.csv"):
            target = tmp / ("only-" + name)
            target.mkdir()
            (target / name).write_text("keep me")
            assert run("make_test_sheet.py", "--out", target, cwd=tmp).returncode == 1
            assert list(target.iterdir()) == [target / name]
            assert (target / name).read_text() == "keep me"
        symlink = tmp / "symlink"
        symlink.mkdir()
        (symlink / "scorecard.csv").symlink_to(tmp / "nonexistent")
        assert run("make_test_sheet.py", "--out", symlink, cwd=tmp).returncode == 1
        assert not (symlink / "test_sheet.md").exists()
        assert not (tmp / "nonexistent").exists()
        scorecard = tmp / "dummy.csv"
        columns = ["type", "descriptor_grade", "image_grade"]
        def score(rows, header=columns):
            with scorecard.open("w", newline="") as f:
                w = csv.writer(f)
                w.writerow(header)
                w.writerows(rows)
            return run("score.py", "--scorecard", scorecard)
        result = score([["factual", "1", ".5"], ["factual", "", "1"], ["perceptual", "0", ""]])
        assert result.returncode == 0 and "100% (1)" in result.stdout and "75% (2)" in result.stdout
        assert "ungraded cells — descriptor: 1, image: 1" in result.stdout
        negatives = ["NaN", "sNaN", "Infinity", "-Infinity", "-0.5", "2", "abc", "0.25",
                     "1.0000000000000000001", "1e-999"]
        for invalid in negatives:
            for col in (1, 2):
                row = ["factual", "1", "1"]
                row[col] = invalid
                r = score([["factual", "1", "1"], row])
                assert r.returncode == 1 and not r.stdout and f"line 3" in r.stderr, (invalid, r)
        for bad_type in ("", "fact", "other"):
            r = score([[bad_type, "1", "1"]])
            assert r.returncode == 1 and not r.stdout and "unknown question type" in r.stderr
        for header, row in [(["type", "descriptor_grade"], ["factual", "1"]),
                            (columns + ["type"], ["factual", "1", "1", "factual"]),
                            (columns, ["factual", "1"]),
                            (columns, ["factual", "1", "1", "extra"])]:
            r = score([row], header)
            assert r.returncode == 1 and not r.stdout
        assert {name: digest(BM / name) for name in HISTORICAL} == before
    print(json.dumps({"history_sha256": before, "historical_score": historical.stdout.strip(),
                      "fresh_blank_rows": 36, "overwrite_refusals": 5, "bad_grade_cells": 20,
                      "bad_types": 3, "malformed_csv": 4, "partial_grades": "pass"}, indent=2))

if __name__ == "__main__":
    main()
