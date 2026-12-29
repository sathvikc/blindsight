"""Actual installed table-only/mixed behavior. Scratch stub is not a product change."""
from pathlib import Path
import json,sys,time,hashlib,subprocess
import blindsight
from blindsight.modules import tables,ocr
P=Path(__file__).resolve().parent;F=json.loads((P/'freeze.json').read_text());case=next(x for x in F['sources'] if x['id']==sys.argv[1]);mode=sys.argv[2];mixed=len(sys.argv)>3 and sys.argv[3]=='mixed'
p=P/'rasters'/case['raster'];assert hashlib.sha256(p.read_bytes()).hexdigest()==case['sha256'];assert blindsight.__version__=='0.45.0'
calls=[];read_calls=[];table_calls=[];state={'phase':'general'}
orig_cell=tables._cell_texts
def wrap_cell(*args,**kw):
 table_calls.append({'plan':mode,'box':list(args[1])});state['phase']='table'
 try:
  if mode=='skip-cell-reader':return None
  return orig_cell(*args,**kw)
 finally:state['phase']='general'
tables._cell_texts=wrap_cell
if tables.pytesseract is not None:
 orig_read=tables.pytesseract.image_to_data
 def witness(*args,**kw):
  read_calls.append({'phase':state['phase'],'size':list(args[0].size if isinstance(args[0].size, tuple) else args[0].shape),'timeout':kw.get('timeout'),'lang':kw.get('lang')})
  return orig_read(*args,**kw)
 tables.pytesseract.image_to_data=witness
orig_popen=subprocess.Popen
def witness_popen(*a,**kw):
 args=a[0] if a else kw.get('args')
 if isinstance(args,(list,tuple)) and args and Path(str(args[0])).name=='tesseract':
  calls.append({'phase':state['phase'],'kind':'version' if '--version' in args else 'read','arg_count':len(args)})
 return orig_popen(*a,**kw)
subprocess.Popen=witness_popen
if mode=='base':assert tables.pytesseract is None and ocr.pytesseract is None
else:assert tables.pytesseract is not None
start=time.perf_counter();d=blindsight.extract(p,modules=['ocr','tables'] if mixed else ['tables']);dt=(time.perf_counter()-start)*1000
data=d.get('tables').data;geom={**data,'tables':[{k:v for k,v in t.items() if k!='cells'} for t in data['tables']]}
def digest(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()
text=d.to_text();payload=d.to_json();ocrmod=d.get('ocr') if mixed else None
print(json.dumps({'id':case['id'],'mode':mode,'mixed':mixed,'reader_available':tables.pytesseract is not None,'wall_ms':dt,'geometry':geom,'cells':[{'status':'null' if t['cells'] is None else 'populated','nonblank':None if t['cells'] is None else sum(bool(x.strip()) for row in t['cells'] for x in row),'sha256':digest(t['cells'])} for t in data['tables']],'json_bytes':len(json.dumps(payload,separators=(',',':')).encode()),'text_bytes':len(text.encode()),'text_reports_unavailable':'text unavailable (OCR missing or failed)' in text,'table_cell_calls':table_calls,'reader_wrapper_calls':read_calls,'tesseract_process_calls':calls,'general_ocr_sha256':None if ocrmod is None else digest(ocrmod.data)}))
