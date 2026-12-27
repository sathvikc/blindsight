"""Actual installed read_text and describe_image through MCP stdio."""
from pathlib import Path
import hashlib, json, os, subprocess, sys, tempfile, shutil, struct
from PIL import Image, ImageDraw, ImageFont, ImageCms
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
SOURCES={
 "texteditor0.png":"77c4bbf8c4f7fa36198d833c2a318cc9c4626fbf19cf1d49a68b0a27c3af5801",
 "mars.png":"a346d20a525216e1b9cb846497a9fe06631e3977bd72cabddd4acdbe709ff95d",
}
MODES=(("2024-11-05",False),("2025-03-26",False),("2025-06-18",False),("2025-06-18",True))
def digest(data):return hashlib.sha256(data).hexdigest()
def session(calls,proto,strict=False,unavailable=False):
    frames=[dict(jsonrpc="2.0",id=1,method="initialize",params=dict(protocolVersion=proto,capabilities={},clientInfo={"name":"alpha-notice","version":"1"})),
            dict(jsonrpc="2.0",method="notifications/initialized"),
            dict(jsonrpc="2.0",id=2,method="tools/list")]
    frames.extend(dict(jsonrpc="2.0",id=i,method="tools/call",params=dict(name=n,arguments=a)) for i,(n,a) in enumerate(calls,3))
    env={**os.environ,"OMP_THREAD_LIMIT":"1","BLINDSIGHT_MCP_JSON_ONLY":str(int(strict))}
    if unavailable:env["PATH"]=""
    p=subprocess.run([sys.executable,"-m","blindsight.mcp_server"],input="".join(json.dumps(x)+"\n" for x in frames),text=True,capture_output=True,env=env,check=True,timeout=180)
    out=[json.loads(x)["result"] for x in p.stdout.splitlines()]
    assert len(out)==len(calls)+2 and out[0]["protocolVersion"]==proto
    return out[1]["tools"],out[2:]
def prepare(folder,sources):
    for name,d in SOURCES.items():
        assert digest((sources/name).read_bytes())==d
        shutil.copyfile(sources/name,folder/name)
    # Known visible dark text on a transparent canvas; white text is invisible
    # on the measured white matte. No semantic or character-accuracy claim.
    font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",36)
    im=Image.new("RGBA",(400,160),(20,40,200,0))
    draw=ImageDraw.Draw(im);draw.text((15,18),"VISIBLE 2468",font=font,fill=(0,0,0,255));draw.text((15,85),"WHITE 13579",font=font,fill=(255,255,255,255))
    im.save(folder/"rgba.png")
    Image.new("RGBA",(80,50),(30,40,50,0)).save(folder/"zero.png")
    partial=Image.new("RGBA",(80,50),(30,40,50,128));partial.save(folder/"partial.png")
    im.convert("LA").save(folder/"la.png")
    p=Image.new("P",(80,50),0);p.putpalette([255,255,255,0,0,0]+[0]*762);p.paste(1,(10,10,40,30));p.save(folder/"keyed.png",transparency=0)
    im.convert("RGB").save(folder/"rgb.png")
    im.convert("RGB").convert("RGBA").save(folder/"opaque-alpha.png")
    exif=Image.Exif();exif[274]=6
    im.save(folder/"display.png",exif=exif)
    icc=bytearray(ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
    icc[24:36]=struct.pack(">6H",2026,1,1,0,0,0)
    icc=bytes(icc)
    im.save(folder/"icc.png",icc_profile=icc)
    Image.new("RGBA",(400,160),(50,0,0,255)).save(folder/"pages.tif",save_all=True,append_images=[Image.fromarray(np.asarray(im))])
    Image.new("RGBA",(400,160),(0,0,0,0)).save(folder/"frames.webp",save_all=True,append_images=[Image.fromarray(np.asarray(im))],duration=100,loop=1,lossless=True)
    Image.fromarray(np.asarray(im)).save(folder/"frames.gif",save_all=True,append_images=[Image.new("RGBA",im.size,(0,0,0,0))],duration=100,loop=1,disposal=2)
    Image.new("RGBA",(400,160),(0,0,0,0)).save(folder/"frames.png",save_all=True,append_images=[Image.fromarray(np.asarray(im))],duration=100,loop=1,blend=0,disposal=0)
    cases=[
      ("real-text",{"source":"texteditor0.png","include_positions":True}),
      ("real-empty",{"source":"mars.png"}),
      ("rgba",{"source":"rgba.png","include_positions":True}),
      ("zero",{"source":"zero.png"}),
      ("partial",{"source":"partial.png"}),
      ("la",{"source":"la.png"}),
      ("keyed",{"source":"keyed.png"}),
      ("rgb",{"source":"rgb.png"}),
      ("opaque-alpha",{"source":"opaque-alpha.png"}),
      ("native-oriented",{"source":"display.png"}),
      ("display",{"source":"display.png","coordinate_frame":"display"}),
      ("icc",{"source":"icc.png","color_mode":"icc-srgb"}),
      ("selected-page",{"source":"pages.tif","page_index":1}),
      ("selected-webp",{"source":"frames.webp","frame_index":1}),
      ("default-gif",{"source":"frames.gif"}),
      ("selected-apng",{"source":"frames.png","frame_index":1}),
      ("invalid-frame",{"source":"rgba.png","frame_index":1}),
      ("invalid-page",{"source":"pages.tif","page_index":4}),
    ]
    return cases
def main(sources):
    with tempfile.TemporaryDirectory(prefix="read-alpha-") as tmp:
        folder=Path(tmp);cases=prepare(folder,sources)
        old=Path.cwd();os.chdir(folder)
        try:
            fixtures={p.name:digest(p.read_bytes()) for p in sorted(folder.glob("*"))}
            records=[]
            # Baseline descriptor JSON is the existing measured evidence. On
            # native stills independently cross-check alpha from decoded PNG.
            for label,args in cases:
                selected={k:v for k,v in args.items() if k!="include_positions"}
                r=[("describe_image", selected|{"modules":["ocr","tables"],"format":"json"}),
                   ("read_text",args)]
                _,replies=session(r,"2025-06-18")
                desc,read=replies
                if not desc["isError"] and not any(k in args for k in ("frame_index","page_index","coordinate_frame","color_mode")) and args["source"].endswith(".png"):
                    with Image.open(args["source"]) as im:
                        alpha=np.asarray(im.convert("RGBA").getchannel("A"))
                    expected={"alpha_composite":"#ffffff","alpha_zero_pixels":int((alpha==0).sum()),"alpha_partial_pixels":int(((alpha>0)&(alpha<255)).sum()),"alpha_opaque_pixels":int((alpha==255).sum())}
                    assert desc["structuredContent"].get("image_view")== (expected if (alpha<255).any() else None)
                records.append({"id":label,"args":args,"describe":desc,"read":read})
            # Both real cases across all other modes plus one unavailable backend.
            extra=[]
            for proto,strict in MODES:
                _,results=session([("read_text",args) for _,args in cases[:2]],proto,strict)
                extra.append({"protocol":proto,"strict":strict,"results":results})
            _,unavailable=session([("read_text",{"source":"rgba.png"}),("describe_image",{"source":"rgba.png","modules":["ocr","tables"],"format":"json"})],"2025-06-18",unavailable=True)
            return {"fixtures":fixtures,"records":records,"modes":extra,"no_tesseract":unavailable}
        finally:os.chdir(old)
if __name__=="__main__":
    print(json.dumps(main(Path(sys.argv[1]).resolve()),indent=2,ensure_ascii=False))
