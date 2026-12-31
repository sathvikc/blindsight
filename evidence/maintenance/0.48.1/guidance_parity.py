import json,os,sys,subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image
old,new,dest=map(lambda x:Path(x).absolute(),sys.argv[1:4])
codes="codes extra from this project's checkout or a trusted local wheel"
ocr="ocr extra from this project's checkout or a trusted local wheel"
allowed={"blindsight 0.48.0":"blindsight 0.48.1","ZXing unavailable. Install blindsight[codes]":f"ZXing unavailable. Install the {codes}.","OCR unavailable: install blindsight[ocr] and system Tesseract":f"OCR unavailable: install the {ocr} and system Tesseract","decoder for codes (zxing requires blindsight[codes])":f"decoder for codes (zxing requires the {codes})","Reader for codes. zxing requires blindsight[codes].":f"Reader for codes. zxing requires the {codes}.","needs blindsight[codes]":f"needs the {codes}","Python OCR support unavailable; install or check blindsight[ocr]":f"Python OCR support unavailable; install or check the {ocr}"}
def replace(x,table):
 if isinstance(x,str):
  for a,b in table.items():x=x.replace(a,b)
  return x
 if isinstance(x,list):return [replace(v,table) for v in x]
 if isinstance(x,dict):return {k:replace(v,table) for k,v in x.items()}
 return x
with TemporaryDirectory() as tmp:
 p=Path(tmp)/'panel.png';Image.new('RGB',(24,16),(100,120,140)).save(p)
 path=str(p);q=['known words','missing words'];mods=['stats','ocr','codes'];box=[.125,.125,.75,.75]
 script=f"""import json,blindsight
from importlib.util import find_spec
assert find_spec('pytesseract') is None and find_spec('zxingcpp') is None
p={path!r};m={mods!r};q={q!r};b={box!r}
print(json.dumps([blindsight.extract(p,modules=m,codes_backend='zxing').to_json(),blindsight.extract(p,modules=m,codes_backend='zxing',crop=b).to_json(),blindsight.locate_text(p,q[0]),blindsight.locate_text_batch(p,q)]))
"""
 cli=[[path,'-m',','.join(mods),'--codes-backend','zxing','-f','json'],
      [path,'-m',','.join(mods),'--codes-backend','zxing','--crop',*map(str,box),'-f','json'],
      [path,'--locate-text',q[0],'-f','json'],[path,'--locate-texts',json.dumps(q),'-f','json'],
      [path,'-m','stats,colors','-f','json'],[path,'--measure-color-palette','-f','json']]
 readers={'source':path,'modules':mods,'codes_backend':'zxing','format':'json'}
 calls=[('describe_image',readers),('inspect_region',{**readers,**dict(zip(('x0','y0','x1','y1'),box))}),('locate_text',{'source':path,'query':q[0],'format':'json'}),('locate_text_batch',{'source':path,'queries':q,'format':'json'}),('read_text',{'source':path}),('capabilities',{}),('describe_image',{'source':path,'modules':['stats','colors'],'format':'json'}),('measure_color_palette',{'source':path,'format':'json'})]
 def run(py,argv,stdin=None,strict=False):
  return subprocess.run([str(py),'-I',*argv],cwd=tmp,input=stdin,text=True,capture_output=True,check=True,timeout=50,env={**os.environ,'BLINDSIGHT_MCP_JSON_ONLY':'1' if strict else '0'}).stdout
 def collect(py):
  result={'python':json.loads(run(py,['-c',script])),'cli':[json.loads(run(py,['-m','blindsight',*a])) for a in cli],'help':' '.join(run(py,['-m','blindsight','--help']).split())}
  assert result['python']==result['cli'][:4]
  for mode,ver,strict in [('modern','2025-06-18',False),('strict','2025-06-18',True),('legacy','2024-11-05',False)]:
   r=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':ver,'clientInfo':{'name':'install-review','version':'1'},'capabilities':{}}},{'jsonrpc':'2.0','method':'notifications/initialized'},{'jsonrpc':'2.0','id':2,'method':'tools/list'}]
   for i,(name,args) in enumerate(calls,3):r.append({'jsonrpc':'2.0','id':i,'method':'tools/call','params':{'name':name,'arguments':args}})
   replies=[json.loads(x) for x in run(py,['-m','blindsight.mcp_server'],''.join(json.dumps(z)+'\n' for z in r),strict).splitlines()]
   assert len(replies)==len(r)-1 and all('result' in x and not x['result'].get('isError',False) for x in replies)
   result[mode]=replies
  return result
 a,b=collect(old),collect(new);expected=replace(a,allowed)
 for mode in ('modern','strict','legacy'):expected[mode][0]['result']['serverInfo']['version']='0.48.1'
 for k in expected:
  if expected[k]!=b[k]: print('Unexpected',k)
 assert expected==b
 dest.write_text(json.dumps({'old':replace(a,{tmp:'<fixture>'}),'new':replace(b,{tmp:'<fixture>'}),'allowed_strings':allowed,'result':'exact after explicitly allowed guidance and server version changes'},indent=2)+'\n')
 print('Exact guidance parity: 4 Python,6 CLI,help,3×(18 schemas/initialize,8 actual calls); only enumerated strings/version differ')
