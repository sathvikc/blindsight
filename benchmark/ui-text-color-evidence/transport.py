"""Actual installed exact color ROI transport checks of selected frozen controls."""
import json,subprocess,sys
from pathlib import Path
from blindsight import measure_color_regions

rows={r["id"]:r for r in json.load(open("results.json"))}
cases=[("govuk-default","#ffffff"),("govuk-default","#0f7a52"),("control-tiny","#777777"),("govuk-disabled","#0f7a52"),("control-gradient","#ffffff")]
proof=[]
for id,color in cases:
    box=rows[id]["box"]
    crop=[box[0]/1000,box[1]/800,box[2]/1000,box[3]/800]
    source=id+".png"
    api=measure_color_regions(source,color,crop=crop)
    def call(args,stdin=None):
        return subprocess.run([sys.executable,*args],input=stdin,text=True,capture_output=True,check=True,timeout=90).stdout
    cli=json.loads(call(["-m","blindsight",source,"--measure-color",color,"--crop",*map(str,crop),"-f","json"]))
    req=[{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"ui-color-evidence","version":"1"}}},{"jsonrpc":"2.0","method":"notifications/initialized"},{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"measure_color_regions","arguments":{"source":source,"color":color,"crop":crop,"format":"json"}}}]
    r=json.loads(call(["-m","blindsight.mcp_server"],"".join(json.dumps(x)+"\n" for x in req)).splitlines()[-1])["result"]
    assert not r["isError"] and api==cli==r["structuredContent"]==json.loads(r["content"][0]["text"])
    assert api["matched_pixels"]==rows[id]["exact_color_queries"][color]["matched_pixels"]
    proof.append(dict(case=id,color=color,matched_pixels=api["matched_pixels"],box=api["region"]["box_pixels"],all_interfaces_equal=True))
Path("transport.json").write_text(json.dumps(proof,indent=2)+"\n")
print(proof)
