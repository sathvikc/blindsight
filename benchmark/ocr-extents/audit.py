"""Capture baseline native Tesseract rows before adding extents; replay candidate."""
import hashlib, json, math, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from blindsight import extract
from blindsight.modules import ocr

ROOT = Path(sys.argv[2])
ROOT.mkdir(exist_ok=True)
ORACLE = Path(__file__).with_name("frozen.json")
font = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

def fixtures():
    im = Image.new("RGB", (1100, 520), "white")
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(font, 46)
    for pos, word in [((70,65),"ALPHA"),((405,65),"BOUNDARY"),((760,65),"OMEGA"),
                      ((70,225),"Café"),((410,225),"Résumé"),((760,225),"TOTAL"),
                      ((70,385),"123.45"),((410,385),"MIDDLE"),((760,385),"END")]:
        d.text(pos, word, font=f, fill="black")
    im.save(ROOT/"synthetic.png")
    im.rotate(18, expand=True, fillcolor="white", resample=Image.Resampling.BICUBIC).save(ROOT/"synthetic-tilt.png")
    im.resize((475,225), Image.Resampling.LANCZOS).save(ROOT/"synthetic-small.png")
    Image.new("RGB",(300,200),"white").save(ROOT/"synthetic-blank.png")
    return sorted(ROOT.glob("*.png"))

def quad(w, name, dims, native_dims, angle):
    l,t,width,height = [w[k] for k in ("left","top","width","height")]
    W,H=dims; N,M=native_dims
    a = math.radians(angle or 0)
    out=[]
    for x,y in ((l,t),(l+width,t),(l+width,t+height),(l,t+height)):
        if name in ("binarized","inverted"): x,y=x/2,y/2
        elif name=="deskewed":
            dx,dy=x-N/2,y-M/2
            x,y=math.cos(a)*dx-math.sin(a)*dy+W/2,math.sin(a)*dx+math.cos(a)*dy+H/2
        out.append([x/W,y/H])
    return out

def capture(path, enabled=False):
    raw={}; state={"name":"original","angle":None}
    base, candidates, deskew=ocr._extract_words,ocr._candidates,ocr._deskew_pass
    def record(im):
        words=base(im)
        raw[state["name"]]={"size":list(im.size),"words":words,"angle":state["angle"]}
        return words
    def candidate(gray):
        for name,im,mapper in candidates(gray):
            state["name"]=name
            yield name,im,mapper
    def tilted(gray,angle):
        state["angle"]=angle
        return deskew(gray,angle)
    ocr._extract_words,ocr._candidates,ocr._deskew_pass=record,candidate,tilted
    try:
        descriptor=extract(str(path),modules=["ocr"],**({"ocr_word_extents":True} if enabled else {}))
    finally:
        ocr._extract_words,ocr._candidates,ocr._deskew_pass=base,candidates,deskew
    data=descriptor.get("ocr").data
    chosen=raw[data["pass"]]
    with Image.open(path) as im: dims=list(im.size)
    words=chosen["words"][:80]
    return dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),size=dims,
                passes=list(raw),selected=data["pass"],native=chosen,
                default=data,quads=[quad(w,data["pass"],dims,chosen["size"],chosen["angle"]) for w in words])

def memberships(q,b):
    x0,y0,x1,y1=b
    return all(x0<=x<=x1 and y0<=y<=y1 for x,y in q)

if __name__=="__main__":
    paths=fixtures()
    if sys.argv[1]=="freeze":
        record={p.name:capture(p) for p in paths}
        ORACLE.write_text(json.dumps(record,ensure_ascii=False,separators=(",",":"))+"\n")
        print([(k,v["selected"],len(v["native"]["words"])) for k,v in record.items()])
    else:
        record=json.loads(ORACLE.read_text()); count=bad=baseline_fp=baseline_fn=line_fp=line_fn=0
        for p in paths:
            old=record[p.name]; new=capture(p,True); data=new["default"]; ext=data.pop("word_extents")
            assert new["sha256"]==old["sha256"] and new["passes"]==old["passes"] and new["selected"]==old["selected"]
            assert data==old["default"]
            assert len(ext)==len(old["quads"])
            for i,(item,q,w,center) in enumerate(zip(ext,old["quads"],old["native"]["words"],data["word_boxes"])):
                assert item["text"]==w["text"] and item["confidence"]==w["conf"]
                assert max(abs(a-b) for pair,pair2 in zip(item["quad"],q) for a,b in zip(pair,pair2))<1e-9
                assert item["bbox"]==[min(z[0] for z in item["quad"]),min(z[1] for z in item["quad"]),max(z[0] for z in item["quad"]),max(z[1] for z in item["quad"])]
                count+=1
                for n in (2,3,5):
                    for x in range(n):
                        for y in range(n):
                            box=(x/n,y/n,(x+1)/n,(y+1)/n); truth=memberships(q,box)
                            definite=memberships(item["quad"],box)
                            bad+=truth!=definite
                            centered=box[0]<=center["cx"]<=box[2] and box[1]<=center["cy"]<=box[3]
                            baseline_fp+=centered and not truth; baseline_fn+=truth and not centered
                            lines=[l for l in data["line_boxes"] if l["x0"]<=center["cx"]<=l["x1"] and l["y0"]<=center["cy"]<=l["y1"]]
                            line=any(box[0]<=l["x0"] and box[1]<=l["y0"] and box[2]>=l["x1"] and box[3]>=l["y1"] for l in lines)
                            line_fp+=line and not truth; line_fn+=truth and not line
        print(dict(words=count,queries=count*38,geometry_errors=bad,center_false_accepts=baseline_fp,center_misses=baseline_fn,line_heuristic_false_accepts=line_fp,line_heuristic_misses=line_fn))
