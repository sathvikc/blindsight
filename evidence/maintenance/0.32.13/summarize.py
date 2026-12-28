"""Regenerate readable response hashes from the archived literal probes."""
import gzip
import hashlib
import json
from pathlib import Path

root = Path(__file__).parent

def digest(response):
    return hashlib.sha256(json.dumps(response,sort_keys=True,separators=(",",":")).encode()).hexdigest()

summary = {}
for version in ("13", "104"):
    old = json.loads(gzip.decompress((root/f"old-pillow{version}.json.gz").read_bytes()))["cases"]
    new = json.loads(gzip.decompress((root/f"new-pillow{version}.json.gz").read_bytes()))["cases"]
    rows = []
    for x,y in zip(old,new,strict=True):
        case = {"case":x["case"],"expected":x["expected"],"expected_code":x["expected_code"]}
        for label,c in [("old",x),("new",y)]:
            api, crop = c["api"], c["crop"]
            d = {}
            if "error" not in api:
                d["display"] = {"code":api.get("source_orientation",{}).get("code"),"size":[api["width"],api["height"]]}
            if "error" not in crop:
                d["crop_box"] = crop.get("region",{}).get("box_pixels")
            if "literal_crop_matches" in c:
                d["literal_crop_matches"]=c["literal_crop_matches"]
                d["literal_pixels_exact"]=c["direct"].get("literal_pixels_exact")
            keys = ("api","cli","mcp","crop","native","pairwise","relaxed_python")
            d["response_hashes"] = {k:digest(c[k]) for k in keys if k in c and "error" not in c[k]}
            errors = {k:c[k]["error"] for k in keys if k in c and "error" in c[k]}
            if errors:
                d["errors"] = errors
            case[label] = d
        rows.append(case)
    summary[version] = rows
print(json.dumps(summary,indent=2))
