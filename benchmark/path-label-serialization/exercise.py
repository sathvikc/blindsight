"""Record real filesystem path label behavior against exact str equivalents."""
from pathlib import Path
import contextlib,hashlib,io,json,os,shutil,sys,tempfile
from PIL import Image
from blindsight import extract,__version__
from blindsight.mcp_server import _extract_from_source

ROOT=Path(__file__).resolve().parents[2]
NAMES=["examples/images/qr_code.png","examples/images/receipt.png",
       "examples/animation-frames/status.gif","examples/display-coordinates/order-encoded.jpg"]
def digest(x):return hashlib.sha256(x).hexdigest()
def packed(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
class Custom(os.PathLike):
    def __init__(self,value,after=None):self.value=value;self.after=after;self.calls=0
    def __fspath__(self):
        self.calls+=1
        return self.after if self.calls>1 and self.after is not None else self.value
    def __str__(self):return "not-the-filesystem-path"
class Broken(os.PathLike):
    def __init__(self):self.calls=0
    def __fspath__(self):self.calls+=1;raise RuntimeError("intentional path conversion failure")

def fixture_hashes():
    return {p:digest((ROOT/p).read_bytes()) for p in NAMES}

def run():
    fixtures=fixture_hashes()
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);old=Path.cwd();os.chdir(root)
        try:
            folder=Path("assets");folder.mkdir()
            for p in NAMES:shutil.copyfile(ROOT/p,folder/Path(p).name)
            shutil.copyfile(folder/"qr_code.png",folder/"é 雪 [quote'].png")
            (folder/"alias.png").symlink_to("qr_code.png")
            Image.new("L",(20,15),35).save(folder/"pages.tif",save_all=True,append_images=[Image.new("RGB",(24,16),(10,80,200))])
            fixtures["authored/pages.tif"]=digest((folder/"pages.tif").read_bytes())
            cases=[
              ("str-lexical","./assets//qr_code.png","./assets//qr_code.png",{}),
              ("pathlib",Path("assets/qr_code.png"),"assets/qr_code.png",{}),
              ("unicode",Path("assets/é 雪 [quote'].png"),"assets/é 雪 [quote'].png",{}),
              ("absolute",root/"assets/qr_code.png",str(root/"assets/qr_code.png"),{}),
              ("symlink",Path("assets/alias.png"),"assets/alias.png",{}),
              ("custom",Custom("./assets//qr_code.png"),"./assets//qr_code.png",{}),
              ("stateful",Custom("./assets//qr_code.png","assets/receipt.png"),"./assets//qr_code.png",{}),
              ("receipt",Path("assets/receipt.png"),"assets/receipt.png",{}),
              ("later-gif",Path("assets/status.gif"),"assets/status.gif",{"frame_index":2}),
              ("display-jpeg",Custom("assets/order-encoded.jpg"),"assets/order-encoded.jpg",{"coordinate_frame":"display"}),
              ("page",Custom("assets/pages.tif","assets/receipt.png"),"assets/pages.tif",{"page_index":1}),
            ]
            for name,value,label,opts in cases:
                mods=["stats","colors"]
                expected=extract(label,modules=mods,**opts)
                expected_json=expected.to_json()
                scan={"case":name,"expected_label":label.replace(tmp,"<tmp>"),"opts":opts}
                try:
                    d=extract(value,modules=mods,**opts)
                    j=d.to_json();observed=j["source"]
                    scan["source_type"]=type(observed).__name__;scan["label_exact"]=type(observed) is str and observed==label
                    scan["non_source_exact"]={k:v for k,v in j.items() if k!="source"}=={k:v for k,v in expected_json.items() if k!="source"}
                    scan["non_source_sha256"]=digest(packed({k:v for k,v in j.items() if k!="source"}))
                    scan["expected_json_sha256"]=digest(packed(expected_json|{"source":label.replace(tmp,"<tmp>")}))
                    scan["text_exact"]=d.to_text()==expected.to_text()
                    try:
                        json.dumps(j,ensure_ascii=False);scan["json_serializable"]=True
                        scan["json_exact"]=j==expected_json
                    except TypeError as e:scan["json_serializable"]=False;scan["json_error"]=str(e)
                except Exception as e:scan["error"]={"type":type(e).__name__,"message":str(e).replace(tmp,"<tmp>")}
                if hasattr(value,"calls"):scan["fspath_calls"]=value.calls
                rows.append(scan)
            invalid=[
              ("bytes",b"assets/qr_code.png"),("bytes-pathlike",Custom(b"assets/qr_code.png")),
              ("filelike",io.BytesIO((folder/"qr_code.png").read_bytes())),
              ("invalid-pathlike",Custom(42)),("broken-pathlike",Broken()),
              ("arbitrary-int",42),("missing",Path("assets/absent.png")),
            ]
            errors=[]
            for name,value in invalid:
                r={"case":name}
                try:
                    d=extract(value,modules=["stats"]);r["accepted"]=True;r["source_type"]=type(d.source).__name__
                except Exception as e:r.update(accepted=False,error=type(e).__name__,message=str(e).replace(tmp,"<tmp>"))
                if hasattr(value,"calls"):r["fspath_calls"]=value.calls
                errors.append(r)
            # MCP intentionally accepts its documented string transport only.
            mcp=_extract_from_source("./assets//qr_code.png",modules=["stats"],crop=(.1,.1,.9,.9))
            try:_extract_from_source(Path("assets/qr_code.png"),modules=["stats"])
            except Exception as e:mcp_path_error=type(e).__name__
            else:mcp_path_error=None
            mcp_receipt={"source":mcp.source,"region":mcp.region,"json_sha256":digest(packed(mcp.to_json())),
                         "text_sha256":digest(mcp.to_text().encode()),"nonstring_error":mcp_path_error}
        finally:os.chdir(old)
    return {"version":__version__,"fixtures":fixtures,"cases":rows,"invalid":errors,"mcp_crop":mcp_receipt}
if __name__=="__main__":print(json.dumps(run(),indent=2,ensure_ascii=False))
