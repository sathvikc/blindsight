"""Compare installed entry points outside the checkout, including MCP stdio."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
SAMPLE = ("weather-jpeg", "diagram-shannon-edge", "checkout-touch", "fw9--2024-reexport",
          "florida-sep", "fw4--2025", "control-837-tint")
LEGACY = (("compare_images", "--compare-to", "image_changes", "render_changes"),
          ("locate_image", "--locate-in", "image_relation", "render_location"))


def check(root, target, operations):
    env = dict(os.environ, PYTHONPATH=str(target), PYTHONNOUSERSITE="1")
    scripts = target / "bin"
    rows = {r["id"]: r for r in json.loads((HERE / "manifest.json").read_text())}

    def command(*args, stdin=None):
        return subprocess.run(args, env=env, cwd=root, text=True, input=stdin, capture_output=True,
                              check=True).stdout.rstrip("\n")

    def python(code, *args):
        return command(sys.executable, "-c", code, *args)

    imported = python("import blindsight; print(blindsight.__file__)")
    assert Path(imported).is_relative_to(target)
    messages = [{"jsonrpc": "2.0", "id": 0, "method": "initialize",
                 "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                            "clientInfo": {"name": "test", "version": "1"}}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}]
    expected = {}
    digests = {}
    for name, flag, module, render in operations:
        code = (f"import json,sys; from blindsight import {name}; "
                f"from blindsight.{module} import {render}; "
                f"d={name}(*sys.argv[1:]); print(json.dumps([d,{render}(d)]))")
        for key in SAMPLE:
            q, r = [str(root / "cases" / rows[key][k]) for k in ("query", "reference")]
            data, text = json.loads(python(code, q, r))
            for fmt in ("json", "text"):
                raw = command(scripts / "blindsight", q, flag, r, "-f", fmt)
                assert (json.loads(raw) == data if fmt == "json" else raw == text), (name, key)
                args = {"query": q, "reference": r, "format": fmt}
                number = len(messages)
                messages.append({"jsonrpc": "2.0", "id": number, "method": "tools/call",
                                 "params": {"name": name, "arguments": args}})
                expected[number] = (fmt, data, text)
            payload = json.dumps([data, text], sort_keys=True)
            digests[name + "/" + key] = sha256(payload.encode()).hexdigest()

    stdin = "".join(json.dumps(m) + "\n" for m in messages)
    responses = [json.loads(line) for line in command(scripts / "blindsight-mcp",
                                                      stdin=stdin).splitlines()]
    assert len(responses) == len(expected) + 2
    tools = responses[1]["result"]["tools"]
    assert all(op[0] in {t["name"] for t in tools} for op in operations)
    for response in responses[2:]:
        fmt, data, text = expected.pop(response["id"])
        result = response["result"]
        assert not result.get("isError")
        raw = result["content"][0]["text"]
        assert (json.loads(raw) == data if fmt == "json" else raw == text), response["id"]
    assert not expected
    return digests, tools


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for arg in ("root", "baseline", "current"):
        p.add_argument(arg, type=Path)
    args = p.parse_args()
    before, tools = check(args.root.resolve(), args.baseline.resolve(), LEGACY)
    after, current = check(args.root.resolve(), args.current.resolve(), LEGACY)
    assert before == after and all(tool in current for tool in tools)
    print(json.dumps(dict(installed_python_cli_stdio_equal=True, legacy_matches=after,
                          original_schemas=len(tools)), indent=2))
