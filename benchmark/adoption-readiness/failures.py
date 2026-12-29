"""Verify refusal/validation over installed CLI and MCP, without using private paths."""
import json,subprocess,sys,os,importlib.metadata
from pathlib import Path
from blindsight import measure_color_palette,measure_color_runs,measure_color_connectivity,locate_text,compare_pixel_changes
P=Path;binpath=P(sys.executable).parent
chart=str(P("inputs/chart.PNG").resolve());missing=str(P("inputs/not-present.png").resolve())
cases=[
 ("invalid-limit",measure_color_palette,{"source":missing,"limit":65},[missing,"--measure-color-palette","--palette-limit","65"],"measure_color_palette",{"source":missing,"limit":65},"limit must be an integer from 1 to 64"),
 ("invalid-axis",measure_color_runs,{"source":missing,"color":"#ffffff","axis":"diagonal","positions":[0]},[missing,"--measure-color-runs",'{"color":"#ffffff","axis":"diagonal","positions":[0]}'],"measure_color_runs",{"source":missing,"color":"#ffffff","axis":"diagonal","positions":[0]},"axis must be rows or columns"),
 ("out-of-bounds",measure_color_connectivity,{"source":chart,"color":"#9999ff","points":[[511,60]]},[chart,"--measure-color-connectivity",'{"color":"#9999ff","points":[[511,60]]}'],"measure_color_connectivity",{"source":chart,"color":"#9999ff","points":[[511,60]]},"point is outside the native image"),
 ("blank-text",locate_text,{"path":missing,"query":"   "},[missing,"--locate-text","   "],"locate_text",{"source":missing,"query":"   "},"query must contain")
]
out={};requests=[]
for i,(name,fn,kwargs,cli,tool,mcp,expected) in enumerate(cases,2):
 try:fn(**kwargs)
 except ValueError as e:
    assert expected in str(e);python_error=str(e)
 else:raise AssertionError("did not reject "+name)
 r=subprocess.run([str(binpath/"blindsight"),*cli,"-f","json"],capture_output=True,text=True)
 assert r.returncode in (1,2) and expected in r.stderr and not r.stdout
 out[name]={"python_error":python_error,"cli_status":r.returncode,"cli_error":r.stderr.strip()}
 requests.append({"jsonrpc":"2.0","id":i,"method":"tools/call","params":{"name":tool,"arguments":dict(mcp,format="json")}})
# Valid explicit gray16 command is accepted as an operation, but palette PNG refuses this sample mode.
gray=compare_pixel_changes(chart,chart,sample_mode="gray16");assert gray["status"]=="abstain" and gray["reason"]=="unsupported_sample_depth" and gray["color_space"]=="decoded-gray16"
r=subprocess.run([str(binpath/"blindsight"),chart,"--compare-pixels-to",chart,"--pixel-sample-mode","gray16","-f","json"],capture_output=True,text=True);assert r.returncode==0 and json.loads(r.stdout)==gray
requests.append({"jsonrpc":"2.0","id":6,"method":"tools/call","params":{"name":"compare_pixel_changes","arguments":{"first":chart,"second":chart,"sample_mode":"gray16","format":"json"}}})
for protocol,strict in [("2025-06-18",False),("2025-06-18",True),("2024-11-05",False)]:
 init=[{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":protocol,"clientInfo":{"name":"adoption","version":"1"},"capabilities":{}}},{"jsonrpc":"2.0","method":"notifications/initialized"}]
 raw=subprocess.check_output([str(binpath/"blindsight-mcp")],input="".join(json.dumps(x)+"\n" for x in init+requests),env=dict(os.environ,BLINDSIGHT_MCP_JSON_ONLY="1" if strict else "0"),text=True)
 replies=[json.loads(r) for r in raw.splitlines()]
 for rep,case in zip(replies[1:5],cases):
    res=rep["result"];assert res["isError"] and case[-1] in res["content"][0]["text"] and "structuredContent" not in res
    out[case[0]][protocol+("-strict" if strict else "")]=res["content"][0]["text"]
 last=replies[-1]["result"];assert not last["isError"] and json.loads(last["content"][0]["text"])==gray
out["explicit-gray16-wrong-depth"]=gray
P("failures-"+importlib.metadata.version("blindsight")+".json").write_text(json.dumps(out,indent=2).replace(str(P.cwd())+"/","")+"\n")
print("invalid input and explicit precision refusal controls passed")
