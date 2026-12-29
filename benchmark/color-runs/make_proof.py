"""Annotated CC0 (Chetvorno/King of Hearts) crop with independently measured intervals."""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
r=json.loads(Path("product-results.json").read_text())["circuit-blue"]
strip=next(s for s in r["candidate"]["strips"] if s["index"]==193)
box=next(s for s in r["full_roi_box_projection"]["predictions"] if s["index"]==193)
im=Image.open("rasters/circuit.png").convert("RGB")
crop=im.crop((170,150,980,239))
scale=1
canvas=Image.new("RGB",(850,250),"#fafafa");d=ImageDraw.Draw(canvas)
font=ImageFont.load_default(size=15);small=ImageFont.load_default(size=12)
d.text((20,10),"Known blue ink across native row y=193",font=font,fill="#121212")
d.text((20,30),"CC0 electrical diagram: native x=170…979, source raster cropped only for this illustration.",font=small,fill="#222222")
canvas.paste(crop,(20,55))
d.line((20,98,829,98),fill="#cc3300",width=1)
for a,b in strip["runs"]:
    d.rectangle((20+a-170,147,20+b-170-1,156),fill="#004dff")
for a,b in box["bbox_projection"]:
    d.rectangle((20+a-170,178,20+b-170-1,187),fill="#be7b00")
d.text((20,160),"Exact runs [198,203), [351,359), [938,942) = 17 matching pixels",font=small,fill="#0033cc")
d.text((20,191),"Bounding-box projection includes unmeasured pixels; it is not a scanline mask.",font=small,fill="#704300")
d.text((20,224),"Only measured decoded RGB8 pixel intervals. No path identity, shape or electrical inference.",font=small,fill="#222222")
canvas.save("circuit-row-proof.png")
