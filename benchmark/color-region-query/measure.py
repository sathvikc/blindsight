"""Compare installed candidate with independent frozen masks and old generic regions."""
import argparse,hashlib,json,time,resource
from pathlib import Path
from collections import defaultdict
import cv2
from blindsight import extract
def rgb(s):return [int(s[i:i+2],16) for i in (1,3,5)]
def iou(a,b):
 v=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
 return v/max(1,(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-v)
def grade_base(c,data):
 w,h=c['size'];truth=c['truth']['regions'];color=rgb(c['color']);k=max(20,c['tolerance'])
 boxes=[([r['bbox'][0]*w,r['bbox'][1]*h,r['bbox'][2]*w,r['bbox'][3]*h],r['hex']) for r in data.get('regions',[]) if not r.get('background') and max(abs(a-b) for a,b in zip(color,rgb(r['hex'])))<=k]
 used=set();matched=set()
 for overlap,i,j in sorted((iou(b,t['box_pixels']),i,j) for i,(b,_) in enumerate(boxes) for j,t in enumerate(truth))[::-1]:
  if overlap<.5:break
  if i not in used and j not in matched:used.add(i);matched.add(j)
 return dict(localized=len(matched),eligible=c['truth']['eligible_components'],unmatched_candidate=len(boxes)-len(used))
def grade_query(c,data):
 t=c['truth'];expected_complete=t['eligible_components']<=128
 rows=[{k:q[k] for k in ('box_pixels','pixels')} for q in data['regions']]
 s=all(data[k]==t[k] for k in ('matched_pixels','components','eligible_components')) and data['regions_complete']==expected_complete and rows==t['regions']
 assert data['matched_fraction']==t['matched_pixels']/(c['size'][0]*c['size'][1])
 if expected_complete:assert data['status']==('measured' if t['matched_pixels'] else 'no_match')
 else:assert data['status']=='component_cap' and not rows
 return dict(exact=s,localized=len(rows),eligible=t['eligible_components'])
def main():
 p=argparse.ArgumentParser();p.add_argument('manifest',type=Path);p.add_argument('cases',type=Path);p.add_argument('mode',choices=('old','new'));p.add_argument('output',type=Path);a=p.parse_args();cv2.setNumThreads(1)
 with a.output.open('w') as f:
  for c in json.loads(a.manifest.read_text())['cases']:
   file=a.cases/c['image'];assert hashlib.sha256(file.read_bytes()).hexdigest()==c['sha256']
   start=time.perf_counter()
   if a.mode=='old':
    d=extract(str(file),modules=['regions']).get('regions');data=d.data if d.available else {};score=grade_base(c,data)
   else:
    from blindsight import measure_color_regions
    data=measure_color_regions(file,c['color'],tolerance=c['tolerance'],min_pixels=c['min_pixels']);score=grade_query(c,data)
   secs=time.perf_counter()-start;row=dict(id=c['id'],data=data,score=score,seconds=secs,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
   print(c['id'],score,round(secs,3),flush=True);f.write(json.dumps(row)+'\n');f.flush()
if __name__=='__main__':main()
