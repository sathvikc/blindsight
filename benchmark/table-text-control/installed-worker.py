"""Record actual installed API and table/general reader work without skipping in a wrapper."""
from pathlib import Path
import json,sys,time,hashlib,subprocess
import blindsight
from blindsight.modules import tables,ocr
plan=json.loads(sys.argv[1]);path=Path(plan['path']);assert hashlib.sha256(path.read_bytes()).hexdigest()==plan['sha256'];assert blindsight.__version__==plan['version']
state={'phase':'general'};reads=[];processes=[];cells=[]
orig=tables._cell_texts
def witness(*a,**kw):
 cells.append(list(a[1]));state['phase']='table'
 try:return orig(*a,**kw)
 finally:state['phase']='general'
tables._cell_texts=witness
if tables.pytesseract is not None:
 original=tables.pytesseract.image_to_data
 def wrapped(*a,**kw):
  reads.append({'phase':state['phase'],'size':list(a[0].size if isinstance(a[0].size,tuple) else a[0].shape)})
  return original(*a,**kw)
 tables.pytesseract.image_to_data=wrapped
popen=subprocess.Popen
def wrap_popen(*a,**kw):
 arg=a[0] if a else kw.get('args')
 if isinstance(arg,(list,tuple)) and arg and Path(str(arg[0])).name=='tesseract':processes.append({'phase':state['phase'],'kind':'version' if '--version' in arg else 'read'})
 return popen(*a,**kw)
subprocess.Popen=wrap_popen
start=time.perf_counter();d=blindsight.extract(path,**plan['kwargs']);ms=(time.perf_counter()-start)*1000
j=d.to_json();t=d.to_text();j['source']=j['source'].replace(str(path),path.name,1);t=t.replace(str(path),path.name,1)
# The source labels are normalized only for storing portable receipts. No other field is modified.
print(json.dumps({'plan':{**plan,'path':path.name},'version':blindsight.__version__,'reader_installed':tables.pytesseract is not None,'wall_ms':ms,'json':j,'text_sha256':hashlib.sha256(t.encode()).hexdigest(),'text_bytes':len(t.encode()),'json_bytes':len(json.dumps(j,separators=(',',':')).encode()),'table_cell_calls':cells,'reader_calls':reads,'processes':processes,'not_requested_text':'cell text: not requested' in t,'unavailable_text':'OCR missing or failed' in t}))
