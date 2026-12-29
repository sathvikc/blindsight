"""Draw actual measured boxes on a small public-domain SSA form crop."""
import json,sys
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
root=Path(sys.argv[1]);receipt=json.loads(Path(sys.argv[2]).read_text())['cases']['ssa']
source=Image.open(root/'holdout/rasters/ssa.png').convert('RGB');w,h=source.size
good=receipt['Full Middle Name']['result']['matches'][0]
wide=receipt['First Full Middle Name']['result']['matches'][0]
# Both candidates refer to the same real repeated name-field row.
box=wide['bbox'];crop=(max(0,int(box[0]*w)-20),max(0,int(box[1]*h)-5),min(w,int(box[2]*w)+20),min(h,int(box[3]*h)+8))
original=source.crop(crop); font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',19)
canvas=Image.new('RGB',(max(850,original.width+42),original.height*2+155),'white');draw=ImageDraw.Draw(canvas)
for i,(hit,label,color) in enumerate([(good,'Full Middle Name: measured word boxes; within explicit spacing limit','#147a42'),(wide,'First Full Middle Name: same OCR line, separate printed fields','#b3261e')]):
    pic=original.copy();d=ImageDraw.Draw(pic)
    for word in hit['words']:
        b=word['bbox'];d.rectangle([b[0]*w-crop[0],b[1]*h-crop[1],b[2]*w-crop[0],b[3]*h-crop[1]],outline=color,width=2)
    y=20+i*(original.height+65);draw.text((20,y),label,fill='#111111',font=font)
    canvas.paste(pic,(20,y+28));draw.text((20,y+30+original.height),f"gap ratio {hit['gap_ratio']:.2f}; {hit['gap_policy']}",fill=color,font=font)
canvas.save(sys.argv[3])
