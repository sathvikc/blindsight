"""Prove the separate recipe on the frozen 37-case manifest."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

import numpy as np
from PIL import Image
from convert_trusted import convert

raw,controls,out=map(Path,sys.argv[1:4])
manifest=json.loads(Path(__file__).with_name("freeze.json").read_text())
rows=[]
with tempfile.TemporaryDirectory() as tmp:
    for r in manifest["cases"]:
        f=(controls if r["origin"]=="control" else raw)/r["file"]
        assert sha256(f.read_bytes()).hexdigest()==r["sha256"]
        dest=Path(tmp)/("out-"+f.name)
        try:
            convert(f,dest)
        except Exception as e:
            assert not dest.exists(),r["file"]
            assert r["kind"]!="keyed",(r["file"],e)
            rows.append({"file":r["file"],"refused":True,"reason":str(e)[:400]})
        else:
            assert r["kind"]=="keyed",r["file"]
            with Image.open(dest) as source:im=np.asarray(source)
            a=im[:,:,3];v=im[:,:,:3].copy();v[a==0]=255
            assert sha256(a.tobytes()).hexdigest()==r["alpha8_sha256"]
            assert sha256(v.tobytes()).hexdigest()==r["white_rgb8_sha256"]
            rows.append({"file":r["file"],"refused":False,"alpha_exact":True,"white_rgb8_exact":True})
out.write_text(json.dumps(rows,indent=2)+"\n")
print(sum(not x["refused"] for x in rows),"accepted, exact;",sum(x["refused"] for x in rows),"refused")
