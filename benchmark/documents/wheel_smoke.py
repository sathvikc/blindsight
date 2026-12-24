"""Exercise the installed package outside the source checkout, with OCR optional."""
import importlib.metadata
import json
import subprocess
import sys
from pathlib import Path

import blindsight

scripts = Path(sys.executable).parent
assert "site-packages" in blindsight.__file__, blindsight.__file__
assert blindsight.__version__ == importlib.metadata.version("blindsight")
assert subprocess.check_output([scripts / "blindsight", "--version"]).decode().strip() == f"blindsight {blindsight.__version__}"
manifest = json.loads(Path("manifest.json").read_text())
cases = [(manifest[1], "tables"), (manifest[48], "ocr")]
messages = []
expected = []
for row, module in cases:
    source = row["file"]
    result = blindsight.extract(source, [module]).to_json()
    data = result["modules"][module]
    if module == "tables":
        assert data["data"]["count"] == 1
        assert data["data"]["tables"][0]["cells"] == row["cells"]
    else:
        assert "Total " + row["amount"] in data["data"]["lines"]
    assert json.loads(subprocess.check_output([scripts / "blindsight", source, "-m", module, "-f", "json"], timeout=30)) == result
    expected.append(result)
    messages.append(dict(method="tools/call", params={"name": "describe_image", "arguments": {"source": source, "modules": [module], "format": "json"}}))
messages.append(dict(method="tools/call", params={"name": "read_text", "arguments": {"source": cases[1][0]["file"]}}))
raw = "".join(json.dumps({**msg, "jsonrpc": "2.0", "id": i})+"\n" for i,msg in enumerate(messages))
res = subprocess.run([scripts / "blindsight-mcp"], input=raw, capture_output=True, text=True, check=True, timeout=45)
answers = [json.loads(line)["result"] for line in res.stdout.splitlines()]
assert len(answers) == 3
for data, answer in zip(expected, answers):
    assert json.loads(answer["content"][0]["text"]) == data
assert "Total " + cases[1][0]["amount"] in answers[-1]["content"][0]["text"]
print("Wheel CLI, library and MCP agree on ruled table and receipt.")
