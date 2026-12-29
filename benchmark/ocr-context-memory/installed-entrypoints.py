"""Actual installed old/new OCR-only, known-text and unaffected route parity."""
from pathlib import Path
import json,sys,os,subprocess,hashlib
import blindsight
P=Path(__file__).resolve().parent;root=P.parent
assert blindsight.__version__=='0.42.1'
old=Path(sys.argv[1]).absolute();new=Path(sys.executable)
base=sys.argv[2]=='base' if len(sys.argv)>2 else False
def old_py(path,mode,queries,opts):
 code="""import sys,json,blindsight
p,mode,queries,opts=sys.argv[1:];q=json.loads(queries);o=json.loads(opts)
if mode=='single':r=blindsight.locate_text(p,q[0],**o)
elif mode=='batch':r=blindsight.locate_text_batch(p,q,**o)
else:
 d=blindsight.extract(p,**o);r={'json':d.to_json(),'text':d.to_text()}
print(json.dumps(r))"""
 return json.loads(subprocess.check_output([str(old),'-I','-c',code,str(path),mode,json.dumps(queries),json.dumps(opts)],text=True))
def mcp(exe,name,args,protocol='2025-06-18',strict=0):
 requests=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':protocol,'clientInfo':{'name':'ocr-review','version':'1'},'capabilities':{}}},{'jsonrpc':'2.0','method':'notifications/initialized'},{'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':name,'arguments':args}}]
 rows=[json.loads(l) for l in subprocess.check_output([str(exe.parent/'blindsight-mcp')],input=''.join(json.dumps(x)+'\n' for x in requests),text=True,env=dict(os.environ,BLINDSIGHT_MCP_JSON_ONLY=str(strict))).splitlines()]
 v=rows[-1]['result'];assert not v['isError'],v;txt=v['content'][0]['text']
 if args.get('format')=='json':
  r=json.loads(txt)
  if protocol=='2025-06-18':assert v['structuredContent']==r
  else:assert 'structuredContent' not in v
  return r
 return txt
def cli(exe,path,mode,queries,opts):
 args=[str(exe.parent/'blindsight'),str(path),'-f','json']
 if mode=='single':args+=['--locate-text',queries[0]]
 elif mode=='batch':args+=['--locate-texts',json.dumps(queries)]
 else:
  if 'modules' in opts:args+=['-m',','.join(opts['modules'])]
  if opts.get('ocr_word_extents'):args+=['--ocr-word-extents']
 for k,flag in [('ocr_word_limit','--ocr-word-limit'),('ocr_order','--ocr-order'),('frame_index','--frame-index'),('coordinate_frame','--coordinate-frame'),('color_mode','--color-mode'),('page_index','--page-index'),('match_limit','--text-match-limit'),('max_gap_ratio','--text-max-gap-ratio')]:
  if k in opts and opts[k] is not None:args += [flag,str(opts[k])]
 if 'crop' in opts:args+=['--crop',*map(str,opts['crop'])]
 return json.loads(subprocess.check_output(args,text=True))
def json_mcp_args(path,mode,queries,opts):
 args={'source':str(path),'format':'json',**opts}
 if mode=='single':return 'locate_text',{**args,'query':queries[0]}
 if mode=='batch':return 'locate_text_batch',{**args,'queries':queries}
 if 'crop' in args:
  crop=args.pop('crop');args.update(dict(zip(['x0','y0','x1','y1'],crop)))
  return 'inspect_region',args
 return 'describe_image',args
def normalize(x):
 if isinstance(x,dict):return {k:normalize(v) for k,v in x.items()}
 if isinstance(x,list):return [normalize(v) for v in x]
 if isinstance(x,str):return x.replace(str(root)+'/', '')
 return x
def digest(value):return hashlib.sha256(json.dumps(normalize(value),sort_keys=True,separators=(',',':')).encode()).hexdigest()
plans=[]
for c in json.loads((P/'frozen.json').read_text()):
 if base and c['id'] not in {'gnome','display','crop'}:continue
 plans.append({**c,'mode':'ocr','queries':[],'options':{**c['options'],'modules':['ocr'],'ocr_word_extents':True,'ocr_word_limit':2000,'ocr_order':'engine'}})
for c in json.loads((P/'known-text-freeze.json').read_text()):
 if base and c['id'] not in {'gnome-single','gnome-batch'}:continue
 plans.append({**c,'mode':c['id'].split('-')[-1]})
if not base:
 ui=next(c for c in plans if c['id']=='gnome')
 plans.extend([{**ui,'id':'mixed-stats-colors-ocr','options':{'modules':['stats','ocr','colors'],'ocr_word_extents':True,'ocr_word_limit':2000,'ocr_order':'engine'}},{**ui,'id':'mixed-ocr-tables','options':{'modules':['ocr','tables'],'ocr_order':'engine'}}])
rows=[]
for c in plans:
 path=root/c['path'];assert hashlib.sha256(path.read_bytes()).hexdigest()==c['input_sha256']
 mode=c['mode'];q=c['queries'];opts=c['options']
 previous=old_py(path,mode,q,opts)
 if mode=='single':actual=blindsight.locate_text(path,q[0],**opts)
 elif mode=='batch':actual=blindsight.locate_text_batch(path,q,**opts)
 else:
  descriptor=blindsight.extract(path,**opts)
  assert descriptor.to_text()==previous['text'];actual=descriptor.to_json();previous=previous['json']
 assert actual==previous,(c['id'],'Python')
 assert cli(new,path,mode,q,opts)==previous,(c['id'],'CLI')
 name,args=json_mcp_args(path,mode,q,opts)
 for protocol,strict in [('2025-06-18',0),('2025-06-18',1),('2024-11-05',0)]:
  assert mcp(new,name,args,protocol,strict)==previous,(c['id'],protocol,strict)
 rows.append({'id':c['id'],'input_sha256':c['input_sha256'],'mode':mode,'old_python_digest':digest(previous),'current_five_transport_digest':digest(actual),'all_equal':True,'result':normalize(actual)})
 print(c['id'],'five exact',flush=True)
 (P/('installed-base-results.json' if base else 'installed-entrypoint-results.json')).write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n')
if not base:
 ui=root/'adoption-study/rasters/ui-before.png';args={'source':str(ui),'include_positions':True,'ocr_order':'engine'}
 read=[]
 for protocol,strict in [('2025-06-18',0),('2025-06-18',1),('2024-11-05',0)]:
  a=mcp(old,'read_text',args,protocol,strict);b=mcp(new,'read_text',args,protocol,strict)
  assert a==b
  read.append({'protocol':protocol,'strict':bool(strict),'exact':True,'text':normalize(b)})
 (P/'installed-read-text-results.json').write_text(json.dumps(read,indent=2)+'\n')
 print('read_text (OCR+tables) exact all three protocols',flush=True)
