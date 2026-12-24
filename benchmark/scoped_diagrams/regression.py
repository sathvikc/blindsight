"""Same-source exact default and old opt-in output hashes across checkouts."""
import hashlib
import json
import sys
from pathlib import Path
from blindsight import extract

def run(roots):
    result={}
    for root in roots:
        for path in sorted(Path(root).glob("*.png")):
            values={}
            for name,modules in (("default",None),("diagram",["diagram"]),("containment",["containment"])):
                d=extract(str(path),modules=modules)
                values[name+"_json"]=hashlib.sha256(json.dumps(d.to_json(),sort_keys=True,separators=(",",":")).encode()).hexdigest()
                values[name+"_text"]=hashlib.sha256(d.to_text().encode()).hexdigest()
            result[f"{Path(root).name}/{path.name}"]=values
    return result

if __name__=="__main__":
    print(json.dumps(run(sys.argv[1:]),indent=2))
