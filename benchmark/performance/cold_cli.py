"""Fresh-Python-process CLI timings on one frozen synthetic receipt."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from profile import clock, diff, MODULES


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--main", type=Path, required=True)
    p.add_argument("--current", type=Path, required=True)
    p.add_argument("--candidate", type=Path, required=True)
    p.add_argument("--manifest", type=Path, required=True)
    p.add_argument("--runs", type=int, default=3)
    a = p.parse_args()
    receipt = next(x for x in json.loads(a.manifest.read_text()) if x["id"]=="receipt")
    assert hashlib.sha256(Path(receipt["path"]).read_bytes()).hexdigest() == receipt["sha256"]
    out = []
    items = (("main", a.main), ("0.7.1", a.current), ("candidate", a.candidate))
    for repeat in range(a.runs):
        for label, repo in items if repeat%2==0 else items[::-1]:
            # OS filesystem caches deliberately not flushed.
            env = {**os.environ, "PYTHONPATH": str(repo.resolve())}
            start = clock()
            result = subprocess.run([sys.executable, "-m", "blindsight", receipt["path"],
                                     "--modules", ",".join(MODULES), "--format", "json"],
                                    cwd=repo, env=env, check=True, capture_output=True)
            elapsed = diff(start)
            value = json.loads(result.stdout)
            value["source"] = "receipt"
            canon = json.dumps(value, ensure_ascii=False, sort_keys=True,
                               separators=(",", ":")).encode()
            out.append({"repeat": repeat, "implementation": label, "time": elapsed,
                        "stdout_bytes": len(result.stdout), "canonical_sha256": hashlib.sha256(canon).hexdigest()})
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
