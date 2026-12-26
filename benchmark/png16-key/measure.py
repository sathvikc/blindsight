"""Compare existing decoders against the frozen 16-bit truth, never runtime code."""
import hashlib,json,subprocess,sys,tempfile,time,warnings
from pathlib import Path
import numpy as np
import cv2,png
from PIL import Image
from blindsight.context import load_context
from blindsight import extract
from blindsight.mcp_server import _extract_from_source

HERE=Path(__file__).resolve().parent
raw,controls,out=map(Path,sys.argv[1:4])
frozen=json.loads((HERE/"freeze.json").read_text())
sha=lambda b:hashlib.sha256(b).hexdigest()
def compare(rgb,alpha,row):
    if rgb.shape!=(row["height"],row["width"],3) or alpha.shape!=rgb.shape[:2]:
        return {"shape_mismatch":True}
    assert rgb.dtype==np.uint16 and alpha.dtype==np.uint16
    visual=(rgb>>8).astype(np.uint8)
    binary=np.all((alpha==0)|(alpha==65535))
    mask=(alpha>>8).astype(np.uint8)
    visual[mask==0]=255
    return {"alpha_exact":sha(mask.tobytes())==row["alpha8_sha256"],"visual_exact":sha(visual.tobytes())==row["white_rgb8_sha256"],
            "binary_alpha":bool(binary),"zero_pixels":int(np.count_nonzero(alpha==0)),
            "white_rgb8_sha256":sha(visual.tobytes())}
def failure(fn):
    try:
        fn();return {"accepted":True}
    except Exception as e:return {"accepted":False,"error":str(e)}
def magick16(file,row):
    cmd=["magick","-limit","thread","1","-limit","memory","128MiB","-limit","map","256MiB",
         str(file),"-alpha","on","-depth","16","-endian","MSB","rgba:-"]
    p=subprocess.run(cmd,capture_output=True,timeout=20)
    status={"exit":p.returncode,"stderr":p.stderr.decode(errors="replace")[:600],"bytes":len(p.stdout)}
    if p.returncode==0 and len(p.stdout)==row["height"]*row["width"]*8:
        a=np.frombuffer(p.stdout,dtype=">u2").astype(np.uint16).reshape(row["height"],row["width"],4)
        return a,status
    return None,status

