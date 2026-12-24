"""Explicit benchmark setup; all external binaries remain outside repository."""
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import quote
import hashlib
import json
import subprocess
import sys
from fixtures import build as build_synthetic
from public_truth import build as build_public

HERE=Path(__file__).resolve().parent


def prepare(root):
    synthetic=root/"synthetic"
    public=root/"public"
    public.mkdir(parents=True,exist_ok=True)
    assert json.loads(json.dumps(build_synthetic(synthetic)))==json.loads((HERE/"synthetic.json").read_text())
    manifest=json.loads((HERE/"public.json").read_text())
    for name,case in manifest.items():
        source=public/name
        if source.exists():
            content=source.read_bytes()
        else:
            normalized=name.replace(" ","_")
            prefix=hashlib.md5(normalized.encode(),usedforsecurity=False).hexdigest()
            url=f"https://upload.wikimedia.org/wikipedia/commons/{prefix[0]}/{prefix[:2]}/{quote(normalized)}"
            with urlopen(Request(url,headers={"User-Agent":"BlindsightScopedBenchmark/0.10 (https://github.com/sathvikc/blindsight)"}),timeout=45) as response:
                content=response.read(1_000_000)
        if hashlib.sha256(content).hexdigest()!=case["source_sha256"]:
            raise ValueError("Source changed: "+name)
        if not source.exists():
            source.write_bytes(content)
        subprocess.run(["inkscape",str(source),"-w","960","-b","white","-y","1","-o",str(source.with_suffix(".png"))],check=True)
    assert json.loads(json.dumps(build_public(public)))==manifest,"source raster/hash changed"


if __name__=="__main__":
    prepare(Path(sys.argv[1]).resolve())
