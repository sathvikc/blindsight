"""Acquire only hash-pinned authored examples and CSS; no remote scripts."""
import argparse,hashlib,json,shutil,subprocess
from pathlib import Path

def main():
    p=argparse.ArgumentParser()
    p.add_argument("work",type=Path)
    a=p.parse_args()
    repo=Path(__file__).parent
    a.work.mkdir(parents=True,exist_ok=True)
    freeze=json.loads((repo/"freeze.json").read_text())
    for source in freeze["sources"]:
        dst=a.work/source["file"]
        if source["url"].startswith("https://fixture.invalid/"):
            shutil.copyfile(repo/source["file"],dst)
        elif not dst.exists():
            subprocess.run(["curl","-fL","--max-time","90",source["url"],"-o",str(dst)],check=True)
        assert hashlib.sha256(dst.read_bytes()).hexdigest()==source["sha256"],dst
    shutil.copyfile(repo/"canvas-control.html",a.work/"canvas-control.html")
    shutil.copyfile(repo/"protocol.md",a.work/"protocol.md")

if __name__=="__main__":
    main()
