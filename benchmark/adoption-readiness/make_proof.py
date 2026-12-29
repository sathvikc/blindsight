"""Visual proof: overlay actual measured results on licensed local fixture rasters."""
import json,gzip
from PIL import Image,ImageFont,ImageDraw
from pathlib import Path
D=ImageDraw.Draw
p=Path("audit-0.41.0-ocr.json")
r=json.loads(p.read_text() if p.exists() else gzip.decompress(Path(str(p)+".gz").read_bytes()))["requests"]
font=ImageFont.truetype("DejaVuSans.ttf",19);small=ImageFont.truetype("DejaVuSans.ttf",15);bold=ImageFont.truetype("DejaVuSans-Bold.ttf",25)
img=Image.new("RGB",(1080,930),"#ffffff");d=D(img)
d.text((22,17),"Three actual measurement workflows",font=bold,fill="#172537")
d.text((22,60),"1. Color → runs → seed groups",font=font,fill="#172537")
chart=Image.open("rasters/chart.png").convert("RGB");c=D(chart)
for strip in r["chart-runs"]["python"]["strips"]:
 x0,x1=strip["runs"][0];y=strip["index"];c.line((x0,y,x1-1,y),fill="#111111",width=1);c.ellipse((x1-3,y-3,x1+3,y+3),outline="#d24720",width=2)
img.paste(chart,(20,93));d.text((550,120),"Exact sample #9999ff\nCrop: 1,749 pixels\nRow counts: 172, 34, 310, 137,\n275, 103, 68, 172\nSeed groups: 1, 1, 2, null",font=font,fill="#172537",spacing=10)
d.text((550,277),"Dots mark measured interval ends.\nCounts are not chart-axis values.\nChart: Webaware / public domain.",font=small,fill="#4b5563",spacing=7)
d.text((22,452),"2. Known-text query: one observed title, five words",font=font,fill="#172537")
poster=Image.open("rasters/document.png").convert("RGB");bbox=r["title"]["python"]["matches"][0]["bbox"];w,h=poster.size;x,y,X,Y=[round(v*t) for v,t in zip(bbox,[w,h,w,h])];D(poster).rectangle((x,y,X-1,Y-1),outline="#e64016",width=4)
strip=poster.crop((0,0,w,175));strip.thumbnail((1040,150));img.paste(strip,(20,485))
d.text((22,638),"Orange box: measured union. The PDF author line bounds are separate. CDC / public domain.",font=small,fill="#4b5563")
d.text((22,675),"3. Exact 8 × 8 known edit on explicitly chosen white canvas",font=font,fill="#172537")
for i,name in enumerate(("ui-before","ui-after")):
 tile=Image.open("rasters/"+name+".png").crop((628,60,710,97)).resize((328,148),Image.Resampling.NEAREST)
 box=[(650-628)*4,(72-60)*4,(658-628)*4-1,(80-60)*4-1]
 D(tile).rectangle(box,outline="#f5bd42",width=2);img.paste(tile,(20+i*350,710));d.text((20+i*350,862),name.replace("ui-","").title(),font=small,fill="#172537")
d.text((725,730),"64 changed pixels\n[650, 72, 658, 80)\nOriginal alpha pair abstained.\nGNOME dialog: Frap / CC0",font=small,fill="#172537",spacing=10)
img.save("workflow-proof.png")
