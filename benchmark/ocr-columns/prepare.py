"""Fetch just the frozen public page images; refuse mismatched source bytes."""
from __future__ import annotations
import hashlib,json,sys,urllib.parse,urllib.request
from pathlib import Path
import fixtures

HERE=Path(__file__).resolve().parent
AGENT="BlindsightBenchmark/1.0 (reproduce document-column research)"
def get(url):
    req=urllib.request.Request(url,headers={"User-Agent":AGENT})
    with urllib.request.urlopen(req,timeout=60) as r:return r.read()

def verify(path,expected):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
        raise ValueError(f"fixture byte hash differs: {path.name}")

def prepare(root):
    root.mkdir(parents=True,exist_ok=True)
    truth=json.loads((HERE/"freeze.json").read_text())
    metadata=[]
    for name,r in truth.items():
        if r['group']=="synthetic":continue
        p=root/name
        if r['group']=="public-document":
            q=urllib.parse.urlencode(dict(dataset="docling-project/DocLayNet-v1.2",
                config="default",split="test",offset=r["index"],length=1))
            response=json.loads(get("https://datasets-server.huggingface.co/rows?"+q))
            entry=response["rows"][0];row=entry["row"]
            if entry["row_idx"]!=r["index"] or row["metadata"]!=r["metadata"]:
                raise ValueError("dataset row identity or metadata changed")
            if r["revision"] not in row["image"]["src"]:
                raise ValueError("dataset image service revision changed")
            if row["bboxes"]!=r["annotation_boxes"] or row["category_id"]!=r["annotation_categories"]:
                raise ValueError("dataset annotation changed")
            metadata.append(dict(index=r["index"],metadata=row["metadata"],
                bboxes=row["bboxes"],category_id=row["category_id"]))
            if not p.exists():p.write_bytes(get(row["image"]["src"]))
        elif not p.exists():
            source=r["source"]
            if "commons.wikimedia.org/wiki/File:" in source:
                original=urllib.parse.unquote(source.split("File:")[1]).replace(" ","_")
                h=hashlib.md5(original.encode()).hexdigest()
                source=f"https://upload.wikimedia.org/wikipedia/commons/{h[0]}/{h[:2]}/{urllib.parse.quote(original)}"
            p.write_bytes(get(source))
        verify(p,r["sha256"])
    (root/"candidates.json").write_text(json.dumps(metadata))
    generated=fixtures.real(root)|fixtures.synthetic(root)
    if generated!=truth:
        # JSON serializing turns all tuple coordinates into arrays.
        if json.loads(json.dumps(generated))!=truth:raise ValueError("frozen metadata or synthetic bytes differ")
    print("All frozen public and synthetic fixture hashes match.")
if __name__=="__main__":prepare(Path(sys.argv[1]))