rows=[]
with tempfile.TemporaryDirectory() as tmp:
 for row in frozen["cases"]:
    file=(controls if row["origin"]=="control" else raw)/row["file"]
    assert sha(file.read_bytes())==row["sha256"]
    result={k:row[k] for k in ("file","kind","origin")}
    if row["kind"]=="bounded-oversize":
        # Explicit research preflight avoids asking any decoder to allocate this raster.
        result["skipped_by_resource_cap"]=row["width"]*row["height"]>16_000_000
        rows.append(result);continue
    if row["kind"]=="keyed":
        w,h,data,info=png.Reader(filename=str(file)).read()
        source=np.asarray(list(data),dtype=np.uint16).reshape(h,w,-1)
        assert sha(source.astype(">u2").tobytes())==row["raw_samples_sha256"]
        is_gray=source.shape[2]==1
        key=np.array(row["key"],dtype=np.uint16)
        truth_alpha=np.where(np.all(source==key,axis=2),0,65535).astype(np.uint16)
        truth_rgb=np.repeat(source,3,axis=2) if is_gray else source
        truth=compare(truth_rgb,truth_alpha,row)
        assert truth["alpha_exact"] and truth["visual_exact"]
        with Image.open(file) as im:
            pill=im.convert("RGBA")
            mask=np.asarray(pill)[:,:,3]
            result["pillow_naive"]={"mode":im.mode,"zero_pixels":int(np.count_nonzero(mask==0)),
              "alpha_exact":sha(mask.tobytes())==row["alpha8_sha256"],"raw_key":str(im.info.get("transparency"))}
        result["blindsight_refusal"]=failure(lambda:extract(str(file),modules=["stats","colors"],color_mode="decoded"))
        result["blindsight_crop_refusal"]=failure(lambda:_extract_from_source(str(file),modules=["stats","colors"],crop=(0,0,.5,.5)))
        result["icc_refusal"]=failure(lambda:extract(str(file),modules=["colors"],color_mode="icc-srgb"))
        t=time.perf_counter();a=cv2.imread(str(file),cv2.IMREAD_UNCHANGED);ms=(time.perf_counter()-t)*1000
        if a is not None:
            cv={"dtype":str(a.dtype),"shape":list(a.shape),"milliseconds":ms}
            if a.dtype==np.uint16:
                if a.ndim==2:
                    orig=a[:,:,None];rgb=np.repeat(orig,3,axis=2);native_alpha=np.full(a.shape,65535,dtype=np.uint16)
                elif a.shape[2] in (3,4):
                    rgb=a[:,:,:3][:,:,::-1]
                    orig=rgb[:,:,:1] if is_gray else rgb
                    native_alpha=a[:,:,3] if a.shape[2]==4 else np.full(a.shape[:2],65535,dtype=np.uint16)
                else:raise ValueError(a.shape)
                cv["source_samples_exact"]=sha(orig.astype(">u2").tobytes())==row["raw_samples_sha256"]
                cv["native"]=compare(rgb,native_alpha,row)
                cv["manual_key"]=compare(rgb,np.where(np.all(orig==key,axis=2),0,65535).astype(np.uint16),row)
            result["opencv"]=cv
        t=time.perf_counter();a,m=magick16(file,row);m["milliseconds"]=(time.perf_counter()-t)*1000
        if a is not None:
            m|=compare(a[:,:,:3],a[:,:,3],row)
            m["opaque_samples_exact"]=bool(np.array_equal(a[:,:,:3][truth_alpha!=0],truth_rgb[truth_alpha!=0]))
            # The caller-owned recipe explicitly saves 8-bit RGBA and retains alpha counts.
            reduced=(a>>8).astype(np.uint8)
            # Do not carry source gamma, EXIF, or ICC metadata with the deliberately converted raster.
            dst=Path(tmp)/"converted.png";Image.fromarray(reduced).save(dst)
            c=load_context(str(dst),composite_alpha=True)
            m["recipe_white_rgb_exact"]=sha(np.asarray(c.visual_pil.convert("RGB")).tobytes())==row["white_rgb8_sha256"]
            got=extract(str(dst),modules=["stats","colors"]).to_json()
            count=row["transparent_pixels"];n=row["width"]*row["height"]
            m["recipe_alpha_count_exact"]=got.get("image_view") == ({"alpha_composite":"#ffffff","alpha_zero_pixels":count,"alpha_partial_pixels":0,"alpha_opaque_pixels":n-count} if count else None)
            c.pil.close()
        result["imagemagick"]=m
    elif row["kind"]=="malformed":
        result["pillow"]=failure(lambda:Image.open(file).load())
        # PyPNG's CRC and structure handling is independent of Pillow.
        result["pypng"]=failure(lambda:list(png.Reader(filename=str(file)).read()[2]))
        a=cv2.imread(str(file),cv2.IMREAD_UNCHANGED);result["opencv_returned_pixels"]=a is not None
        a,m=magick16(file,row);result["imagemagick"]={**m,"returned_pixels":a is not None}
        result["blindsight"]=failure(lambda:extract(str(file),modules=["stats"]))
    else:
        # Observe metadata/actual decoding only; partial-alpha inputs are not keyed cases.
        with Image.open(file) as im:result["pillow_mode"]=im.mode
        result["blindsight"]=failure(lambda:extract(str(file),modules=["stats","colors"]))
    rows.append(result)
    print(row["file"],result.get("imagemagick",{}).get("alpha_exact"),result.get("imagemagick",{}).get("visual_exact"),flush=True)
report={"freeze_sha256":sha((HERE/"freeze.json").read_bytes()),"versions":{"opencv":cv2.__version__,"pillow":Image.__version__,
         "pypng":png.__version__,"imagemagick":subprocess.check_output(["magick","-version"],text=True).strip()},
        "cases":rows}
out.write_text(json.dumps(report,indent=2)+"\n")
