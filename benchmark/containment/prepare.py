"""Explicit scratch-only benchmark inputs. No dataset download at runtime."""
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.parse import quote
import hashlib
import json
import subprocess
import sys
from fixtures import build

HERE=Path(__file__).resolve().parent

def prepare(root):
    root.mkdir(exist_ok=True)
    manifest=json.loads((HERE/'cases.json').read_text())
    for name,case in manifest.items():
        if case['split']!='public': continue
        source=root/name
        if source.exists():
            content=source.read_bytes()
        else:
            prefix=hashlib.md5(name.encode(),usedforsecurity=False).hexdigest()
            url=f'https://upload.wikimedia.org/wikipedia/commons/{prefix[0]}/{prefix[:2]}/{quote(name)}'
            with urlopen(Request(url,headers={'User-Agent':'BlindsightContainmentBenchmark/0.9 (https://github.com/sathvikc/blindsight)'}),timeout=45) as response:
                content=response.read(1_000_000)
        if hashlib.sha256(content).hexdigest()!=case['source_sha256']:
            raise ValueError('Source changed: '+name)
        if not source.exists(): source.write_bytes(content)
        subprocess.run(['inkscape',str(source),'-w','960','-b','white','-y','1','-o',str(root/(name+'.png'))],check=True)
    assert json.loads(json.dumps(build(root)))==manifest, "rendered pixel SHA or truth changed"

if __name__=='__main__':
    prepare(Path(sys.argv[1]).resolve())
