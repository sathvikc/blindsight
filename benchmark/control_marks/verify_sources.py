"""Explicit source hash check, separate from runtime and fixture generation."""
import argparse, hashlib, json
from pathlib import Path
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('sources',type=Path);a=p.parse_args()
    records=json.loads(Path(__file__).with_name('sources.json').read_text())
    for r in records:
        assert hashlib.sha256((a.sources/r['file']).read_bytes()).hexdigest()==r['sha256'],r['file']
    print(f"{len(records)} source hashes verified")
