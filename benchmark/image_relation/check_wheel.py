"""Verify exact saved payloads through an installed wheel and real MCP stdio."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import subprocess

from blindsight import locate_image
from blindsight.image_relation import render_location

HERE=Path(__file__).resolve().parent
IDS=("garden-crop","balanced-rotate","watertown-quarter","diagram-basic-rotate",
     "mock-197-reencode","uspop-crop","sales-rotate","repeat-201","lattice-201",
     "flat-333","partial-201","balanced-vs-plains")

def run(root, scripts):
    rows=json.loads((HERE/"confirm.json").read_text())
    selected=[row for row in rows if row["id"] in IDS]
    assert len(selected)==len(IDS)
    rpc=[]; expected=[]
    for row in selected:
        q=(root/"inputs"/row["query"]).resolve()
        r=(root/"inputs"/row["reference"]).resolve()
        result=locate_image(q,r)
        assert result==row["result"],row["id"]
        text=render_location(result)
        for fmt in ("json","text"):
            output=subprocess.check_output([str(scripts/"blindsight"),str(q),"--locate-in",str(r),"-f",fmt],text=True)
            if fmt=="json":
                assert json.loads(output)==result
            else:
                assert output.rstrip("\n")==text
            rpc.append({"jsonrpc":"2.0","id":len(rpc)+1,"method":"tools/call",
                        "params":{"name":"locate_image","arguments":{"query":str(q),"reference":str(r),"format":fmt}}})
            expected.append((fmt,result,text))
        print(row["id"],"installed API + CLI",flush=True)
    p=subprocess.run([str(scripts/"blindsight-mcp")],input="".join(json.dumps(x)+"\n" for x in rpc),capture_output=True,text=True,check=True)
    responses=[json.loads(line) for line in p.stdout.splitlines()]
    assert len(responses)==len(expected)
    for response,(fmt,result,text) in zip(responses,expected):
        assert not response["result"]["isError"]
        value=response["result"]["content"][0]["text"]
        assert (json.loads(value)==result if fmt=="json" else value==text)
    print(len(selected),"installed API/CLI/MCP paired text+JSON examples match")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path);p.add_argument("scripts",type=Path)
    a=p.parse_args();run(a.root,a.scripts)
