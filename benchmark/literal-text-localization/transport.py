"""Exercise an installed wheel from outside its source tree against real fixtures."""
import json,os,subprocess,sys,hashlib
from pathlib import Path
from blindsight import locate_text,__version__

D=Path(__file__).resolve().parent

def check_transports(image,query,gap,crop,expected):
    args=[sys.executable,'-I','-m','blindsight',str(image),'--locate-text',query,'--text-max-gap-ratio',str(gap),'-f','json']
    if crop is not None:args+=['--crop',*map(str,crop)]
    cli=json.loads(subprocess.check_output(args,text=True));assert cli==expected
    for protocol,strict in [('2025-06-18',False),('2025-06-18',True),('2024-11-05',False)]:
        q={'source':str(image),'query':query,'max_gap_ratio':gap,'format':'json'}
        if crop is not None:q['crop']=crop
        requests=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':protocol,'capabilities':{},'clientInfo':{'name':'evidence','version':'1'}}},
                  {'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':'locate_text','arguments':q}}]
        env=dict(os.environ,BLINDSIGHT_MCP_JSON_ONLY='1' if strict else '0')
        result=json.loads(subprocess.check_output([sys.executable,'-I','-m','blindsight.mcp_server'],input=''.join(json.dumps(r)+'\n' for r in requests),text=True,env=env).splitlines()[-1])['result']
        assert not result['isError'] and json.loads(result['content'][0]['text'])==expected
        if protocol=='2025-06-18':assert result['structuredContent']==expected
        else:assert 'structuredContent' not in result


def main():
    root=Path(sys.argv[1]);out=Path(sys.argv[2]);receipt=[]
    cases=[('pricing','Help center access',None),('checkout','First name Last name',None),('fw9','Part I',None),('f1040','Last name',None),('mdn-firstform','  Send   your  message  ',None),('mdn-responsive','Card On',None),('ssa','First Full Middle Name',None),('pricing','Help center access',[.11,.31,.34,.40])]
    for case,query,crop in cases:
        hold=case.startswith('mdn') or case=='ssa';suite='holdout' if hold else 'development'
        image=(root/('holdout' if hold else '')/'rasters'/f'{case}.png').resolve()
        frozen=json.loads((D/('holdout' if hold else '')/'frozen.json').read_text())['cases'][case]
        assert hashlib.sha256(image.read_bytes()).hexdigest()==frozen['sha256']
        expected=locate_text(image,query,max_gap_ratio=1,crop=crop)
        if crop is None:
            prior=json.loads((D/f'candidate-{suite}.json').read_text())['cases'][case][query]['result'];assert prior=={**expected,'source':f'{case}.png'}
        check_transports(image,query,1,crop,expected)
        receipt.append({'case':case,'query':query,'crop':crop,'result':{**expected,'source':f'{case}.png'},'python_cli_mcp_modern_strict_legacy_equal':True})
        out.write_text(json.dumps({'version':__version__,'cases':receipt},separators=(',',':'))+'\n');print(case,query,expected['observed_match_count'],flush=True)

if __name__=='__main__':main()
