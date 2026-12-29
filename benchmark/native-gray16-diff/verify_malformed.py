"""Reproduce independent review's malformed PNG16 fixtures on an installed wheel."""
import json,os,struct,subprocess,sys,zlib
from pathlib import Path

root=Path(sys.argv[1]).resolve()
exe=Path(sys.argv[2]).absolute()
root.mkdir(parents=True,exist_ok=True)
def chunk(t,d,bad=False):
    return struct.pack('>I',len(d))+t+d+struct.pack('>I',(zlib.crc32(t+d)+int(bad))&0xffffffff)
h=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',2,1,16,0,0,0,0))
raw=b'\0\x12\x34\x56\x78';d=zlib.compress(raw)
i=chunk(b'IDAT',d);e=chunk(b'IEND',b'')
valid=root/'valid.png';valid.write_bytes(h+i+e)
cases={'idat-crc':h+chunk(b'IDAT',d,True)+e,'iend-crc':h+i+chunk(b'IEND',b'',True),
       'missing-iend':h+i,'trailing-iend':h+i+e+b'x','unknown-critical':h+chunk(b'QXYZ',b'x')+i+e,
       'duplicate-ihdr':h+i+h[8:]+e,'nonempty-iend':h+i+chunk(b'IEND',b'x'),
       'missing-adler':h+chunk(b'IDAT',d[:-4])+e,'extra-raw':h+chunk(b'IDAT',zlib.compress(raw+b'\0\xfe\xff'))+e,
       'trailing-compressed':h+chunk(b'IDAT',d+b'junk')+e}
env=os.environ.copy();env.pop('PYTHONPATH',None)
out={}
for label,content in cases.items():
    p=root/(label+'.png');p.write_bytes(content)
    cli=subprocess.run([str(exe),'-I','-m','blindsight',str(valid),'--compare-pixels-to',str(p),
                        '--pixel-sample-mode','gray16','-f','json'],cwd=root,env=env,text=True,capture_output=True)
    assert cli.returncode==1 and not cli.stdout, (label,cli)
    snippet="import sys;from blindsight import compare_pixel_changes;\ntry: compare_pixel_changes(*sys.argv[1:],sample_mode='gray16')\nexcept (ValueError,OSError,SyntaxError) as e: print(type(e).__name__);sys.exit(0)\nsys.exit(2)"
    api=subprocess.run([str(exe),'-I','-c',snippet,str(valid),str(p)],cwd=root,env=env,text=True,capture_output=True)
    assert api.returncode==0, (label,api)
    messages=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-06-18','capabilities':{},'clientInfo':{'name':'gray16-malformed','version':'1'}}},
              {'jsonrpc':'2.0','method':'notifications/initialized'},
              {'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':'compare_pixel_changes','arguments':{'first':str(valid),'second':str(p),'sample_mode':'gray16','format':'json'}}}]
    lines=subprocess.check_output([str(exe),'-I','-m','blindsight.mcp_server'],input=''.join(json.dumps(x)+'\n' for x in messages),cwd=root,env=env,text=True).splitlines()
    result=json.loads(lines[-1])['result'];assert result['isError'] and 'structuredContent' not in result,(label,result)
    out[label]={'python_error':api.stdout.strip(),'cli_status':cli.returncode,'mcp_error':True,'compared':False}
print(json.dumps(out,indent=2))
