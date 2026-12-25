"""Post-gate diagnostic only. Never adjusts truth, acceptance or detector."""
import argparse,json
from pathlib import Path
import cv2,numpy as np
from PIL import Image
from blindsight.context import load_context
from candidate import masks,complement,residual,witness,measure,max_gap

def main():
 p=argparse.ArgumentParser();p.add_argument('cases',type=Path);p.add_argument('results',type=Path);p.add_argument('output',type=Path);a=p.parse_args();cv2.setNumThreads(1)
 rows=[json.loads(x) for x in a.results.read_text().splitlines()]
 audit=dict(cases=0,side_records=0,shared_records=0,source_sample_positions=0,missing_raw_witnesses=0)
 diagnostics=[]
 for c in rows:
  ctx=load_context(str(a.cases/(c['id']+'.png')),composite_alpha=True)
  binary,hm,vm=masks(ctx.gray)
  assert not np.any(hm&~binary) and not np.any(vm&~binary)
  boxes=complement(hm,vm);res=wit=0;surv=[]
  for box in boxes or []:
   if residual(hm,vm,box):res+=1;continue
   x,y,X,Y=box
   sides=[witness(hm,x,X,y,True),witness(vm.T,y,Y,X,False),witness(hm,x,X,Y,False),witness(vm.T,y,Y,x,True)]
   if any(z is None for z in sides):wit+=1;continue
   surv.append(box)
  n=sum(len(g['cells']) for g in c['candidate']['data']['groups'])
  diagnostics.append(dict(id=c['id'],complement=None if boxes is None else len(boxes),residual_rejected=res,witness_rejected=wit,before_groups=len(surv),after_groups=n))
  for gp in c['candidate']['data']['groups']:
   for cell in gp['cells']:
    for i,s in enumerate(cell['sides']):
     original=(binary if i in (0,2) else binary.T)[s['line'],s['start']:s['end']]>0
     assert len(original)==s['length'] and original.sum()>=s['supported'] and max_gap(original)<=s['max_gap']
     audit['side_records']+=1;audit['source_sample_positions']+=len(original)
   for e in gp['adjacency']:
    original=(binary.T if e['axis']=='x' else binary)[e['line'],e['start']:e['end']]>0
    assert original.sum()>=e['supported'] and max_gap(original)<=e['max_gap']
    audit['shared_records']+=1;audit['source_sample_positions']+=len(original)
  audit['cases']+=1
 # Independently inspect actual native screenshot dark pixels at the
 # frozen manual line and the reported line. NOT an alternative score.
 g=np.asarray(Image.open(a.cases/'nlm-years.png').convert('L'))
 drift=[]
 for observed,annotated in [(328,331),(346,348),(369,371),(386,389),(421,424),(444,447),(462,466),(479,482)]:
  drift.append(dict(observed=observed,annotated=annotated,length=557,observed_dark_lt128=int((g[observed,5:562]<128).sum()),annotated_dark_lt128=int((g[annotated,5:562]<128).sum())))
 a.output.write_text(json.dumps(dict(audit=audit,stages=diagnostics,nlm_line_drift=drift),indent=2)+'\n')
if __name__=='__main__':main()
