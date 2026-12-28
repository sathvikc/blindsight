"""Installed explicit PNG display tests using literal asymmetric source pixels."""
import json, os, struct, subprocess, zlib
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageFile, __version__ as pillow
from blindsight import compare_images, extract, __version__ as version
from blindsight.context import load_context
from blindsight.mcp_server import _extract_from_source
from check_keys import chunk


def exif(code):
    e=Image.Exif()
    if code is not None: e[274]=code
    else: e[271]="Example camera"
    return e.tobytes()


def cases():
    # Asymmetric textured source, no reliance on decoder orientation.
    rng=np.random.default_rng(841)
    pixels=rng.integers(0,256,size=(64,96,3),dtype=np.uint8)
    pixels[:14,:30]=(255,0,0);pixels[35:60,55:90]=(0,255,0)
    head=b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">2I5B",96,64,8,2,0,0,0))
    data=zlib.compress(b"".join(b"\0"+row.tobytes() for row in pixels))
    idat=chunk(b"IDAT",data); end=chunk(b"IEND",b"")
    def e(code): return chunk(b"eXIf",exif(code)[6:])
    def text(code): return chunk(b"tEXt",b"exif\0"+exif(code))
    bad=e(6)[:-1]+bytes([e(6)[-1]^1])
    canonical=[(f"early-{code}",e(code)+idat,code,True) for code in range(1,9)]
    extras=[
      ("no-exif",idat,None,True),("exif-no-orientation",e(None)+idat,None,True),
      ("legacy-late-6",idat+e(6),6,True),("legacy-late-3",idat+e(3),3,True),
      ("legacy-late-two-idats",chunk(b"IDAT",data[:len(data)//2])+chunk(b"IDAT",data[len(data)//2:])+e(6),6,True),
      ("legacy-text-only",text(6)+idat,6,True),("text-before-exif",text(3)+e(6)+idat,6,True),
      ("early-duplicate",e(6)+e(3)+idat,None,False),("early-same",e(6)+e(6)+idat,None,False),
      ("late-duplicate",e(6)+idat+e(3),None,False),("late-same",e(6)+idat+e(6),None,False),
      ("between-idat",idat+e(6)+chunk(b"IDAT",b""),None,False),
      ("bad-crc-early",bad+idat,None,False),("bad-crc-late",idat+bad,None,False),
      ("text-overrides-early",e(6)+text(3)+idat,None,False),("text-overrides-late",e(6)+idat+text(3),None,False),
      ("text-not-exif",e(6)+idat+chunk(b"tEXt",b"exif\0garbage"),None,False)]
    transforms={None:lambda x:x,1:lambda x:x,2:lambda x:x[:,::-1],3:lambda x:x[::-1,::-1],
                4:lambda x:x[::-1],5:lambda x:x.transpose(1,0,2),6:lambda x:np.rot90(x,-1),
                7:lambda x:x.transpose(1,0,2)[::-1,::-1],8:lambda x:np.rot90(x,1)}
    for name,body,code,valid in canonical+extras:
        yield name,head+body+end,pixels,transforms[code](pixels) if valid else None,code

def summary(obj):
    return {k:obj[k] for k in ("width","height","source_orientation","region","modules") if k in obj}

def run(operation,path):
    try:return operation()
    except Exception as exc:return {"error":type(exc).__name__+": "+str(exc).replace(str(path),"<image>")}

def api(path, mode="display"):
    return summary(extract(path,modules=["stats"],coordinate_frame=mode).to_json())

def cli(path,exe):
    p=subprocess.run([exe,str(path),"-m","stats","-f","json","--coordinate-frame","display"],capture_output=True,text=True,timeout=30)
    if p.returncode:return {"error":p.stderr.strip().replace(str(path),"<image>")}
    return summary(json.loads(p.stdout))

def mcp(path,exe,name):
    args={"source":str(path),"modules":["stats"],"format":"json","coordinate_frame":"display"}
    if name=="inspect_region":args.update(x0=0,y0=0,x1=.5,y1=.5)
    request={"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":name,"arguments":args}}
    p=subprocess.run([exe],input=(json.dumps(request)+"\n").encode(),capture_output=True,timeout=30,check=True)
    result=json.loads(p.stdout)["result"]
    if result["isError"]:return {"error":result["content"][0]["text"].replace(str(path),"<image>")}
    return summary(json.loads(result["content"][0]["text"]))

def direct(path,expected,code):
    ctx=load_context(path,composite_alpha=True,coordinate_frame="display")
    out={"orientation":ctx.source_orientation}
    if expected is not None:out["literal_pixels_exact"]=bool(np.array_equal(np.asarray(ctx.visual_pil),expected))
    ctx.pil.close()
    return out

def main():
    records=[]
    with TemporaryDirectory() as td:
        path=Path(td)/"image.png";reference=Path(td)/"crop.png"
        for name,raw,pixels,expected,code in cases():
            path.write_bytes(raw)
            case={"case":name,"expected":"measure" if expected is not None else "refuse","expected_code":code,
                  "direct":run(lambda:direct(path,expected,code),path),
                  "api":run(lambda:api(path),path),"cli":run(lambda:cli(path,os.environ["PROBE_CLI"]),path),
                  "mcp":run(lambda:mcp(path,os.environ["PROBE_MCP"],"describe_image"),path),
                  "crop":run(lambda:mcp(path,os.environ["PROBE_MCP"],"inspect_region"),path)}
            if expected is not None:
                h,w=expected.shape[:2]
                Image.fromarray(expected[:h//2,:w//2]).save(reference)
                ref=extract(reference,modules=["stats"]).to_json()["modules"]
                case["literal_crop_matches"]=(case["crop"].get("region",{}).get("box_pixels")==[0,0,w//2,h//2]
                    and case["crop"].get("modules")==ref)
                case["literal_shape"]=[w,h]
            if name.startswith("bad-crc"):
                ImageFile.LOAD_TRUNCATED_IMAGES=True
                try:case["relaxed_python"]=run(lambda:api(path),path)
                finally:ImageFile.LOAD_TRUNCATED_IMAGES=False
            if name in ("no-exif","early-6","legacy-late-6","early-duplicate","late-duplicate","text-overrides-late"):
                case["native"]=run(lambda:api(path,"native"),path)
                case["pairwise"]=run(lambda:compare_images(path,path),path)
            records.append(case)
    print(json.dumps({"version":version,"pillow":pillow,"cases":records},indent=2).replace(str(path),"<image>").replace(str(reference),"<crop>"))

if __name__=="__main__":main()
