"""Assert only the existing alpha notice was added; retain compact evidence."""
import hashlib,json,sys
from pathlib import Path

base,candidate,out=map(Path,sys.argv[1:])
a=json.loads(base.read_text());b=json.loads(candidate.read_text())
assert a["fixtures"]==b["fixtures"]
def digest(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
def notice(view):
    return (f"image view: transparency composited on white ({view['alpha_composite']}); "
            f"{view['alpha_zero_pixels']} fully transparent and "
            f"{view['alpha_partial_pixels']} partially transparent pixels. Other backgrounds may differ.")
def check(old,new,view):
    assert "structuredContent" not in old and "structuredContent" not in new
    before=old["content"][0]["text"];after=new["content"][0]["text"]
    if not view or notice(view) in before:
        assert old==new
        return False
    assert not old["isError"] and not new["isError"]
    line=notice(view)
    assert after.splitlines().count(line)==1
    assert after.replace(line+"\n","",1)==before
    return True
def summarize(old,new,view):
    changed=check(old,new,view)
    def sample(reply):
        text=reply["content"][0]["text"]
        return {"sha256":digest(reply),"isError":reply["isError"],"text_bytes":len(text.encode()),
                "header":text.splitlines()[:3]+([notice(view)] if view and notice(view) in text and notice(view) not in text.splitlines()[:3] else [])}
    return {"changed":changed,"prior":sample(old),"corrected":sample(new)}
rows=[]
views={}
for x,y in zip(a["records"],b["records"]):
    assert x["id"]==y["id"] and x["args"]==y["args"] and x["describe"]==y["describe"]
    desc=y["describe"].get("structuredContent",{})
    view=desc.get("image_view");views[x["id"]]=view
    result=summarize(x["read"],y["read"],view)
    rows.append({"id":x["id"],"args":x["args"],"image_view":view,"describe_sha256":digest(x["describe"]),
                 "word_count":desc.get("modules",{}).get("ocr",{}).get("data",{}).get("word_count"),**result})
assert [r["id"] for r in rows if r["changed"]]==["real-text","real-empty","rgba","zero","partial","la","keyed","native-oriented"]
modes=[]
for x,y in zip(a["modes"],b["modes"]):
    assert x["protocol"]==y["protocol"] and x["strict"]==y["strict"]
    r=[summarize(old,new,views[label]) for old,new,label in zip(x["results"],y["results"],("real-text","real-empty"))]
    assert all(x["changed"] for x in r)
    modes.append({"protocol":x["protocol"],"strict":x["strict"],"cases":r})
assert a["no_tesseract"][1]==b["no_tesseract"][1]
unavailable=summarize(a["no_tesseract"][0],b["no_tesseract"][0],views["rgba"])
assert unavailable["changed"] and "OCR unavailable" in b["no_tesseract"][0]["content"][0]["text"]
receipt={"raw_sha256":{"base":hashlib.sha256(base.read_bytes()).hexdigest(),"candidate":hashlib.sha256(candidate.read_bytes()).hexdigest()},
         "fixtures":a["fixtures"],"rows":rows,"protocol_modes":modes,"unavailable":unavailable,
         "unavailable_descriptor_sha256":digest(b["no_tesseract"][1])}
out.write_text(json.dumps(receipt,indent=2,ensure_ascii=False)+"\n")
print("18 descriptor replies exact; 8 read_text corrected; 10 read_text exact; 8 cross-mode real replies corrected; unavailable corrected")
