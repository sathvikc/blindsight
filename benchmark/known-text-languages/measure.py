"""Temporary language forwarding experiment on frozen authored targets, no installed edits."""
from pathlib import Path
import csv,hashlib,json,sys,subprocess,time,itertools,os
import blindsight
from blindsight.modules import ocr
from blindsight.text_locations import project_text_locations_batch,validate_text_queries
P=Path(__file__).resolve().parent;root=P.parent
assert blindsight.__version__=='0.42.1'
assert Path(os.environ['TESSDATA_PREFIX']).resolve()==(P/'tessdata').resolve()
def grouped(rows):
 # Independent exact contiguous TSV line runs, preserve token spelling/order.
 keep=[r for r in rows if r['text'].strip() and float(r['conf'])>=0]
 return [' '.join(r['text'].strip() for r in g) for k,g in itertools.groupby(keep,key=lambda r:(str(r['block_num']),str(r['par_num']),str(r['line_num'])))]
def count(lines,q):
 toks=q.split();return sum(sum(line[i:i+len(toks)]==toks for i in range(len(line)-len(toks)+1)) for line in [l.split() for l in lines])
def direct(path,lang):
 cmd=['tesseract',str(path),'stdout']
 if lang is not None:cmd+=['-l',lang]
 cmd+=['-c','tessedit_create_tsv=1']
 start=time.perf_counter();r=subprocess.run(cmd,text=True,capture_output=True,timeout=45);ms=(time.perf_counter()-start)*1000
 if r.returncode:return {'error':r.stderr[-500:],'code':r.returncode,'ms':ms}
 rows=list(csv.DictReader(r.stdout.splitlines(),delimiter='\t'))
 return {'lines':grouped(rows),'ms':ms,'stderr':r.stderr.strip(),'kept_words':sum(1 for x in rows if x['text'].strip() and float(x['conf'])>=0)}
def trial(path,lang,c,order='engine'):
 original=ocr.pytesseract.image_to_data;calls=[]
 def forward(image,*args,**kwargs):
  if lang is not None:kwargs['lang']=lang
  raw=original(image,*args,**kwargs)
  n=len(raw['text']);rows=[{k:raw[k][i] for k in raw} for i in range(n)]
  calls.append({'dimensions':list(image.size),'source_format':image.format,'mode':image.mode,'lines':grouped(rows),'words':sum(1 for x in rows if x['text'].strip() and float(x['conf'])>=0)})
  return raw
 ocr.pytesseract.image_to_data=forward
 start=time.perf_counter()
 try:d=blindsight.extract(path,modules=['ocr'],ocr_word_limit=2000,ocr_word_extents=True,ocr_order=order)
 finally:ocr.pytesseract.image_to_data=original
 ms=(time.perf_counter()-start)*1000
 data=d.get('ocr');output=d.to_json();results=None
 if order=='engine':
  queries=[t['query'] for t in c['targets']]
  results=project_text_locations_batch(d,validate_text_queries(queries,8,1),8,1)['results']
  # Max eight queries and requested slot envelope are public contract, these
  # predeclared plans fit (real query targets 7, controls 4).
  for a,b in zip(results,c['targets']):assert a['query']==b['query']
 direct_result=direct(path,lang)
 if 'lines' in direct_result and calls:direct_result['original_lines_equal']=direct_result['lines']==calls[0]['lines']
 d.source=c['relative_path']
 return {'lang':lang,'order':order,'ms':ms,'available':data.available,'note':data.note,'pass':data.data.get('pass'),'calls':calls,'descriptor':d.to_json(),'text':d.to_text(),'results':[{**r,'source':c['relative_path']} for r in results] if results is not None else None,'direct':direct_result}
def main():
 cases=json.loads((P/'freeze.json').read_text());rows=[]
 for c in cases:
  p=root/c['relative_path'];assert hashlib.sha256(p.read_bytes()).hexdigest()==c['raster_sha256']
  l=c['intended_tesseract_language']
  variants=[None,l,l+'+eng','eng+'+l] if l!='eng' else [None,'eng']
  if c['id']=='blank':variants=[None,'hin','tel','ara']
  out=[]
  for lang in variants:
   a=trial(p,lang,c);out.append(a)
   scores=[]
   if a['results'] is not None:
    for t,r in zip(c['targets'],a['results']):
     expected=t['authored_exact_count'];n=r.get('observed_match_count')
     scores.append({'query':t['query'],'authored':expected,'observed':n,'presence_correct':n is not None and (n>0)==(expected>0),'exact_count':n==expected,'located':sum(m['status']=='located' for m in r['matches']),'direct_original_count':count(a['direct']['lines'],t['query']) if 'lines' in a['direct'] else None})
   a['scores']=scores
   print(c['id'],lang,a['pass'],len(a['calls']),round(a['ms']),sum(s['presence_correct'] and s['authored']>0 for s in scores),sum(s['authored']>0 for s in scores),sum(s['presence_correct'] and s['authored']==0 for s in scores),'direct_same',a['direct'].get('original_lines_equal'),flush=True)
  # Existing default spatial ordering measured, not modified, on Arabic.
  if l=='ara':
   a=trial(p,l,c,order='spatial');a['scores']=[]
   # Descriptor accessor may have nested module-specific fields; record raw
   # spatial result and later score its exact emitted lines without rewriting.
   out.append(a)
  rows.append({'id':c['id'],'runs':out})
  (P/'results.json').write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n')
if __name__=='__main__':main()
