"""Actual stdio MCP requests on local authored frame/page derivatives."""
from pathlib import Path
import hashlib,json,os,subprocess,sys,tempfile,shutil
from PIL import Image
import blindsight

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
MODES=(("2024-11-05",False),("2025-03-26",False),("2025-06-18",False),("2025-06-18",True))
def sha(data):return hashlib.sha256(data).hexdigest()
def session(calls,proto,strict=False):
    frames=[dict(jsonrpc="2.0",id=1,method="initialize",params=dict(protocolVersion=proto,capabilities={},clientInfo={"name":"pair-selector","version":"1"})),
            dict(jsonrpc="2.0",method="notifications/initialized"),
            dict(jsonrpc="2.0",id=2,method="tools/list")]
    frames.extend(dict(jsonrpc="2.0",id=i,method="tools/call",params=dict(name=n,arguments=a)) for i,(n,a) in enumerate(calls,3))
    p=subprocess.run([sys.executable,"-m","blindsight.mcp_server"],input="".join(json.dumps(x)+"\n" for x in frames),text=True,capture_output=True,env={**os.environ,"OMP_THREAD_LIMIT":"1","BLINDSIGHT_MCP_JSON_ONLY":str(int(strict))},check=True,timeout=180)
    rows=[json.loads(x)["result"] for x in p.stdout.splitlines()]
    assert rows[0]["protocolVersion"]==proto and len(rows)==len(calls)+2
    return rows[1]["tools"],rows[2:]
def prepare(folder):
    view=ROOT/"examples/viewport-overlap"
    for name in ("first.png","second.png"):
        shutil.copyfile(view/name,folder/name)
    shutil.copyfile(ROOT/"examples/animation-frames/status.gif",folder/"status.gif")
    with Image.open(folder/"first.png") as a,Image.open(folder/"second.png") as b:
        a=a.convert("RGB");b=b.convert("RGB")
        a.save(folder/"frames.gif",save_all=True,append_images=[b.copy()],duration=100,loop=0)
        a.copy().save(folder/"pages.tif",save_all=True,append_images=[b.copy()])
        a.crop((20,60,180,220)).save(folder/"patch.png")
    truth={}
    for name in ("frames.gif","pages.tif","status.gif"):
        with Image.open(folder/name) as img:
            idx=2 if name=="status.gif" else 1
            frames=[]
            for i in (0,idx):
                img.seek(i);rgb=img.convert("RGB")
                frames.append({"index":i,"size":list(rgb.size),"rgb_sha256":sha(rgb.tobytes())})
                if name=="frames.gif" and i==0: rgb.save(folder/"gif-zero.png")
            assert frames[0]["rgb_sha256"]!=frames[1]["rgb_sha256"]
            truth[name]=frames
    return truth
def call_list():
    return [
        ("locate_image",{"query":"frames.gif","reference":"gif-zero.png"}),
        ("compare_images",{"query":"pages.tif","reference":"first.png"}),
        ("find_occurrences",{"query":"patch.png","reference":"first.png"}),
        ("measure_viewport_overlap",{"first":"first.png","second":"second.png"}),
    ]
def main():
    with tempfile.TemporaryDirectory(prefix="pair-selectors-") as tmp:
        folder=Path(tmp);truth=prepare(folder);old=Path.cwd();os.chdir(folder)
        try:
            files={p.name:sha(p.read_bytes()) for p in sorted(folder.glob("*"))}
            modes=[]
            for proto,strict in MODES:
                cases=[]
                for name,args in call_list():
                    for id,extra in (("default",{}),("frame-zero",{"frame_index":0}),("frame-one",{"frame_index":1}),("page-zero",{"page_index":0}),("page-one",{"page_index":1})):
                        cases.append((name,id,args|extra|{"format":"json"}))
                    for id,extra in (("default-text",{}),("frame-one-text",{"frame_index":1}),("page-one-text",{"page_index":1})):
                        cases.append((name,id,args|extra|{"format":"text"}))
                    cases.append((name,"implicit-format",args))
                tools,res=session([(name,args) for name,_,args in cases],proto,strict)
                modes.append({"protocol":proto,"strict":strict,"tools_sha256":sha(json.dumps(tools,sort_keys=True).encode()),"rows":[{"name":name,"id":id,"args":args,"reply":r} for (name,id,args),r in zip(cases,res)]})
            cases=[]
            for name,args in call_list():
                for id,extra in (("negative-frame",{"frame_index":-1}),("false-frame",{"frame_index":False}),("true-frame",{"frame_index":True}),("float-frame",{"frame_index":0.0}),("string-frame",{"frame_index":"0"}),("null-frame",{"frame_index":None}),("null-page",{"page_index":None}),("invalid-page",{"page_index":"1"})):
                    cases.append((name,id,args|extra|{"format":"json"}))
            # Actual still-only animation refusal, distinct selected input evidence.
            cases += [
                ("find_occurrences","animated-control",{"query":"patch.png","reference":"frames.gif","format":"json"}),
                ("measure_viewport_overlap","animated-control",{"first":"frames.gif","second":"gif-zero.png","format":"json"}),
                ("find_occurrences","multipage-control",{"query":"patch.png","reference":"pages.tif","format":"json"}),
                ("describe_image","select-gif",{"source":"frames.gif","frame_index":1,"modules":["stats","colors"],"format":"json"}),
                ("describe_image","select-tiff",{"source":"pages.tif","page_index":1,"modules":["stats","colors"],"format":"json"}),
                ("describe_image","select-status-gif",{"source":"status.gif","frame_index":2,"modules":["codes"],"format":"json"}),
            ]
            _,res=session([(n,args) for n,_,args in cases],"2025-06-18")
            more=[{"name":n,"id":id,"args":args,"reply":r} for (n,id,args),r in zip(cases,res)]
            return {"version":blindsight.__version__,"fixtures":files,"decoded_truth":truth,"modes":modes,"more":more}
        finally:os.chdir(old)
if __name__=="__main__":print(json.dumps(main(),indent=2))
