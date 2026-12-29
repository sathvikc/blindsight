"""Installed base-only missing-reader contract and actual tool schemas."""
from pathlib import Path
import json,subprocess,sys,os
from blindsight import locate_text_batch,__version__
P=Path(__file__).resolve().parent;root=P.parent;exe=Path(sys.executable).parent
assert __version__=='0.42.0';p=root/'adoption-study/rasters/ui-before.png';q=['Cancel','Downloads','missing']
r=locate_text_batch(p,q);assert all(x['status']=='ocr_unavailable' and 'observed_match_count' not in x for x in r['results'])
assert json.loads(subprocess.check_output([str(exe/'blindsight'),str(p),'--locate-texts',json.dumps(q),'-f','json'],text=True))==r
def tools(env,protocol,strict,call=False):
 req=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':protocol,'clientInfo':{'name':'review','version':'1'},'capabilities':{}}},{'jsonrpc':'2.0','method':'notifications/initialized'},{'jsonrpc':'2.0','id':2,'method':'tools/list'}]
 if call:req.append({'jsonrpc':'2.0','id':3,'method':'tools/call','params':{'name':'locate_text_batch','arguments':{'source':str(p),'queries':q,'format':'json'}}})
 rows=[json.loads(x)['result'] for x in subprocess.check_output([str(env)],input=''.join(json.dumps(x)+'\n' for x in req),text=True,env=dict(os.environ,BLINDSIGHT_MCP_JSON_ONLY=str(strict))).splitlines()]
 return rows
old=Path(sys.argv[1]).absolute().parent/'blindsight-mcp';receipt=[]
for protocol,strict in [('2025-06-18',0),('2025-06-18',1),('2024-11-05',0)]:
 a=tools(old,protocol,strict);b=tools(exe/'blindsight-mcp',protocol,strict,True);old_tools=a[1]['tools'];new=b[1]['tools'];assert len(old_tools)==17 and len(new)==18
 assert [t for t in new if t['name']!='locate_text_batch']==old_tools
 assert 'locate_text_batch' in b[0]['instructions']
 result=b[2];assert not result['isError'] and json.loads(result['content'][0]['text'])==r
 if protocol=='2025-06-18':assert result['structuredContent']==r
 else:assert 'structuredContent' not in result
 receipt.append({'protocol':protocol,'strict':bool(strict),'old_17_schemas_unchanged':True,'new_18_tools':True,'missing_ocr_exact':True})
(P/'candidate-base-results.json').write_text(json.dumps({'missing_ocr':{'results':[{**x,'source':'gnome'} for x in r['results']]},'transports':receipt},indent=2)+'\n')
print('base Python+CLI+3 MCP missing OCR and 17 original definitions unchanged')
