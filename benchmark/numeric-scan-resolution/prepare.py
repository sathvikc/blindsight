"""Reproduce only the predeclared public scan raster inputs."""
from __future__ import annotations
import argparse,hashlib,json,subprocess,shutil
from pathlib import Path
from PIL import Image

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("pdf",type=Path)
    p.add_argument("work",type=Path)
    args=p.parse_args()
    frozen=Path(__file__).with_name("freeze.json")
    m=json.loads(frozen.read_text())
    assert sha(args.pdf)==m["pdf_sha256"]
    args.work.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(args.pdf,args.work/"state-annual-1969.pdf")
    shutil.copyfile(frozen,args.work/"freeze.json")
    for dpi in (160,300):
        subprocess.run(["pdftoppm","-f","1","-l","1","-r",str(dpi),"-singlefile","-png",
                        str(args.pdf),str(args.work/f"page1-{dpi}")],check=True)
    with Image.open(args.work/"page1-160.png") as im:
        im.convert("RGB").resize(tuple(m["master_size"]),Image.Resampling.BICUBIC).save(args.work/"page1-160-bicubic.png")
    for name,digest in m["raster_hashes"].items():
        assert sha(args.work/name)==digest,name

if __name__=="__main__":
    main()
