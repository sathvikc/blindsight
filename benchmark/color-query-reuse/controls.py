"""Reproduce decode counters and explicit failure controls, outside timed runs."""
import json,struct,zlib
from pathlib import Path
import measure
import blindsight.color_regions as cr
from PIL import Image

real_open=Image.open
real_load=cr.load_measured_source
proof=[]
for c in measure.freeze["cases"]+measure.freeze["controls"]:
    for mode,fn in (("repeated",measure.repeated),("prototype",measure.decode_once)):
        counts={"Image.open":0,"load_measured_source":0}
        def op(*a,**k):
            counts["Image.open"]+=1
            return real_open(*a,**k)
        def ld(*a,**k):
            counts["load_measured_source"]+=1
            return real_load(*a,**k)
        Image.open=op
        cr.load_measured_source=ld
        measure.load_measured_source=ld
        try:result=fn(c["source"],c["queries"])
        finally:
            Image.open=real_open
            cr.load_measured_source=real_load
            measure.load_measured_source=real_load
        proof.append(dict(case=c["id"],mode=mode,counts=counts,queries=len(result),statuses=[r["status"] for r in result]))
q=measure.freeze["cases"][0]["queries"][0]
for id,source,qs in (("query-limit","missing.png",[q]*9),
                     ("invalid-later-option","missing.png",[q,{**q,"tolerance":False}]),
                     ("aggregate-limit","dust.png",[q]*8)):
    counts={"Image.open":0,"load_measured_source":0}
    def op(*a,**k):
        counts["Image.open"]+=1
        return real_open(*a,**k)
    def ld(*a,**k):
        counts["load_measured_source"]+=1
        return real_load(*a,**k)
    Image.open=op
    measure.load_measured_source=ld
    try:measure.decode_once(source,qs)
    except ValueError as exc:proof.append(dict(case=id,mode="prototype",counts=counts,error=str(exc)))
    else:raise AssertionError(id)
    finally:
        Image.open=real_open
        measure.load_measured_source=real_load
Path("decode-counts.json").write_text(json.dumps(proof,indent=2)+"\n")

# Deterministic additional failure controls; do not count as real benchmark queries.
data=Path("bars.png").read_bytes()
Path("truncated.png").write_bytes(data[:len(data)//2])
def chunk(name,data):
    return struct.pack(">I",len(data))+name+data+struct.pack(">I",zlib.crc32(name+data)&0xffffffff)
Path("keyed16.png").write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",2,1,16,2,0,0,0))+
    chunk(b"tRNS",struct.pack(">3H",1000,2000,3000))+
    chunk(b"IDAT",zlib.compress(b"\0"+struct.pack(">6H",1000,2000,3000,1000,2000,3001)))+chunk(b"IEND",b""))
rows=[]
for source in ("missing.png",".","truncated.png","keyed16.png"):
    outcome=[]
    for f in (measure.repeated,measure.decode_once):
        try:f(source,[q,q])
        except Exception as e:outcome.append((type(e).__name__,str(e)))
        else:raise AssertionError(source)
    assert outcome[0]==outcome[1],(source,outcome)
    rows.append(dict(source=source,error_type=outcome[0][0],message=outcome[0][1],base_and_prototype_equal=True))
counts={"load":0,"measure":0}
real_measure=measure._measure
def load(*a,**k):
    counts["load"]+=1
    return real_load(*a,**k)
def masked(*a,**k):
    counts["measure"]+=1
    return real_measure(*a,**k)
measure.load_measured_source=load
measure._measure=masked
try:measure.decode_once("bars.png",[q,{**q,"crop":[0,0,.0001,.0001]}])
except ValueError as e:rows.append(dict(source="bars.png",case="later physically empty crop",error_type=type(e).__name__,message=str(e),counts=counts))
else:raise AssertionError("expected batch failure")
finally:
    measure.load_measured_source=real_load
    measure._measure=real_measure
assert counts=={"load":0,"measure":0}
Path("errors.json").write_text(json.dumps(rows,indent=2)+"\n")
