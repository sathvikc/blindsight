"""Verify the exact frozen replies and count only actual silent-selector fixes."""
import hashlib,json,sys
from pathlib import Path

base,candidate,out=map(Path,sys.argv[1:])
a=json.loads(base.read_text());b=json.loads(candidate.read_text())
assert a["fixtures"]==b["fixtures"] and a["decoded_truth"]==b["decoded_truth"]
def check_refused(before,after,args):
    assert not before["isError"] and after["isError"] and "structuredContent" not in after
    message=after["content"][0]["text"]
    if "page_index" in args:
        assert message=="error: pairwise operations do not accept TIFF page selection"
    elif type(args["frame_index"]) is int and 1<=args["frame_index"]<=31:
        assert message=="error: pairwise operations do not accept later frame selection"
    else:
        assert message=="error: frame_index must be an integer from 0 to 31"

counts=[]
for x,y in zip(a["modes"],b["modes"]):
    assert (x["protocol"],x["strict"],x["tools_sha256"])==(y["protocol"],y["strict"],y["tools_sha256"])
    defaults={(r["name"],r["id"]):r["reply"] for r in x["rows"] if r["id"] in ("default","default-text","implicit-format")}
    changed=unchanged=0
    for before,after in zip(x["rows"],y["rows"]):
        assert {k:v for k,v in before.items() if k!="reply"}=={k:v for k,v in after.items() if k!="reply"}
        old,new=before["reply"],after["reply"]
        id=before["id"];name=before["name"];args=before["args"]
        if id in ("default","frame-zero","default-text","implicit-format") or (x["strict"] and id.endswith("-text")):
            assert old==new
            if id=="frame-zero":assert old==defaults[name,"default"]
            unchanged+=1
        else:
            assert old==defaults[name,"default-text" if id.endswith("-text") else "default"]
            check_refused(old,new,args);changed+=1
    counts.append({"protocol":x["protocol"],"strict":x["strict"],"corrected":changed,"unchanged":unchanged})
    assert changed==(12 if x["strict"] else 20)
default_modern={r["name"]:r["reply"] for r in a["modes"][2]["rows"] if r["id"]=="default"}
invalid=control=0
for before,after in zip(a["more"],b["more"]):
    assert {k:v for k,v in before.items() if k!="reply"}=={k:v for k,v in after.items() if k!="reply"}
    old,new=before["reply"],after["reply"]
    if before["id"].endswith("-control") or before["id"].startswith("select-"):
        assert old==new and not old["isError"];control+=1
    else:
        assert old==default_modern[before["name"]]
        check_refused(old,new,before["args"]);invalid+=1
assert invalid==32 and control==6
summary={"base_sha256":hashlib.sha256(base.read_bytes()).hexdigest(),"candidate_sha256":hashlib.sha256(candidate.read_bytes()).hexdigest(),
         "fixtures":a["fixtures"],"decoded_truth":a["decoded_truth"],"modes":counts,"invalid_corrected":invalid,"other_controls_exact":control,
         "corrected":sum(row["corrected"] for row in counts)+invalid,"unchanged":sum(row["unchanged"] for row in counts)+control}
out.write_text(json.dumps(summary,indent=2)+"\n")
print(summary["corrected"],"corrected;",summary["unchanged"],"unchanged")
