"""Fetch only frozen public source inputs; never replace a changed hash."""
from pathlib import Path
import hashlib,json,sys,urllib.parse,urllib.request

root=Path(sys.argv[1]);root.mkdir(parents=True,exist_ok=True)
rows=json.loads(Path(__file__).with_name("manifest.json").read_text())
def request(url):
    return urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"BlindSight evaluation research (github.com/sathvikc/blindsight)"}),timeout=90).read()
def fetch(name,url,expected):
    p=root/name
    if not p.exists():
        data=request(url)
        if hashlib.sha256(data).hexdigest()!=expected:raise ValueError(f"source changed: {name}")
        p.write_bytes(data)
    if hashlib.sha256(p.read_bytes()).hexdigest()!=expected:raise ValueError(f"source changed: {name}")
def dataset(dataset,offset,length):
    query=urllib.parse.urlencode(dict(dataset=dataset,config="default",split="train",offset=offset,length=length))
    return json.loads(request("https://datasets-server.huggingface.co/rows?"+query))
for r in rows:
    if "source_file" in r:
        fetch(r["source_file"],r["source"],r["source_sha256"])
    elif r["id"]=="wiki-sidebar":
        name="Wikipedia_Main_Page_(with_sidebar).png";h=hashlib.md5(name.encode()).hexdigest()
        fetch(r["file"],f"https://upload.wikimedia.org/wikipedia/commons/{h[0]}/{h[:2]}/{urllib.parse.quote(name)}",r["image_sha256"])
    elif r["kind"]=="supplement":
        x=dataset("finebooks/bhl-impact-gt",r["row_idx"],1)
        assert x["rows"][0]["row"]["image"]["src"]==r["source"]
        fetch(r["file"],r["source"],r["image_sha256"])
        fetch(r["xml_file"],r["xml_source"],r["xml_sha256"])
        (root/f"bhl-{r['row_idx']}-fetch.json").write_text(json.dumps(x))
    elif r["id"]=="enp-fraktur-1":
        x=dataset("biglam/europeana-newspapers-ground-truth",0,2)
        asset=x["rows"][r["row_idx"]]["row"]
        assert r["dataset_revision"] in asset["image"]["src"] and asset["page_id"]==r["page_id"]
        fetch(r["file"],asset["image"]["src"],r["image_sha256"])
        (root/"enp-0.json").write_text(json.dumps(x))
