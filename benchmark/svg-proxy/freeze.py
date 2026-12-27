"""Research-only source audit of pinned trusted files; not a general sanitizer."""
from __future__ import annotations
import base64,hashlib,json,os,re,struct,subprocess,sys,tempfile,time
from pathlib import Path
from defusedxml import ElementTree
import numpy as np
from PIL import Image
from scipy import ndimage

HERE=Path(__file__).resolve().parent
SVG="{http://www.w3.org/2000/svg}"
ALLOWED={"svg","g","defs","title","desc","metadata","path","rect","circle","ellipse","line","polygon","polyline","text","tspan","textPath","use","symbol","clipPath","mask","linearGradient","radialGradient","stop","image","style","filter","feBlend"}
FRAGMENT=re.compile(r"#[A-Za-z_][A-Za-z0-9_.:-]*\Z")
URL=re.compile(r"url\(\s*(?:'([^']*)'|\"([^\"]*)\"|([^\s)]+))\s*\)",re.I)
LITERAL=b'''<svg xmlns="http://www.w3.org/2000/svg" width="240" height="120" viewBox="0 0 240 120">
<title>GHOST TITLE</title><defs><clipPath id="clip"><rect width="20" height="30"/></clipPath></defs>
<style>.hidden {display:none}</style>
<g transform="translate(20 10)" clip-path="url(#clip)"><rect width="80" height="30" fill="#ef4444"/></g>
<rect class="hidden" x="100" y="5" width="80" height="30" fill="#ef4444"/>
<rect x="100" y="5" width="80" height="30" fill="#ef4444" opacity="0"/>
<text class="hidden" x="20" y="50">HIDDEN</text>
<text x="20" y="90" font-family="DejaVu Sans" font-size="24" fill="#000000">VISIBLE</text>
</svg>'''
def digest(data):return hashlib.sha256(data).hexdigest()
def local_attr(k):return k.rsplit("}",1)[-1]
def png_ref(value):
    if not value.startswith("data:image/png;base64,"):raise ValueError("only pinned embedded PNG permitted")
    raw=base64.b64decode("".join(value.split(",",1)[1].split()),validate=True)
    if len(raw)>512*1024 or raw[:16]!=b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR":raise ValueError("embedded PNG bounds/header")
    w,h=struct.unpack(">II",raw[16:24])
    if not (0<w<=2048 and 0<h<=2048 and w*h<=4_000_000):raise ValueError("embedded PNG dimensions")
    return {"bytes":len(raw),"size":[w,h],"sha256":digest(raw)}
def style_refs(v):
    if any(x in v.lower() for x in ("@","\\","/*","expression(")):raise ValueError("unsupported CSS syntax")
    seen=URL.findall(v)
    if len(seen)!=len(re.findall(r"url\s*\(",v,re.I)):raise ValueError("unsupported CSS URL")
    if any(not FRAGMENT.fullmatch(next(x for x in a if x)) for a in seen):raise ValueError("external CSS URL")
