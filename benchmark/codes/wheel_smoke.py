"""Run from the first fixture directory using a clean wheel environment."""
from __future__ import annotations

import importlib.metadata
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import blindsight


def check():
    assert "site-packages" in blindsight.__file__, blindsight.__file__
    assert blindsight.__version__ == importlib.metadata.version("blindsight")
    extra = importlib.util.find_spec("zxingcpp") is not None
    scripts = Path(sys.executable).parent
    cli = scripts / "blindsight"
    assert subprocess.check_output([cli, "--version"]).decode().strip() == f"blindsight {blindsight.__version__}"
    messages = [dict(method="initialize", params={"protocolVersion": "2025-06-18"}),
                dict(method="tools/list", params={})]
    truth = json.loads(Path("manifest.json").read_text())
    expected = {}
    for backend, path in [("opencv", "qr.png"), ("opencv", "sample40.png"), ("zxing", "qr.png"),
                          ("zxing", "sample.png"), ("zxing", "code128.png")]:
        opts = dict(source=path, modules=["codes"], format="json", codes_backend=backend)
        data = blindsight.extract(path, ["codes"], codes_backend=backend).to_json()
        result = data["modules"]["codes"]
        if backend == "zxing" and not extra:
            assert not result["available"] and "[codes]" in result["note"]
        else:
            labels = [[c["type"], c["value"]] for c in result["data"]["codes"]]
            assert labels == truth[path]["expected"]
        args = [cli, path, "-m", "codes", "-f", "json", "--codes-backend", backend]
        assert json.loads(subprocess.check_output(args, timeout=15)) == data
        expected[len(messages)] = data
        messages.append(dict(method="tools/call", params={"name": "describe_image", "arguments": opts}))
    messages.extend([dict(method="tools/call", params={"name": "describe_image",
                                                      "arguments": dict(source="missing", modules=["layout"])}),
                     dict(method="ping")])
    raw = "".join(json.dumps({**msg, "jsonrpc": "2.0", "id": i}) + "\n" for i, msg in enumerate(messages))
    res = subprocess.run([scripts / "blindsight-mcp"], input=raw, capture_output=True,
                         text=True, check=True, timeout=15)
    responses = [json.loads(line)["result"] for line in res.stdout.splitlines()]
    assert len(responses) == len(messages)
    assert "codes_backend" in responses[1]["tools"][0]["inputSchema"]["properties"]
    for i, data in expected.items():
        assert json.loads(responses[i]["content"][0]["text"]) == data
    assert responses[-2]["isError"] and responses[-1] == {}
    print(f"Wheel with zxing={extra}. CLI, library and MCP agree on {len(expected)} cases.")


if __name__ == "__main__":
    check()
