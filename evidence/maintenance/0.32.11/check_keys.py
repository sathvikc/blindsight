from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image, __version__ as pillow_version
from blindsight import extract, __version__ as bs_version
from blindsight.context import load_context
import json,subprocess,struct,zlib,os
import numpy as np

def chunk(t,p): return struct.pack('>I',len(p))+t+p+struct.pack('>I',zlib.crc32(t+p)&0xffffffff)
def pack(samples,depth):
    row=[]
    for i in range(0,len(samples),8//depth):
        v=0
        for s in samples[i:i+8//depth]: v=(v<<depth)|s
        row.append(v)
    return bytes(row)
def png(depth,key):
    samples=list(range(1<<depth))*(32//(1<<depth))
    data=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',32,16,depth,0,0,0,0))
    data+=chunk(b'tRNS',struct.pack('>H',key))+chunk(b'IDAT',zlib.compress((b'\0'+pack(samples,depth))*16))+chunk(b'IEND',b'')
    return data,np.tile(np.asarray(samples,dtype=np.uint8),(16,1))
def command_result(exe,p,tool=None):
    if tool:
        req={"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":tool,"arguments":{"source":str(p),"modules":["stats"],"format":"json"}}}
        if tool=="inspect_region": req["params"]["arguments"].update(x0=0,y0=0,x1=1,y1=1)
        out=subprocess.run([exe],input=(json.dumps(req)+'\n').encode(),capture_output=True,timeout=30)
        r=json.loads(out.stdout)["result"]
        if r["isError"]: return {"error":r["content"][0]["text"].split(": ")[-1]}
        obj=json.loads(r["content"][0]["text"])
    else:
        out=subprocess.run([exe,str(p),"-m","stats","-f","json"],capture_output=True,timeout=30)
        if out.returncode: return {"error":out.stderr.decode().strip().split(": ")[-1]}
        obj=json.loads(out.stdout)
    return {"mean":obj["modules"]["stats"]["data"]["channels"]["r"]["mean"],"alpha":obj.get("image_view")}
if __name__=="__main__":
    work=Path(__file__).parent.resolve()
    cli=str(Path(os.environ["PROBE_CLI"]).absolute());mcp=str(Path(os.environ["PROBE_MCP"]).absolute())
    cases=[]
    for depth in (1,2,4):
        maxvalue=(1<<depth)-1
        for key in (0,maxvalue,maxvalue+1,maxvalue+2,255,256,65535):
            p=work/f"gray-{depth}-key-{key}.png"
            raw,samples=png(depth,key);p.write_bytes(raw)
            literal_rgb=np.repeat((samples*(255//maxvalue))[...,None],3,axis=2)
            alpha=np.where(samples==(key&maxvalue),0,255).astype(np.uint8)
            expected=np.where(alpha[...,None]==0,255,literal_rgb)
            with Image.open(p) as im:
                decoder_key=im.info.get("transparency")
                decoded=np.asarray(im.convert("RGB")).copy()
                pillow_alpha=np.asarray(im.convert("RGBA").getchannel("A")).copy()
            rawmask=np.where(decoded[...,0]==(key&maxvalue)*(255//maxvalue),0,255).astype(np.uint8)
            rawmask_visual=np.where(rawmask[...,None]==0,255,decoded)
            magick=subprocess.run(["magick",str(p),"-alpha","on","-depth","8","rgba:-"],capture_output=True,timeout=30)
            if magick.returncode==0 and len(magick.stdout)==32*16*4:
                mg=np.frombuffer(magick.stdout,dtype=np.uint8).reshape(16,32,4)
                libpng_alpha_exact=bool(np.array_equal(mg[...,3],alpha))
            else: libpng_alpha_exact=None
            try:
                ctx=load_context(str(p),composite_alpha=True)
                baseline={"rgb_exact":bool(np.array_equal(ctx.rgb,expected)),"mean":float(ctx.rgb[...,0].mean()),"alpha":ctx.image_view}
                ctx.pil.close()
            except Exception as e: baseline={"error":str(e)}
            case={"depth":depth,"encoded_key":key,"literal_key":key&maxvalue,"decoder_key":decoder_key,
                  "expected_mean":float(expected[...,0].mean()),"expected_zero":int((alpha==0).sum()),
                  "decoded_rgb_samples_exact":bool(np.array_equal(decoded,literal_rgb)),
                  "raw_mask_exact":bool(np.array_equal(rawmask_visual,expected) and np.array_equal(rawmask,alpha)),
                  "pillow_native_alpha_exact":bool(np.array_equal(pillow_alpha,alpha)),
                  "imagemagick_alpha_exact":libpng_alpha_exact,"baseline":baseline}
            if (depth,key) in [(1,0),(1,1),(1,2),(1,256),(2,7),(4,16)]:
                case["installed_python"] = {}
                try:
                    desc=extract(str(p),modules=["stats"]).to_json()
                    case["installed_python"]={"mean":desc["modules"]["stats"]["data"]["channels"]["r"]["mean"],"alpha":desc.get("image_view")}
                except Exception as exc: case["installed_python"]={"error":str(exc)}
                case["installed_cli"]=command_result(cli,p)
                case["installed_mcp"]=command_result(mcp,p,"describe_image")
                case["installed_crop"]=command_result(mcp,p,"inspect_region")
            cases.append(case)
    print(json.dumps({"pillow":pillow_version,"blindsight":bs_version,"cases":cases},indent=2))
