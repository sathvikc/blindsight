"""Check the existing locate_image payloads against its archived 0.11 trial."""
from __future__ import annotations
import argparse
import json
from pathlib import Path

from blindsight import locate_image

HERE=Path(__file__).resolve().parent


def run(root):
    expected=[]
    for split in ("dev","confirm"):
        expected.extend(json.loads((HERE.parent/"image_relation"/(split+".json")).read_text()))
    for i,row in enumerate(expected,1):
        q=root/"inputs"/row["query"]; r=root/"inputs"/row["reference"]
        actual=locate_image(q,r)
        if actual!=row["result"]:
            raise RuntimeError("existing locate_image result differs: "+row["id"])
        if i%20==0: print(i,"existing payloads identical",flush=True)
    print(len(expected),"existing locator payloads identical")


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path)
    run(p.parse_args().root)
