from pathlib import Path
import json,hashlib
from PIL import Image,ImageDraw,ImageFont
P=Path(__file__).resolve().parent;root=P.parent
cases={
 'gnome':('adoption-study/rasters/ui-before.png',['Open File','Cancel','Downloads',' Music ','Downloads','Automatically Detected','Text Files','ZzyzxQ9']), 
 'cdc':('adoption-study/rasters/document.png',['STOP THE SPREAD OF GERMS','Avoid','Wash your hands','20 seconds.','cdc.gov/COVID19','Avoid','touching your eyes,','ZzyzxQ9']),
 'fda':('perspective-study/fda-front.png',['Handling Flour Safely:','OUTBREAK','Dos and Don’ts','cookie and pastry dough','March 2022','raw flour','raw flour','ZzyzxQ9']),
 'nasa':('perspective-study/nasa-front.png',['National Aeronautics','The Telescope','Cassegrain reflector,','95 minutes.','NASAfacts','Hubble','Hubble','ZzyzxQ9']),
 'va':('perspective-study/va-front.png',['Food Safety:','Clean, Separate, Cook','Hand washing instructions:','disposable towel.','Page 1','Wash your hands','  Wash   your hands  ','ZzyzxQ9']),
 'pico':('palette-study/rasters/pico-outline.png',['Primary','Secondary','Contrast','ZzyzxQ9'])}
# Separately synthetic dense word-cap test: large readable repeated labels, known final marker.
im=Image.new('RGB',(3600,3100),'white');d=ImageDraw.Draw(im)
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',25)
for row in range(80):
 d.text((50,25+row*36),' '.join(['Item']*30),fill='black',font=font)
d.text((50,2945),'TailMarker',fill='black',font=font)
cap=P/'word-cap.png';im.save(cap)
cases['word-cap']=('text-batch-study/word-cap.png',['Item','Item Item','TailMarker','ZzyzxQ9','Item'])
rows=[]
for id,(path,queries) in cases.items():
 p=root/path
 with Image.open(p) as img:size=list(img.size)
 rows.append({'id':id,'relative_path':path,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'image_size':size,'queries':queries,'match_limit':3 if id=='word-cap' else 8,'max_gap_ratio':1.0,'kind':'synthetic_cap_control' if id=='word-cap' else 'public_real_source'})
out=P/'frozen.json';out.write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n')
print('freeze',hashlib.sha256(out.read_bytes()).hexdigest(),len(rows),sum(len(x['queries']) for x in rows))
