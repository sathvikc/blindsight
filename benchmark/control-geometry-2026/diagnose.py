"""Post-gate diagnostics only: ablate fixed changes, inspect actual candidate
proposals overlapping annotated misses. These outputs are not release evidence.
"""
import argparse, importlib.util, json, math, sys, time
from pathlib import Path
from collections import Counter
import cv2
from blindsight import extract
from blindsight.context import load_context
from blindsight.modules import control_marks as candidate
from measure import iou, score, xywh

def old_module(path):
 spec=importlib.util.spec_from_file_location('blindsight.modules._baseline_control_marks',path)
 m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def main():
 ap=argparse.ArgumentParser();ap.add_argument('manifest',type=Path);ap.add_argument('cases',type=Path);ap.add_argument('baseline_module',type=Path);ap.add_argument('candidate_results',type=Path);ap.add_argument('out',type=Path);a=ap.parse_args();cv2.setNumThreads(1)
 old=old_module(a.baseline_module);orig_geometry=candidate._geometry;orig_proposals=candidate._proposals
 cases=json.loads(a.manifest.read_text())['cases'];candidate_rows={r['id']:r for r in map(json.loads,a.candidate_results.read_text().splitlines())};out={'ablations':{},'public_misses':{}}
 for name in ('proposal_only','corner_only'):
  candidate._geometry=old._geometry if name=='proposal_only' else orig_geometry
  candidate._proposals=orig_proposals if name=='proposal_only' else lambda mask,gray:old._proposals(mask)
  rows=[]
  for c in cases:
   d=extract(str(a.cases/(c['id']+'.png')),modules=['control_marks']).get('control_marks');data=d.data if d.available else {};rows.append({'id':c['id'],'data':data,'score':score(c,data.get('controls',[])),'available':d.available,'note':d.note})
  out['ablations'][name]=rows
 candidate._geometry=orig_geometry;candidate._proposals=orig_proposals
 # Actual proposals near a missed truth box. Geometry trace records the
 # return guard, not a threshold inferred from a truth-box oracle. A valid
 # proposal later absent can be lost in dedup or repeated-group gating.
 for c in cases:
  if c['category']!='public' or c['negative']:continue
  r=candidate_rows[c['id']];missed=r['score']['missed']
  if not missed:continue
  ctx=load_context(str(a.cases/(c['id']+'.png')),composite_alpha=True);g=ctx.gray;h,w=g.shape;block=min(41,min(h,w)//2*2+1);mask=cv2.adaptiveThreshold(g,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,cv2.THRESH_BINARY_INV,block,13);raw=orig_proposals(mask,g);records=[]
  if raw is None:
   out['public_misses'][c['id']]={'reason':'proposal_limit','missed':missed};continue
  origw,origh=c['size']
  code=orig_geometry.__code__;source=Path(candidate.__file__).read_text().splitlines()
  for j in missed:
   box=c['truth'][j]['box'];scaled=[v*(w/origw if i%2==0 else h/origh) for i,v in enumerate(box)];near=[]
   for b,expanded in raw:
    x,y,bw,bh=b;overlap=iou(scaled,[x,y,x+bw,y+bh]);
    if overlap<.5:continue
    ret=[]
    def trace(f,event,arg):
     if f.f_code is code:
      if event=='return':ret.append(f.f_lineno)
      return trace
     return None
    sys.settrace(trace)
    try:z=orig_geometry(b,mask,g)
    finally:sys.settrace(None)
    reason='valid_proposal_before_grouping' if z and (not expanded or z['kind']=='square') else ('expanded_candidate_not_square' if z else source[ret[-1]-1].strip() if ret else 'unknown')
    near.append(dict(box=list(b),expanded=expanded,truth_iou=round(overlap,5),reason=reason))
   records.append(dict(truth=j,kind=c['truth'][j]['kind'],state=c['truth'][j]['state'],working_box=scaled,near_proposals=len(near),guard_counts=dict(Counter(n['reason'] for n in near)),proposals=near))
  out['public_misses'][c['id']]={'working_size':[w,h],'proposal_count':len(raw),'misses':records}
 a.out.write_text(json.dumps(out,indent=2)+'\n')
if __name__=='__main__':main()
