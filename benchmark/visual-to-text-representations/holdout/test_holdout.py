"""Structural checks only; no model responses or accuracy claims."""
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path
import pytest
from generate_holdout import ARMS,plan
from score_holdout import score,read
HERE=Path(__file__).resolve().parent
def test_matched_frozen_packets():
    labels=read(HERE/"labels.json");sources=read(HERE/"sources.json");freeze=read(HERE/"frozen.json")
    assert len(labels)==24 and len(sources)==24
    old=read(HERE.parent/"sources.json")
    assert not ({s.get("source_sha256") for s in sources if "source_sha256" in s}&{s.get("source_sha256") for s in old if "source_sha256" in s})
    for name,h in freeze["hashes"].items():
        p=HERE.parent/"represent.py" if name=="pilot_represent.py" else HERE/name
        assert sha256(p.read_bytes()).hexdigest()==h
    _,key=plan(labels)
    assert key==read(HERE/"answer-key.json")
    for case in labels:
        assert Counter(v["arm"] for pack in key.values() for v in pack.values() if v["case"]==case)==Counter(ARMS)
    m=read(HERE/"measurements.json")
    for packet,items in key.items():
        real=[x for x in items.values() if x["stratum"]!="control"]
        assert Counter(x["correct"] for x in items.values())==dict.fromkeys("ABCD",6)
        assert Counter(x["arm"] for x in real)==dict.fromkeys(ARMS,4)
        for a in ARMS: assert Counter(x["correct"] for x in real if x["arm"]==a)==dict.fromkeys("ABCD",1)
        raw=(HERE/"packets"/f"{packet}.txt").read_bytes();assert sha256(raw).hexdigest()==m["packets"][packet]["sha256"]
        assert len(raw)==m["packets"][packet]["bytes"]
        assert all(s.get("url","__unlikely__").encode() not in raw for s in sources)
def test_strict_and_paired_scoring(tmp_path):
    key=read(HERE/"answer-key.json")
    for packet,items in key.items():
        (tmp_path/f"{packet}.json").write_text(json.dumps({i:{"choice":e["correct"],"confidence":"high"} for i,e in items.items()}))
    result=score(key,tmp_path)
    assert all(v["n"]==20 and v["correct"]==20 for v in result["real"].values())
    assert all(p["both_correct"]==20 for p in result["paired_vs_no_evidence"].values())
    p=tmp_path/"packet-1.json";v=read(p);v["1"]["confidence"]="certain";p.write_text(json.dumps(v))
    with pytest.raises(ValueError):score(key,tmp_path)
    p.write_text('{"1":{},"1":{}}')
    with pytest.raises(ValueError):score(key,tmp_path)
