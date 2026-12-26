"""Compare actual installed public Python/CLI/MCP on frozen theme pairs."""
from pathlib import Path
import gzip,hashlib,json,os,subprocess,sys
import jsonschema
import blindsight

capture,prepared,installed=map(lambda p:Path(p).resolve(),sys.argv[1:4])
assert Path(blindsight.__file__).resolve().is_relative_to(installed)
f=json.loads(gzip.decompress(Path(__file__).with_name("freeze.json.gz").read_bytes()))
def check(item):
    p=(capture if item.get("directory")=="capture" else prepared)/item["file"]
    assert hashlib.sha256(p.read_bytes()).hexdigest()==item["sha256"]
    return str(p)
selected={}
for c in f["pairs"]:
    if c["kind"] in {"positive","identity"} and c["variant"] in {"light","dark"}:
        selected.setdefault((c["source"],c["variant"]),c)
pairs=list(selected.values())
# One additional duplicate pair and both synthetic controls are representative.
pairs += [next(c for c in f["pairs"] if c["variant"]=="duplicates")]
pairs += [c for c in f["pairs"] if c["source"]=="synthetic"]
methods={"find_occurrences":"--find-occurrences-in","locate_image":"--locate-in","compare_images":"--compare-to"}
cases=[]
for c in pairs:
    q,r=check(c["query"]),check(c["reference"])
    for method,flag in methods.items():
        expected=getattr(blindsight,method)(q,r)
        cli=json.loads(subprocess.check_output([sys.executable,"-m","blindsight",q,flag,r,"-f","json"],cwd=prepared))
        assert cli==expected,(c["id"],method)
        cases.append((method,q,r,expected))
messages=[{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"theme-study","version":"1"}}},
 {"jsonrpc":"2.0","method":"notifications/initialized"},{"jsonrpc":"2.0","id":2,"method":"tools/list"}]
messages += [{"jsonrpc":"2.0","id":i+3,"method":"tools/call","params":{"name":m,"arguments":{"query":q,"reference":r,"format":"json"}}} for i,(m,q,r,_) in enumerate(cases)]
wire="".join(json.dumps(m)+"\n" for m in messages)
for strict in ("0","1"):
    p=subprocess.run([sys.executable,"-m","blindsight.mcp_server"],input=wire,text=True,capture_output=True,check=True,
                     env={**os.environ,"BLINDSIGHT_MCP_JSON_ONLY":strict},cwd=prepared)
    replies={m["id"]:m["result"] for line in p.stdout.splitlines() if "id" in (m:=json.loads(line))}
    schemas={t["name"]:t.get("outputSchema") for t in replies[2]["tools"]}
    for i,(m,q,r,expected) in enumerate(cases):
        data=replies[i+3]
        assert not data["isError"] and data["structuredContent"]==expected==json.loads(data["content"][0]["text"]),(i,m)
        if strict=="1":jsonschema.validate(expected,schemas[m])
        else:assert schemas[m] is None
print(json.dumps({"version":blindsight.__version__,"pairs":len(pairs),"python_cli_equal":len(cases),
                  "actual_mcp_equal":2*len(cases),"strict_schemas_validated":len(cases),
                  "statuses":sorted({x[3]["status"] for x in cases})}))
