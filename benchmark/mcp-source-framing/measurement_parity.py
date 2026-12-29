"""Check unchanged prior installed measurements and MCP schemas outside ingress."""
import json,pathlib,subprocess,os,sys,gzip
P=pathlib.Path
HERE=P(__file__).resolve().parent
PRIOR=HERE.parent/"adoption-readiness"
def load(path):
 p=P(path)
 return json.loads(p.read_text() if p.exists() else gzip.decompress(P(str(p)+".gz").read_bytes()))
out={}
for env in ("base","ocr"):
 a,b=(load((PRIOR if v=="0.41.1" else HERE)/f"audit-{v}-{env}.json") for v in ("0.41.1","0.41.2"))
 assert a["deps"]==b["deps"]
 for key in ("requests","prior_color_recipe","prior_image_comparison"):
    assert a[key]==b[key],(env,key)
 if env=="ocr":
    assert a["prior_text_recipe"]==b["prior_text_recipe"] and a["missing_tesseract"]["locate"]==b["missing_tesseract"]["locate"]
 for mode,prior in a["mcp"].items():
    now=b["mcp"][mode];assert prior["tool_names"]==now["tool_names"] and prior["instructions"]==now["instructions"]
    assert prior["capabilities"].replace("0.41.1","0.41.2")==now["capabilities"]
 out[env]={"identical_plans":len(a["requests"]),"deps":a["deps"],"legacy_modern_strict":True,"prior_recipe_equal":True}
assert load(PRIOR/"failures-0.41.1.json")==load(HERE/"failures-0.41.2.json")
out["prior_failure_controls_equal"]=True
msg=[{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","clientInfo":{"name":"source-parity","version":"1"},"capabilities":{}}},{"jsonrpc":"2.0","method":"notifications/initialized"},{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}]
def listing(binpath,strict):
 raw=subprocess.check_output([binpath],input="".join(json.dumps(x)+"\n" for x in msg),env=dict(os.environ,BLINDSIGHT_MCP_JSON_ONLY=str(int(strict))),text=True)
 return json.loads(raw.splitlines()[-1])["result"]["tools"]
if len(sys.argv)==3:
 for strict in (False,True):
    a,b=(listing(path,strict) for path in sys.argv[1:]);assert len(a)==len(b);changed=[]
    for x,y in zip(a,b):
        assert x["name"]==y["name"]
        s=x["inputSchema"].get("properties",{}).get("source")
        t=y["inputSchema"].get("properties",{}).get("source")
        if s and t and s.get("description")!=t.get("description"):
            changed.append(x["name"])
            t["description"]=s["description"]
        assert x==y,x["name"]
    assert set(changed)=={"describe_image","read_text","locate_text","inspect_region"}
    out["strict" if strict else "normal"]={"unchanged_schema_excluding_source_description":True,"description_only":changed}
P("measurement-parity.json").write_text(json.dumps(out,indent=2)+"\n");print(json.dumps(out,indent=2))
