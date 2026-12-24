"""Offline wheel check. Run from outside checkout after regenerating rasters."""

from __future__ import annotations

import json
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path

import blindsight

HERE = Path(__file__).resolve().parent


def check(root: Path):
    assert version("blindsight") == blindsight.__version__ == "0.8.0"
    print(blindsight.__file__)
    assert HERE.parents[1] not in Path(blindsight.__file__).resolve().parents
    assert (
        subprocess.check_output(["blindsight", "--version"], text=True).strip()
        == "blindsight 0.8.0"
    )
    for split in ("dev", "confirm"):
        rows = json.loads((HERE / f"{split}-after.json").read_text())["rows"]
        for name, row in rows.items():
            d = blindsight.extract(str(root / (name + ".png")), modules=["diagram"])
            assert d.to_json()["modules"] == row["modules"], name
        print(split, len(rows), "module payloads reproduced")

    path = str(root / "Shannon_communication_system.png")
    d = blindsight.extract(path, modules=["diagram"])
    assert d.diagram_path(0, 3) == [0, 1, 2, 3]
    assert d.diagram_path(5, 3) == [4, 2, 3]
    assert d.diagram_path(3, 0) is None
    print(d.to_text())
    data = json.loads(
        subprocess.check_output(["blindsight", path, "-m", "diagram", "-f", "json"])
    )
    assert data == d.to_json()
    message = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": "describe_image",
            "arguments": {"source": path, "modules": ["diagram"], "format": "json"},
        },
    }
    result = json.loads(
        subprocess.check_output(
            ["blindsight-mcp"], input=json.dumps(message) + "\n", text=True
        )
    )["result"]
    assert json.loads(result["content"][0]["text"]) == data
    print("Directed routes, CLI and MCP verified")


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve())
