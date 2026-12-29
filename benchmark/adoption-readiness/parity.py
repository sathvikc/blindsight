"""Compare 0.41.0 and 0.41.1 adoption receipts; only routing guidance may differ."""
import json,pathlib,subprocess,os,sys,gzip
P=pathlib.Path
def load(name):
    p=P(name)
    return json.loads(p.read_text() if p.exists() else gzip.decompress(P(name+".gz").read_bytes()))
out={}
for env in ("base","ocr"):
    a=load("audit-0.41.0-"+env+".json");b=load("audit-0.41.1-"+env+".json")
    assert a["deps"]==b["deps"],(a["deps"],b["deps"])
    # Every native measurement field and per-transport equality must stay equal.
    assert a["requests"]==b["requests"] and a["prior_color_recipe"]==b["prior_color_recipe"] and a["prior_image_comparison"]==b["prior_image_comparison"],env
    if env=="ocr":
        assert a["prior_text_recipe"]==b["prior_text_recipe"]
        assert a["missing_tesseract"]["locate"]==b["missing_tesseract"]["locate"]
    for mode,v in b["mcp"].items():
        assert v["tool_names"]==a["mcp"][mode]["tool_names"]
        assert v["instructions"]!=a["mcp"][mode]["instructions"]
        assert v["capabilities"]!=a["mcp"][mode]["capabilities"]
        for name in ("locate_text","measure_color_palette","measure_color_runs","measure_color_connectivity","compare_pixel_changes"):
            assert name in v["instructions"] and name in v["capabilities"]
    out[env]={"deps":a["deps"],"identical_plans":len(a["requests"]),"legacy_modern_strict":True,"prior_recipe_equal":True,"routing_guidance_changed":True}
assert load("failures-0.41.0.json")==load("failures-0.41.1.json")
out["invalid_and_refused_controls_equal"]=True
# Compare full advertised tools, including strict schemas; the only change is the overview description.
msg=[{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","clientInfo":{"name":"adoption","version":"1"},"capabilities":{}}},{"jsonrpc":"2.0","method":"notifications/initialized"},{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}]
def listing(binpath,strict):
    out=subprocess.check_output([binpath],input="".join(json.dumps(x)+"\n" for x in msg),env=dict(os.environ,BLINDSIGHT_MCP_JSON_ONLY=str(int(strict))),text=True)
    return json.loads(out.splitlines()[-1])["result"]["tools"]
if len(sys.argv)==3:
 for strict in (False,True):
    a=listing(sys.argv[1],strict);b=listing(sys.argv[2],strict)
    assert len(a)==len(b)
    for x,y in zip(a,b):
        assert x["name"]==y["name"]
        if x["name"]=="describe_image":
            assert x["description"]!=y["description"]
            x={k:v for k,v in x.items() if k!="description"};y={k:v for k,v in y.items() if k!="description"}
        assert x==y
 out["complete_modern_normal_and_strict_tool_schemas_equal"]=True
P("parity-checks.json").write_text(json.dumps(out,indent=2)+"\n")
print(json.dumps(out,indent=2))