def audit(data):
    if not 0<len(data)<=1_048_576:raise ValueError("source size cap")
    s=data.decode("utf-8")
    if re.search(r"<!\s*(DOCTYPE|ENTITY)|<\?(?!xml\s)",s,re.I):raise ValueError("DTD/entity/processing instruction")
    root=ElementTree.fromstring(data,forbid_dtd=True,forbid_entities=True,forbid_external=True)
    if root.tag!=SVG+"svg":raise ValueError("not SVG root")
    nodes=list(root.iter())
    if len(nodes)>2048:raise ValueError("element count cap")
    if "viewBox" in root.attrib:
        dims=[float(v) for v in re.split(r"[\s,]+",root.attrib["viewBox"].strip())][2:]
    else:dims=[float(root.attrib[v].removesuffix("px")) for v in ("width","height")]
    if len(dims)!=2 or not all(0<x<=4000 for x in dims) or 960*dims[1]/dims[0]>1600:raise ValueError("viewport cap")
    tags={};texts=[];titles=[];embedded=[];ids=set()
    for n in nodes:
        tag=local_attr(n.tag)
        if n.tag.startswith(SVG):
            if tag not in ALLOWED:raise ValueError("unsupported SVG element: "+tag)
            tags[tag]=tags.get(tag,0)+1
        elif tag not in {"namedview","perspective","RDF","Work","format","type","title"}:
            raise ValueError("unsupported metadata element")
        if tag=="style":style_refs(n.text or "")
        if n.tag==SVG+"text":texts.append(" ".join("".join(n.itertext()).split()))
        if n.tag==SVG+"title":titles.append(" ".join("".join(n.itertext()).split()))
        if n.get("id"):ids.add(n.get("id"))
        for k,v in n.attrib.items():
            key=local_attr(k).lower()
            if key.startswith("on") or key=="base":raise ValueError("event or base attribute")
            if key in ("src","href"):
                if FRAGMENT.fullmatch(v):
                    if v=="#"+str(n.get("id")):raise ValueError("recursive reference")
                elif n.tag==SVG+"image" and v.startswith("data:image/png;base64,"):embedded.append(png_ref(v))
                else:raise ValueError("external or unsupported reference")
            elif k=="{http://www.w3.org/1999/02/22-rdf-syntax-ns#}resource" and v=="http://purl.org/dc/dcmitype/StillImage":
                pass # precise descriptive RDF on the pinned map, not rendered reference
            elif re.search(r"(?i)https?:|file:|data:|javascript:",v):raise ValueError("external attribute")
            if key=="style" or "url" in v.lower():style_refs(v)
    for n in nodes:
        for k,v in n.attrib.items():
            if local_attr(k)=="href" and FRAGMENT.fullmatch(v) and v[1:] not in ids:raise ValueError("unresolved local href")
    return {"tags":tags,"viewport":dims,"source_text":texts,"source_title":titles,"embedded_png":embedded}
def negatives():
    ns='xmlns="http://www.w3.org/2000/svg" width="240" height="120"'
    wrap=lambda body:f"<svg {ns}>{body}</svg>".encode()
    return {
      "malformed":b"<svg",
      "doctype":b'<!DOCTYPE svg SYSTEM "https://invalid.example/dtd"><svg '+ns.encode()+b'/>',
      "entity":b'<!DOCTYPE svg [<!ENTITY e SYSTEM "file:///not-a-real-file">]><svg '+ns.encode()+b'>&e;</svg>',
      "stylesheet":b'<?xml-stylesheet href="https://invalid.example/css"?><svg '+ns.encode()+b'/>',
      "script":wrap("<script>throw 0</script>"),
      "event":wrap('<rect onload="throw 0" />'),
      "foreign":wrap("<foreignObject/>"),
      "animation":wrap("<animate/>"),
      "remote":wrap('<image href="https://invalid.example/image.png"/>'),
      "local":wrap('<use href="file:///not-a-real-file#x"/>'),
      "base":wrap('<g xml:base="https://invalid.example/"/>'),
      "css-import":wrap('<style>@import "https://invalid.example/css";</style>'),
      "css-escape":wrap(r'<rect style="fill:u\72l(https://invalid.example/a)"/>'),
      "css-external":wrap('<rect fill="url(https://invalid.example/a)"/>'),
      "nested-svg-image":wrap('<image href="data:image/svg+xml;base64,PHN2Zy8+"/>'),
      "recursive":wrap('<use id="a" href="#a"/>'),
      "viewport":b'<svg xmlns="http://www.w3.org/2000/svg" width="1" height="4000"/>',
      "size":b" "*1_048_577,
      "elements":wrap("<g/>"*2049),
    }
