"""Compare returned center evidence, not OCR recognition accuracy."""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from PIL import Image


def run(root, manifest, fresh, limit):
    import cv2
    from blindsight import extract
    cv2.setNumThreads(1)
    records = []
    for f in manifest["fixtures"]:
        path = root / (f["id"] + ".png")
        if fresh and not path.exists():
            src = root / (f["source"] + ".pdf")
            assert hashlib.sha256(src.read_bytes()).hexdigest() == manifest["sources"][f["source"]]["sha256"]
            subprocess.run(["pdftoppm", "-f", str(f["page"]), "-l", str(f["page"]),
                            "-r", "160", "-singlefile", "-png", str(src), str(path.with_suffix(""))], check=True)
        assert hashlib.sha256(path.read_bytes()).hexdigest() == f["png_sha256"], path
        kwargs = {} if limit is None else {"ocr_word_limit": limit}
        result = extract(str(path), modules=["ocr"], **kwargs).get("ocr")
        if not result.available:
            records.append(dict(id=f["id"],category=f["class"],error=result.note))
            print(f["id"], result.note, flush=True)
            continue
        a = result.data
        w,h = Image.open(path).size
        dx,dy = f.get("crop", [0,0])[:2]
        boxes = a["word_boxes"]
        labels = []
        for mode, expected,x0,y0,x1,y1 in f["labels"]:
            if mode != "word":
                continue
            nearby = [(i, b["text"]) for i,b in enumerate(boxes)
                      if x0 <= b["cx"]*w+dx <= x1 and y0 <= b["cy"]*h+dy <= y1]
            matches = [i for i,v in nearby if v == expected]
            state = "exact" if len(matches)==1 else "ambiguous" if len(matches)>1 else "wrong" if nearby else "missing"
            labels.append(dict(expected=expected,state=state,nearby=nearby))
        obj = {k:v for k,v in a.items() if k not in ("word_boxes","word_boxes_count","word_boxes_truncated")}
        hashed = lambda value: hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()
        records.append(dict(id=f["id"],category=f["class"],word_count=a["word_count"],
                            returned=len(boxes),reported=a.get("word_boxes_count"),
                            truncated=a.get("word_boxes_truncated"),non_center_hash=hashed(obj),
                            prefix_hash=hashed(boxes[:80]),center_bytes=len(json.dumps(boxes,separators=(",",":")).encode()),
                            labels=labels))
        print(f["id"], len(boxes), a["word_count"], dict(collections.Counter(l["state"] for l in labels)), flush=True)
    return records


def main():
    p=argparse.ArgumentParser()
    p.add_argument("root", type=Path);p.add_argument("output",type=Path)
    p.add_argument("--development",action="store_true")
    p.add_argument("--limit",type=int)
    p.add_argument("--only", help="Only run a named fixture (e.g. county-table).")
    args=p.parse_args()
    here=Path(__file__).parent
    m=json.loads((here.parent / "real_documents" / "manifest.json" if args.development else here / "manifest.json").read_text())
    if args.only:
        m["fixtures"] = [f for f in m["fixtures"] if f["id"] == args.only]
        if not m["fixtures"]:
            p.error("unknown fixture")
    args.output.write_text(json.dumps(run(args.root,m,not args.development,args.limit),indent=2)+"\n")

if __name__ == "__main__":
    main()
