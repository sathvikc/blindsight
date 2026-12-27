"""Frozen actual MCP line-position and follow-up crop evidence."""
from pathlib import Path
import hashlib,json,math,os,re,shutil,subprocess,sys,tempfile
from PIL import Image,ImageDraw,ImageFont
import blindsight

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
MODES=(("2024-11-05",False),("2025-03-26",False),("2025-06-18",False),("2025-06-18",True))
KEYS=("x0","y0","x1","y1")
PATTERN=re.compile(r'^\(([-+0-9.e]+),([-+0-9.e]+)\)-\(([-+0-9.e]+),([-+0-9.e]+)\) "(.*)"$')
def hash_bytes(data):return hashlib.sha256(data).hexdigest()
def digest(data):return hash_bytes(json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode())
def session(calls,proto="2025-06-18",strict=False,unavailable=False):
    frames=[dict(jsonrpc="2.0",id=1,method="initialize",params=dict(protocolVersion=proto,capabilities={},clientInfo={"name":"line-coords","version":"1"})),
            dict(jsonrpc="2.0",method="notifications/initialized")]
    frames.extend(dict(jsonrpc="2.0",id=i,method="tools/call",params=dict(name=n,arguments=a)) for i,(n,a) in enumerate(calls,3))
    env={**os.environ,"OMP_THREAD_LIMIT":"1","BLINDSIGHT_MCP_JSON_ONLY":str(int(strict))}
    if unavailable:env["PATH"]=""
    p=subprocess.run([sys.executable,"-m","blindsight.mcp_server"],input="".join(json.dumps(x)+"\n" for x in frames),text=True,capture_output=True,env=env,check=True,timeout=180)
    rows=[json.loads(x)["result"] for x in p.stdout.splitlines()]
    assert rows[0]["protocolVersion"]==proto and len(rows)==len(calls)+1
    return rows[1:]
def pixel_box(coords,size):
    if not all(math.isfinite(x) and 0<=x<=1 for x in coords) or coords[0]>=coords[2] or coords[1]>=coords[3]:
        return None
    box=[round(v*n) for v,n in zip(coords,[size[0],size[1],size[0],size[1]])]
    if box[2]-box[0]<4 or box[3]-box[1]<4:return None
    return box
def parse_positions(reply):
    assert not reply["isError"] and "structuredContent" not in reply
    lines=reply["content"][0]["text"].splitlines();tag="--- line positions (fractions of image) ---"
    if tag not in lines:return lines,[]
    pos=lines.index(tag)
    rows=[]
    for line in lines[pos+1:]:
        m=PATTERN.fullmatch(line);assert m,line
        rows.append((list(map(float,m.groups()[:4])),m.group(5)))
    return lines[:pos],rows
def prepare(folder,sources):
    for s in json.loads((HERE/"sources.json").read_text()):
        p=sources/s["name"];assert hash_bytes(p.read_bytes())==s["sha256"]
        shutil.copyfile(p,folder/p.name)
    shutil.copyfile(ROOT/"examples/images/app_ui.png",folder/"app_ui.png")
    blank=Image.new("RGB",(800,600),"white");blank.save(folder/"blank.png")
    control=blank.copy();font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",34)
    draw=ImageDraw.Draw(control);draw.text((35,40),"ONE CLEAR LINE",fill="black",font=font);draw.text((55,420),"SECOND LINE",fill="black",font=font)
    exif=Image.Exif();exif[274]=6;control.save(folder/"oriented.png",exif=exif)
    blank.copy().save(folder/"pages.tif",save_all=True,append_images=[control.copy()])
    blank.copy().save(folder/"frames.gif",save_all=True,append_images=[control.copy()],duration=100,loop=1)
    return [
      ("cdc",{"source":"cdc570.png"}),
      ("nist",{"source":"nist61r3.png"}),
      ("gnome",{"source":"gnome-processes.png"}),
      ("ui-control",{"source":"app_ui.png"}),
      ("engine-control",{"source":"app_ui.png","ocr_order":"engine"}),
      ("native-exif",{"source":"oriented.png"}),
      ("display-exif",{"source":"oriented.png","coordinate_frame":"display"}),
      ("page-control",{"source":"pages.tif","page_index":1}),
      ("frame-control",{"source":"frames.gif","frame_index":1}),
      ("blank",{"source":"blank.png"}),
    ]
