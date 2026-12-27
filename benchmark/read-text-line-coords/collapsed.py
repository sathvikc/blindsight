"""Supplement: both collapsed real CDC boxes, and dark-pixel witnesses."""
from pathlib import Path
import argparse,hashlib,json,subprocess,os
import numpy as np
from PIL import Image

HERE=Path(__file__).resolve().parent
def main(args):
    base=json.loads(args.base_json.read_text());new=json.loads(args.candidate_json.read_text())
    source=args.source.resolve();assert hashlib.sha256(source.read_bytes()).hexdigest()==base["fixtures"]["cdc570.png"]
    a,b=base["records"][0],new["records"][0]
    assert a["id"]==b["id"]=="cdc"
    with Image.open(source) as im:
        assert im.mode=="RGB"
        dark=np.asarray(im.convert("L"))<128
    rows=[]
    for x,y in zip(a["lines"],b["lines"]):
        if x["oracle_pixels"] is None or x["old_pixels"] is not None:continue
        results={}
        for key,interpreter,entry in (("before",args.base,x),("after",args.candidate,y)):
            params={"name":"inspect_region","arguments":{"source":source.name,"modules":["stats"],"format":"json",**dict(zip(("x0","y0","x1","y1"),entry["reported"]))}}
            messages=[{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18"}},
                      {"jsonrpc":"2.0","id":2,"method":"tools/call","params":params}]
            run=subprocess.run([str(interpreter.absolute()),"-m","blindsight.mcp_server"],input="".join(json.dumps(m)+"\n" for m in messages),cwd=source.parent,text=True,capture_output=True,check=True,env={**os.environ,"OMP_THREAD_LIMIT":"1"},timeout=30)
            reply=json.loads(run.stdout.splitlines()[-1])["result"]
            results[key]={"coords":entry["reported"],"isError":reply["isError"]}
            if reply["isError"]:results[key]["message"]=reply["content"][0]["text"]
            else:results[key]["region"]=reply["structuredContent"]["region"]
        assert results["before"]["isError"] and not results["after"]["isError"]
        assert results["after"]["region"]["box_pixels"]==x["oracle_pixels"]
        l,t,r,bottom=x["oracle_pixels"]
        rows.append({"line_index":x["i"],"oracle_pixels":x["oracle_pixels"],"dark_pixels_lt128":int(dark[t:bottom,l:r].sum()),**results})
    assert len(rows)==2
    args.out.write_text(json.dumps({"source_sha256":base["fixtures"]["cdc570.png"],"rows":rows},indent=2)+"\n")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("base","candidate","base-json","candidate-json","source","out"):p.add_argument("--"+key,type=Path,required=True)
    main(p.parse_args())
