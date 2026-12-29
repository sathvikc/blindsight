import hashlib,importlib.metadata,json,os,subprocess,sys,collections
from pathlib import Path
import numpy as np,cv2
from PIL import Image
from blindsight import measure_color_palette,measure_color_runs,measure_color_connectivity,measure_color_regions,compare_pixel_changes,compare_images,locate_text,extract
P=Path;root=P.cwd();binpath=P(sys.executable).parent
env=os.environ.copy();env["TMPDIR"]=str(root/"tmp")
result={"python":sys.version,"version":importlib.metadata.version("blindsight"),"deps":{},"requests":{}}
for dep in ("numpy","Pillow","opencv-python","pytesseract"):
 try:result["deps"][dep]=importlib.metadata.version(dep)
 except importlib.metadata.PackageNotFoundError:result["deps"][dep]=None
assert result["version"] in ("0.41.0","0.41.1","0.41.2")
plans=[]
def local(path):return str(P(path).resolve())
def add(name,fn,arguments,cli,mcp):
 a=fn(**arguments)
 run=subprocess.run([str(binpath/"blindsight"),*cli,"-f","json"],env=env,capture_output=True,text=True)
 assert run.returncode==0,(name,run.stderr)
 b=json.loads(run.stdout)
 assert a==b,(name,a,b)
 result["requests"][name]={"python":a,"cli_equal":True,"cli_exit":run.returncode}
 plans.append((name,mcp[0],mcp[1],a))
 return a
chart=local("inputs/chart.PNG");crop=[.30,.16,.61,.20];palette=add("chart-palette",measure_color_palette,{"source":chart,"limit":4,"crop":crop},[chart,"--measure-color-palette","--palette-limit","4","--crop",*map(str,crop)],("measure_color_palette",{"source":chart,"limit":4,"crop":crop}))
# Independent raw pixels plus scalar count; source palette expanded exactly.
rgb=np.asarray(Image.open(chart).convert("RGB"));other=subprocess.check_output(["magick",chart,"-alpha","off","-depth","8","rgb:-"])
assert rgb.tobytes()==other
x,y,X,Y=palette["region"]["box_pixels"];hist=collections.Counter(map(tuple,rgb[y:Y,x:X].reshape(-1,3).tolist()));rank=sorted(hist.items(),key=lambda a:(-a[1],a[0]))
assert palette["colors"]==[{"color":"#%02x%02x%02x"%c,"pixels":n} for c,n in rank[:4]]
color=palette["colors"][0]["color"];positions=[60,93,126,159,192,225,258,291];span=[148,494];opts={"color":color,"axis":"rows","positions":positions,"span":span}
runs=add("chart-runs",measure_color_runs,{"source":chart,**opts},[chart,"--measure-color-runs",json.dumps(opts)],("measure_color_runs",{"source":chart,**opts}))
mask=np.all(rgb==list(bytes.fromhex(color[1:])),axis=2)
old=[]
for s,y in zip(runs["strips"],positions):
 xs=np.flatnonzero(mask[y,span[0]:span[1]])+span[0]
 assert len(xs)==s["matched_pixels"] and s["runs"]==[[int(xs[0]),int(xs[-1])+1]]
 oldcrop=[(span[0]+1e-7)/511,(y+1e-7)/341,(span[1]-1e-7)/511,(y+1-1e-7)/341]
 r=measure_color_regions(chart,color,min_pixels=1,crop=oldcrop);old.append(r)
 # exact matching count in crop result
 assert r["matched_pixels"]==s["matched_pixels"],(r,s)
points=[[160,60],[310,60],[160,126],[160,70]];opts={"color":color,"points":points}
conn=add("chart-connectivity",measure_color_connectivity,{"source":chart,**opts},[chart,"--measure-color-connectivity",json.dumps(opts)],("measure_color_connectivity",{"source":chart,**opts}))
n,l,stats,_=cv2.connectedComponentsWithStats(mask.astype("uint8"),8);groups={};want=[]
for x,y in points:
 label=int(l[y,x])
 if label and label not in groups:groups[label]=len(groups)+1
 want.append(groups.get(label))
assert [s["group"] for s in conn["seeds"]]==want
for label,g in groups.items():
 x,y,w,h,n=map(int,stats[label]);assert conn["groups"][g-1]=={"group":g,"box_pixels":[x,y,x+w,y+h],"matched_pixels":n}
result["prior_color_recipe"]={"eight_crops":old,"bytes":sum(len(json.dumps(r,separators=(",",":")).encode()) for r in old),"one_run_bytes":len(json.dumps(runs,separators=(",",":")).encode()),"old_whole_regions":measure_color_regions(chart,color,min_pixels=1)}
# exact screenshot regression: first refuses actual partial alpha, then supplied explicit matte works.
for name,a,b in [("ui-alpha","rasters/ui-alpha-before.png","rasters/ui-alpha-after.png"),("ui-explicit-matte","rasters/ui-before.png","rasters/ui-after.png")]:
 a,b=local(a),local(b);r=add(name,compare_pixel_changes,{"first":a,"second":b},[a,"--compare-pixels-to",b],("compare_pixel_changes",{"first":a,"second":b}))
 if name=="ui-alpha":assert r["status"]=="abstain" and r["reason"]=="nonopaque_image"
 else:
  delta=np.any(np.asarray(Image.open(a))!=np.asarray(Image.open(b)),axis=2);assert r["changed_pixels"]==int(delta.sum())==64
  assert r["regions"][0]["box_pixels"]==[650,72,658,80]
  old=compare_images(b,a)
  assert old["status"]=="compared" and old["region_count"]==0
  result["prior_image_comparison"]={"status":old["status"],"region_count":old["region_count"],"minimum_region_pixels":old["minimum_region_pixels"],"checked_query_fraction":old["checked_query_fraction"],"method":old["method"]}

