"""Post-probe diagnostic: direct decoder format selection is not Blindsight."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
import zxingcpp as zx

p=argparse.ArgumentParser(description=__doc__)
p.add_argument("root",type=Path)
p.add_argument("out",type=Path)
a=p.parse_args()
formats={"UPC-A": zx.BarcodeFormat.UPCA, "EAN-8":zx.BarcodeFormat.EAN8,
         "UPC-E":zx.BarcodeFormat.UPCE}
rows=[]
for case in json.loads((a.root/"manifest.json").read_text()):
    if case["group"] not in formats:
        continue
    path=a.root/case["file"]
    assert hashlib.sha256(path.read_bytes()).hexdigest()==case["sha256"]
    im=np.array(Image.open(path).convert("L"))
    reads=zx.read_barcodes(im,formats=[formats[case["group"]]],
                           return_errors=True,text_mode=zx.TextMode.Plain)
    rows.append(dict(file=case["file"],filter=case["group"],expected=case["expected"],
                     equivalent_full=case.get("equivalent_full"),reads=[
                         dict(type=str(x.format),value=x.text,valid=x.valid) for x in reads]))
a.out.write_text(json.dumps(rows,indent=2)+"\n")
