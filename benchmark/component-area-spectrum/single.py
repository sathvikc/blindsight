import json,time
from pathlib import Path
from blindsight import measure_color_regions
F=json.load(open('freeze.json'));R={r['id']:r for r in json.load(open('results.json'))};out=[]
for p in F['plans']:
 start=time.perf_counter();r=measure_color_regions(p['source_file'],p['color']);duration=time.perf_counter()-start
 e=R[p['id']];assert r['matched_pixels']==e['matching_pixels'] and r['components']==e['components']
 if r['regions_complete']:
  area=[v['pixels'] for v in r['regions']]
  assert [[lo,hi,sum(lo<=x<hi for x in area),sum(x for x in area if lo<=x<hi)] for lo,hi,*_ in e['bins']]==e['bins']
 d={'id':p['id'],'components':r['components'],'complete':r['regions_complete'],'status':r['status'],'seconds':duration,'json_bytes':len(json.dumps(r,separators=(',',':')))}
 out.append(d);print(d,flush=True)
Path('single-receipts.json').write_text(json.dumps(out,indent=2)+'\n')