def main(sources):
    with tempfile.TemporaryDirectory(prefix="line-coords-") as tmp:
        folder=Path(tmp);cases=prepare(folder,sources);old=Path.cwd();os.chdir(folder)
        try:
            fixtures={p.name:hash_bytes(p.read_bytes()) for p in sorted(folder.glob("*"))}
            records=[]
            for label,args in cases:
                desc,read,default=session([("describe_image",args|{"modules":["ocr","tables"],"format":"json"}),("read_text",args|{"include_positions":True}),("read_text",args)])
                assert not desc["isError"],desc
                data=desc["structuredContent"];size=[data["width"],data["height"]]
                boxes=data["modules"]["ocr"]["data"]["line_boxes"]
                prefix,positions=parse_positions(read)
                assert len(boxes)==len(positions)
                lines=[]
                for i,(b,(v,t)) in enumerate(zip(boxes,positions)):
                    assert t==b["text"]
                    coords=[b[k] for k in KEYS];oracle=pixel_box(coords,size)
                    old_coords=[float(f"{x:.2f}") for x in coords];old_pixels=pixel_box(old_coords,size)
                    actual=pixel_box(v,size)
                    lines.append({"i":i,"text_sha256":hash_bytes(t.encode()),"json":coords,"reported":v,
                                  "oracle_pixels":oracle,"old_pixels":old_pixels,"reported_pixels":actual})
                samples=[]
                for predicate in (lambda r:r["oracle_pixels"] is not None and r["old_pixels"] is None,
                                  lambda r:r["oracle_pixels"] is not None and r["old_pixels"] is not None and r["old_pixels"]!=r["oracle_pixels"],
                                  lambda r:r["oracle_pixels"] is not None and r["old_pixels"]==r["oracle_pixels"]):
                    match=next((r for r in lines if predicate(r)),None)
                    if match is None:continue
                    req=args|dict(zip(KEYS,match["reported"]))|{"modules":["stats"],"format":"json"}
                    reply=session([("inspect_region",req)])[0]
                    if reply["isError"]:
                        assert match["reported_pixels"] is None,reply
                        samples.append({"i":match["i"],"isError":True,"message":reply["content"][0]["text"]})
                    else:
                        actual=reply["structuredContent"]["region"]["box_pixels"]
                        assert actual==match["reported_pixels"],(match,actual)
                        samples.append({"i":match["i"],"isError":False,"region":reply["structuredContent"]["region"]})
                records.append({"id":label,"args":args,"size":size,"descriptor_sha256":digest(desc),"prefix_sha256":digest(prefix),"default_sha256":digest(default),
                                "positions_bytes":len(read["content"][0]["text"].encode()),"lines":lines,"samples":samples})
            modes=[]
            for proto,strict in MODES:
                r=session([("read_text",cases[2][1]|{"include_positions":True}),("read_text",cases[2][1])],proto,strict)
                prefix,positions=parse_positions(r[0])
                modes.append({"protocol":proto,"strict":strict,"prefix_sha256":digest(prefix),"default_sha256":digest(r[1]),
                              "positions_sha256":digest([[v,hash_bytes(t.encode())] for v,t in positions])})
            missing,=session([("read_text",{"source":"app_ui.png","include_positions":True})],unavailable=True)
            assert "OCR unavailable" in missing["content"][0]["text"] and "line positions" not in missing["content"][0]["text"]
            return {"version":blindsight.__version__,"fixtures":fixtures,"records":records,"modes":modes,"unavailable_sha256":digest(missing)}
        finally:os.chdir(old)
if __name__=="__main__":print(json.dumps(main(Path(sys.argv[1]).resolve()),indent=2))
