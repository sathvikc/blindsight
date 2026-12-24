"""Write the compact audit trail for one split to stdout."""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path


def export(manifest, reports):
    raw = Path(manifest).read_bytes()
    cases = json.loads(raw)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    fields = ["labels", "status", "ms", "tokens", "full_ms", "full_tokens"]
    writer.writerow(["name", "group", "sha256", "expected"] +
                    [f"{mode}_{key}" for mode in ("main", "opencv", "zxing") for key in fields])
    main, opencv, zxing = [json.loads(Path(report).read_text()) for report in reports]
    for report in (main, opencv, zxing):
        assert report["manifest"] == hashlib.sha256(raw).hexdigest()
    for name, case in cases.items():
        line = [name, case["group"], case["sha256"], json.dumps(case["expected"])]
        for report in (main, opencv, zxing):
            row = report["rows"][name]
            assert row.get("other_modules") == main["rows"][name].get("other_modules")
            data = row["codes"]["data"]
            labels = [[c["type"], c["value"]] for c in data.get("codes", [])]
            status = data.get("status", row["codes"]["note"])
            line.extend([json.dumps(labels), json.dumps(status),
                         row["selected"]["ms"], row["selected"]["tokens"],
                         row.get("full", {}).get("ms"), row.get("full", {}).get("tokens")])
        writer.writerow(line)


if __name__ == "__main__":
    export(sys.argv[1], sys.argv[2:])
