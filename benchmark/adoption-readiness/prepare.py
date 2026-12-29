"""Fetch only exact public fixture bytes, render and verify the documented rasters."""
import hashlib,json,pathlib,urllib.request,subprocess
import numpy as np
from PIL import Image
P=pathlib.Path;s=json.loads(P("sources.json").read_text())
P("inputs").mkdir(exist_ok=True);P("rasters").mkdir(exist_ok=True);P("tmp").mkdir(exist_ok=True)
for k in ("chart","document","ui"):
 item=s[k];p=P(item["file"])
 if not p.exists():
    req=urllib.request.Request(item["url"],headers={"User-Agent":"BlindSight public-source adoption audit; https://github.com/sathvikc/blindsight"})
    with urllib.request.urlopen(req,timeout=60) as r:data=r.read(8*1024*1024+1)
    if len(data)>8*1024*1024 or hashlib.sha256(data).hexdigest()!=item["sha256"]:raise ValueError("source changed or too large")
    p.write_bytes(data)
 if hashlib.sha256(p.read_bytes()).hexdigest()!=item["sha256"]:raise ValueError("source changed: "+k)
subprocess.run(["pdftoppm","-f","1","-l","1","-r","144","-png","-singlefile","inputs/document.pdf","rasters/document"],check=True)
Image.open(s["chart"]["file"]).convert("RGB").save("rasters/chart.png")
p=Image.open(s["ui"]["file"]).convert("RGBA");a=np.asarray(p);assert int((a[:,:,3]!=255).sum())==140208
q=Image.alpha_composite(Image.new("RGBA",p.size,(255,255,255,255)),p).convert("RGB")
q.save("rasters/ui-before.png");v=np.asarray(q).copy();v[72:80,650:658]=[16,85,190];Image.fromarray(v).save("rasters/ui-after.png")
p.save("rasters/ui-alpha-before.png");a=a.copy();a[72:80,650:658,:3]=[16,85,190];Image.fromarray(a,"RGBA").save("rasters/ui-alpha-after.png")
for name,value in s["raster_hashes"].items():
 if hashlib.sha256((P("rasters")/name).read_bytes()).hexdigest()!=value["sha256"]:raise ValueError("raster changed: "+name)
