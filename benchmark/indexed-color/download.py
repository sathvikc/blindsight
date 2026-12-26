"""Retrieve only frozen public source bytes and exact research implementations."""
import hashlib,json,sys,urllib.request
from pathlib import Path
raw,research=map(Path,sys.argv[1:3]);raw.mkdir(parents=True,exist_ok=True);research.mkdir(parents=True,exist_ok=True)
manifest=json.loads(Path(__file__).with_name('manifest.json').read_text())
def get(url,path,digest):
    if path.exists():b=path.read_bytes()
    else:
        req=urllib.request.Request(url,headers={'User-Agent':'BlindSightResearch/1.0 (https://github.com/sathvikc/blindsight)'})
        with urllib.request.urlopen(req,timeout=90) as res:b=res.read(32*1024*1024+1)
    if len(b)>32*1024*1024 or hashlib.sha256(b).hexdigest()!=digest:raise ValueError('source changed: '+path.name)
    if not path.exists():path.write_bytes(b)
for r in manifest['cases']:
 s=r['source'];get(s['url'],raw/s['file'],s['source_sha256'])
base='https://raw.githubusercontent.com/sathvikc/blindsight/'+manifest['research_commit']+'/benchmark/visual-to-text-representations/'
for filename,sha in [('represent.py',manifest['original_encoder_sha256']),('prepare.py',manifest['original_normalizer_sha256'])]:get(base+filename,research/filename,sha)