def rgba_and_mask(path,color,tol):
    with Image.open(path) as im:
        rgba=np.asarray(im.convert("RGBA")).copy()
    u=rgba.astype(np.uint32);a=u[...,3:4]
    rgb=((u[...,:3]*a+255*(255-a)+127)//255).astype(np.uint8)
    want=np.array([int(color[i:i+2],16) for i in (1,3,5)],np.int16)
    mask=np.all(np.abs(rgb.astype(np.int16)-want)<=tol,axis=2)
    labs,n=ndimage.label(mask,structure=np.ones((3,3),np.uint8))
    counts=np.bincount(labs.ravel())
    boxes=[]
    for i,(y,x) in enumerate(ndimage.find_objects(labs,max_label=n),1):
        if counts[i]>=4:boxes.append({"box_pixels":[x.start,y.start,x.stop,y.stop],"pixels":int(counts[i])})
    boxes.sort(key=lambda x:(x["box_pixels"][1],x["box_pixels"][0],x["box_pixels"][3],x["box_pixels"][2],x["pixels"]))
    return {"size":list(rgb.shape[:2][::-1]),"rgba_sha256":digest(rgba.tobytes()),"rgb_sha256":digest(rgb.tobytes()),
            "matched_pixels":int(mask.sum()),"components":n,"eligible_components":len(boxes),"boxes":boxes},rgb
def render(src,dest,width,engine):
    command=([sys.executable,str(HERE/"offline.py"),"inkscape",str(src),"--export-area-page",
              f"--export-width={width}","--export-type=png",f"--export-filename={dest}"] if engine=="inkscape"
             else [sys.executable,str(HERE/"offline.py"),"node",str(HERE/"render.cjs"),str(src),str(dest),str(width)])
    start=time.perf_counter()
    with tempfile.TemporaryDirectory() as home:
        proc=subprocess.run(command,env=dict(os.environ,HOME=home,XDG_CONFIG_HOME=home,XDG_CACHE_HOME=home),
                            capture_output=True,text=True,timeout=40,check=True)
    result={"render_ms":round((time.perf_counter()-start)*1000,3)}
    if engine=="resvg":result.update(json.loads(proc.stdout))
    return result
def main():
    originals,outputs=map(Path,sys.argv[1:3]);outputs.mkdir(parents=True,exist_ok=True)
    sources=json.loads((HERE/"sources.json").read_text())
    literal=outputs/"literal.svg";literal.write_bytes(LITERAL)
    sources.append({"file":"literal.svg","category":"authored visibility/clip control","sha256":digest(LITERAL),"color":"#ef4444","tolerance":0})
    result={"sources":[],"rasters":[],"negatives":[]}
    for name,data in negatives().items():
        try:audit(data)
        except Exception as exc:result["negatives"].append({"name":name,"sha256":digest(data),"refused":str(exc)})
        else:raise AssertionError(name)
    # Only these exact byte-pinned trusted files reach renderer.
    for source in sources:
        src=literal if source["file"]=="literal.svg" else originals/source["file"]
        data=src.read_bytes()
        assert digest(data)==source["sha256"]
        result["sources"].append({"file":source["file"],**audit(data)})
        for width in (480,960):
            for engine in ("inkscape","resvg"):
                dest=outputs/f"{src.stem}-{engine}-{width}.png"
                row={"file":source["file"],"engine":engine,"width":width,"raster":dest.name,
                     "color":source["color"],"tolerance":source["tolerance"]}
                row.update(render(src,dest,width,engine))
                truth,rgb=rgba_and_mask(dest,source["color"],source["tolerance"])
                assert truth["size"][0]==width and rgb.shape[0]*rgb.shape[1]<=4_000_000
                row.update(truth,png_sha256=digest(dest.read_bytes()),png_bytes=dest.stat().st_size)
                if source["file"]=="literal.svg":
                    scale=width//240
                    assert row["matched_pixels"]==20*30*scale**2 and row["boxes"]==[{"box_pixels":[20*scale,10*scale,40*scale,40*scale],"pixels":20*30*scale**2}]
                result["rasters"].append(row)
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
