"""Supplementary direct CLI checks using the exact provider-prepared input file."""
from pathlib import Path
import sys,os,json,hashlib,csv,itertools,subprocess
from PIL import Image
import blindsight
from blindsight.context import _load_ocr_context
from pytesseract.pytesseract import save,tesseract_cmd
P=Path(__file__).resolve().parent;root=P.parent
assert blindsight.__version__=='0.42.1'
def kept(rows):
 return [r for r in rows if r['text'].strip() and float(r['conf'])>=0]
def lines(rows):
 return [' '.join(r['text'].strip() for r in group) for _,group in itertools.groupby(rows,key=lambda r:(r['block_num'],r['par_num'],r['line_num']))]
def extents(words,width,height):
 out=[]
 for r in words[:2000]:
  l,t,w,h=map(int,(r['left'],r['top'],r['width'],r['height']))
  q=[[l/width,t/height],[(l+w)/width,t/height],[(l+w)/width,(t+h)/height],[l/width,(t+h)/height]] if w>0 and h>0 else None
  box=[l/width,t/height,(l+w)/width,(t+h)/height] if q else None
  out.append({'text':r['text'].strip(),'confidence':float(int(float(r['conf']))),'quad':q,'bbox':box,'within_image':bool(box and all(0<=v<=1 for v in box))})
 return out
cases={c['id']:c for c in json.loads((P/'freeze.json').read_text())}
results=json.loads((P/'results.json').read_text());out=[]
for group in results:
 c=cases[group['id']];path=root/c['relative_path'];ctx=_load_ocr_context(str(path));w,h=ctx.visual_pil.size
 for r in group['runs']:
  if r['order']!='engine':continue
  lang=r['lang']
  with save(ctx.visual_pil) as (_,prepared):
   pp=Path(prepared);b=pp.read_bytes()
   cmd=[tesseract_cmd,str(pp),'stdout']
   if lang is not None:cmd+=['-l',lang]
   cmd+=['-c','tessedit_create_tsv=1']
   result=subprocess.run(cmd,capture_output=True,text=True,timeout=45,check=True)
   with Image.open(pp) as im:
    dpi=im.info.get('dpi');raster_sha=hashlib.sha256(im.tobytes()).hexdigest()
   words=kept(list(csv.DictReader(result.stdout.splitlines(),delimiter='\t',quoting=csv.QUOTE_NONE)))
   from_direct=lines(words)
   equal=r['calls'][0]['lines']==from_direct
   same_geometry=None
   if r['pass']=='original':
    same_geometry=extents(words,w,h)==r['descriptor']['modules']['ocr']['data']['word_extents']
   out.append({'id':c['id'],'lang':lang,'prepared_input_sha256':hashlib.sha256(b).hexdigest(),'prepared_decoded_raster_sha256':raster_sha,'prepared_dpi':dpi,'original_source_dpi':ctx.visual_pil.info.get('dpi'),'prepared_original_line_equality':equal,'exact_original_geometry_if_winning_pass':same_geometry,'direct_tsv_sha256':hashlib.sha256(result.stdout.encode()).hexdigest(),'direct_lines':from_direct})
   assert equal,(c['id'],lang,'lines')
   if same_geometry is not None:assert same_geometry,(c['id'],lang,'geometry')
 print(c['id'],'all prepared direct original lines exact',flush=True)
 (P/'prepared-direct-results.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')
