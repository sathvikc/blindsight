"""Post-gate causal diagnostic on previously exposed source controls only."""
import argparse, json, importlib.util
from pathlib import Path
import cv2
from blindsight import extract
from blindsight.modules import control_marks as m
from diagnose import old_module
from measure import score

def main():
 ap=argparse.ArgumentParser();ap.add_argument('old_module',type=Path);ap.add_argument('original_manifest',type=Path);ap.add_argument('original_cases',type=Path);ap.add_argument('label_manifest',type=Path);ap.add_argument('label_cases',type=Path);ap.add_argument('out',type=Path);a=ap.parse_args();cv2.setNumThreads(1)
 old=old_module(a.old_module);g,p=m._geometry,m._proposals;rows=[]
 original=json.loads(a.original_manifest.read_text());labels=json.loads(a.label_manifest.read_text())['cases'];fixtures=[]
 for c in original:
  if c['name'] in ('nps-blank','nps-controlled-marks'):
   truth=[{**t,'box':[t['box'][0],t['box'][1],t['box'][0]+t['box'][2],t['box'][1]+t['box'][3]]} for t in c['truth']]
   fixtures.append((dict(id=c['name'],truth=truth,size=[c['width'],c['height']]),a.original_cases/(c['name']+'.png')))
 for c in labels:
  if c['id'] in ('nih-ui','cdc-right','usda-three-columns'):fixtures.append((c,a.label_cases/(c['id']+'.png')))
 for name in ('proposal_only','corner_only'):
  m._geometry=old._geometry if name=='proposal_only' else g
  m._proposals=p if name=='proposal_only' else lambda mask,gray:old._proposals(mask)
  for c,path in fixtures:
   d=extract(str(path),modules=['control_marks']).get('control_marks');data=d.data if d.available else {};rows.append(dict(mode=name,id=c['id'],data=data,score=score(c,data.get('controls',[]))))
 m._geometry=g;m._proposals=p
 a.out.write_text(json.dumps(rows,indent=2)+'\n')
if __name__=='__main__':main()
