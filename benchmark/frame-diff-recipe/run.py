"""Bounded research-only comparison; no API or detector."""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageChops, __version__ as pillow
from scipy import ndimage, __version__ as scipy
from blindsight import compare_images
from blindsight.context import load_context

HERE = Path(__file__).parent


def digest(data):
    return hashlib.sha256(data).hexdigest()


def packed(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True).encode()


def describe_mask(mask, components):
    components.sort(key=lambda c: (-c[0], c[1:]))
    ys, xs = np.nonzero(mask)
    box = [int(xs.min()), int(ys.min()), int(xs.max()+1), int(ys.max()+1)] if len(xs) else None
    return {"count": int(mask.sum()), "bbox": box, "mask_sha256": digest(np.ascontiguousarray(mask, dtype=np.uint8).tobytes()),
            "components": len(components), "component_sha256": digest(packed(components)), "largest": components[:3]}


def oracle(a, b):
    if a.shape != b.shape:
        raise ValueError("unequal canvases")
    mask = a != b if a.ndim == 2 else np.any(a != b, axis=2)
    labels, count = ndimage.label(mask, structure=np.ones((3, 3), dtype=np.uint8))
    counts = np.bincount(labels.ravel())
    components = []
    for i, (y, x) in enumerate(ndimage.find_objects(labels, max_label=count), 1):
        components.append([int(counts[i]), x.start, y.start, x.stop, y.stop])
    return describe_mask(mask, components)


def recipe(a, b):
    """Exact changed decoded pixels; never infer object boundaries or motion."""
    if a.shape != b.shape:
        raise ValueError("unequal canvases")
    delta = ImageChops.difference(Image.fromarray(a), Image.fromarray(b))
    # RGBA getbbox defaults to alpha-only in some Pillow builds; OR ALL channels.
    mask = np.asarray(delta)
    mask = mask != 0 if mask.ndim == 2 else np.any(mask != 0, axis=2)
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    components = [[int(count), int(x), int(y), int(x+w), int(y+h)]
                  for x, y, w, h, count in stats[1:n]]
    return describe_mask(mask, components)


