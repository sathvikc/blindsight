import json, hashlib, os, subprocess, sys
from pathlib import Path
from blindsight import extract
p=Path(sys.argv[1]).resolve();output=Path(sys.argv[2])
cases=['irs-w8-status','nhsn-prevention','nchs-scan-therapy','panel-dense-circle','panel-negative-glyphs']
def digest(obj):return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':')).encode()).hexdigest()
receipts=[]
for id in cases:
 source=str((p/(id+'.png')).resolve());d=extract(source,modules=['control_marks'])
 cmd=[sys.executable,'-m','blindsight',source,'-m','control_marks','-f','json']
 cli=json.loads(subprocess.check_output(cmd));assert cli==d.to_json()
 cli_text=subprocess.check_output(cmd[:-1]+['text'],text=True).rstrip('\n');assert cli_text==d.to_text().rstrip('\n')
 requests=[dict(jsonrpc='2.0',id=i,method='tools/call',params=dict(name='describe_image',arguments=dict(source=source,format=f,modules=['control_marks']))) for i,f in enumerate(['json','text'],1)]
 r=subprocess.run([sys.executable,'-m','blindsight.mcp_server'],input=''.join(json.dumps(q)+'\n' for q in requests),text=True,stdout=subprocess.PIPE,check=True)
 out=[json.loads(line)['result']['content'][0]['text'] for line in r.stdout.splitlines()]
 assert json.loads(out[0])==d.to_json() and out[1]==d.to_text()
 receipts.append(dict(id=id,python_cli_mcp_exact=True,marks_sha256=digest(d.to_json())))
 # Full default extraction on same actual images; opt-in marks must not be selected.
 default=extract(source).to_json();receipts[-1]['default_sha256']=digest(default)
 marks=extract(source,modules=['control_marks','ocr','stats']).to_json()
 # Compare all non-control modules including meta/notes.
 data=marks.copy();print(id, list(data),flush=True)
 # Descriptor JSON stores the modules as a map.
 if isinstance(data.get('modules'),dict):data['modules'].pop('control_marks',None)
 elif isinstance(data.get('modules'),list):data['modules']=[x for x in data['modules'] if x.get('name')!='control_marks']
 else:raise ValueError('unexpected modules')
 receipts[-1]['non_control_sha256']=digest(data)
output.write_text(json.dumps(receipts,indent=2)+'\n')
