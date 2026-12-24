"""Verify the actual installed entry points against source extraction output."""
from pathlib import Path
from importlib.metadata import version
import json
import subprocess
import sys
import blindsight

def run(archive):
    assert version("blindsight")==blindsight.__version__=="0.10.1"
    installed=Path(blindsight.__file__).resolve()
    # A test virtualenv may itself live inside the checkout. Verify the
    # module came from site-packages, not the source directory.
    assert "site-packages" in installed.parts
    assert installed.parent != Path(__file__).resolve().parents[2]/"blindsight"
    assert subprocess.check_output(["blindsight","--version"],text=True).strip()=="blindsight 0.10.1"
    expected=json.loads(Path(archive).read_text())
    for source,payload in expected.items():
        d=blindsight.extract(source,modules=["scoped_diagram"])
        assert d.to_json()==payload,source
        cli=json.loads(subprocess.check_output(["blindsight",source,"-m","scoped_diagram","-f","json"],text=True))
        assert cli==payload,source
        message={"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"describe_image","arguments":{"source":source,"modules":["scoped_diagram"],"format":"json"}}}
        reply=json.loads(subprocess.check_output(["blindsight-mcp"],input=json.dumps(message)+"\n",text=True))
        assert json.loads(reply["result"]["content"][0]["text"])==payload,source
        expected_text=d.to_text()
        cli_text=subprocess.check_output(["blindsight",source,"-m","scoped_diagram","-f","text"],text=True)
        assert cli_text.removesuffix("\n")==expected_text,source
        message["params"]["arguments"]["format"]="text"
        reply=json.loads(subprocess.check_output(["blindsight-mcp"],input=json.dumps(message)+"\n",text=True))
        assert reply["result"]["content"][0]["text"]==expected_text,source
    print(len(expected),"installed Python, CLI and MCP JSON and text payloads match")

if __name__=="__main__":
    run(sys.argv[1])
