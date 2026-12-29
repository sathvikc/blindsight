"""Fresh installed candidate resource proof and exact zero-load controls."""
from pathlib import Path
import json,sys,subprocess,random,statistics
from PIL import Image
P=Path(__file__).resolve().parent;O=P/'rasters';new=Path(sys.argv[1]).absolute();old=Path(sys.argv[2]).absolute()
def run(exe,p):return json.loads(subprocess.check_output([str(exe),'-I',str(P/'installed-worker.py'),json.dumps(p)],text=True))
def size(name):
 with Image.open(O/name) as x:return list(x.size)
primary=json.loads((P/'stress-results.json').read_text());extra=json.loads((P/'extra-modes-results.json').read_text())
plans=[]
for r in primary+extra:
 p=dict(r['plan']);method=p.pop('method')
 if method=='candidate':
  p['size']=size(p['a']);plans.append((new,p,r))
 elif method=='native' and p['case']=='old-nearcap-full':
  p['size']=size(p['a']);plans.extend([(new,{**p,'case':'new-ordinary-full'},r),(old,p,r)])
random.Random(4500).shuffle(plans)
rows=[]
for exe,p,expected in plans:
 r=run(exe,p);v=r['result'];ref=expected['result'];assert all(v[k]==ref[k] for k in ('status','changed_pixels','components','regions_complete','regions','changed_fraction','image_size')),(p,r,ref)
 if 'region' in ref:assert v['region']==ref['region']
 rows.append(r);print(p['case'],p.get('repeat'),r['version'],r['post']['VmHWM']/1024,r['ms'],flush=True)
(P/'installed-resource-results.json').write_text(json.dumps(rows,indent=2)+'\n')
# Resource envelope frozen before study; not intrinsic memory guarantees.
all_new=[r for r in rows if r['version']=='0.45.0' and r['plan']['case']!='new-ordinary-full'];assert max(r['post']['VmHWM']/1024 for r in all_new)<=256
old_full=statistics.median(r['post']['VmHWM']/1024 for r in rows if r['version']=='0.44.0')
actual=[r for r in all_new if r['plan']['case'].endswith('-4k-roi')];assert max(r['post']['VmHWM']/1024 for r in actual)<=1.1*old_full
# Distinct old header precedence on mismatches/mixed unsupported pair. Invalid normalized crop before either open.
large='pure-retina-base.png';large2='pure-retina-text.png';small='pure-ordinary-base.png'
box=[39,88,261,172]
controls=[
 dict(case='old-full',a=large,b=large2,reason='input_cap',source='first',zero_load=True),
 dict(case='crop-cap',a=large,b=large2,normalized_crop=[0,0,1,1],reason='crop_cap',zero_load=True),
 dict(case='invalid-normalized-before-path',a='missing',b='missing',normalized_crop=[0,0,1.01,1],reason='error',zero_load=True,zero_open=True),
 dict(case='empty-rounded-crop',a=large,b=large2,normalized_crop=[0,0,.00001,.00001],reason='error',zero_load=True),
 dict(case='side-over',a='side-over.png',b='side-over.png',normalized_crop=[0,0,.01,.1],reason='input_cap',source='first',zero_load=True),
 dict(case='area-over',a='area-over.png',b='area-over.png',normalized_crop=[0,0,.01,.01],reason='input_cap',source='first',zero_load=True),
 dict(case='byte-over',a='bytes-over.png',b='bytes-over.png',normalized_crop=[0,0,.01,.01],reason='source_bytes_cap',source='first',zero_load=True,zero_open=True),
 dict(case='caller-lower-pillow-limit',a=large,b=large2,crop=box,size=[3840,2160],caller_limit=8294399,reason='error',zero_load=True),
 dict(case='truncated',a='truncated.png',b=large2,crop=box,size=[3840,2160],reason='error',zero_load=False),
 dict(case='mismatched-small-first',a=small,b=large,normalized_crop=[0,0,.1,.1],reason='input_cap',source='second',zero_load=True),
 dict(case='mismatched-large-first',a=large,b=small,normalized_crop=[0,0,.1,.1],reason='input_cap',source='first',zero_load=True),
 dict(case='mixed-webp-second',a=large,b='extra-webp.webp',normalized_crop=[0,0,.1,.1],reason='input_cap',source='first',zero_load=True),
 dict(case='large-gif',a='extra-gif.gif',b='extra-gif.gif',normalized_crop=[0,0,.1,.1],reason='input_cap',source='first',zero_load=True),
 dict(case='large-apng',a='extra-apng.png',b='extra-apng.png',normalized_crop=[0,0,.1,.1],reason='animated_image',source='first',zero_load=True),
 dict(case='large-rgb16',a='extra-rgb16-header.png',b='extra-rgb16-header.png',normalized_crop=[0,0,.1,.1],reason='unsupported_sample_depth',source='first',zero_load=True),
 dict(case='large-gray16',a='installed-large-gray16.png',b='installed-large-gray16.png',normalized_crop=[0,0,.1,.1],sample_mode='gray16',reason='input_cap',source='first',zero_load=True),
 dict(case='whole-rgba-alpha',a='opaque-rgba.png',b='outer-alpha.png',crop=box,size=[3840,2160],reason='nonopaque_image',source='second',zero_load=False),
 dict(case='whole-keyed-gray',a='extra-gray-key-a.png',b='extra-gray-key-outer.png',crop=[10,10,250,150],size=[4096,2197],reason='nonopaque_image',source='second',zero_load=False),
 dict(case='whole-LA-alpha',a='extra-gray-alpha-a.png',b='extra-la-outer.png',crop=[10,10,250,150],size=[4096,2197],reason='nonopaque_image',source='second',zero_load=False),
 dict(case='exact9m-source',a='exact9m-a.png',b='exact9m-b.png',crop=[0,0,1,1],size=[4000,2250],reason=None,count=1,zero_load=False),
 dict(case='one-over-roi',a='exact9m-a.png',b='exact9m-b.png',crop=[0,0,2000,2001],size=[4000,2250],reason='crop_cap',zero_load=True)]
out=[]
for p in controls:
 r=run(new,p);v=r['result'];why=v.get('reason',v.get('status') if v.get('status')=='error' else None);assert why==p['reason'],(p,r)
 assert v.get('reason_source')==p.get('source')
 assert (len(r['decoder_load_invocations'])==0)==p['zero_load'],(p,r)
 if p.get('zero_open'):assert not r['image_open_invocations']
 if 'count' in p:assert p['count']==v['changed_pixels']
 out.append(r);print('control',p['case'],why,len(r['decoder_load_invocations']),flush=True)
(P/'installed-boundaries.json').write_text(json.dumps(out,indent=2)+'\n')
print('resource gate passes',len(rows),len(out),max(r['post']['VmHWM']/1024 for r in all_new),old_full)
