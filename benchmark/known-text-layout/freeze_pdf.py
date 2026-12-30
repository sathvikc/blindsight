from pathlib import Path
import fitz,hashlib,math,json,subprocess
from PIL import Image,ImageDraw
P=Path('.');source=P/'sources/w4.pdf';doc=fitz.open(source);p=doc[0]; pix=p.get_pixmap(matrix=fitz.Matrix(2,2),alpha=False); pix.save('w4-page.png'); W,H=pix.width,pix.height
sha=lambda b:hashlib.sha256(b).hexdigest()
lines=[]
for b in p.get_text('dict')['blocks']:
 for l in b.get('lines',[]):
  t=' '.join(''.join(s['text'] for s in l['spans']).split());
  if t:lines.append({'text':t,'bbox':[2*v for v in l['bbox']]})
pop=' '.join(subprocess.check_output(['pdftotext','-f','1','-l','1','-layout',str(source),'-'],text=True).split());cases=[]
def target(t):
 m=[l for l in lines if l['text']==t];assert len(m)==1,(t,m); assert t in pop,(t,pop[:200]); return m[0]
def add(id,ts,kind,eligible,roi=None):
 if roi is None:roi=[max(0,math.floor(min(t['bbox'][0] for t in ts))-3),max(0,math.floor(min(t['bbox'][1] for t in ts))-3),min(W,math.ceil(max(t['bbox'][2] for t in ts))+3),min(H,math.ceil(max(t['bbox'][3] for t in ts))+3)]
 cases.append({'id':id,'family':'irs','path':'w4-page.png','sha256':sha(Path('w4-page.png').read_bytes()),'size':[W,H],'targets':ts,'roi':roi,'kind':kind,'eligible':eligible})
for i,t in enumerate(('Form W-4','2027','OMB No. 1545-0074','Last name','Address','City or town, state, and ZIP code','Credits','Date')):add(f'w4-line-{i}',[target(t)],'real_line','line')
add('w4-sparse',[target('(a) First name and middle initial'),target('Last name'),target('(b) Social security number')],'real_sparse','sparse')
add('w4-multiline',[target(t) for t in ('Step 1:','Enter','Personal','Information')],'wrong_layout','none')
# Empty source-only field, bounds independently exclude every authored text line.
roi=[680,190,850,205];assert all(not(max(roi[0],t['bbox'][0])<min(roi[2],t['bbox'][2]) and max(roi[1],t['bbox'][1])<min(roi[3],t['bbox'][3])) for t in lines);add('w4-blank-field',[],'real_blank','none',roi)
Path('pdf-freeze.json').write_text(json.dumps({'source':{'url':'https://www.irs.gov/pub/irs-pdf/fw4.pdf','sha256':sha(source.read_bytes()),'license':'US federal government blank document, source not redistributed'},'poppler_text_sha256':sha(pop.encode()),'cases':cases},indent=2)+'\n')
# Clearly synthetic controls, no authored text.
controls=[]
for id in ('blank','icons','lines'):
 im=Image.new('RGB',(400,180),'white');d=ImageDraw.Draw(im)
 if id=='icons':
  for x in (40,110,180,250,320):d.rectangle((x,50,x+20,90),outline='black',width=3);d.line((x,90,x+20,50),fill='black',width=3)
 if id=='lines':
  for y in (15,40,65,90,115):d.line((20,y,380,y),fill='black',width=2)
 path=f'{id}.png';im.save(path);controls.append({'id':id,'family':'synthetic','path':path,'sha256':sha(Path(path).read_bytes()),'size':[400,180],'targets':[],'roi':[5,5,395,175],'kind':'synthetic_negative','eligible':'none'})
Path('negative-freeze.json').write_text(json.dumps({'cases':controls},indent=2)+'\n')
