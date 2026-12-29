"""Evaluate exact native-color ROI using independent masks and manual crops."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path

import fitz
import numpy as np
from PIL import Image
from scipy.ndimage import label, find_objects
from blindsight import measure_color_regions

FILES = {
    "bars.png": ("https://www.cdc.gov/nchs/images/databriefs/561-570/db562-fig2.png", "e7cf35cffaec5e6fb3c240499341a3bf86a2d5409c944282f32bf2094de1e7cc"),
    "line.png": ("https://www.cdc.gov/nchs/images/databriefs/501-550/db549-fig1.png", "4501c8c9798dd7682fe6373b1f886a4af2f7ee7384f886bf02795d58f0f5d1ba"),
    "map.png": ("https://www.cdc.gov/nchs/images/databriefs/551-560/db556-fig1.png", "b801ad156b31ea540b73bfe8fa80587dc5bdb47727f06d39a1b35bd40e50e228"),
    "dust.png": ("https://assets.science.nasa.gov/content/dam/science/psd/mars/downloadable_items/4/7/47246_1-PIA25286-InSights_Dusty_Solar_Panel.png", "1e22bcd85df7a9970c89e488fc9b58c01a2e8c588f2bb6c6f4979226595bc5b9"),
    "fda3500.pdf": ("https://www.fda.gov/media/76299/download", "1147d7c86bb002cba7fb9352ca8e3402524d8fa0236916b7bf7e5dcdcf88bf9c"),
    "nist.pdf": ("https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.1230-2.pdf", "3065da61873d90ba44564deea2940cd036d5f3d883105ffce0c8d3a8e80d3172"),
}

# Rectangles fixed from the visible plots/panel/header/control group before the query.
CASES = [
    ("bars-plot", "bars.png", "#002b5c", [90, 130, 940, 484], 1, 0),
    ("bars-stripe", "bars.png", "#002b5c", [90, 300, 940, 400], 1, 0),
    ("line-2014-2019", "line.png", "#6d9d31", [78, 64, 501, 501], 1, 0),
    ("map-west", "map.png", "#002b5c", [40, 82, 245, 433], 1, 0),
    ("dust-panel", "dust.png", "#cf8355", [540, 540, 900, 715], 1, 0),
    ("dust-panel-min32", "dust.png", "#cf8355", [540, 540, 900, 715], 32, 0),
    ("form-blue-header", "fda-form.png", "#00aee6", [74, 740, 700, 785], 1, 0),
    ("ui-blue-marks", "nist-ui.png", "#1d448d", [25, 460, 370, 650], 1, 0),
    ("absent-color", "bars.png", "#ff00ff", [90, 130, 940, 484], 1, 0),
    # Original frozen color-region-query photo tolerance, not a tuned new value.
    ("dust-panel-historical-tolerance-min1", "dust.png", "#cf8355", [540, 540, 900, 715], 1, 8),
    ("dust-panel-historical-tolerance-min32", "dust.png", "#cf8355", [540, 540, 900, 715], 32, 8),
]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def connected_truth(visual, color, tolerance, minimum):
    channels = np.array([int(color[i:i+2], 16) for i in (1, 3, 5)], dtype=np.int16)
    mask = np.all(np.abs(visual.astype(np.int16) - channels) <= tolerance, axis=2)
    regions, n = label(mask, structure=np.ones((3, 3), int))
    counts = np.bincount(regions.ravel())
    eligible = [i for i in range(1, n+1) if counts[i] >= minimum]
    expected = []
    if len(eligible) <= 128:
        objects = find_objects(regions)
        for i in eligible:
            y, x = objects[i-1]
            expected.append(dict(box_pixels=[x.start, y.start, x.stop, y.stop], pixels=int(counts[i])))
        expected.sort(key=lambda q: (q["box_pixels"][1], q["box_pixels"][0],
                                     q["box_pixels"][3], q["box_pixels"][2], q["pixels"]))
    return int(mask.sum()), n, len(eligible), expected


def assert_truth(actual, visual, color, tolerance, minimum):
    pixels, components, eligible, boxes = connected_truth(visual, color, tolerance, minimum)
    assert actual["matched_pixels"] == pixels
    assert actual["matched_fraction"] == pixels / (visual.shape[0]*visual.shape[1])
    assert actual["components"] == components and actual["eligible_components"] == eligible
    assert actual["regions_complete"] == (eligible <= 128)
    assert [{k: v for k, v in item.items() if k != "bbox"} for item in actual["regions"]] == boxes


def prepare():
    for file, (_, digest) in FILES.items():
        assert sha(file) == digest, file
    with fitz.open("fda3500.pdf") as document:
        document[0].get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False).save("fda-form.png")
    with fitz.open("nist.pdf") as document:
        Path("nist-ui.png").write_bytes(document.extract_image(759)["image"])


def full_summary(full):
    return {k: full[k] for k in ("status", "matched_pixels", "components", "eligible_components", "regions_complete")}


def real_cases():
    rows = []
    for name, source, color, box, minimum, tolerance in CASES:
        with Image.open(source) as im:
            sub = im.crop(box)
            visual = np.asarray(sub.convert("RGB"))
            path = Path(name + "-crop.png")
            sub.save(path)
            size = list(im.size)
        full = measure_color_regions(source, color, tolerance=tolerance, min_pixels=minimum)
        actual = measure_color_regions(path, color, tolerance=tolerance, min_pixels=minimum)
        assert_truth(actual, visual, color, tolerance, minimum)
        derivable = full["regions_complete"] and full["components"] == full["eligible_components"]
        cross = derived = 0
        x0, y0, x1, y1 = box
        for region in full["regions"]:
            a, b, c, d = region["box_pixels"]
            area = max(0, min(c, x1)-max(a, x0))*max(0, min(d, y1)-max(b, y0))
            if not area:
                continue
            if a >= x0 and b >= y0 and c <= x1 and d <= y1:
                derived += region["pixels"]
            else:
                cross += 1
                # Only a filled rectangle lets aggregate bounds certify its clipped count.
                if region["pixels"] == (c-a)*(d-b):
                    derived += area
                else:
                    derivable = False
        if derivable:
            assert derived == actual["matched_pixels"]
        row = dict(case=name, source=source, source_sha256=sha(source), source_size=size,
                   box=box, color=color, min_pixels=minimum, roi=actual,
                   full_summary=full_summary(full), roi_count_derivable_from_existing_full_result=derivable,
                   manual_crop_matches_independent_oracle=True)
        if tolerance:
            row["tolerance"] = tolerance
        else:
            row["crossing_listed_components"] = cross
        rows.append(row)
        print(name, "exact", flush=True)
    return rows


def control_cases(repo):
    results = []
    a = np.zeros((8, 12, 4), np.uint8)
    a[:, :4] = [200,20,40,0]; a[:,4:8] = [0,0,255,128]; a[:,8:] = [0,255,0,255]
    Image.fromarray(a).save("alpha.png")
    box = [2,1,9,7]
    b = a[1:7,2:9].astype(np.uint16)
    visual = ((b[:,:,:3]*b[:,:,3:]+255*(255-b[:,:,3:])+127)//255).astype(np.uint8)
    g = np.tile(np.array([0,1,256,257,32768,65535,65534,514], dtype=np.uint16), (8,1))
    Image.fromarray(g).save("gray16.png")
    boxg = [2,1,7,7]
    p = ((g[1:7,2:7].astype(np.uint32)+128)//257).astype(np.uint8)
    vg = np.repeat(p[:,:,None],3,axis=2)
    indexed = Image.new("P",(12,8)); indexed.putpalette([180,20,40,0,255,0]+[0,0,0]*254)
    indexed.paste(1,(4,0,12,8)); indexed.save("palette.png",transparency=0,bits=1)
    boxp = [2,1,9,7]
    with Image.open("palette.png") as im:
        vp = np.asarray(Image.alpha_composite(Image.new("RGBA",(7,6),"white"),im.crop(boxp).convert("RGBA")).convert("RGB"))
    u=np.full((16,16,3),255,np.uint8); u[2:14,2:4]=[1,2,3]; u[2:14,12:14]=[1,2,3]; u[12:14,2:14]=[1,2,3]
    Image.fromarray(u).save("u-shape.png")
    boxu=[0,0,16,10]
    icc=repo/"examples/icc-color/swapped.png"; boxi=[4,5,40,30]
    with Image.open(icc) as im: vi=np.asarray(im.crop(boxi).convert("RGB"))
    jpeg=repo/"examples/display-coordinates/order-encoded.jpg";boxj=[10,10,200,300]
    with Image.open(jpeg) as im: vj=np.asarray(im.crop(boxj).convert("RGB"))
    jcol="#%02x%02x%02x"%tuple(vj[0,0])
    controls = [
        ("alpha-white","alpha.png",box,visual,"#ffffff"), ("alpha-blue-matte","alpha.png",box,visual,"#7f7fff"),
        ("gray16-nearest","gray16.png",boxg,vg,"#808080"),("palette-white","palette.png",boxp,vp,"#ffffff"),
        ("connected-split","u-shape.png",boxu,u[:10],"#010203"),
        ("icc-decoded-red",icc,boxi,vi,"#990000"),("icc-display-green-not-applied",icc,boxi,vi,"#009900"),
        ("jpeg-native",jpeg,boxj,vj,jcol),
    ]
    for name, source, rect, pixels, color in controls:
        with Image.open(source) as im:
            sub=im.crop(rect); path=Path(name+"-manual.png")
            extra={"transparency":im.info["transparency"]} if im.mode=="P" else {}
            sub.save(path,**extra)
        actual=measure_color_regions(path,color);assert_truth(actual,pixels,color,0,1)
        full=measure_color_regions(source,color)
        src_label=str(source) if isinstance(source,str) else "repository:"+str(source.relative_to(repo))
        results.append(dict(case=name,source=src_label,box=rect,color=color,full_components=full["components"],roi=actual,oracle_equal=True))
    for name,size in [("area-cap",(2001,2000)),("side-cap",(4097,10))]:
        p=Path(name+".png");Image.new("RGB",size,"red").save(p)
        out=measure_color_regions(p,"#ff0000")
        assert out["status"]=="abstain" and out["reason"]=="input_cap"
        q=p.with_name(name+"-manual.png")
        with Image.open(p) as im:im.crop((0,0,4,4)).save(q)
        manual=measure_color_regions(q,"#ff0000");assert manual["matched_pixels"]==16
        results.append(dict(case=name,full_status=out["status"],reason=out["reason"],manual_pixels=manual["matched_pixels"]))
    with open("bytes-cap.png","wb") as f:f.truncate(32*1024*1024+1)
    out=measure_color_regions("bytes-cap.png","#ff0000");assert out["reason"]=="source_bytes_cap"
    results.append(dict(case="bytes-cap",reason=out["reason"]))
    Image.new("RGB",(12,8),"red").save("unsupported.tiff")
    out=measure_color_regions("unsupported.tiff","#ff0000");assert out["reason"]=="unsupported_format"
    results.append(dict(case="TIFF",reason=out["reason"]))
    Image.new("RGB",(12,8),"red").save("animated.gif",save_all=True,append_images=[Image.new("RGB",(12,8),"blue")],duration=50)
    out=measure_color_regions("animated.gif","#ff0000");assert out["reason"]=="animated_image"
    results.append(dict(case="animation",reason=out["reason"]))
    return results


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("work",type=Path)
    parser.add_argument("repo",type=Path)
    args=parser.parse_args()
    repo=args.repo.resolve()
    os.chdir(args.work)
    prepare()
    new_real=real_cases()
    new_controls=control_cases(repo)
    Path("replayed-real.json").write_text(json.dumps(new_real,indent=2)+"\n")
    Path("replayed-controls.json").write_text(json.dumps(new_controls,indent=2)+"\n")


if __name__=="__main__":
    main()