def white(a):
    u = a.astype(np.uint32)
    alpha = u[:, :, 3:4]
    return ((u[:, :, :3]*alpha+255*(255-alpha)+127)//255).astype(np.uint8)


def independent(path, index):
    with Image.open(path) as im:
        for step in range(index+1):
            im.seek(step)
            im.load()
        raw = np.asarray(im.convert("RGBA")).copy()
    return raw, white(raw)


def selected(path, index, **options):
    ctx = load_context(str(path), composite_alpha=True, frame_index=index, **options)
    try:
        if not ctx.source_frame or ctx.source_frame["decoder_frame_index"] != index:
            raise ValueError("requested source is not established animation")
        # Native RGB matte before any working-raster resize, and decoded RGBA.
        # Raw alpha is a decoder view, not original encoded hidden samples.
        raw = np.asarray(ctx.pil.convert("RGBA")).copy()
        rgb = np.asarray(ctx.visual_pil.convert("RGB")).copy()
        return raw, rgb, ctx.source_frame
    finally:
        ctx.pil.close()


def comparisons(a, b):
    result = {}
    for k, aa, bb in (("rgba",a[0],b[0]), ("alpha",a[0][:,:,3],b[0][:,:,3]), ("white",a[1],b[1])):
        truth = oracle(aa, bb)
        start = time.perf_counter()
        measured = recipe(aa, bb)
        ms = (time.perf_counter()-start)*1000
        assert measured == truth, (k, measured, truth)
        result[k] = {"evidence": measured, "recipe_ms": round(ms, 3), "bytes": len(packed(measured))}
    return result


def controls(folder):
    # Exact authored 8-bit SOURCE frames, including transparent hidden RGB,
    # alpha-only white changes and separate diagonal/disjoint visible marks.
    a = np.full((24,32,4), 255, dtype=np.uint8)
    a[0:4,0:4] = [12,34,56,0]
    b = a.copy()
    b[0:4,0:4] = [91,82,73,0]
    b[6:10,6:10] = [255,255,255,100]
    b[13,13] = [0,0,0,255]
    b[14,14] = [0,0,0,255]
    b[18:20,18:21] = [0,0,0,255]
    c = a.copy()
    c[4:9,14:19] = [255,0,0,255]
    frames = [Image.fromarray(v) for v in (a,b,c)]
    frames[0].save(folder/"source.png",save_all=True,append_images=frames[1:],duration=100,
                   blend=[0,0,0],disposal=[0,0,0])
    frames[0].save(folder/"poster.png",save_all=True,append_images=frames[1:],default_image=True,
                   duration=[100,100],blend=[0,0],disposal=[0,0])
    # Later decoder frame follows a disposed transparent GIF rectangle.
    g = [Image.new("P",(32,24),0) for _ in range(3)]
    for im in g:
        im.putpalette([0,0,0,255,255,255,255,0,0]+[0]*759)
    g[0].paste(2,(1,1,8,8)); g[1].paste(1,(11,11,17,17)); g[2].paste(2,(20,4,28,12))
    g[0].save(folder/"dispose.gif",save_all=True,append_images=g[1:],transparency=0,disposal=[1,2,1],
              duration=100,optimize=False)
    frames[0].save(folder/"still.png")
    p = folder/"source.png"
    (folder/"malformed.png").write_bytes(p.read_bytes()[:len(p.read_bytes())//2])
    pairs = [{"file":"source.png","pairs":[[0,1],[1,2],[2,2]]},
             {"file":"poster.png","pairs":[[0,1],[1,2]]},
             {"file":"dispose.gif","pairs":[[0,1],[1,2]]}]
    return pairs, a, b


def main():
    source_dir = Path(sys.argv[1])
    published = json.loads((HERE/"sources.json").read_text())
    for source in published:
        assert digest((source_dir/source["file"]).read_bytes()) == source["sha256"]
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        synthetic, a, b = controls(root)
        direct = comparisons((a,white(a)),(b,white(b)))
        assert direct["rgba"]["evidence"]["count"] == 40
        assert direct["alpha"]["evidence"]["count"] == 16
        assert direct["white"]["evidence"]["count"] == 8
        assert direct["white"]["evidence"]["components"] == 2
        for catalog, folder in ((published, source_dir),(synthetic, root)):
            for source in catalog:
                for i,j in source["pairs"]:
                    path = folder/source["file"]
                    row = {"file":source["file"],"pair":[i,j],"source_sha256":digest(path.read_bytes()),
                           "published":folder==source_dir}
                    try:
                        start=time.perf_counter()
                        left,right=selected(path,i),selected(path,j)
                        row["selection_ms"]=round((time.perf_counter()-start)*1000,3)
                    except (ValueError,OSError,EOFError) as exc:
                        row["refused"]=str(exc)
                        results.append(row)
                        continue
                    ia,ib=independent(path,i),independent(path,j)
                    row["same_sequential_decoded_rgba"]=[bool(np.array_equal(left[0],ia[0])),bool(np.array_equal(right[0],ib[0]))]
                    row["same_sequential_matte"]=[bool(np.array_equal(left[1],ia[1])),bool(np.array_equal(right[1],ib[1]))]
                    row["size"]=list(left[1].shape[:2][::-1])
                    row["frames"]=[left[2],right[2]]
                    row["selected"]=comparisons(left,right)
                    row["sequential"]=comparisons(ia,ib)
                    row["same_matte_evidence"]=row["selected"]["white"]["evidence"]==row["sequential"]["white"]["evidence"]
                    for val, name in ((left[1],"a.png"),(right[1],"b.png")):
                        Image.fromarray(val).save(root/name)
                    start=time.perf_counter()
                    comp=compare_images(root/"b.png",root/"a.png")
                    row["legacy_compare"]={"status": comp["status"],"reason":comp.get("reason"),
                                           "regions":comp.get("region_count"),"ms":round((time.perf_counter()-start)*1000,3)}
                    results.append(row)
        refusals=[]
        for path,index,kwargs in ((root/"still.png",1,{}),(root/"still.png",0,{}),
                                  (root/"malformed.png",2,{}),(root/"source.png",31,{}),
                                  (root/"source.png",32,{}),(root/"source.png",-1,{}),
                                  (root/"source.png",1,{"coordinate_frame":"display"}),
                                  (root/"source.png",1,{"color_mode":"icc-srgb"})):
            try:
                selected(path,index,**kwargs)
            except (ValueError,OSError,EOFError) as exc:
                refusals.append([path.name,index,kwargs,str(exc)])
            else:
                raise AssertionError((path,index,kwargs))
        # Exact unequal-canvas geometry must not silently resize/register.
        try:
            recipe(a,b[:23])
        except ValueError as exc:
            refusals.append(["unequal-canvas",str(exc)])
        else:
            raise AssertionError("unequal canvas accepted")
    out={"versions":{"pillow":pillow,"numpy":np.__version__,"cv2":cv2.__version__,"scipy":scipy},
         "freeze":{"protocol":digest((HERE/"PROTOCOL.md").read_bytes()),"sources":digest((HERE/"sources.json").read_bytes())},
         "literal_control":direct,"cases":results,"refusals":refusals}
    print(json.dumps(out,indent=2))


if __name__ == "__main__":
    main()
