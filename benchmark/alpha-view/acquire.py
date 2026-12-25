"""Fetch accepted public source files only; verify every frozen digest."""
import hashlib,json,sys,urllib.request,subprocess
from pathlib import Path
here=Path(__file__).parent; root=Path(sys.argv[1]);root.mkdir(exist_ok=True)
entries={}
for file in ('sources.json','other-sources.json','document-sources.json','gnome-sources.json'):
    entries.update({r['id']:r for r in json.loads((here/file).read_text()) if 'error' not in r})
for item in json.loads((here/'manifest.json').read_text()):
    if item['kind']=='controlled':continue
    n=item['id'];r=entries[n]
    target=root/r.get('original_file',r['file'])
    target.parent.mkdir(exist_ok=True)
    if not target.exists():
        req=urllib.request.Request(r['url'],headers={'User-Agent':'BlindSight benchmark reproducibility/1.0'})
        with urllib.request.urlopen(req,timeout=60) as resp:
            target.write_bytes(resp.read())
    assert hashlib.sha256(target.read_bytes()).hexdigest()==r.get('original_sha256',r['sha256']),n
    if 'rendition' in r:
        out=root/r['file']
        subprocess.run(['pdftocairo','-transp','-png','-f','1','-l','1','-singlefile','-r','100',str(target),str(out.with_suffix(''))],check=True)
    actual=root/r['file']
    assert hashlib.sha256(actual.read_bytes()).hexdigest()==item['source_sha256'],n
    print(n)
