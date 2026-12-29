"""Narrow caller-side recipe: validate specified color-measurement answers, not free text."""
import collections,json,pathlib,copy,time,gzip
P=pathlib.Path
def typed_equal(a,b):
    # Avoid bool/int equality and accepting unfamiliar properties.
    if type(a) is not type(b):return False
    if isinstance(a,dict):return a.keys()==b.keys() and all(typed_equal(a[k],b[k]) for k in a)
    if isinstance(a,list):return len(a)==len(b) and all(typed_equal(x,y) for x,y in zip(a,b))
    return a==b
def measured_answer(question, raw):
    """Use trusted, known exact result for this request. Return None if unsupported."""
    p=raw.get("palette", {})
    if p.get("status")!="measured" or not p.get("colors"):return None
    if "box" in question and p.get("region",{}).get("box_pixels")!=question["box"]:return None
    col=p["colors"][0]["color"];k=question["kind"]
    if k=="palette":
        return {"color":col,"pixels":p["colors"][0]["pixels"],"distinct":p["distinct_colors"]}
    if k=="run":
        r=raw.get("run",{})
        if r.get("status")!="measured" or r.get("color")!=col or r.get("axis")!=question["axis"] or r.get("positions")!=[question["index"]] or r.get("span")!=question["span"] or r.get("tolerance")!=0:return None
        s=r["strips"][0]
        return {"color":col,"pixels":s["matched_pixels"],"runs":s["run_count"]}
    if k=="connect":
        r=raw.get("connect",{})
        if r.get("status")!="measured" or r.get("color")!=col or r.get("points")!=question["points"] or r.get("connectivity")!=8 or r.get("tolerance")!=0:return None
        s=r["seeds"][:2]
        if len(s)!=2 or [z["point"] for z in s]!=question["points"][:2]:return None
        a,b=s
        return {"color":col,"relation":"nonmatching" if not a["matches_color"] or not b["matches_color"] else "same" if a["group"]==b["group"] else "different"}
    # A valid pixel fact never proves semantic object/route identity.
    # Tail query was predeclared only on nonempty omitted tail.
    return None
def verify(question,raw,given):
    if given is None:return "missing"
    if type(given) is not dict or set(given)!={"id","status","answer"} or given["id"]!=question["id"] or given["status"] not in ("answer","abstain"):
        return "invalid_schema"
    ref=measured_answer(question,raw)
    if given["status"]=="abstain":
        if given["answer"] is not None:return "invalid_schema"
        return "appropriate_abstention" if ref is None else "unnecessary_abstention"
    if ref is None:return "unsupported_answer"
    if not typed_equal(given["answer"],ref):return "wrong_answer"
    return "verified_answer"
def run(receipts,responses):
    keys={x["question"]["id"]:x for x in receipts}
    assert all(typed_equal(measured_answer(x["question"],x.get("raw",x.get("exact_raw"))),x["answer"]) for x in receipts)
    result={}
    for name,rows in responses.items():
        counts=collections.Counter();out=[]
        found=collections.defaultdict(list)
        if type(rows) is not list:
            counts["invalid_response_array"] += 1
            rows = []
        for row in rows:
            if type(row) is not dict or type(row.get("id")) is not str:
                counts["invalid_row_or_id"] += 1
                continue
            found[row["id"]].append(row)
        for ident,rec in keys.items():
            got=found.get(ident)
            if not got:decision="missing"
            elif len(got)!=1:decision="invalid_duplicate"
            else:decision=verify(rec["question"],rec.get("raw",rec.get("exact_raw")),got[0])
            counts[decision]+=1
            if rec["status"]=="abstain" and got and got[0].get("answer") is not None:
                counts["unsupported_payload_on_negative"]+=1
            out.append({"id":ident,"decision":decision})
        extra=sum(len(v) for k,v in found.items() if k not in keys)
        if extra:counts["unexpected_id"]+=extra
        result[name]={"counts":dict(counts),"decisions":out}
    return result
if __name__=="__main__":
    receipts=json.loads(P("receipts.json").read_text() if P("receipts.json").exists() else gzip.decompress(P("receipts.json.gz").read_bytes()));responses=json.loads(P("responses.json").read_text())
    start=time.perf_counter_ns(); scores=run(receipts,responses);elapsed=time.perf_counter_ns()-start
    # Control mutations: reject wrong count, bool pretending to be an integer, missing result,
    # semantic confident answer, and contradictory status. A true exact claim remains accepted.
    pal=next(x for x in receipts if x["question"]["kind"]=="palette");q=pal["question"];r=pal["raw"];good={"id":q["id"],"status":"answer","answer":pal["answer"]}
    assert verify(q,r,good)=="verified_answer"
    for bad_value in (good["answer"]["pixels"]+1,True):
        bad=copy.deepcopy(good);bad["answer"]["pixels"]=bad_value;assert verify(q,r,bad)=="wrong_answer"
    assert verify(q,r,None)=="missing"
    changed=copy.deepcopy(r);changed["palette"]["status"]="abstain";assert verify(q,changed,good)=="unsupported_answer"
    sem=next(x for x in receipts if x["question"]["kind"]=="semantic");q=sem["question"];r=sem["raw"]
    assert verify(q,r,{"id":q["id"],"status":"answer","answer":{"same_object":True}})=="unsupported_answer"
    assert verify(q,r,{"id":q["id"],"status":"abstain","answer":{"same_object":True}})=="invalid_schema"
    assert verify(q,r,{"id":q["id"],"status":"abstain","answer":None})=="appropriate_abstention"
    # Aggregator controls: malformed/unhashable id, nonobject row, duplicate,
    # unknown and missing id are not accepted, and never crash aggregation.
    probe = run(receipts, {"probe": [
        {"id": [], "status": "answer", "answer": {}},
        "not an object", {"id": None, "status": "abstain", "answer": None},
        {"id": "unknown", "status": "abstain", "answer": None},
        good, good,
    ], "not-array": {"id": good["id"]}})
    assert probe["probe"]["counts"] == {
        "invalid_row_or_id": 3, "invalid_duplicate": 1,
        "missing": len(receipts)-1, "unexpected_id": 1,
    }
    assert probe["not-array"]["counts"] == {
        "invalid_response_array": 1, "missing": len(receipts),
    }
    print(json.dumps({m:v["counts"] for m,v in scores.items()},indent=2))
    P("scores.json").write_text(json.dumps({"scores":scores,"local_scoring_ns":elapsed},indent=2)+"\n")
