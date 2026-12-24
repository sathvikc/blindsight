import json, subprocess, sys
from pathlib import Path
import blindsight
assert "site-packages" in blindsight.__file__
assert blindsight.__version__ == "0.6.0"
source = str(Path(sys.argv[1]).resolve())
desc = blindsight.extract(source, modules=["codes", "stats"])
full = desc.to_text()
bounded = desc.to_text(max_chars=600)
assert len(bounded) <= 600
assert "https://sathvikc.github.io/lume-js/" in bounded
cli = [str(Path(sys.executable).parent / "blindsight")]
assert subprocess.check_output(cli + [source, "-m", "codes,stats", "--max-chars", "600"], text=True).rstrip("\n") == bounded
args = {"source": source, "modules": ["codes", "stats"], "max_chars": 600}
calls = [
  {"name": "describe_image", "arguments": args},
  {"name": "inspect_region", "arguments": {"source": source, "modules": ["codes"], "x0": 0, "y0": 0, "x1": 1, "y1": 1, "format": "json"}},
  {"name": "describe_image", "arguments": {**args, "format": "json"}},
]
raw = "".join(json.dumps({"jsonrpc":"2.0", "id": i, "method":"tools/call", "params": p})+"\n" for i,p in enumerate(calls))
proc = subprocess.run([str(Path(sys.executable).parent / "blindsight-mcp")], input=raw, text=True, capture_output=True, check=True)
out = [json.loads(line)["result"] for line in proc.stdout.splitlines()]
assert out[0]["content"][0]["text"] == bounded
assert json.loads(out[1]["content"][0]["text"])["region"]["box_pixels"] == [0,0,360,360]
assert out[2]["isError"]
print("Wheel Python, installed CLI and MCP agree; JSON crop and invalid budget passed")
