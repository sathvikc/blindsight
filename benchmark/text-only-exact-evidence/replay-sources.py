"""Fetch exact public licensed source bytes; reject silently changed fixtures."""
import hashlib,json,urllib.request,pathlib
from PIL import Image
P=pathlib.Path
sources=json.loads(P("sources.json").read_text())
P("inputs").mkdir(exist_ok=True);P("rasters").mkdir(exist_ok=True)
for name,item in sources.items():
    if "exclusion" in item:continue
    path=P(item["file"])
    if not path.exists():
        req=urllib.request.Request(item["url"],headers={"User-Agent":"BlindSight reproducible benchmark; https://github.com/sathvikc/blindsight"})
        with urllib.request.urlopen(req,timeout=60) as file:
            data=file.read(8*1024*1024+1)
        if len(data)>8*1024*1024:raise ValueError("fixture exceeds bound")
        if hashlib.sha256(data).hexdigest()!=item["sha256"]:raise ValueError("source changed: "+name)
        path.write_bytes(data)
    if hashlib.sha256(path.read_bytes()).hexdigest()!=item["sha256"]:raise ValueError("source changed: "+name)
    if name in ("stacked","photo"):
        Image.open(path).convert("RGB").save(P("rasters")/(name+".png"))
