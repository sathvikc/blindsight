"""Installed transport, exact replay, unaffected overview/pairwise and prior archive checks."""
from pathlib import Path
import gzip,hashlib,importlib.util,json,os,subprocess,sys
import cv2
from blindsight import measure_color_regions,extract
from blindsight.color_regions import render_color_regions
H=Path(__file__).resolve().parent;ROOT=H.parents[1]
root,base,env,oldroot,replay,out=map(lambda x:Path(x).resolve(),sys.argv[1:])
spec=importlib.util.spec_from_file_location('wire',H.parent/'region-retention'/'verify.py');wire=importlib.util.module_from_spec(spec);spec.loader.exec_module(wire)
cv2.setNumThreads(1);M=json.loads((root/'frozen.json').read_text());R={r['id']:r for r in json.loads((root/'candidate.json').read_text())['rows']}
os.chdir(root)
calls=[];expected=[];textcalls=[];texts=[];ncli=0
# Actual asset white count, exact/tolerance, orientation, ICC and negative high-depth controls.
for id in ('worn_brick_wall-0','dirt-2','rock_path-3','linotype-regression-0','ramp-128','adam7-2','oriented-2','gray-icc-2','brick_wall_001.png-0','gray-alpha16.png-0','single-apng16.png-0','large.png-0'):
 c=next(r for r in M['cases'] if r['id']==id);r=R[id]['result']
 flags=[c['file'],'--measure-color',c['color'],'--color-tolerance',c['tolerance'],'--color-min-pixels',c['min_pixels']]
 assert json.loads(wire.call_cli(env,[*flags,'-f','json']))==r
 t=render_color_regions(r);assert wire.call_cli(env,[*flags,'-f','text']).rstrip('\n')==t;ncli+=2
 a={'source':c['file'],'color':c['color'],'tolerance':c['tolerance'],'min_pixels':c['min_pixels'],'format':'json'}
 calls.append(('measure_color_regions',a));expected.append(r);textcalls.append(('measure_color_regions',a|{'format':'text'}));texts.append(t)
neg=[]
for id in ('key-gray16.png-0','key-rgb16.png-0','late-key.png-0','bad-ihdr-crc.png-0'):
 c=next(r for r in M['cases'] if r['id']==id);r=R[id]
 args=[str(env/'bin/blindsight'),c['file'],'--measure-color',c['color'],'-f','json']
 z=subprocess.run(args,env=wire.env(env),capture_output=True,text=True);assert z.returncode and not z.stdout
 neg.append(('measure_color_regions',{'source':c['file'],'color':c['color'],'format':'json'}))
for opt,val in (('--coordinate-frame','display'),('--color-mode','icc-srgb')):
 z=subprocess.run([str(env/'bin/blindsight'),'worn_brick_wall.png','--measure-color','#ffffff',opt,val,'-f','json'],env=wire.env(env),capture_output=True,text=True);assert z.returncode and not z.stdout
 neg.append(('measure_color_regions',{'source':'worn_brick_wall.png','color':'#ffffff','format':'json',opt[2:].replace('-','_'):val}))
modes=[]
for rev,strict in [('2024-11-05',False),('2025-03-26',False),('2025-06-18',False),('2025-06-18',True)]:
 _,replies,sizes=wire.session(env,calls+neg+textcalls,rev,strict)
 assert [wire.payload(x) for x in replies[:len(calls)]]==expected
 assert all(x['isError'] for x in replies[len(calls):len(calls)+len(neg)])
 tail=replies[-len(textcalls):]
 if strict:assert all(x['isError'] for x in tail)
 else:assert [x['content'][0]['text'] for x in tail]==texts
 modes.append(dict(protocol=rev,strict=strict,json_exact=len(calls),negative_refused=len(neg),text_exact=0 if strict else len(textcalls),strict_text_refused=len(textcalls) if strict else 0,wire_bytes=sizes))
print('selected transport exact',flush=True)
# Original old color-query corpus, only exact re-created records and unchanged original source.
orig=json.loads((H.parent/'color-region-query/manifest.json').read_text());old= {c['id']:c for c in orig['cases']};rep=json.loads(replay.read_text());fresh={c['id']:c for c in rep['cases']}
arch={r['id']:r['data'] for r in json.load(gzip.open(H.parent/'color-region-query/results.json.gz','rt'))['new']}
exact=[];excluded=[]
for id,c in old.items():
 if fresh[id]!=c or (c['source'] in orig['sources'] and rep['sources'][c['source']]['sha256']!=orig['sources'][c['source']]['sha256']):
  excluded.append(id);continue
 p=oldroot/c['image'];assert hashlib.sha256(p.read_bytes()).hexdigest()==c['sha256']
 data=measure_color_regions(p,c['color'],tolerance=c['tolerance'],min_pixels=c['min_pixels']);assert data==arch[id],id
 exact.append(id)
