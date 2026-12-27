"""Actual installed CLI/MCP budget boundaries, JSON transport and historical parity."""
from pathlib import Path
import gzip,hashlib,importlib.util,json,os,subprocess,sys,zipfile
from blindsight import extract
from blindsight.mcp_server import _extract_from_source
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
base,target,basewheel,newwheel,inputs,baseline_json,out=map(lambda p:Path(p).resolve(),sys.argv[1:])
spec=importlib.util.spec_from_file_location("wire",HERE.parent/"region-retention"/"verify.py");wire=importlib.util.module_from_spec(spec);spec.loader.exec_module(wire)
F=json.loads((HERE/"frozen.json").read_text());R=json.loads((HERE/"requests.json").read_text())
baseline={r['id']:r for r in json.loads(baseline_json.read_text())['cases']}
rows={r['id']:r for r in F['sources']};cases=list(rows.values())
for r in R:cases.append({**rows[r['source']],**r})
for r in cases:
 if r['id'] in ('extranet-selected','cdc-selected','oriented-crop','archive-crop'):continue
 r['path']=r['file'];r['budget']=baseline[r['id']]['minimum_feasible']
cases=[r for r in cases if 'budget' in r and r['id'] in ('mars','cdc-chart','animation','archive','museum-crop')]  # Bounded representative cross-path checks; all 23 measured in Python.
os.chdir(inputs)
def cli_flags(case):
 a=[case['path']]
 for k,v in case['options'].items():a.extend(['--'+k.replace('_','-'),str(v)])
 if case.get('modules') is not None:a.extend(['-m',','.join(case['modules'])])
 return a
def mcp_args(case):
 a={'source':case['path'],**case['options']}
 if case.get('modules') is not None:a['modules']=case['modules']
 if 'crop' in case:a.update(dict(zip(('x0','y0','x1','y1'),case['crop'])))
 return a
def descriptor(case):
 args=mcp_args(case);source=args.pop('source')
 if 'crop' in case:
  crop=tuple(args.pop(k) for k in ('x0','y0','x1','y1'))
  return _extract_from_source(source,crop=crop,**args)
 return extract(source,**args)
def bits(s):
 b=s.encode();return {'characters':len(s),'bytes':len(b),'gzip_bytes':len(gzip.compress(b,mtime=0)),'sha256':hashlib.sha256(b).hexdigest()}
expected=[];calls=[];cli=[]
for c in cases:
 d=descriptor(c);b=c['budget'];text=d.to_text(max_chars=b)
 assert len(text)<=b
 a=mcp_args(c)|{'format':'text','max_chars':b}
 calls.append(('inspect_region' if 'crop' in c else 'describe_image',a));expected.append(text)
 if 'crop' not in c:
  args=cli_flags(c)+['--max-chars',str(b)]
  old=subprocess.run([str(base/'bin/blindsight'),*args],env=wire.env(base),text=True,capture_output=True)
  assert old.returncode!=0 and 'max_chars too small' in old.stderr
  new=wire.call_cli(target,args).rstrip('\n');assert new==text
  # One below the minimum remains a real refusal.
  impossible=subprocess.run([str(target/'bin/blindsight'),*cli_flags(c),'--max-chars',str(b-1)],env=wire.env(target),text=True,capture_output=True)
  assert impossible.returncode and 'max_chars too small' in impossible.stderr
  for fmt in ('json','text'):
   assert wire.call_cli(target,cli_flags(c)+['-f',fmt])==wire.call_cli(base,cli_flags(c)+['-f',fmt])
  cli.append({'id':c['id'],'budget':b,'new':bits(new),'old_refused':True,'one_below_refused':True})
 print('Budget boundary prepared:',c['id'],flush=True)
# Actual successful text replies on all normal versions. Strict mode retains its
# existing text rejection (and JSON+budget rejection), no schema alteration.
wirechecks=[]
for protocol in ('2024-11-05','2025-03-26','2025-06-18'):
 _,a,_=wire.session(base,calls,protocol);_,b,_=wire.session(target,calls,protocol)
 for (tool,args),old,new,e in zip(calls,a,b,expected):
  assert old['isError'] and 'max_chars too small' in old['content'][0]['text']
  assert not new['isError'] and new['content'][0]['text']==e and 'structuredContent' not in new
 wirechecks.append({'protocol':protocol,'old_refusals_corrected':len(calls)})
 print('Protocol verified:',protocol,flush=True)
_,s,_=wire.session(target,calls,'2025-06-18',True)
assert all(x['isError'] and 'JSON-only' in x['content'][0]['text'] for x in s)
bad=[(tool,args|{'format':'json'}) for tool,args in calls]
for strict in (False,True):
 _,s,_=wire.session(target,bad,'2025-06-18',strict)
 assert all(x['isError'] and 'max_chars is text-only' in x['content'][0]['text'] for x in s)

