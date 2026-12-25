"""Supplemental exact token coverage in independently annotated text regions."""
from pathlib import Path
import difflib,json,sys,xml.etree.ElementTree as E
import cv2,numpy as np
from blindsight import extract
cv2.setNumThreads(1)
root=Path(sys.argv[1]);ns={"p":"http://schema.primaresearch.org/PAGE/gts/pagecontent/2010-03-19"}
for row in json.loads((Path(__file__).parent/"manifest.json").read_text()):
    if row["kind"] not in ("supplement","challenge"):continue
    r=extract(str(root/row["file"]),modules=["ocr"],ocr_word_limit=2000,ocr_word_extents=True,ocr_order="engine").get("ocr")
    if not r.available:
        print(json.dumps(dict(id=row["id"],available=False,note=r.note)),flush=True);continue
    data=r.data
    if row["kind"]=="supplement":
        p=E.parse(root/row["xml_file"]).find(".//p:Page",ns)
        reg={z.get("id"):z for z in p.findall("p:TextRegion",ns) if z.findall("p:Coords/p:Point",ns)}
        order=sorted((int(x.get("index")),x.get("regionRef")) for x in p.findall(".//p:RegionRefIndexed",ns))
        texts=[]
        for _,id in order:
            if id not in reg:continue
            z=reg[id]
            # The manually corrected region TextEquiv is authoritative. Do
            # not duplicate text also present in child line/word elements.
            u=z.find("p:TextEquiv/p:Unicode",ns)
            texts.append(u.text if u is not None and u.text else "")
    else:
        x=json.loads((root/"enp-0.json").read_text())["rows"][row["row_idx"]]["row"]
        regs={z["id"]:z for z in x["regions"] if z["kind"]=="TextRegion"}
        texts=[regs[id]["text"] for id in x["reading_order"] if id in regs]
    polys=[np.asarray(r,np.float32) for r in row["regions"]]
    assert len(polys)==len(texts)
    words=[[] for _ in texts];unassigned=0
    for w in data["word_extents"]:
        if not w["within_image"] or w["bbox"] is None:unassigned+=1;continue
        x,y,a,b=w["bbox"];corners=[(x,y),(x,b),(a,y),(a,b)]
        hits=[i for i,p in enumerate(polys) if all(cv2.pointPolygonTest(p,q,False)>=0 for q in corners)]
        if len(hits)!=1:unassigned+=1;continue
        words[hits[0]].append(w["text"])
    reference=[t.split() for t in texts]
    matches=sum(sum(x.size for x in difflib.SequenceMatcher(None,a,b,autojunk=False).get_matching_blocks()) for a,b in zip(reference,words))
    print(json.dumps(dict(id=row["id"],available=True,reference_literal_tokens=sum(map(len,reference)),
        actual_recognized_words=data["word_count"],assigned_recognized=sum(map(len,words)),
        unassigned_returned=unassigned,truncated=data["word_boxes_truncated"],
        exact_case_sensitive_sequence_matches=matches,regions_with_reference_text=sum(bool(x) for x in reference))),flush=True)
