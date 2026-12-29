"""Actual CC0 maze crop with the measured post-score controlled occlusion and bridge."""
from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
import json

r=json.loads(Path("product-results.json").read_text())
canvas=Image.new("RGB",(960,425),"#fafafa")
draw=ImageDraw.Draw(canvas)
large=ImageFont.load_default(size=20);font=ImageFont.load_default(size=15);small=ImageFont.load_default(size=13)
draw.text((20,10),"Same-color pixel groups - exact native evidence",font=large,fill="#151515")
draw.text((20,38),"CC0 maze artwork by Jkwchui. Changes are explicitly authored controls, not actual defects.",font=small,fill="#343434")
# Two native left-wall crops, both seeds on the original stroke center.
for j,(name,id,title) in enumerate([
    ("maze","development-maze","Original wall"),
    ("maze-cut","development-maze-cut","White break (controlled edit)")]):
    x0=20+j*230; y0=80;crop=(20,100,175,310)
    im=Image.open("rasters/"+name+".png").convert("RGB")
    canvas.paste(im.crop(crop),(x0,y0))
    d=ImageDraw.Draw(canvas);d.text((x0,y0-20),title,font=font,fill="#202020")
    seeds=r[id]["candidate"]["seeds"]
    for s in seeds[:2]:
        x,y=s["point"];cx=x0+x-crop[0];cy=y0+y-crop[1];g=s["group"]
        color="#0872ce" if g==1 else "#e45227"
        d.ellipse((cx-8,cy-8,cx+8,cy+8),outline=color,width=3)
        d.text((cx+12,cy-10),f"G{g}: [{x},{y}]",font=small,fill=color)
    d.text((x0,y0+225),"Same group" if j==0 else "Different groups",font=font,fill="#202020")
# Actual authored bridge near the original entrance; show identical two points across the full crop.
for j,(name,id,title) in enumerate([("maze","development-maze","Entrance"),("maze-join","development-maze-join","Gray bridge (edit)")]):
    x0=480+j*240;y0=80;im=Image.open("rasters/"+name+".png").convert("RGB")
    # Use a smaller native crop of the authored x50..125 entrance.
    crop=(20,50,225,185);canvas.paste(im.crop(crop),(x0,y0))
    d=ImageDraw.Draw(canvas);d.text((x0,y0-20),title,font=font,fill="#202020")
    d.text((x0,y0+150),"Gap" if j==0 else "Matching bridge pixels",font=font,fill="#202020")
    sd=r[id]["candidate"]["seeds"]
    d.text((x0,y0+183),"Seeds [50,150] and [905,200]",font=small,fill="#333333")
    d.text((x0,y0+203),f"Group {sd[0]['group']} / group {sd[5]['group']}",font=font,fill="#0872ce")
draw.text((20,355),"Same group means an eight-neighbor path of the selected decoded RGB8 color. No path coordinates or graph meaning inferred.",font=small,fill="#202020")
draw.text((20,382),"Coordinates are native. The second bridge witness is outside the small illustrative crop; the measured query uses the whole raster.",font=small,fill="#333333")
canvas.save("maze-connectivity-proof.png")
