"""Actual CC0 24-swatch chart and the measured full/limited exact inventory."""
import json
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
r=json.loads(Path("product-results.json").read_text())
full=r["swatches-top32"]["new_list"];limited=r["swatches-top16"]["new_list"]
shown={v["color"] for v in limited["colors"]}
im=Image.open("rasters/swatches.png").convert("RGB")
canvas=Image.new("RGB",(1030,530),"#fafafa");d=ImageDraw.Draw(canvas)
font=ImageFont.load_default(size=15);small=ImageFont.load_default(size=13);title=ImageFont.load_default(size=22)
d.text((20,10),"Actual exact RGB counts, not a quantized palette",font=title,fill="#202020")
d.text((20,42),"Ccompagnon / Iketsi, ColorChart.svg (CC0). Fixed raster 610 x 410.",font=small,fill="#333333")
canvas.paste(im,(20,65))
d.text((650,65),"Exact native inventory (limit 32)",font=font,fill="#171717")
d.text((650,86),"25 distinct colors / 250,100 pixels",font=small,fill="#262626")
for i,row in enumerate(full["colors"]):
    col=i//13;pos=i%13;x=650+col*180;y=111+pos*21
    d.rectangle((x,y,x+16,y+16),fill=row["color"],outline="#555555")
    d.text((x+22,y+1),f"{row['color']}  {row['pixels']:,}",font=small,fill="#202020")
    if row["color"] not in shown:d.text((x+146,y+1),"*",font=font,fill="#b43200")
d.text((650,405),f"Limit 16: {limited['omitted_colors']} colors / {limited['omitted_pixels']:,} pixels omitted",font=small,fill="#9b3000")
d.text((650,426),"* Exact codes withheld at the smaller limit.",font=small,fill="#9b3000")
d.text((650,449),"Ties use RGB order, not perceived importance.",font=small,fill="#333333")
d.text((20,495),"Counts apply to displayed decoded samples only. Equal-sized swatches deliberately exercise deterministic ties.",font=font,fill="#202020")
canvas.save("swatch-inventory-proof.png")
