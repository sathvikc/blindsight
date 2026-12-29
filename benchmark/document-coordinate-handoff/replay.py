"""Actual document screenshot-to-source evidence handoff, using installed Blindsight."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import fitz
import numpy as np
from PIL import Image
from blindsight import compare_images, extract, locate_image, map_region, measure_color_regions

URL = "https://www.fda.gov/media/76299/download"
PDF_HASH = "1147d7c86bb002cba7fb9352ca8e3402524d8fa0236916b7bf7e5dcdcf88bf9c"
RASTER_HASHES = {
    "master.png": "0c066d8676b71ecfad36de347fca15c0fb8e7362cb634c6acebfe1b3c4c3bec7",
    "exact-crop.png": "924973f923601ad598127e5570085fc18e2a827e2c150f2e99fb7239da2f7aff",
    "rendered-crop.png": "d39e2fe41565192827d4466721a39e5e849ac5d5a35b43e9857f85ea79f8b887",
    "unrelated.png": "f5272a610a7b94c3192b73c18030d67fcdfa0b894089d2d100189525fcb5e3b4",
}
LABELS = [
    ("low-test-range", slice(4, 7), "Low Test Range"),
    ("high-test-range", slice(7, 10), "High Test Range"),
    ("date", slice(10, 13), "Date (e.g., 01-Jan-1900)"),
]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def cli(*args):
    return json.loads(subprocess.run([sys.executable, "-m", "blindsight", *map(str,args), "-f", "json"],
                                     capture_output=True, text=True, check=True, timeout=90).stdout)


def mcp(name, **args):
    requests = [
        {"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18",
         "capabilities":{},"clientInfo":{"name":"document-handoff","version":"1"}}},
        {"jsonrpc":"2.0","method":"notifications/initialized"},
        {"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":name,"arguments":{**args,"format":"json"}}},
    ]
    out = subprocess.run([sys.executable,"-m","blindsight.mcp_server"],
                         input="".join(json.dumps(x)+"\n" for x in requests),
                         capture_output=True,text=True,check=True,timeout=90)
    result=json.loads(out.stdout.splitlines()[-1])["result"]
    assert not result["isError"], result
    assert result["structuredContent"]==json.loads(result["content"][0]["text"])
    return result["structuredContent"]


def equal(actual, cli_result, mcp_result):
    assert actual == cli_result == mcp_result


def prepare(pdf):
    assert sha(pdf)==PDF_HASH
    with fitz.open(pdf) as document:
        page=document[2]
        page.get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).save("master.png")
        document[1].get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).save("unrelated.png")
        page.get_pixmap(matrix=fitz.Matrix(1.5,1.5),clip=fitz.Rect(24,20,588,700),alpha=False).save("rendered-crop.png")
        # PDF text is independent source truth, not used for OCR or alignment.
        truth={label:list(page.search_for(text)[0]) for label,_,text in LABELS}
    with Image.open("master.png") as original:
        original.crop((48,40,1176,1400)).save("exact-crop.png")
    assert {name:sha(name) for name in RASTER_HASHES} == RASTER_HASHES
    return truth


def evaluate(query, truth):
    out={"query":query,"pairs":[],"labels":[]}
    for reference in ("master.png","unrelated.png"):
        location=locate_image(query,reference)
        comparison=compare_images(query,reference)
        equal(location,cli(query,"--locate-in",reference),mcp("locate_image",query=query,reference=reference))
        equal(comparison,cli(query,"--compare-to",reference),mcp("compare_images",query=query,reference=reference))
        out["pairs"].append(dict(reference=reference,location=location,comparison=comparison))
    location=out["pairs"][0]["location"]
    assert location["status"]=="mapped" and out["pairs"][0]["comparison"]["region_count"]==0
    assert out["pairs"][1]["location"]["status"]=="abstain" and out["pairs"][1]["comparison"]["status"]=="abstain"
    Path("location.json").write_text(json.dumps(location))
    d=extract(query,modules=["ocr"],ocr_word_limit=2000,ocr_word_extents=True).to_json()
    equal(d,cli(query,"-m","ocr","--ocr-word-limit",2000,"--ocr-word-extents"),
          mcp("describe_image",source=query,modules=["ocr"],ocr_word_limit=2000,ocr_word_extents=True))
    words=d["modules"]["ocr"]["data"]["word_extents"]
    for label,indices,text in LABELS:
        chosen=words[indices]
        observed=" ".join(word["text"] for word in chosen)
        expected=text if query=="exact-crop.png" or label!="date" else "Date (e.9., 01-Jan-1900)"
        assert observed==expected
        b=[min(w["bbox"][0] for w in chosen),min(w["bbox"][1] for w in chosen),
           max(w["bbox"][2] for w in chosen),max(w["bbox"][3] for w in chosen)]
        # Fixed six-master-pixel margin around the measured word union.
        b=[max(0,b[0]-6/1128),max(0,b[1]-6/1360),min(1,b[2]+6/1128),min(1,b[3]+6/1360)]
        mapped=map_region(location,b)
        equal(mapped,cli("location.json","--map-region",*b),mcp("map_region",location=location,region=b))
        assert mapped["status"]=="mapped"
        # Literal independent PDF clip placement, in original master pixels.
        expected_quad=np.array([[48+b[0]*1128,40+b[1]*1360],[48+b[2]*1128,40+b[1]*1360],
                                [48+b[2]*1128,40+b[3]*1360],[48+b[0]*1128,40+b[3]*1360]])
        actual_quad=np.array(mapped["target_quad"])*[1224,1584]
        error=float(np.linalg.norm(expected_quad-actual_quad,axis=1).max())
        assert error<.3
        coords=[mapped["inspect_region"][k] for k in ("x0","y0","x1","y1")]
        crop=extract("master.png",modules=["ocr"],crop=coords).to_json()
        equal(crop,cli("master.png","-m","ocr","--crop",*coords),
              mcp("inspect_region",source="master.png",modules=["ocr"],**mapped["inspect_region"]))
        assert crop["region"]["box_pixels"]==mapped["target_box_pixels"]
        reread=crop["modules"]["ocr"]["data"]["text"]
        assert reread==text
        color=measure_color_regions("master.png","#000000",crop=coords)
        equal(color,cli("master.png","--measure-color","#000000","--crop",*coords),
              mcp("measure_color_regions",source="master.png",color="#000000",crop=coords))
        with Image.open("master.png") as source:
            independent=int(np.all(np.array(source.crop(mapped["target_box_pixels"]).convert("RGB"))==0,axis=2).sum())
        assert color["matched_pixels"]==independent and color["region"]["box_pixels"]==mapped["target_box_pixels"]
        out["labels"].append(dict(label=label,pdf_text=text,pdf_text_bbox=truth[label],
          observed_query_text=observed,query_word_boxes=chosen,query_crop=b,mapped=mapped,
          maximum_corner_error_px=error,actual_original_crop=crop["region"],reread=reread,
          black_pixels=color["matched_pixels"],independent_black_pixels=independent,all_interfaces_equal=True))
        print(query,label,"map error",error,"reread",reread,"black pixels",independent,flush=True)
    return out


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("pdf",type=Path)
    parser.add_argument("work",type=Path)
    parser.add_argument("output",type=Path)
    a=parser.parse_args()
    pdf,work,output=a.pdf.resolve(),a.work.resolve(),a.output.resolve()
    os.chdir(work)
    truth=prepare(pdf)
    result={"source_url":URL,"source_sha256":PDF_HASH,"raster_sha256":RASTER_HASHES,
            "source_page":3,"unrelated_page":2,"master_render_scale":2,
            "query_render_scale":1.5,"query_pdf_clip":[24,20,588,700],
            "results":[evaluate(q,truth) for q in ("exact-crop.png","rendered-crop.png")]}
    output.write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    main()
