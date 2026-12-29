"""All frozen exact palette plans and source abstentions through installed entrypoints."""
import hashlib,importlib.metadata,json,os,subprocess,sys
from pathlib import Path
from blindsight import measure_color_palette
f=json.loads(Path("freeze.json").read_text())
expected=json.loads(Path("product-results.json").read_text())
unsupported=json.loads(Path("product-unsupported-receipt.json").read_text())
entries=Path(sys.executable).parent
result={"version":importlib.metadata.version("blindsight"),
        "deps":{n:importlib.metadata.version(n) for n in ("numpy","Pillow","opencv-python")},"plans":{}}
assert result["version"]=="0.41.0"
requests=[];wanted={}
for i,p in enumerate(f["plans"],start=2):
    path=Path("rasters",p["source"]+".png").resolve();meta=f["rasters"]["rasters/"+path.name]
    assert hashlib.sha256(path.read_bytes()).hexdigest()==meta["sha256"]
    w,h=meta["size"];crop=[v/d for v,d in zip(p["box"],[w,h,w,h])]
    options={"limit":p["limit"],"crop":crop}
    a=measure_color_palette(path,**options);assert a==expected[p["id"]]["new_list"]
    b=json.loads(subprocess.check_output([entries/"blindsight",str(path),"--measure-color-palette","--palette-limit",str(p["limit"]),"--crop",*map(str,crop),"-f","json"],text=True))
    assert a==b
    result["plans"][p["id"]]={"canonical_sha256":hashlib.sha256(json.dumps(a,sort_keys=True,separators=(",",":")).encode()).hexdigest(),"python_cli_equal":True}
    wanted[i]=(p["id"],a)
    requests.append({"jsonrpc":"2.0","id":i,"method":"tools/call","params":{"name":"measure_color_palette","arguments":{"source":str(path),**options,"format":"json"}}})
for i,(name,sha) in enumerate(f["unsupported"].items(),start=2+len(f["plans"])):
    path=Path("rasters",name).resolve();assert hashlib.sha256(path.read_bytes()).hexdigest()==sha
    a=measure_color_palette(path);assert a==unsupported[name]
    b=json.loads(subprocess.check_output([entries/"blindsight",str(path),"--measure-color-palette","-f","json"],text=True));assert a==b
    result["plans"][name]={"canonical_sha256":hashlib.sha256(json.dumps(a,sort_keys=True,separators=(",",":")).encode()).hexdigest(),"python_cli_equal":True}
    wanted[i]=(name,a)
    requests.append({"jsonrpc":"2.0","id":i,"method":"tools/call","params":{"name":"measure_color_palette","arguments":{"source":str(path),"format":"json"}}})
for protocol,strict in (("2025-06-18",False),("2025-06-18",True),("2024-11-05",False)):
    init=[{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":protocol,"clientInfo":{"name":"palette-benchmark","version":"1"},"capabilities":{}}},
          {"jsonrpc":"2.0","method":"notifications/initialized"}]
    env=os.environ.copy();env["BLINDSIGHT_MCP_JSON_ONLY"]="1" if strict else "0"
    raw=subprocess.check_output([entries/"blindsight-mcp"],input="".join(json.dumps(x)+"\n" for x in init+requests),env=env,text=True)
    replies=[json.loads(line) for line in raw.splitlines()]
    assert replies[0]["result"]["serverInfo"]["version"]==result["version"] and replies[0]["result"]["protocolVersion"]==protocol
    assert len(replies)==len(wanted)+1
    for reply in replies[1:]:
        name,a=wanted[reply["id"]];b=reply["result"]
        assert not b["isError"] and json.loads(b["content"][0]["text"])==a
        if protocol=="2025-06-18":assert b["structuredContent"]==a
        else:assert "structuredContent" not in b
        result["plans"][name][protocol+("-strict" if strict else "")]=True
Path("installed-results.json").write_text(json.dumps(result,indent=2)+"\n")
print("All installed Python, CLI, modern, strict and legacy MCP outputs match:",len(wanted),"plans")
