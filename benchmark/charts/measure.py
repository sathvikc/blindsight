"""Measure actual public extractor with one selected frozen split."""
from __future__ import annotations
import argparse,hashlib,json,time,sys,platform
from pathlib import Path
from score import score
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--repo',required=True,type=Path);p.add_argument('--fixtures',required=True,type=Path)
    p.add_argument('--manifest',required=True,type=Path);p.add_argument('--out',required=True,type=Path)
    p.add_argument('--split',choices=['dev','confirm'],required=True)
    a=p.parse_args();sys.path.insert(0,str(a.repo.resolve()))
    from blindsight import extract
    import blindsight,cv2,PIL,numpy,pytesseract
    env={'python':platform.python_version(),'opencv':cv2.__version__,'pillow':PIL.__version__,'numpy':numpy.__version__,'tesseract':str(pytesseract.get_tesseract_version()),'blindsight':blindsight.__version__}
    with a.out.open('w') as f:
        for c in json.loads(a.manifest.read_text())['cases']:
            if c['split']!=a.split:continue
            path=a.fixtures/(c['id']+'.png')
            assert hashlib.sha256(path.read_bytes()).hexdigest()==c['sha256']
            start=time.perf_counter()
            modules=extract(str(path),modules=['ocr','regions','colors','structure']).to_json()['modules']
            ms=round((time.perf_counter()-start)*1000,2)
            assert all(modules[k]['available'] for k in ('ocr','regions','colors','structure'))
            f.write(json.dumps({'id':c['id'],'sha256':c['sha256'],'ms':ms,'modules':modules,'environment':env},separators=(',',':'))+'\n');f.flush()
            s=score(c,modules);print(c['id'],{k:v for k,v in s.items() if isinstance(v,int)},flush=True)
if __name__=='__main__':main()
