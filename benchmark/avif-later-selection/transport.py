"""Actual installed Python/CLI/MCP on the public-frame dataset and historical archives."""
from pathlib import Path
import gzip,hashlib,importlib.util,json,os,subprocess,sys,zipfile
from blindsight import extract
from blindsight.mcp_server import _tool_read_text
H=Path(__file__).resolve().parent;ROOT=H.parents[1]
root,base,env,oracle,p11,p10,out=map(lambda x:Path(x).resolve(),sys.argv[1:])
spec=importlib.util.spec_from_file_location('wire',H.parent/'region-retention'/'verify.py');wire=importlib.util.module_from_spec(spec);spec.loader.exec_module(wire)
os.chdir(root)
rows=json.loads((oracle/'candidate13.json').read_text())['rows'];cases={(r['file'],r['index']):r for r in rows if r['status']=='measured'}
calls=[];expected=[];textcalls=[];texts=[];cli_count=0
for name,index in [('star-8bpc.avifs',2),('sample.avif',17),('cloth.avif',7),('colors-animated-12bpc-keyframes-0-2-3.avif',3),('variable-alpha.avif',3),('rotation-track.avif',1)]:
 args={'source':name,'frame_index':index,'modules':['stats','colors'],'format':'json'}
 row=cases[(name,index)]
 result=json.loads(wire.call_cli(env,[name,'--frame-index',index,'-m','stats,colors','-f','json']));assert result==row['overview'];cli_count+=1
 desc=extract(name,frame_index=index,modules=['stats','colors']);text=desc.to_text()
 assert wire.call_cli(env,[name,'--frame-index',index,'-m','stats,colors','-f','text']).rstrip('\n')==text;cli_count+=1
 calls += [('describe_image',args),('inspect_region',args|dict(x0=.125,y0=.25,x1=.875,y1=.75))]
 expected += [result,row['crop']]
 textcalls.append(('describe_image',args|{'format':'text'}));texts.append(text)
# Real read_text path: compare same selected-frame direct extractor; recognition not scored.
read_args={'source':'star-8bpc.avifs','frame_index':2}
read_expected=_tool_read_text(read_args)
assert 'AVIF decoder index 2' in read_expected
neg=[('describe_image',{'source':name,'frame_index':idx,'modules':['stats'],'format':'json'}) for name,idx in [('white_1x1.avif',1),('sample.avif',24),('corrupt-selected.avif',3),('truncated.avif',1),('star-8bpc-with-alpha.avifs',1),('star-12bpc-with-alpha.avifs',1),('too-many-bytes.avif',1),('work-cap.avif',31)]]
for tool,args in neg:
 result=subprocess.run([str(env/'bin/blindsight'),args['source'],'--frame-index',str(args['frame_index']),'-m','stats','-f','json'],env=wire.env(env),capture_output=True,text=True);assert result.returncode!=0 and not result.stdout
checks=[]
for protocol,strict in [('2024-11-05',False),('2025-03-26',False),('2025-06-18',False),('2025-06-18',True)]:
 _,replies,sizes=wire.session(env,calls+neg+textcalls+[('read_text',read_args)],protocol,strict)
 assert [wire.payload(r) for r in replies[:len(calls)]]==expected
 assert all(r['isError'] for r in replies[len(calls):len(calls)+len(neg)])
 assert replies[-1]['content'][0]['text']==read_expected and not replies[-1]['isError']
 tail=replies[-len(textcalls)-1:-1]
 if strict:assert all(r['isError'] for r in tail)
 else:assert [r['content'][0]['text'] for r in tail]==texts
 checks.append(dict(protocol=protocol,strict=strict,json_exact=len(calls),negative_refused=len(neg),text_exact=0 if strict else len(textcalls),strict_text_refused=len(textcalls) if strict else 0,read_text_exact=1,wire_sizes=sizes))
# Compatibility: current default descriptors across repository examples and actual sources.
default=[]
for p in list((ROOT/'examples/images').glob('*'))+[root/r['file'] for r in json.loads((oracle/'oracle.json').read_text())['rows'] if 'with-alpha.avifs' not in r['file']]+[root/'white_1x1.avif',root/'corrupt-selected.avif']:
 if not p.is_file() or p.suffix.lower() not in ('.png','.jpg','.jpeg','.gif','.webp','.avif','.avifs'):continue
 # Default extraction of all modules can be expensive; real AVIF examples select stats/colors,
 # legacy repository examples use full default descriptor.
 flags=[] if p.parent==ROOT/'examples/images' else ['-m','stats,colors']
 for fmt in ('json','text'):
  args=[str(p),*flags,'-f',fmt];a=wire.call_cli(base,args);b=wire.call_cli(env,args);assert a==b
  default.append(dict(file=p.name,format=fmt,sha256=hashlib.sha256(a.encode()).hexdigest()))