# Document: base has no OCR wrapper; fresh extra works; exact matching scope.
doc=local("rasters/document.png");q="STOP THE SPREAD OF GERMS"
for name,extra,cli in [("title",{},[]),("title-crop",{"crop":[0,0,1,.11]},["--crop","0","0","1",".11"]),("title-negative",{},[])]:
 query=q if name!="title-negative" else "NOT PRINTED IN TITLE"
 a=add(name,locate_text,{"path":doc,"query":query,**extra},[doc,"--locate-text",query,*cli],("locate_text",{"source":doc,"query":query,**extra}))
 if result["deps"]["pytesseract"] is None:assert a["status"]=="ocr_unavailable"
 else:
  assert a["status"]=="observed"
  if name=="title-negative":assert a["observed_match_count"]==0
  else:assert a["observed_match_count"]==1 and a["matches"][0]["status"]=="located" and len(a["matches"][0]["words"])==5
# Older full OCR descriptor exposes the same actual word extents, but also all recognized text.
if result["deps"]["pytesseract"]:
    import xml.etree.ElementTree as ET
    full=extract(doc,modules=["ocr"],ocr_word_extents=True,ocr_order="engine").to_json()
    data=full["modules"]["ocr"]["data"]
    requested=q.split();received=result["requests"]["title"]["python"]["matches"][0]["words"]
    assert data["lines"][0]==q and [x["text"] for x in data["word_extents"][:5]]==requested
    for prior,now in zip(data["word_extents"][:5],received):
        assert {k:prior[k] for k in ("text","bbox","quad","confidence")}==now
    authored=subprocess.check_output(["pdftotext","-bbox-layout","inputs/document.pdf","-"])
    xml=ET.fromstring(authored)
    page=next(x for x in xml.iter() if x.tag.endswith("}page"))
    line=next(x for x in page.iter() if x.tag.endswith("}line"))
    assert [x.text for x in line]==requested
    pdf_box=[float(line.attrib[k])*2 for k in ("xMin","yMin","xMax","yMax")]
    bbox=result["requests"]["title"]["python"]["matches"][0]["bbox"]
    ocr_box=[v*d for v,d in zip(bbox,[1224,1584,1224,1584])]
    assert pdf_box[0]<=ocr_box[0] and pdf_box[1]<=ocr_box[1] and ocr_box[2]<=pdf_box[2] and ocr_box[3]<=pdf_box[3]
    result["prior_text_recipe"]={"full_ocr_descriptor_bytes":len(json.dumps(full,separators=(",",":")).encode()),"targeted_result_bytes":len(json.dumps(result["requests"]["title"]["python"],separators=(",",":")).encode()),"authored_page_line_box_pixels":pdf_box,"observed_ink_box_pixels":ocr_box,"old_words_equal":True,"full_ocr_word_count":data["word_count"]}
# Modern/strict/legacy MCP equivalence and actual onboarding instructions.
result["mcp"]={}
def rpc(protocol,strict,requests,custom_env=env):
 init=[{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":protocol,"clientInfo":{"name":"adoption","version":"1"},"capabilities":{}}},{"jsonrpc":"2.0","method":"notifications/initialized"}]
 cfg=dict(custom_env,BLINDSIGHT_MCP_JSON_ONLY="1" if strict else "0")
 out=subprocess.check_output([str(binpath/"blindsight-mcp")],input="".join(json.dumps(x)+"\n" for x in init+requests),env=cfg,text=True)
 return [json.loads(row) for row in out.splitlines()]
for protocol,strict in [("2025-06-18",False),("2025-06-18",True),("2024-11-05",False)]:
 requests=[{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}},{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"capabilities","arguments":{}}}]
 for i,(name,tool,args,expected) in enumerate(plans,start=4):requests.append({"jsonrpc":"2.0","id":i,"method":"tools/call","params":{"name":tool,"arguments":dict(args,format="json")}})
 replies=rpc(protocol,strict,requests)
 assert replies[0]["result"]["protocolVersion"]==protocol
 assert replies[0]["result"]["serverInfo"]["version"]==result["version"]
 mode=protocol+("-strict" if strict else "")
 result["mcp"][mode]={"instructions":replies[0]["result"]["instructions"],"capabilities":replies[2]["result"]["content"][0]["text"],"tool_names":[x["name"] for x in replies[1]["result"]["tools"]]}
 for reply,plan in zip(replies[3:],plans):
  name,tool,args,want=plan;r=reply["result"];assert not r["isError"] and json.loads(r["content"][0]["text"])==want,(mode,name,r)
  if protocol=="2025-06-18":assert r["structuredContent"]==want
  else:assert "structuredContent" not in r
  result["requests"][name][mode]=True
# Missing executable diagnostics for the optional wheel environment; no real system path changes.
if result["deps"]["pytesseract"] is not None:
 res=rpc("2025-06-18",False,[{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"capabilities","arguments":{}}},{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"locate_text","arguments":{"source":doc,"query":q,"format":"json"}}}],dict(env,PATH="/nonexistent"))
 result["missing_tesseract"]={"capabilities":res[1]["result"]["content"][0]["text"],"locate":res[2]["result"]["structuredContent"]}
 assert result["missing_tesseract"]["locate"]["status"]=="ocr_unavailable"
# Preserve only relative source labels in checked-in receipts; actual calls use absolute paths.
Path("audit-"+result["version"]+"-"+("ocr" if result["deps"]["pytesseract"] else "base")+".json").write_text(json.dumps(result,indent=2).replace(str(root)+"/","")+"\n")
print(result["deps"],len(plans),"5 transport paths matched",result["prior_color_recipe"]["bytes"],result["prior_color_recipe"]["one_run_bytes"])
