"""Verify the installed, unchanged public interfaces on selected frozen cases."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys

import jsonschema
import cv2
import blindsight

root = Path(sys.argv[1]).resolve()
expected_install = Path(sys.argv[2]).resolve()
if not Path(blindsight.__file__).resolve().is_relative_to(expected_install):
    raise RuntimeError(f"not installed package: {blindsight.__file__}")

freeze = json.loads(Path(__file__).with_name("freeze.json").read_text())
cv2.setNumThreads(1)

def checked(item):
    p = root / item["file"]
    assert hashlib.sha256(p.read_bytes()).hexdigest() == item["sha256"]
    return str(p)

cases=[]
sources={s["id"]:s for s in freeze["browser"]["sources"]}
for c in freeze["browser"]["cases"]:
    if c["kind"]=="positive":
        r=checked({"file":c["reference"],"sha256":c["sha256"]})
        for n,t in sources[c["source"]]["templates"].items():
            cases.append((c["id"]+"-"+n,checked(t),r))
for c in freeze["controls"]:
    n=str(c["query_size"])
    cases.append((c["id"],checked(c["templates"][n]),checked(c["reference"])))

expected=[]
for name,q,r in cases:
    py=blindsight.find_occurrences(q,r)
    cli=json.loads(subprocess.check_output([sys.executable,"-m","blindsight",q,
                         "--find-occurrences-in",r,"-f","json"],cwd=root))
    assert py==cli, (name,py,cli)
    expected.append(py)

messages=[{"jsonrpc":"2.0","id":1,"method":"initialize","params":{
    "protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"benchmark","version":"1"}}},
    {"jsonrpc":"2.0","method":"notifications/initialized"},
    {"jsonrpc":"2.0","id":2,"method":"tools/list"}]
messages += [{"jsonrpc":"2.0","id":i+3,"method":"tools/call","params":{"name":"find_occurrences",
                "arguments":{"query":q,"reference":r,"format":"json"}}}
             for i,(_,q,r) in enumerate(cases)]
wire="".join(json.dumps(m)+"\n" for m in messages)
for strict in ("0","1"):
    env={**os.environ,"BLINDSIGHT_MCP_JSON_ONLY":strict}
    p=subprocess.run([sys.executable,"-m","blindsight.mcp_server"],input=wire,text=True,
                     capture_output=True,check=True,env=env,cwd=root)
    replies={m["id"]:m["result"] for line in p.stdout.splitlines() if "id" in (m:=json.loads(line))}
    tool=next(t for t in replies[2]["tools"] if t["name"]=="find_occurrences")
    if strict=="1":
        schema=tool["outputSchema"]
    else:
        assert "outputSchema" not in tool
    for i,item in enumerate(expected):
        result=replies[i+3]
        assert not result["isError"]
        assert result["structuredContent"]==item==json.loads(result["content"][0]["text"]),cases[i][0]
        if strict=="1":
            jsonschema.validate(item,schema)
print(json.dumps({"version":blindsight.__version__,"python_cli_equal":len(cases),
                  "mcp_std_io_equal":2*len(cases),"strict_schema_validated":len(cases),
                  "statuses":sorted({x["status"] for x in expected})}))
