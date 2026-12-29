"""Additional exact whole-source alpha/animation controls and shipped invalid option preflight."""
from pathlib import Path
import json,hashlib,subprocess,sys
from PIL import Image
P=Path(__file__).resolve().parent;O=P/'rasters';exe=Path(sys.argv[1]).absolute()
with Image.open(O/'extra-gray-key-a.png') as im:
 im.load();im.putpixel((0,0),0);im.save(O/'extra-gray-key-outer.png',transparency=0)
with Image.open(O/'extra-gray-alpha-a.png') as im:
 im.load();im.putpixel((0,0),(im.getpixel((0,0))[0],254));im.save(O/'extra-la-outer.png')
a=Image.new('RGB',(3840,2160),'white');b=a.copy();b.putpixel((1,1),(0,0,0));a.save(O/'extra-apng.png',save_all=True,append_images=[b],duration=[100,100],loop=0)
freeze=[]
for n in ('extra-gray-key-outer.png','extra-la-outer.png','extra-apng.png'):
 p=O/n;freeze.append({'file':n,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size})
(P/'last-boundaries-freeze.json').write_text(json.dumps(freeze,indent=2)+'\n')
rows=[]
for id,a,b,reason in (
 ('gray-key-outside','extra-gray-key-a.png','extra-gray-key-outer.png','nonopaque_image'),
 ('gray-alpha-outside','extra-gray-alpha-a.png','extra-la-outer.png','nonopaque_image'),
 ('large-apng','extra-apng.png','extra-apng.png','animated_image')):
 plan={'case':id,'method':'candidate','a':a,'b':b,'crop':[10,10,250,150]}
 r=json.loads(subprocess.check_output([str(exe),'-I',str(P/'feasibility.py'),json.dumps(plan)],text=True))
 assert r['result']['reason']==reason,(id,r)
 rows.append(r)
# Existing shipped public API validates normalized edges before either source I/O.
code='''import blindsight
from blindsight import color_regions
def fail(*a,**kw):raise AssertionError("source path reached")
color_regions._native_path=fail
try:blindsight.compare_pixel_changes("missing","missing",crop=[0,0,1.001,1])
except ValueError as e:print(type(e).__name__,str(e))
else:raise AssertionError("invalid crop accepted")'''
v=subprocess.check_output([str(exe),'-I','-c',code],text=True).strip();assert 'crop' in v.lower() or 'x1' in v.lower();rows.append({'case':'shipped-invalid-normalized-before-path','result':v})
(P/'last-boundaries-results.json').write_text(json.dumps(rows,indent=2)+'\n');print([(x.get('plan',{}).get('case',x.get('case')),x['result'],len(x.get('decoder_load_invocations',[]))) for x in rows])