# Examples of actual JSON wire/text/structured sizes. No projection API added.
wirecases=[]
for id in ('cdc-chart','archive','museum-crop'):
 c=next(x for x in cases if x['id']==id)
 for mods in ((None,['stats']) if id=='cdc-chart' else (['stats'],)):
  a=mcp_args(c)|{'format':'json'}
  if mods is not None:a['modules']=mods
  tool='inspect_region' if 'crop' in c else 'describe_image'
  req=[(tool,a)]
  for protocol,strict in (('2025-03-26',False),('2025-06-18',False),('2025-06-18',True)):
   _,old,_=wire.session(base,req,protocol,strict);_,new,size=wire.session(target,req,protocol,strict);assert old==new
   response=new[0];payload=wire.payload(response);text=response['content'][0]['text']
   frame=json.dumps({'jsonrpc':'2.0','id':3,'result':response},ensure_ascii=True)+'\n';assert len(frame.encode())==size[0]
   if protocol=='2025-06-18':assert payload==response['structuredContent']
   else:assert 'structuredContent' not in response
   module=payload['modules']['stats']
   projected={k:v for k,v in payload.items() if k not in ('source','modules')}|{'modules':{'stats':{'available':module['available'],'note':module['note'],'data':{k:module['data'][k] for k in ('brightness','contrast') if k in module['data']}}}}
   wirecases.append({'id':id,'modules':mods or 'default','protocol':protocol,'strict':strict,
                     'actual_wire':bits(frame),'text_payload':bits(text),'compact_object':bits(json.dumps(payload,separators=(',',':'))),
                     'native_structured_present':'structuredContent' in response,
                     'projected_fields':bits(json.dumps(projected,separators=(',',':')))})
  print('JSON transport verified:',id,mods,flush=True)
def members(p):
 with zipfile.ZipFile(p) as z:return {n.split('/',1)[-1] if '.dist-info/' in n else n:z.read(n) for n in z.namelist()}
a,b=members(basewheel),members(newwheel);assert a.keys()==b.keys();changed=[n for n in a if a[n]!=b[n]]
assert set(changed)=={'blindsight/__init__.py','blindsight/formatter.py','METADATA','RECORD'},changed
# Historical exact geometry and descriptor outputs.
history=wire.old_archive_requests();probes=[("map_region",p) for p,_ in history];known=[r for _,r in history]
ret=HERE.parent/"region-retention";regs={r["id"]:r["existing_location"] for r in json.loads((ret/"registrations.json").read_text())}
for r in json.loads((ret/"verification.json").read_text())["cases"]:
 e=r["result"]
 if "reference_bbox" in e:box=e["reference_bbox"]
 else:
  p=next(p for p in json.loads((ret/"manifest.json").read_text())["pairs"] if p["id"]==r["pair"])
  s=next(q for q in p["regions"] if q["id"]==r["region"])["reference_box_pixels"];w,h=p["reference_size"];box=[v/d for v,d in zip(s,[w,h,w,h])]
 probes.append(("measure_region_retention",{"location":regs[r["pair"]],"region":box,"format":"json"}));known.append(e)
for version,strict in (("2024-11-05",False),("2025-03-26",False),("2025-06-18",False),("2025-06-18",True)):
 _,replies,_=wire.session(target,probes,version,strict);assert [wire.payload(x) for x in replies]==known
ex=ROOT/"examples";img=ex/"images";views=ex/"viewport-overlap"
history=[
 ("receipt","describe_image",{"source":str(img/"receipt.png"),"modules":["ocr","tables"],"ocr_order":"engine"}),
 ("qr","describe_image",{"source":str(img/"qr_code.png"),"modules":["codes"]}),
 ("diagram","describe_image",{"source":str(ex/"scoped-diagram/whole.png"),"modules":["diagram","containment","scoped_diagram"]}),
 ("animation","describe_image",{"source":str(ex/"animation-frames/status.gif"),"modules":["stats","colors"],"frame_index":2}),
 ("oriented","describe_image",{"source":str(ex/"display-coordinates/order-encoded.jpg"),"modules":["stats","colors"],"coordinate_frame":"display"}),
 ("crop-display","inspect_region",{"source":str(ex/"display-coordinates/order-encoded.jpg"),"modules":["stats","colors"],"coordinate_frame":"display","x0":.1,"y0":.1,"x1":.9,"y1":.75}),
 ("viewport-positive","measure_viewport_overlap",{"first":str(views/"first.png"),"second":str(views/"second.png")}),
 ("viewport-identical","measure_viewport_overlap",{"first":str(views/"first.png"),"second":str(views/"first.png")})]
archive=json.load(gzip.open(HERE.parent/"mcp-structured-evidence/frozen-results.json.gz","rt"))
_,replies,_=wire.session(target,[(t,a|{"format":"json"}) for _,t,a in history])
for (name,t,args),r in zip(history,replies):
 result=wire.payload(r)
 if "source" in args:result["source"]=result["source"].replace(args["source"],Path(args["source"]).name,1)
 assert result==archive[name]["data"],name
out.write_text(json.dumps({'cli':cli,'normal_text_wire':wirechecks,'strict_text_refused':len(calls),'normal_strict_json_budget_refused':len(bad)*2,'json_wire_sizes':wirecases,
 'default_cli_exact':len(cli)*2,'archived_geometry_exact':len(probes)*4,'archived_descriptors_exact':len(history),'wheel_entries':len(a),'changed_entries':changed,
 'base_wheel_bytes':basewheel.stat().st_size,'candidate_wheel_bytes':newwheel.stat().st_size},indent=2)+'\n')
print('Installed CLI/MCP budgets, unchanged JSON, exact historical geometry and descriptor checks passed.')
