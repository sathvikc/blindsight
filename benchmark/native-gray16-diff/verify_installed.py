"""Verify actual frozen inputs through installed Python, CLI, and MCP stdio."""
import json,os,subprocess,sys
from pathlib import Path
import jsonschema

root=Path(sys.argv[1]).resolve()
base=Path(sys.argv[2]).absolute()
candidate=Path(sys.argv[3]).absolute()
rows=json.loads(Path(__file__).with_name("candidate.json").read_text())


def run(exe,args,stdin=None,strict=False):
    env={**os.environ,"BLINDSIGHT_MCP_JSON_ONLY":"1" if strict else "0"}
    env.pop("PYTHONPATH",None)
    return subprocess.run([str(exe),*args],input=stdin,text=True,check=True,capture_output=True,
                          cwd=root,env=env,timeout=90).stdout


def api(exe,requests):
    snippet="import json,sys;from blindsight import compare_pixel_changes as f;print(json.dumps([f(**x) for x in json.load(sys.stdin)]))"
    return json.loads(run(exe,["-I","-c",snippet],json.dumps(requests)))


def cli(exe,requests):
    out=[]
    for args in requests:
        cmd=["-I","-m","blindsight",args["first"],"--compare-pixels-to",args["second"],"--pixel-sample-mode","gray16"]
        if args.get("crop") is not None:cmd+=["--crop",*map(str,args["crop"])]
        out.append(json.loads(run(exe,cmd+["-f","json"])))
    return out


def mcp(exe,requests,protocol,strict):
    messages=[{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":protocol,"capabilities":{},"clientInfo":{"name":"gray16-replay","version":"1"}}},
              {"jsonrpc":"2.0","method":"notifications/initialized"},{"jsonrpc":"2.0","id":2,"method":"tools/list"}]
    for i,args in enumerate(requests,3):
        messages.append({"jsonrpc":"2.0","id":i,"method":"tools/call","params":{"name":"compare_pixel_changes","arguments":{**args,"format":"json"}}})
    responses=[json.loads(line)["result"] for line in run(exe,["-I","-m","blindsight.mcp_server"],"".join(json.dumps(x)+"\n" for x in messages),strict).splitlines()]
    schema=next(t for t in responses[1]["tools"] if t["name"]=="compare_pixel_changes").get("outputSchema")
    out=[]
    for r in responses[2:]:
        assert not r["isError"],r
        d=json.loads(r["content"][0]["text"])
        if protocol=="2025-06-18":assert d==r["structuredContent"]
        if strict and protocol=="2025-06-18":jsonschema.validate(d,schema)
        out.append(d)
    return out


req=[]
for row in rows:
    path=root/row["file"]
    derived=path if row["variant"]=="unsupported-gray-alpha16" else root/(path.stem+"-"+row["variant"]+".png")
    args={"first":str(path),"second":str(derived)}
    if row.get("crop") is not None:args["crop"]=row["crop"]
    req.append(args)
prior=api(base,req);assert prior==api(candidate,req)
selected=[{**r,"sample_mode":"gray16"} for r in req]
results=api(candidate,selected)
assert len(results)==len(rows)
for row,res in zip(rows,results):
    assert res["method"]=="same_coordinate_decoded_gray16" and res["color_space"]=="decoded-gray16"
    observed=row["observed"]
    assert all(res[k]==observed[k] for k in ("status","changed_pixels","components"))
    if row["variant"]=="unsupported-gray-alpha16":assert res==observed
    else:
        assert [r["box_pixels"]+[r["pixels"]] for r in res["regions"]]==observed["regions"]
        assert res.get("reason")==observed["reason"]
assert results==cli(candidate,selected)
for protocol,strict in [("2025-06-18",False),("2025-06-18",True),("2024-11-05",False)]:
    assert mcp(candidate,selected,protocol,strict)==results
print(json.dumps({"requests":len(rows),"unchanged_default":len(prior),"python_cli_structured_strict_legacy_equal":len(results),
                  "results":results},indent=2))
