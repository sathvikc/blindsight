"""Record same-path descriptor hashes in an exact baseline or current checkout."""
import argparse
import hashlib
import json
from pathlib import Path
from blindsight import extract

HERE=Path(__file__).resolve().parent
def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    truth=json.loads((HERE/"manifest.json").read_text())
    names=[x["ref"] for x in truth["sources"]]
    names += [x["query"] for x in truth["cases"] if x["id"] in (
        "balanced-rotate","garden-crop","watertown-quarter","diagram-basic-rotate",
        "mock-197-reencode","repeat-201")]
    result=[]
    for name in names:
        path=str((a.root/"inputs"/name).resolve())
        for modules in (None,["diagram"],["containment"],["scoped_diagram"]):
            d=extract(path,modules=modules)
            result.append({"file":name,"modules":modules,"text":digest(d.to_text()),
                           "json":digest(json.dumps(d.to_json(),sort_keys=True))})
        print(name,flush=True)
    a.output.write_text(json.dumps(result,indent=2)+"\n")

if __name__=="__main__":
    main()
