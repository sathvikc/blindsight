"""Replay all frozen module outputs from an installed wheel outside the checkout."""
import json
from pathlib import Path
from importlib.metadata import version
import subprocess
import sys
import blindsight

HERE=Path(__file__).resolve().parent
def check(root):
    assert version('blindsight')==blindsight.__version__=='0.9.0'
    assert HERE.parents[1] not in Path(blindsight.__file__).resolve().parents
    assert subprocess.check_output(['blindsight','--version'],text=True).strip()=='blindsight 0.9.0'
    count=0
    for split in ('dev','confirm','public'):
        rows=json.loads((HERE/f'{split}-after.json').read_text())
        for name,row in rows.items():
            desc=blindsight.extract(str(root/(name+'.png')),modules=['containment'])
            assert desc.get('containment').data==row['data'],name
            count+=1
    source=str(root/'nested_controls.png')
    desc=blindsight.extract(source,modules=['containment'])
    # IDs of frames are determined solely by raster bounds.
    assert desc.containment_path(0,4)==[0,1,3,4]
    data=json.loads(subprocess.check_output(['blindsight',source,'-m','containment','-f','json'],text=True))
    assert data==desc.to_json()
    message={'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':'describe_image','arguments':{'source':source,'modules':['containment'],'format':'json'}}}
    reply=json.loads(subprocess.check_output(['blindsight-mcp'],input=json.dumps(message)+'\n',text=True))
    assert json.loads(reply['result']['content'][0]['text'])==data
    print(count,'installed wheel payloads identical; Python path, CLI and MCP verified')
if __name__=='__main__':
    check(Path(sys.argv[1]).resolve())
