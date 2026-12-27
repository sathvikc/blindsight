"""Check only the intended four result changes per frozen Pillow build."""
import gzip
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
for version in ("13.0.0", "10.4.0"):
    with gzip.open(HERE / f"base-{version}.json.gz", "rt") as f:
        base = json.load(f)
    with gzip.open(HERE / f"candidate-{version}.json.gz", "rt") as f:
        candidate = json.load(f)
    assert base["fixtures"] == candidate["fixtures"]
    assert len(base["rows"]) == len(candidate["rows"]) == 46
    changes = []
    for before, after in zip(base["rows"], candidate["rows"]):
        if before == after:
            continue
        assert before["case"] == after["case"]
        assert before["limit"] == after["limit"]
        assert before["warnings"] == after["warnings"]
        assert before["png_load_calls"] and not after["png_load_calls"]
        assert before["status"] in ("aligned", "matches", "no_match")
        assert after["error"] == "ValueError"
        assert after["message"] == f"image exceeds {after['limit']} pixels"
        changes.append(before["case"])
    assert changes == ["viewport", "occ-reference", "occ-query", "occ-both"]
    print(version, "4 corrected, 42 unchanged")
