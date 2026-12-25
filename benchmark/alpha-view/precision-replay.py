"""Check installed 0.19.1 replay against frozen 0.19.0 receipts exactly."""
import gzip
import json
from pathlib import Path

here = Path(__file__).parent

def load(name):
    with gzip.open(here / name, "rt") as file:
        return {r["id"]: r["results"] for r in map(json.loads, file)}

def stable(result):
    return {k: stable(v) if isinstance(v, dict) else v for k, v in result.items() if k != "seconds"}

previous = load("candidate.jsonl.gz")
current = load("precision-candidate.jsonl.gz")
assert previous.keys() == current.keys()
for name in previous:
    assert previous[name].keys() == current[name].keys(), name
    for role in previous[name]:
        assert stable(previous[name][role]) == stable(current[name][role]), (name, role)
print(f"{len(previous)} original groups, {sum('mutant' in r for r in previous.values())} mutants; "
      f"{sum(map(len, previous.values()))} source/reference/mutant receipts exactly unchanged except elapsed time.")
