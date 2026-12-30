from pathlib import Path
from collections import Counter
import sys,os,subprocess,json,csv,hashlib,time,unittest.mock as mock
sys.path.insert(0,str(Path('../blindsight').resolve()))
import blindsight
from blindsight.modules import ocr
from pytesseract.pytesseract import save,tesseract_cmd
assert blindsight.__version__=='0.47.0'
os.environ['OMP_THREAD_LIMIT']='1';os.environ['TESSDATA_PREFIX']=str(Path('tessdata').resolve())
sha=lambda b:hashlib.sha256(b).hexdigest(); original=ocr.pytesseract.image_to_data
modes={'default':None,'line':7,'sparse':11};results=[]
def kept(raw):
 rows=csv.DictReader(raw.splitlines(),delimiter='\t',quoting=csv.QUOTE_NONE);return [{'text':r['text'].strip(),'conf':int(float(r['conf'])),'box':[int(r[k]) for k in ('left','top','width','height')],'line':[int(r[k]) for k in ('block_num','par_num','line_num')]} for r in rows if r['text'].strip() and float(r['conf'])>=0]
def as_words(d):
 return [{'text':t.strip(),'conf':int(float(d['conf'][i])),'box':[int(d[k][i]) for k in ('left','top','width','height')],'line':[int(d[k][i]) for k in ('block_num','par_num','line_num')]} for i,t in enumerate(d['text']) if t.strip() and float(d['conf'][i])>=0]
def attempt(case,mode,lang):
 calls=[]; psm=modes[mode]; w,h=case['size']; l,t,r,b=case['roi']; crop=[l/w,t/h,r/w,b/h]; qs=json.loads(Path('tight-supplement-queries.json').read_text())[case['id']]; assert len(qs)<=8
 def wrap(im,**kw):
  if psm is not None:kw['config']=f'--psm {psm}'
  a=time.perf_counter(); data=original(im,**kw);elapsed=time.perf_counter()-a;words=as_words(data)
  calls.append({'image_size':im.size,'milliseconds':elapsed*1000,'lang':kw.get('lang'),'config':kw.get('config'),'words':words})
  if len(calls)==1:
   with save(im) as (_,path):
    prepared=Path(path).read_bytes();cmd=[tesseract_cmd,path,'stdout'];
    if kw.get('lang') is not None:cmd+=['-l',kw['lang']]
    if psm is not None:cmd+=['--psm',str(psm)]
    cmd+=['-c','tessedit_create_tsv=1'];rr=subprocess.run(cmd,capture_output=True,text=True,timeout=30); dw=kept(rr.stdout) if rr.returncode==0 else []
    calls[-1]['direct']={'prepared_sha256':sha(prepared),'returncode':rr.returncode,'stderr':rr.stderr,'words':dw,'equal':dw==words}
  return data
 a=time.perf_counter()
 with mock.patch.object(ocr.pytesseract,'image_to_data',wrap):
  out=blindsight.locate_text_batch(case['path'],qs,crop=crop,ocr_language=lang,match_limit=4)
 elapsed=time.perf_counter()-a
 scores=[]
 for q,res in zip(qs,out['results']):
  expect=[x for x in case['targets'] if x['text']==q]; remaining=list(expect);good=0; unlocated=0; extra=0
  for m in res['matches']:
   if m['status']!='located':unlocated+=1;continue
   ml,mt,mr,mb=m['bbox'];xx=[l+ml*(r-l),t+mt*(b-t),l+mr*(r-l),t+mb*(b-t)];x,y=(xx[0]+xx[2])/2,(xx[1]+xx[3])/2
   for k,e in enumerate(remaining):
    if e['bbox'] is None:continue
    L,T,R,B=e['bbox'];overlap=max(0,min(xx[2],R)-max(xx[0],L))*max(0,min(xx[3],B)-max(xx[1],T));area=(xx[2]-xx[0])*(xx[3]-xx[1]);
    if L-2<=x<=R+2 and T-2<=y<=B+2 and area>0 and overlap/area>=.5:good+=1;remaining.pop(k);break
   else:extra+=1
  scores.append({'query':q,'expected':len(expect),'observed':res.get('observed_match_count'),'good_geometry':good,'unlocated':unlocated,'extra_geometry':extra,'status':res['status']})
 return {'id':case['id'],'family':case['family'],'eligible':case['eligible'],'kind':case['kind'],'mode':mode,'lang':lang,'scores':scores,'calls':calls,'wall_with_direct_ms':elapsed*1000,'output':out,'output_bytes':len(json.dumps(out,ensure_ascii=False,separators=(',',':')).encode())}
for filename in sys.argv[1:]:
 for case in json.loads(Path(filename).read_text())['cases']:
  assert sha(Path(case['path']).read_bytes())==case['sha256'];
  for lang in case.get('languages',[None]):
   for mode in modes:
    rec=attempt(case,mode,lang);results.append(rec);print(case['id'],lang,mode,[(r['query'],r['observed'],r['good_geometry']) for r in rec['scores']],flush=True)
    Path('results-'+sys.argv[1].split('-freeze')[0]+'.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
