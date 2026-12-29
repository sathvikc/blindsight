"""Verify installed 0.35 batch and unchanged 0.34 single-query transports."""
from __future__ import annotations
import argparse,hashlib,json,os
from pathlib import Path
import subprocess,sys
import jsonschema


def run(target, args, stdin=None, strict=False):
    env={**os.environ,"PYTHONPATH":str(target),"BLINDSIGHT_MCP_JSON_ONLY":"1" if strict else "0"}
    return subprocess.run([sys.executable,*args],input=stdin,text=True,env=env,
                          capture_output=True,check=True,timeout=120).stdout


def api(target,cases,batch=False):
    script=(
        "import json,sys;from blindsight import measure_color_regions_batch as f;"
        "print(json.dumps([f(c['source'],c['queries']) for c in json.load(sys.stdin)]))"
        if batch else
        "import json,sys;from blindsight import measure_color_regions as f;"
        "print(json.dumps([{'results':[f(c['source'],**q) for q in c['queries']]} for c in json.load(sys.stdin)]))")
    return json.loads(run(target,["-c",script],json.dumps(cases)))


def mcp(target,cases,batch=False,protocol="2025-06-18",strict=False):
    req=[{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":protocol,
          "capabilities":{},"clientInfo":{"name":"batch-replay","version":"1"}}},
         {"jsonrpc":"2.0","method":"notifications/initialized"},
         {"jsonrpc":"2.0","id":2,"method":"tools/list"}]
    for c in cases:
        if batch:
            items=[{"source":c["source"],"queries":c["queries"],"format":"json"}]
            name="measure_color_regions_batch"
        else:
            items=[{"source":c["source"],**q,"format":"json"} for q in c["queries"]]
            name="measure_color_regions"
        for args in items:
            req.append({"jsonrpc":"2.0","id":len(req),"method":"tools/call",
                        "params":{"name":name,"arguments":args}})
    rows=[json.loads(line)["result"] for line in run(target,["-m","blindsight.mcp_server"],
          "".join(json.dumps(q)+"\n" for q in req),strict).splitlines()]
    if strict:
        tool=next(t for t in rows[1]["tools"] if t["name"]==name)
        schema=tool["outputSchema"]
    out=[]
    i=2
    for c in cases:
        per=[]
        for _ in range(1 if batch else len(c["queries"])):
            row=rows[i];i+=1
            assert not row["isError"],row
            data=json.loads(row["content"][0]["text"])
            if protocol=="2025-06-18":assert data==row["structuredContent"]
            if strict:jsonschema.validate(data,schema)
            per.append(data)
        out.append(per[0] if batch else {"results":per})
    return out


def cli(target,case,batch=False):
    if batch:
        cmd=[case["source"],"--measure-colors",json.dumps(case["queries"]),"-f","json"]
        return json.loads(run(target,["-m","blindsight",*cmd]))
    out=[]
    for q in case["queries"]:
        cmd=[case["source"],"--measure-color",q["color"],"-f","json"]
        for key in ("tolerance","min_pixels"):
            if key in q:cmd+=["--color-"+key.replace("_","-"),str(q[key])]
        if "crop" in q:cmd+=["--crop",*map(str,q["crop"])]
        out.append(json.loads(run(target,["-m","blindsight",*cmd])))
    return {"results":out}


def main():
    parser=argparse.ArgumentParser()
    for arg in ("work","before","after","out"):
        parser.add_argument(arg,type=Path)
    a=parser.parse_args()
    before,after,out=a.before.resolve(),a.after.resolve(),a.out.resolve()
    repo=Path(__file__).resolve().parent
    freeze=json.loads((repo/"freeze.json").read_text())
    proof=json.loads((repo/"proof.json").read_text())
    os.chdir(a.work)
    for path,digest in freeze["file_sha256"].items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    cases=[{**c,"queries":[{k:v for k,v in q.items() if v is not None} for q in c["queries"]]}
           for c in freeze["cases"]+freeze["controls"]]
    expected=[{"results":r["results"]} for r in proof]
    assert api(before,cases)==api(after,cases)==api(after,cases,batch=True)==expected
    assert mcp(before,cases)==mcp(after,cases)==expected
    for protocol,strict in (("2024-11-05",False),("2025-06-18",False),("2025-06-18",True)):
        assert mcp(after,cases,batch=True,protocol=protocol,strict=strict)==expected
    records=[]
    for c,e in zip(cases,expected):
        assert cli(before,c)==cli(after,c)==cli(after,c,batch=True)==e
        digest=hashlib.sha256(json.dumps(e,sort_keys=True,separators=(",",":")).encode()).hexdigest()
        records.append(dict(case=c["id"],queries=len(c["queries"]),exact_frozen_payload_sha256=digest,
                            all_old_new_single_batch_python_cli_mcp_equal=True,strict_schema_checked=True))
        print(c["id"],len(c["queries"]),"all installed interfaces exact",flush=True)
    out.write_text(json.dumps(records,indent=2)+"\n")


if __name__=="__main__":
    main()
