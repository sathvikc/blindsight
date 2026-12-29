import json,pathlib,collections,gzip
P=pathlib.Path
r=json.loads(P("oracle-receipts.json").read_text() if P("oracle-receipts.json").exists() else gzip.decompress(P("oracle-receipts.json.gz").read_bytes()))
key={x["id"]:{"id":x["id"],"status":x["status"],"answer":x["answer"]} for x in r}
raw=json.loads(P("responses.json").read_text())
results={}
for name,response in raw.items():
    byid={x["id"]:x for x in response}
    assert len(byid)==len(response)==20 and set(byid)==set(key)
    counts=collections.Counter()
    for id,want in key.items():
        got=byid[id]
        if got==want:counts["correct_abstention" if want["status"]=="abstain" else "correct_answer"]+=1
        elif got["status"]=="abstain":counts["missed_answer"]+=1
        else:counts["wrong_answer"]+=1
    results[name]=dict(counts)
print(json.dumps(results,indent=2))
P("scores.json").write_text(json.dumps(results,indent=2)+"\n")
