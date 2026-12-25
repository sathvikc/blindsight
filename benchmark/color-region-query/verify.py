"""Actual installed query entrypoints, independent mask audit and prior API parity."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
import numpy as np
import cv2
from PIL import Image
from blindsight import extract,locate_image,compare_images,find_occurrences,measure_viewport_overlap

def digest(a):
 return hashlib.sha256(json.dumps(a,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def call_mcp(name,args):
 q=dict(jsonrpc='2.0',id=1,method='tools/call',params=dict(name=name,arguments=args))
 p=subprocess.run([sys.executable,'-m','blindsight.mcp_server'],input=json.dumps(q)+'\n',text=True,stdout=subprocess.PIPE,check=True)
 r=json.loads(p.stdout)['result'];assert not r.get('isError');return r['content'][0]['text']
def main():
 p=argparse.ArgumentParser();p.add_argument('repo',type=Path);p.add_argument('manifest',type=Path);p.add_argument('cases',type=Path);p.add_argument('scratch',type=Path);p.add_argument('mode',choices=('old','new'));p.add_argument('output',type=Path);a=p.parse_args();cv2.setNumThreads(1)
 root=a.repo.resolve();cases=a.cases.resolve();a.scratch.mkdir(exist_ok=True,parents=True);rec={}
 # Compare actual default Python+CLI+MCP outputs on same source path, and
 # record portable JSON digests with source text normalized.
 default_paths=[cases/(i+'.png') for i in ('bar','map','photo','alpha')]+[root/'examples/images'/n for n in ('receipt.png','app_ui.png','qr_code.png','bar_chart.png')]
 drows=[]
 for file in default_paths:
  source=str(file.resolve());d=extract(source);j=d.to_json()
  cli=json.loads(subprocess.check_output([sys.executable,'-m','blindsight',source,'-f','json']))
  mcp=json.loads(call_mcp('describe_image',dict(source=source,format='json')))
  assert cli==j==mcp
  text=subprocess.check_output([sys.executable,'-m','blindsight',source],text=True).rstrip('\n')
  assert text==d.to_text().rstrip('\n')
  assert call_mcp('describe_image',dict(source=source,format='text')).rstrip('\n')==text
  j['source']='PATH';drows.append(dict(image=file.name,json_sha256=digest(j),transports_exact=True,text_sha256=hashlib.sha256(text.replace(source,'PATH').encode()).hexdigest()))
 rec['default']=drows
 source=root/'examples/scoped-diagram/whole.png';cut=root/'examples/scoped-diagram/cut.png';patch=a.scratch/'patch.png'
 with Image.open(source) as im:im.crop((64,64,144,144)).save(patch)
 pair=dict(locate=locate_image(patch,source),changes=compare_images(cut,source),occurrences=find_occurrences(patch,source),
           overlap=measure_viewport_overlap(root/'examples/viewport-overlap/first.png',root/'examples/viewport-overlap/second.png'))
 rec['pairwise']=pair
 if a.mode=='new':
  from blindsight import measure_color_regions
  from blindsight.color_regions import render_color_regions
  selected={'bar-navy','map-grayblue','ui-red-arrow','fleet-turquoise','org-green','photo-dust','alpha-white','palette-hidden','many-cap','thin-all'}
  all_rows=json.loads(a.manifest.read_text())['cases'];audit=[];entry=[]
  original=cv2.inRange
  # Audit the actual runtime mask by recording the original OpenCV call's
  # binary result while invoking the installed public API; never modify it.
  seen=[]
  def capture(*args,**kwargs):
   mask=original(*args,**kwargs)
   seen.append(hashlib.sha256((mask!=0).astype(np.uint8).tobytes()).hexdigest());return mask
  cv2.inRange=capture
  try:
   for c in all_rows:
    seen.clear();source=str(cases/c['image']);args=dict(tolerance=c['tolerance'],min_pixels=c['min_pixels'])
    d=measure_color_regions(source,c['color'],**args)
    assert seen==[c['truth']['mask_sha256']],c['id']
    audit.append(dict(id=c['id'],actual_mask_sha256=seen[0],exact=True))
    if c['id'] in selected:
     cli=[sys.executable,'-m','blindsight',source,'--measure-color',c['color'],'--color-tolerance',str(c['tolerance']),'--color-min-pixels',str(c['min_pixels'])]
     js=json.loads(subprocess.check_output(cli+['-f','json']));txt=subprocess.check_output(cli,text=True).rstrip('\n')
     margs=dict(source=source,color=c['color'],**args)
     assert js==d==json.loads(call_mcp('measure_color_regions',dict(**margs,format='json')))
     assert txt==render_color_regions(d)==call_mcp('measure_color_regions',margs)
     entry.append(dict(id=c['id'],data_sha256=digest(d),python_cli_mcp_exact=True))
  finally:cv2.inRange=original
  rec['mask_audit']=audit;rec['query_entrypoints']=entry
 a.output.write_text(json.dumps(rec,indent=2)+'\n')
if __name__=='__main__':main()
