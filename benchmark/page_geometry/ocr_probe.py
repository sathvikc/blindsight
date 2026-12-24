"""Optional post-geometry check, synthetic printed targets only.

The geometry detector and truth were already frozen. The run uses all 24
confirmation positive synthetic inputs, no rotation search, no confidence
scoring and no parameter selection from OCR output. Use fixed psm 6 on original
luma and the measured corner warp (both without sharpening). Count exact
case-sensitive line matches after whitespace folding, not characters or words.
This is not a real-document OCR generalization claim.
"""
from __future__ import annotations
import argparse,json,re
from pathlib import Path
import cv2, numpy as np, pytesseract

HERE=Path(__file__).resolve().parent
def main():
    ap=argparse.ArgumentParser();ap.add_argument("fixtures",type=Path);ap.add_argument("result",type=Path);args=ap.parse_args()
    cases=json.loads((HERE/"manifest.json").read_text())
    results={r["id"]:r for r in json.loads(args.result.read_text())}
    def read(gray):
        text=pytesseract.image_to_string(gray,config="--psm 6",timeout=10)
        return [" ".join(x.split()) for x in text.splitlines() if x.strip()]
    rows=[]
    for case in cases:
        if case["split"]!="confirm" or case["kind"]!="positive" or case["source"]!="generated":continue
        img=cv2.imread(str(args.fixtures/case["file"]),cv2.IMREAD_GRAYSCALE)
        d=results[case["id"]]["candidate"];original=read(img);after=[]
        if d["status"]=="located":
            q=np.float32(d["quad"])*np.float32([case["width"]-1,case["height"]-1])
            u,v=d["rectified_size_hint"];s=min(1,1600/max(u,v));u,v=max(2,round(u*s)),max(2,round(v*s))
            t=cv2.getPerspectiveTransform(q,np.float32([[0,0],[u-1,0],[u-1,v-1],[0,v-1]]))
            after=read(cv2.warpPerspective(img,t,(u,v)))
        expected=case["printed_lines"]
        rows.append(dict(id=case["id"],expected=expected,before=original,after=after,
                         before_exact=sum(x in original for x in expected),after_exact=sum(x in after for x in expected)))
    print(json.dumps(rows,indent=2)+"\n",end="")
if __name__=="__main__":main()
