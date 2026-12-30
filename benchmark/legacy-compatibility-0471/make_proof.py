from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import json
P=Path('inputs');f=json.loads(Path('real-freeze.json').read_text());base=Image.open(P/'uswds4k.png');edited=Image.open(P/'uswds4k-edited.png');x,y=f['edit']['point'];b=f['box_pixels'];font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',22);small=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',16);bold=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',22)
im=Image.new('RGB',(1040,620),'#fafafa');d=ImageDraw.Draw(im);d.text((22,16),'Native measurement fixes: same pixels, reliable results',font=bold,fill='#111827');d.text((22,55),'Actual 4K USWDS source + one controlled channel-level edit',font=small,fill='#374151')
for j,(name,a) in enumerate((('Original',base),('One-pixel edit',edited))):
 left=22+j*260;patch=a.crop(b);patch=patch.resize((patch.width*2,patch.height*2),Image.Resampling.NEAREST);im.paste(patch,(left,100));d.text((left,82),name,font=small,fill='#111827');d.rectangle((left+(x-b[0])*2,100+(y-b[1])*2,left+(x-b[0]+1)*2+2,100+(y-b[1]+1)*2+2),outline='#f59e0b',width=2)
 d.text((left,190),str(a.getpixel((x,y)))[:40],font=small,fill='#374151')
d.text((560,90),'Pillow 10.4: large PNG crop',font=bold,fill='#111827');d.text((560,125),'0.47.0: closed-image error',font=font,fill='#b91c1c');d.text((560,160),'0.47.1: exact 1 changed pixel',font=font,fill='#166534');d.text((560,192),'Tolerance 1: 0 changed pixels (explicit)',font=small,fill='#374151')
d.line((20,235,1020,235),fill='#d1d5db',width=2);d.text((22,252),'Exact connectivity, not object recognition',font=bold,fill='#111827')
for j,(lab,rect,col) in enumerate((('Old OpenCV4.8 box',[0,1,1,2],'#dc2626'),('Correct half-open box',[0,1,2,2],'#16a34a'))):
 left=28+j*260;top=320;cell=78;d.text((left,290),lab,font=small,fill='#111827');
 for yy in range(2):
  for xx in range(2):d.rectangle((left+xx*cell,top+yy*cell,left+(xx+1)*cell-2,top+(yy+1)*cell-2),fill='#112233' if yy else '#e5e7eb')
 d.rectangle((left+rect[0]*cell,top+rect[1]*cell,left+rect[2]*cell-2,top+rect[3]*cell-2),outline=col,width=5);d.text((left,490),str(rect),font=font,fill=col)
d.text((560,290),'A matching 1×1 image',font=bold,fill='#111827');d.rectangle((565,335,640,410),fill='#112233',outline='#16a34a',width=4);d.text((660,334),'0.47.0: scalar compare error',font=small,fill='#b91c1c');d.text((660,368),'0.47.1: 1 pixel',font=font,fill='#166534');d.text((660,402),'Box [0,0,1,1]',font=small,fill='#374151')
d.text((22,570),'Actual installed transport receipts and independent scalar/BFS truth accompany this figure.',font=small,fill='#374151');im.save('proof.png')
