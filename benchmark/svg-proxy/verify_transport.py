"""Three actual CLI/older-MCP/strict-MCP proxy comparisons."""
import importlib.util,json,sys
from pathlib import Path
from blindsight import measure_color_regions
here=Path(__file__).resolve().parent
target,proxies=map(lambda x:Path(x).resolve(),sys.argv[1:])
spec=importlib.util.spec_from_file_location("wire",here.parent/"region-retention"/"verify.py")
wire=importlib.util.module_from_spec(spec);spec.loader.exec_module(wire)
cases=[("bar-inkscape-960.png","#4f81bd",0),("gradient-resvg-960.png","#808080",8),("literal-inkscape-960.png","#ef4444",0)]
calls=[];expected=[]
for name,color,tol in cases:
    f=str(proxies/name)
    e=measure_color_regions(f,color,tolerance=tol,min_pixels=4)
    assert json.loads(wire.call_cli(target,[f,"--measure-color",color,"--color-tolerance",str(tol),"--color-min-pixels","4","-f","json"]))==e
    calls.append(("measure_color_regions",{"source":f,"color":color,"tolerance":tol,"min_pixels":4,"format":"json"}))
    expected.append(e)
for version,strict in (("2024-11-05",False),("2025-06-18",True)):
    _,r,_=wire.session(target,calls,version,strict);assert [wire.payload(a) for a in r]==expected
    if strict:assert [a["structuredContent"] for a in r]==expected
print(json.dumps({"cli_exact":3,"mcp_exact":6},indent=2))
