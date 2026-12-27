"""Generate anonymous matched packets from frozen locally retrieved source raster files."""
import hashlib,json,random,sys
from pathlib import Path
import PIL,numpy,cv2,pytesseract
from PIL import Image,ImageOps,ImageDraw
from blindsight import extract,__version__
from blindsight.modules.indexed_color import render
base=Path(__file__).parent
source=Path(sys.argv[1]);work=Path(sys.argv[2]);out=Path(sys.argv[3])
work.mkdir(parents=True,exist_ok=True);out.mkdir(parents=True,exist_ok=True)
def h(b):return hashlib.sha256(b).hexdigest()
def dump(path,x):path.write_text(json.dumps(x,indent=2,ensure_ascii=True)+'\n')
cases=json.loads((base/'cases.json').read_text())
assert len(cases)==20 and __version__=='0.31.3'
options=['A','B','C','D']
arms=['none','json','indexed','combined']
payloads={}; measurements={};gold={}
for k,c in enumerate(cases):
 ident=c['id']
 if c.get('control'):
  im=Image.new('RGB',(512,384),'white'); d=ImageDraw.Draw(im)
  if c['control']==1:d.rectangle((10,10,240,370),fill='#1234a0');d.rectangle((260,10,500,370),fill='#f39812')
  if c['control']==2:
   for x in [40,180,320]:d.ellipse((x,130,x+90,220),fill='#108941')
  if c['control']==3:d.rectangle((40,40,472,344),fill='#777777')
  if c['control']==4:d.rectangle((30,30,480,355),fill='#b49972')
 else:
  raw=(source/c['file']).read_bytes();assert h(raw)==c['sha256']
  with Image.open(source/c['file']) as f:
   img=ImageOps.exif_transpose(f).convert('RGBA')
   canvas=Image.new('RGBA',img.size,'white');canvas.alpha_composite(img)
   im=canvas.convert('RGB');im.thumbnail((640,640),Image.Resampling.LANCZOS)
  im=Image.frombytes('RGB',im.size,im.tobytes())
 f=work/'image.png';im.save(f)
 # The canonical hashes are frozen independently before describing.
 assert h(f.read_bytes())==c['canonical_png_sha256']; assert h(im.tobytes())==c['canonical_rgb_sha256']
 j=extract(str(f)).to_json();j['source']='image'
 js=json.dumps(j,separators=(',',':'),ensure_ascii=True)
 r=extract(str(f),modules=['indexed_color']).get('indexed_color');assert r.available
 idx='\n'.join(render(r.data))
 payloads[ident]={'none':'','json':js,'indexed':idx,'combined':js+'\n\n'+idx}
 measurements[ident]={a:{'bytes':len(v.encode()),'sha256':h(v.encode())} for a,v in payloads[ident].items()}
 gold[ident]={'correct':c['correct'],'negative':c.get('negative',False),'stratum':c['stratum'],'control':bool(c.get('control'))}
 rows=[]
for p in range(4):
 order=list(range(len(cases)));random.Random(420621+p).shuffle(order)
 packet=[]
 for k in order:
  c=cases[k];ident=c['id'];a=arms[(k+p)%4]
  text=c['question']+'\n'+'\n'.join(f'{l}. {o}' for l,o in zip(options,c['choices']))
  evidence=payloads[ident][a]
  packet.append(f'Item {ident}\n{text}'+('\nVisual evidence:\n'+evidence if evidence else '\nNo visual evidence supplied.'))
  rows.append({'packet':p,'id':ident,'arm':a})
 s='\n\n-----\n\n'.join(packet)+'\n'
 (out/f'packet-{p+1}.txt').write_text(s)
dump(out/'measurements.json',measurements);dump(out/'answer-key.json',gold);dump(out/'assignments.json',rows)
dump(out/'versions.json',{'blindsight':__version__,'Pillow':PIL.__version__,'numpy':numpy.__version__,'OpenCV':cv2.__version__,'pytesseract':pytesseract.__version__,'Tesseract':str(pytesseract.get_tesseract_version())})
