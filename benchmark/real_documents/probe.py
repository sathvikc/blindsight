"""Pinned, visually annotated public-domain page scans; no PDF OCR layer read."""
import argparse
import hashlib
import json
import subprocess
import time
from pathlib import Path

from PIL import Image


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(m, root):
    for source, spec in m["sources"].items():
        path = root / (source + ".pdf")
        if not path.exists():
            subprocess.run(["curl", "-fL", spec["url"], "-o", str(path)], check=True)
        assert sha(path) == spec["sha256"], path
    for f in m["fixtures"]:
        full = root / f'{f["source"]}-{f["page"]}.png'
        subprocess.run(["pdftoppm", "-f", str(f["page"]), "-l", str(f["page"]),
                        "-r", "160", "-singlefile", "-png",
                        str(root / (f["source"] + ".pdf")), str(full.with_suffix(""))], check=True)
        im = Image.open(full)
        if "crop" in f:
            im = im.crop(f["crop"])
        dst = root / (f["id"] + ".png")
        im.save(dst)
        print(f["id"], im.size, sha(dst))


def run(m, root, out):
    import cv2
    from blindsight.context import load_context
    from blindsight.modules import ocr, tables
    cv2.setNumThreads(1)
    records = []
    for f in m["fixtures"]:
        p = root / (f["id"] + ".png")
        assert sha(p) == f["png_sha256"], p
        ctx = load_context(str(p))
        result = {"id": f["id"], "class": f["class"], "labels": [], "order_pairs": []}
        t = time.perf_counter()
        try:
            a = ocr.run(ctx)
            result["ocr_ms"] = round(1000 * (time.perf_counter() - t), 1)
            result.update({k: a.get(k) for k in ("word_count", "confidence", "pass", "numeric_disagreements")})
            w, h = Image.open(p).size
            dx, dy = f.get("crop", [0, 0])[:2]
            for mode, expected, x0, y0, x1, y1 in f["labels"]:
                boxes = a["word_boxes"] if mode == "word" else a["line_boxes"]
                def location(b):
                    x = b["cx"] if mode == "word" else (b["x0"] + b["x1"]) / 2
                    y = b["cy"] if mode == "word" else (b["y0"] + b["y1"]) / 2
                    return x*w+dx, y*h+dy
                nearby = [(i, b["text"]) for i, b in enumerate(boxes)
                          if x0 <= location(b)[0] <= x1 and y0 <= location(b)[1] <= y1]
                matches = [i for i, value in nearby if
                           (value == expected if mode == "word" else expected in value)]
                state = "exact" if len(matches) == 1 else "ambiguous" if len(matches)>1 else "wrong-or-fragment" if nearby else "missing-location"
                result["labels"].append({"state": state, "expected": expected, "nearby": nearby, "match_indices": matches})
            for first, second in f.get("order_pairs", []):
                l, r = [result["labels"][k]["match_indices"] for k in (first, second)]
                result["order_pairs"].append("correct" if len(l)==len(r)==1 and l[0]<r[0] else "reversed" if len(l)==len(r)==1 else "unresolved")
        except Exception as exc:
            result["ocr_error"] = type(exc).__name__ + ": " + str(exc)
        t=time.perf_counter()
        try:
            b=tables.run(ctx)
            result["table_ms"] = round(1000*(time.perf_counter()-t),1)
            result["table_count"] = b["count"]
            result["tables"] = [{"rows":x["rows"],"cols":x["cols"],"cells":x.get("cells")} for x in b["tables"]]
        except Exception as exc:
            result["table_error"] = type(exc).__name__ + ": " + str(exc)
        records.append(result)
        print(f["id"], flush=True)
    out.write_text(json.dumps(records,indent=2) + "\n")


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode", choices=["prepare","run"])
    p.add_argument("root",type=Path)
    p.add_argument("out",type=Path,nargs="?")
    a=p.parse_args()
    m=json.loads(Path(__file__).with_name("manifest.json").read_text())
    prepare(m,a.root) if a.mode=="prepare" else run(m,a.root,a.out)
