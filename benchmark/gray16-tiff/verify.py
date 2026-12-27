"""Verify frozen benchmark receipts (timings intentionally not compared)."""
import json,sys
from pathlib import Path

def compare(base,new):
    b=json.load(open(base))["rows"];n=json.load(open(new))["rows"]
    assert len(b)==len(n)==34
    positive=crops=display_refusals=unchanged=0
    for x,y in zip(b,n):
        assert x["name"]==y["name"]
        if x["positive"]:
            r=y["context"]["result"]
            assert r["native_exact"] and r["working_exact"] and r["retained_samples_exact"]
            assert not x["context"]["result"]["native_exact"]
            assert y["descriptor"]["result"]["module_hash"]==y["oracle_descriptor"]["module_hash"]
            for k in ("legacy_pairwise_decode","icc","page_zero","color_query"):
                assert x[k]==y[k],(x["name"],k)
            for frame in ("native","display"):
                o=frame+"_overview"
                if "error" in y[o]:
                    assert x[o]==y[o]
                else:
                    assert y[o]["result"]["module_hash"]==y["oracle_descriptor"]["module_hash"]
                    assert x[o]["result"]["source"]==y[o]["result"]["source"]
                k=frame+"_crop"
                if k not in y: continue
                if "error" in y[k]:
                    assert x[k]==y[k]; display_refusals+=1; continue
                a=y[k]["result"];o=y[k+"_oracle"]
                assert a["box"]["box_pixels"]==o["box"]
                assert a["module_hash"]==o["module_hash"]
                assert x[k]["result"]["box"]==a["box"]
                crops+=1
            positive+=1
        else:
            assert {k:v for k,v in x.items() if k!="context_ms"}=={k:v for k,v in y.items() if k!="context_ms"}, x["name"]
            unchanged+=1
    print(json.dumps({"positive":positive,"exact_crops":crops,"unchanged_display_crop_refusals":display_refusals,"unchanged_controls":unchanged,"unchanged_legacy_pairwise":len(n)},indent=2))
if __name__=="__main__":compare(*sys.argv[1:])
