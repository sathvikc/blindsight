"""Compare hashes from the actual package on the same rasters, across checkouts."""
import hashlib
import json
import sys
from pathlib import Path

from blindsight import extract

def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def run(roots):
    result={}
    for root in roots:
        for path in sorted(Path(root).glob('*.png')):
            d=extract(str(path))
            g=extract(str(path),modules=['diagram'])
            result[f'{Path(root).name}/{path.name}']={
                'default_json':digest(d.to_json()),
                'default_text':hashlib.sha256(d.to_text().encode()).hexdigest(),
                'diagram':digest(g.to_json())}
    return result

if __name__=='__main__':
    print(json.dumps(run(sys.argv[1:]),indent=2))