pair=[]
for flag,tool in [('--locate-in','locate_image'),('--compare-to','compare_images')]:
 args=['sample.avif',flag,'sample.avif','-f','json'];a=wire.call_cli(base,args);b=wire.call_cli(env,args);assert a==b;pair.append(tool)
# Historical 35 maps +24 retention on four protocol modes and eight older descriptors.
probes=[('map_region',p) for p,_ in wire.old_archive_requests()];known=[r for _,r in wire.old_archive_requests()]
ret=H.parent/'region-retention';regs={r['id']:r['existing_location'] for r in json.loads((ret/'registrations.json').read_text())}
for r in json.loads((ret/'verification.json').read_text())['cases']:
 e=r['result']
 if 'reference_bbox' in e:box=e['reference_bbox']
 else:
  p=next(p for p in json.loads((ret/'manifest.json').read_text())['pairs'] if p['id']==r['pair'])
  s=next(q for q in p['regions'] if q['id']==r['region'])['reference_box_pixels'];w,h=p['reference_size'];box=[v/d for v,d in zip(s,[w,h,w,h])]
 probes.append(('measure_region_retention',{'location':regs[r['pair']],'region':box,'format':'json'}));known.append(e)
for protocol,strict in [('2024-11-05',False),('2025-03-26',False),('2025-06-18',False),('2025-06-18',True)]:
 _,replies,_=wire.session(env,probes,protocol,strict);assert [wire.payload(x) for x in replies]==known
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
# Older Pillow versions, actual installed entry points. For 11.3 use representative payloads; 10.4 has no AVIF decoder.
oldenv=wire.env
def with_pillow(target,strict=False):return oldenv(target,strict)|{'PYTHONPATH':str(p11)}
wire.env=with_pillow
r11=json.loads((oracle/'candidate11.json').read_text());same11={(r['file'],r['index']):r for r in r11['rows'] if r['status']=='measured'}
a=same11[('sample.avif',17)];actual=json.loads(wire.call_cli(env,['sample.avif','--frame-index',17,'-m','stats,colors','-f','json']));assert actual==a['overview']
_,rep,_=wire.session(env,[('describe_image',{'source':'sample.avif','frame_index':17,'modules':['stats','colors'],'format':'json'}),('inspect_region',{'source':'sample.avif','frame_index':17,'modules':['stats','colors'],'x0':.125,'y0':.25,'x1':.875,'y1':.75,'format':'json'})],strict=True);assert [wire.payload(x) for x in rep]==[a['overview'],a['crop']]
wire.env=lambda target,strict=False:oldenv(target,strict)|{'PYTHONPATH':str(p10)}
python_cmd=[str(env/'bin/python'),'-c',"from PIL import Image,features;from blindsight import extract;assert not features.check('avif');extract('sample.avif',frame_index=1,modules=['stats'])"]
old=subprocess.run(python_cmd,env=wire.env(env),capture_output=True,text=True);assert old.returncode!=0 and 'UnidentifiedImageError' in old.stderr
for index in (0,1):
 old=subprocess.run([str(env/'bin/blindsight'),'sample.avif','--frame-index',str(index),'-m','stats','-f','json'],env=wire.env(env),capture_output=True,text=True);assert old.returncode!=0 and not old.stdout
_,rep,_=wire.session(env,[('describe_image',{'source':'sample.avif','frame_index':i,'modules':['stats'],'format':'json'}) for i in (0,1)]);assert all(x['isError'] for x in rep)
out.write_text(json.dumps(dict(cli_positive=cli_count,cli_negatives=len(neg),mcp=checks,default_cli_exact=default,pairwise_exact=pair,archived_geometry_exact=len(probes)*4,archived_descriptor_exact=len(hist),old_pillow11_cli=1,old_pillow11_mcp=2,old_pillow10_python_refusal=1,old_pillow10_cli_refusal=2,old_pillow10_mcp_refusal=2),indent=2)+'\n')
print('transport and historical parity verified')
