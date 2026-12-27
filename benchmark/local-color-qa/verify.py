"""Installed CLI/MCP parity and supplemental mapped-enclosure diagnostic."""
from pathlib import Path
import gzip,hashlib,importlib.util,json,os,sys,tempfile,zipfile
from PIL import Image
from blindsight import measure_color_regions
here=Path(__file__).resolve().parent
root,env,basewheel,studywheel,out=map(lambda x:Path(x).resolve(),sys.argv[1:])
spec=importlib.util.spec_from_file_location('wire',here.parent/'region-retention'/'verify.py');wire=importlib.util.module_from_spec(spec);spec.loader.exec_module(wire)
cases={r['id']:r for r in json.load(open(root/'frozen.json'))['cases']}
results=json.load(open(root/'results.json'))['rows']
def members(p):
 with zipfile.ZipFile(p) as z:return {n:z.read(n) for n in z.namelist()}
a,b=members(basewheel),members(studywheel);assert a==b
os.chdir(root)
calls=[];expected=[];diagnostic=[]
with tempfile.TemporaryDirectory() as tmp:
 t=Path(tmp)
 for row in results:
  c=cases[row['id']]
  if row['candidate'] is not None:
   p=t/(c['id']+'-estimate.png')
   with Image.open(c['query']) as im:im.crop(row['mapping']['target_box_pixels']).save(p)
   measured=measure_color_regions(p,c['color'])
   diagnostic.append({'id':c['id'],'exact_box':row['query_box'],'enclosing_box':row['mapping']['target_box_pixels'],'exact_count':row['candidate']['matched_pixels'],'enclosure_count':measured['matched_pixels'],'exact_components':row['candidate']['components'],'enclosure_components':measured['components']})
  if c['id'] not in ('gov-1-recolor','nhs-2-exact','gov-2-partial','nhs-1-duplicate'):continue
  comp=json.loads(wire.call_cli(env,[c['query'],'--compare-to',c['reference'],'-f','json']));assert comp==row['comparison']
  calls.append(('compare_images',{'query':c['query'],'reference':c['reference'],'format':'json'}));expected.append(comp)
  p=t/(c['id']+'.json');p.write_text(json.dumps(comp));w,h=comp['location']['reference_size'];region=[v/d for v,d in zip(c['master_box'],[w,h,w,h])]
  for flag,tool,k,extra in (('--measure-retention','measure_region_retention','retention',[]),('--map-region','map_region','mapping',['--map-direction','reference_to_query'])):
   args=[str(p),flag,*map(str,region),*extra,'-f','json'];result=json.loads(wire.call_cli(env,args));assert result==row[k]
   options={'location':comp,'region':region,'format':'json'}
   if extra:options['direction']='reference_to_query'
   calls.append((tool,options));expected.append(result)
  if row['candidate'] is not None:
   p=t/(c['id']+'-exact.png')
   with Image.open(c['query']) as im:im.crop(row['query_box']).save(p)
   result=json.loads(wire.call_cli(env,[str(p),'--measure-color',c['color'],'-f','json']));assert result==row['candidate']
   calls.append(('measure_color_regions',{'source':str(p),'color':c['color'],'format':'json'}));expected.append(result)
 for protocol,strict in (('2024-11-05',False),('2025-03-26',False),('2025-06-18',False),('2025-06-18',True)):
  _,replies,_=wire.session(env,calls,protocol,strict);assert [wire.payload(r) for r in replies]==expected
 hist=wire.old_archive_requests();probes=[('map_region',p) for p,_ in hist];known=[r for _,r in hist]
 for protocol,strict in (('2024-11-05',False),('2025-03-26',False),('2025-06-18',False),('2025-06-18',True)):
  _,replies,_=wire.session(env,probes,protocol,strict);assert [wire.payload(r) for r in replies]==known
out.write_text(json.dumps({'wheel_entries_identical':len(a),'cli_exact':len(calls),'mcp_exact':4*len(calls),'historical_mapping_exact':4*len(probes),'supplementary_enclosure':diagnostic},indent=2)+'\n')
print('verified',len(a),'wheel files',len(calls),'CLI',4*len(calls),'MCP',4*len(probes),'archived')
