"""Replay all frozen seed plans with a clean wheel and installed CLI/MCP."""
import hashlib,importlib.metadata,json,os,subprocess,sys
from pathlib import Path
from blindsight import measure_color_connectivity

f=json.loads(Path("freeze.json").read_text())
a=json.loads(Path("occlusion-addendum.json").read_text())
assert a["base_freeze_sha"]==hashlib.sha256(Path("freeze.json").read_bytes()).hexdigest()
plans=f["plans"]+a["plans"]
expect=json.loads(Path("product-results.json").read_text())
entries=Path(sys.executable).parent
result={"version":importlib.metadata.version("blindsight"),
        "deps":{n:importlib.metadata.version(n) for n in ("numpy","Pillow","opencv-python")},"plans":{}}
assert result["version"]=="0.40.0"
req=[]
for index,p in enumerate(plans,start=2):
    source=Path("rasters",p["source"]+".png");meta=f["rasters"][str(source)]
    assert hashlib.sha256(source.read_bytes()).hexdigest()==meta["sha256"]
    options={k:p[k] for k in ("color","points","tolerance")}
    py=measure_color_connectivity(source,**options);assert py==expect[p["id"]]["candidate"]
    cli=json.loads(subprocess.check_output([entries/"blindsight",str(source.resolve()),"--measure-color-connectivity",json.dumps(options),"-f","json"],text=True))
    assert py==cli
    digest=hashlib.sha256(json.dumps(py,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    result["plans"][p["id"]]={"canonical_sha256":digest,"seeds":len(py["seeds"]),"groups":len(py["groups"]),"python_cli_equal":True}
    req.append({"jsonrpc":"2.0","id":index,"method":"tools/call","params":{"name":"measure_color_connectivity","arguments":{"source":str(source.resolve()),**options,"format":"json"}}})
for protocol,strict in (("2025-06-18",False),("2025-06-18",True),("2024-11-05",False)):
    start=[{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":protocol,
           "clientInfo":{"name":"seed-benchmark","version":"1"},"capabilities":{}}},
           {"jsonrpc":"2.0","method":"notifications/initialized"}]
    env=os.environ.copy();env["BLINDSIGHT_MCP_JSON_ONLY"]="1" if strict else "0"
    raw=subprocess.check_output([entries/"blindsight-mcp"],input="".join(json.dumps(q)+"\n" for q in start+req),env=env,text=True)
    replies=[json.loads(line) for line in raw.splitlines()]
    assert replies[0]["result"]["serverInfo"]["version"]==result["version"] and replies[0]["result"]["protocolVersion"]==protocol
    for p,reply in zip(plans,replies[1:],strict=True):
        answer=reply["result"];assert not answer["isError"];wanted=expect[p["id"]]["candidate"]
        assert json.loads(answer["content"][0]["text"])==wanted
        if protocol=="2025-06-18":assert answer["structuredContent"]==wanted
        else:assert "structuredContent" not in answer
        result["plans"][p["id"]][protocol+("-strict" if strict else "")]=True
Path("installed-results.json").write_text(json.dumps(result,indent=2)+"\n")
print("Installed Python, CLI, modern/strict/legacy MCP all agree:",len(plans),"plans,",sum(x["seeds"] for x in result["plans"].values()),"seeds")
