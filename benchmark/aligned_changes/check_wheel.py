"""Verify actual installed Python, CLI and MCP payloads against saved evidence."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import subprocess

from blindsight import compare_images, __version__
from blindsight.image_changes import render_changes

HERE=Path(__file__).resolve().parent
IDS=("balanced-rotation-opaque","fruit-jpeg-opaque","diagram-shannon-rotation-opaque",
     "mock-907-jpeg-opaque","uspop-jpeg-opaque","balanced-rotation-unchanged",
     "fruit-jpeg-unchanged","fruit-rotation-tint","fruit-jpeg-two_patches",
     "diagram-basic-rotation-stroke","repeat-391","partial-391","radishes-vs-fruit")

def run(root,scripts):
    rows=json.loads((HERE/"confirm.json").read_text())["rows"]
    selected=[r for r in rows if r["id"] in IDS]
    assert len(selected)==len(IDS)
    assert __version__=="0.12.0"
    expected=[];rpc=[]
    for row in selected:
        q=(root/"inputs"/row["query"]).resolve()
        r=(root/"inputs"/row["reference"]).resolve()
        result=compare_images(q,r)
        assert result==row["candidate"],row["id"]
        text=render_changes(result)
        for fmt in ("json","text"):
            output=subprocess.check_output([str(scripts/"blindsight"),str(q),"--compare-to",str(r),"-f",fmt],text=True)
            assert json.loads(output)==result if fmt=="json" else output.rstrip("\n")==text
            rpc.append({"jsonrpc":"2.0","id":len(rpc)+1,"method":"tools/call",
                        "params":{"name":"compare_images","arguments":{"query":str(q),"reference":str(r),"format":fmt}}})
            expected.append((fmt,result,text))
        print(row["id"],"installed API + CLI",flush=True)
    p=subprocess.run([str(scripts/"blindsight-mcp")],input="".join(json.dumps(x)+"\n" for x in rpc),
                     capture_output=True,text=True,check=True)
    responses=[json.loads(line) for line in p.stdout.splitlines()]
    assert len(responses)==len(expected)
    for response,(fmt,result,text) in zip(responses,expected):
        assert not response["result"]["isError"]
        value=response["result"]["content"][0]["text"]
        assert json.loads(value)==result if fmt=="json" else value==text
    print(len(selected),"installed paired API/CLI/MCP text+JSON cases match")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("scripts",type=Path)
    a=p.parse_args();run(a.root,a.scripts)
