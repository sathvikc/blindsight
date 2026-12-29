"""Replay frozen scans using a clean installed wheel and both MCP protocol generations."""
import hashlib
import importlib.metadata
import json
import subprocess
import sys
from pathlib import Path

from blindsight import measure_color_runs

freeze = json.loads(Path("freeze.json").read_text())
tol = json.loads(Path("tolerance-freeze.json").read_text())
expect = json.loads(Path("product-results.json").read_text())
plans = freeze["plans"] + tol["plans"]
entries = Path(sys.executable).parent
result = {"version": importlib.metadata.version("blindsight"),
          "deps": {name: importlib.metadata.version(name) for name in ("numpy", "Pillow", "opencv-python")},
          "plans": {}}
assert result["version"] == "0.39.0"
requests = []
for index, plan in enumerate(plans, start=2):
    path = Path("rasters", plan["source"]+".png").resolve()
    assert hashlib.sha256(path.read_bytes()).hexdigest() == freeze["rasters"][f"rasters/{path.name}"]["sha256"]
    options = {k:plan[k] for k in ("color","axis","positions","span","tolerance")}
    py = measure_color_runs(path, **options)
    assert py == expect[plan["id"]]["candidate"], plan["id"]
    cli = json.loads(subprocess.check_output([entries/"blindsight", str(path), "--measure-color-runs", json.dumps(options), "-f", "json"], text=True))
    assert py == cli
    canonical = json.dumps(py, sort_keys=True, separators=(",",":")).encode()
    result["plans"][plan["id"]] = {"canonical_sha256":hashlib.sha256(canonical).hexdigest(),
                                  "strips":len(py["strips"]), "python_cli_equal":True}
    requests.append({"jsonrpc":"2.0","id":index,"method":"tools/call",
                     "params":{"name":"measure_color_runs","arguments":{"source":str(path),**options,"format":"json"}}})
for protocol in ("2025-06-18","2024-11-05"):
    start=[{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":protocol,
           "clientInfo":{"name":"scanline-benchmark","version":"1"},"capabilities":{}}},
           {"jsonrpc":"2.0","method":"notifications/initialized"}]
    raw=subprocess.check_output([entries/"blindsight-mcp"],input="".join(json.dumps(q)+"\n" for q in start+requests),text=True)
    replies=[json.loads(line) for line in raw.splitlines()]
    assert replies[0]["result"]["serverInfo"]["version"] == result["version"]
    assert replies[0]["result"]["protocolVersion"]==protocol
    for p,reply in zip(plans,replies[1:],strict=True):
        answer=reply["result"]; assert not answer["isError"]
        existing=expect[p["id"]]["candidate"]
        assert json.loads(answer["content"][0]["text"])==existing
        if protocol=="2025-06-18":
            assert answer["structuredContent"]==existing
        else:
            assert "structuredContent" not in answer
        result["plans"][p["id"]][protocol]=True
Path("installed-results.json").write_text(json.dumps(result,indent=2)+"\n")
print("Installed Python, CLI, modern and legacy MCP all match:",
      len(plans),"plans,",sum(p["strips"] for p in result["plans"].values()),"strips")
