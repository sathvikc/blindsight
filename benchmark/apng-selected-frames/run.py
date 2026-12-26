"""Evaluate candidate and legacy Pillow on frozen independent APNG references."""
from __future__ import annotations
from hashlib import sha256
import json,sys,time
from pathlib import Path
import numpy as np
from PIL import Image
from blindsight.apng import decode_apng
HERE=Path(__file__).resolve().parent
RAW,CONTROLS,OUT=map(Path,sys.argv[1:4]);OUT.mkdir(parents=True,exist_ok=True)
def digest(a):return sha256(a).hexdigest()
def hashes(a):
    a=np.asarray(a.convert("RGBA")).copy()
    a[a[:,:,3]==0]=0
    v=a.astype(np.uint32);white=((v[:,:,:3]*v[:,:,3:4]+255*(255-v[:,:,3:4])+127)//255).astype(np.uint8)
    return {"rgba_zero_hidden":digest(a.tobytes()),"white_rgb":digest(white.tobytes())}
manifest=json.loads((HERE/"freeze.json").read_text());br=json.loads((HERE/"browser-reference.json").read_text())
assert br["freeze_sha256"]==digest((HERE/"freeze.json").read_bytes())
browser={r["id"]:r for r in br["records"]}
results=[]
for record in manifest["real"]+manifest["controls"]:
    path=(RAW if record["kind"]=="published" else CONTROLS)/(record["id"]+".png")
    raw=path.read_bytes();assert digest(raw)==record["sha256"]
    meta=record["metadata"];post=int(meta["poster"]);rows=[]
    b=browser[record["id"]];assert b["status"]=="decoded" and b["count"]==meta["count"]
    for case,bf in zip(record["cases"],b["frames"]):
        i=case["index"];assert bf["animation_index"]==i-post
        ref=case["reference"]
        started=time.monotonic()
        try:
            img,scope=decode_apng(raw,i);actual=hashes(img)
            expected_scope={"format":"APNG","animation_status":"animated","decoder_frame_index":i,"animation_frame_index":i-post,
                "frame_role":"animation-frame","has_default_image":meta["poster"],"decoder_frame_count":meta["count"]+post,
                "duration_ms":case["duration_ms"],"loop_field":meta["loop"],"loop_field_kind":"apng-num-plays"}
            out={"status":"measured","pixels":actual,"exact_reference":actual==ref,"exact_browser_white":actual["white_rgb"]==bf["white_rgb"],
                "scope":scope,"scope_exact":scope==expected_scope}
        except (ValueError,OSError,EOFError) as exc:out={"status":"refused","reason":str(exc)}
        elapsed=time.monotonic()-started
        try:
            with Image.open(path) as im:
                for j in range(i+1):im.seek(j);im.load()
                old_seq=hashes(im)
            with Image.open(path) as im:
                im.seek(i);old_direct=hashes(im)
            baseline={"sequential":old_seq,"direct":old_direct,"seq_exact":old_seq==ref,"direct_exact":old_direct==ref}
        except (ValueError,OSError,EOFError) as exc:baseline={"error":str(exc)}
        rows.append({**case,"candidate":out,"browser_white":bf["white_rgb"],"pillow":baseline,"candidate_seconds":elapsed})
        print(record["id"],i,out["status"],out.get("reason"),out.get("exact_reference"),out.get("exact_browser_white"),flush=True)
    results.append({"id":record["id"],"kind":record["kind"],"cases":rows})
for n in manifest["negatives"]:
    raw=(CONTROLS/(n["id"]+".png")).read_bytes();assert digest(raw)==n["sha256"]
    try:
        decode_apng(raw,n["index"]);out={"status":"measured"}
    except (ValueError,OSError,EOFError) as exc:out={"status":"refused","reason":str(exc)}
    results.append({**n,"candidate":out})
    print(n["id"],out,flush=True)
(OUT/"results.json").write_text(json.dumps(results,indent=2)+"\n")
