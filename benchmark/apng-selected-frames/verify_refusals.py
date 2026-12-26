"""Actual installed malformed/unsupported frame refusals, no substituted pixels."""
from __future__ import annotations
import importlib.util,json,subprocess,sys
from pathlib import Path
import blindsight
from blindsight.mcp_server import _extract_from_source
HERE=Path(__file__).resolve().parent
TARGET,CONTROLS,OUT=map(lambda x:Path(x).resolve(),sys.argv[1:4])
assert str(TARGET) in blindsight.__file__
spec=importlib.util.spec_from_file_location("old_verify",HERE.parent/"region-retention/verify.py")
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
f=json.loads((HERE/"freeze.json").read_text())
cases=[(n["id"],n["index"]) for n in f["negatives"]]+[("partial-over-refuse",1),("partial-over-refuse",2)]
calls=[];rows=[]
for name,i in cases:
    path=CONTROLS/(name+".png")
    for run in (lambda:blindsight.extract(str(path),frame_index=i,modules=["stats"]),
                lambda:_extract_from_source(str(path),modules=["stats"],frame_index=i,crop=(0,0,.5,.5))):
        try:run()
        except (ValueError,OSError,EOFError,SyntaxError):pass
        else:raise AssertionError((name,i,"unexpected returned frame"))
    result=subprocess.run([str(TARGET/"bin/blindsight"),str(path),"--frame-index",str(i),"-m","stats","-f","json"],env=old.env(TARGET),capture_output=True,text=True)
    assert result.returncode!=0,(name,i,result.stdout)
    args={"source":str(path),"frame_index":i,"modules":["stats"]}
    calls.append(("describe_image",args))
    calls.append(("inspect_region",args|{"x0":0,"y0":0,"x1":.5,"y1":.5}))
    rows.append({"case":name,"index":i,"python_crop_cli_refused":True})
_,replies,_=old.session(TARGET,calls,"2025-06-18",True)
assert all(r["isError"] and "structuredContent" not in r for r in replies)
OUT.write_text(json.dumps({"cases":rows,"strict_mcp_refusals":len(replies)},indent=2)+"\n")
print(len(rows),"installed refusal cases,",len(replies),"strict MCP refusals")
