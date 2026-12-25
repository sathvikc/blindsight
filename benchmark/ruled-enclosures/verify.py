"""Verify unchanged installed public extraction API/CLI/MCP after rejected experiment."""
import argparse,json,hashlib,subprocess,sys
from pathlib import Path
from blindsight import extract
def digest(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('cases',type=Path);p.add_argument('repo',type=Path);p.add_argument('output',type=Path);a=p.parse_args();records=[]
 items=[(a.cases/(id+'.png'),['tables','ocr','regions']) for id in ('payroll-right','cms-heading','epa-transfer','nlm-years')]+[(a.repo/'examples/images/receipt.png',None),(a.repo/'examples/images/price_table.png',None)]
 for file,modules in items:
  source=str(file.resolve());d=extract(source,modules=modules);base=[sys.executable,'-m','blindsight',source]+(['-m',','.join(modules)] if modules is not None else [])
  cli=json.loads(subprocess.check_output(base+['-f','json']));cli_text=subprocess.check_output(base+['-f','text'],text=True).rstrip('\n')
  requests=[dict(jsonrpc='2.0',id=i,method='tools/call',params=dict(name='describe_image',arguments=dict(source=source,format=f,**({'modules':modules} if modules is not None else {})))) for i,f in enumerate(('json','text'),1)]
  raw=subprocess.check_output([sys.executable,'-m','blindsight.mcp_server'],input=''.join(json.dumps(q)+'\n' for q in requests),text=True)
  o=[json.loads(l)['result']['content'][0]['text'] for l in raw.splitlines()]
  j=d.to_json();assert cli==j==json.loads(o[0]);assert cli_text==d.to_text().rstrip('\n')==o[1].rstrip('\n')
  j['source']='PATH';records.append(dict(case=file.name,modules=modules,json_sha256=digest(j),text_sha256=hashlib.sha256(cli_text.replace(source,'PATH').encode()).hexdigest(),python_cli_mcp_exact=True))
 a.output.write_text(json.dumps(records,indent=2)+'\n')
if __name__=='__main__':main()
