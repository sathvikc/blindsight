from pathlib import Path
import sys,os,json,hashlib,unittest.mock as mock,subprocess
sys.path.insert(0,str(Path('../blindsight-0462').resolve()))
import blindsight
from blindsight.modules import ocr
assert blindsight.__version__=='0.46.2'
os.environ['OMP_THREAD_LIMIT']='1';os.environ['TESSDATA_PREFIX']=str(Path('tessdata').resolve())
sha=lambda b:hashlib.sha256(b).hexdigest();raw=[];cases={c['id']:c for f in ('ui','pdf','negative','mixed','tight-supplement') for c in json.loads(Path(f+'-freeze.json').read_text())['cases']};orig=ocr.pytesseract.image_to_data
for receipt in ('results-ui.json','results-tight-supplement.json'):
 for r in json.loads(Path(receipt).read_text()):
  c=cases[r['id']]; assert sha(Path(c['path']).read_bytes())==c['sha256']; w,h=c['size'];l,t,rr,b=c['roi']; crop=[l/w,t/h,rr/w,b/h];q=[x['query'] for x in r['output']['results']];calls=[];psm={'default':None,'line':7,'sparse':11}[r['mode']]
  def wrap(im,**kw):
   if psm is not None:kw['config']=f'--psm {psm}'
   d=orig(im,**kw);calls.append({'image_size':list(im.size),'lang':kw.get('lang'),'config':kw.get('config'),'words':[{'text':t.strip(),'conf':int(float(d['conf'][i])),'box':[int(d[k][i]) for k in ('left','top','width','height')],'line':[int(d[k][i]) for k in ('block_num','par_num','line_num')]} for i,t in enumerate(d['text']) if t.strip() and float(d['conf'][i])>=0]});return d
  with mock.patch.object(ocr.pytesseract,'image_to_data',wrap):out=blindsight.locate_text_batch(c['path'],q,crop=crop,ocr_language=r['lang'],match_limit=4)
  expected=[{k:x[k] for k in ('image_size','lang','config','words')}for x in r['calls']];same=out==r['output'];same_calls=calls==expected;raw.append({'id':r['id'],'mode':r['mode'],'language':r['lang'],'full_output_equal':same,'all_engine_passes_equal':same_calls,'actual_output_sha256':sha(json.dumps(out,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()),'engine_calls':len(calls)});assert same and same_calls,(r['id'],r['mode'],r['lang'])
  Path('promoted-base-replay.json').write_text(json.dumps(raw,indent=2,ensure_ascii=False)+'\n')
print(len(raw),'full output and all pass records exact on promoted0.46.2')