source_changes=[dict(source=k,old_sha256=v['sha256'],new_sha256=rep['sources'][k]['sha256']) for k,v in orig['sources'].items() if rep['sources'][k]['sha256']!=v['sha256']]
# Full/crop descriptors and pairwise default behavior remain exact on actual scoped source and unaffected examples.
defaults=[]
for name in ('worn_brick_wall.png','dirt.png','rock_path.png','linotype-regression.png','gray-icc.png','brick_wall_001.png','linotype-distributor.png'):
 for fmt in ('json','text'):
  args=[name,'-m','stats,colors','-f',fmt];a=wire.call_cli(base,args);b=wire.call_cli(env,args);assert a==b
  defaults.append(dict(file=name,format=fmt,sha256=hashlib.sha256(a.encode()).hexdigest()))
crop_calls=[('inspect_region',{'source':name,'x0':.125,'y0':.25,'x1':.875,'y1':.75,'modules':['stats','colors'],'format':'json'}) for name in ('worn_brick_wall.png','rock_path.png','oriented.png','gray-icc.png')]
_,a,_=wire.session(base,crop_calls);_,b,_=wire.session(env,crop_calls);assert a==b
pair=[]
for flag,tool in [('--locate-in','locate_image'),('--compare-to','compare_images')]:
 args=['worn_brick_wall.png',flag,'worn_brick_wall.png','-f','json'];a=wire.call_cli(base,args);b=wire.call_cli(env,args);assert a==b;pair.append(tool)
# Historical 35 mapping +24 retention and eight established descriptor records.
probes=[('map_region',p) for p,_ in wire.old_archive_requests()];known=[r for _,r in wire.old_archive_requests()]
ret=H.parent/'region-retention';regs={r['id']:r['existing_location'] for r in json.loads((ret/'registrations.json').read_text())}
for r in json.loads((ret/'verification.json').read_text())['cases']:
 e=r['result']
 if 'reference_bbox' in e:box=e['reference_bbox']
 else:
  p=next(p for p in json.loads((ret/'manifest.json').read_text())['pairs'] if p['id']==r['pair'])
  s=next(q for q in p['regions'] if q['id']==r['region'])['reference_box_pixels'];w,h=p['reference_size'];box=[v/d for v,d in zip(s,[w,h,w,h])]
 probes.append(('measure_region_retention',{'location':regs[r['pair']],'region':box,'format':'json'}));known.append(e)
for rev,strict in [('2024-11-05',False),('2025-03-26',False),('2025-06-18',False),('2025-06-18',True)]:
 _,replies,_=wire.session(env,probes,rev,strict);assert [wire.payload(x) for x in replies]==known
ex=ROOT/'examples';img=ex/'images';views=ex/'viewport-overlap'
hist=[
 ('receipt','describe_image',{'source':str(img/'receipt.png'),'modules':['ocr','tables'],'ocr_order':'engine'}),
 ('qr','describe_image',{'source':str(img/'qr_code.png'),'modules':['codes']}),
 ('diagram','describe_image',{'source':str(ex/'scoped-diagram/whole.png'),'modules':['diagram','containment','scoped_diagram']}),
 ('animation','describe_image',{'source':str(ex/'animation-frames/status.gif'),'modules':['stats','colors'],'frame_index':2}),
 ('oriented','describe_image',{'source':str(ex/'display-coordinates/order-encoded.jpg'),'modules':['stats','colors'],'coordinate_frame':'display'}),
 ('crop-display','inspect_region',{'source':str(ex/'display-coordinates/order-encoded.jpg'),'modules':['stats','colors'],'coordinate_frame':'display','x0':.1,'y0':.1,'x1':.9,'y1':.75}),
 ('viewport-positive','measure_viewport_overlap',{'first':str(views/'first.png'),'second':str(views/'second.png')}),
 ('viewport-identical','measure_viewport_overlap',{'first':str(views/'first.png'),'second':str(views/'first.png')})]
archive=json.load(gzip.open(H.parent/'mcp-structured-evidence/frozen-results.json.gz','rt'))
_,replies,_=wire.session(env,[(t,a|{'format':'json'}) for _,t,a in hist])
for (name,t,args),r in zip(hist,replies):
 result=wire.payload(r)
 if 'source' in args:result['source']=result['source'].replace(args['source'],Path(args['source']).name,1)
 assert result==archive[name]['data'],name
out.write_text(json.dumps(dict(cli_exact=ncli,cli_refusals=len(neg),mcp=modes,old_color_corpus_exact=exact,excluded=excluded,source_hash_changes=source_changes,default_cli_exact=defaults,default_crop_exact=len(crop_calls),pairwise_exact=pair,archived_geometry_exact=len(probes)*4,archived_descriptors_exact=len(hist)),indent=2)+'\n')
print('verified',len(exact),'historical color records, excluded',excluded)
