"""Acquire the exact published HTML and linked stylesheets; no active content."""
import concurrent.futures
import hashlib
import json
from pathlib import Path
import sys
import subprocess
from urllib.parse import urljoin
from urllib.request import Request, urlopen
from bs4 import BeautifulSoup

ROOT=Path(sys.argv[1])
ROOT.mkdir(parents=True,exist_ok=True)
SOURCES=json.loads(Path(__file__).with_name("sources.json").read_text())

def sha(b): return hashlib.sha256(b).hexdigest()

def download(url):
    with urlopen(Request(url,headers={"User-Agent":"BlindSight local academic-style benchmark"}),timeout=55) as r:
        b=r.read(3_000_001)
        if not b or len(b)>3_000_000:
            raise ValueError(url)
        return b,r.geturl()

def item(url,path,data=None):
    if data is None and path.exists(): data=path.read_bytes(); final=url
    elif data is None: data,final=download(url)
    else: final=url
    path.write_bytes(data)
    return {"url":url,"final_url":final,"file":path.name,"sha256":sha(data),"bytes":len(data)}

def source(row):
    row=dict(row)
    path=ROOT/(row["id"]+".html")
    # Accept the previously acquired exact bytes on first preparation.
    data=path.read_bytes() if path.exists() else None
    row["html"]=item(row["url"],path,data)
    row["rights"]=item(row["license_url"],ROOT/(row["id"]+"-rights.txt"))
    soup=BeautifulSoup(path.read_bytes(),"html.parser")
    if row["theme"]=="graphviz":
        text=soup.select_one("code.language-dot").get_text()
        if not text.startswith("digraph G {") or any(x in text.lower() for x in ("url=", "href=", "image=", "shapefile=", "<img", "file:")):
            raise ValueError("unexpected DOT content")
        dot=ROOT/"graphviz-source.dot"; dot.write_text(text)
        svg=ROOT/"graphviz-render.svg"
        subprocess.run(["dot","-Tsvg",str(dot),"-o",str(svg)],check=True)
        row["dot"]={"file":dot.name,"sha256":sha(dot.read_bytes()),"bytes":dot.stat().st_size}
        row["svg"]={"file":svg.name,"sha256":sha(svg.read_bytes()),"bytes":svg.stat().st_size}
        row["dot_version"]=subprocess.check_output(["dot","-V"],stderr=subprocess.STDOUT,text=True).strip()
        row["css"]=[]
        return row
    links=[]
    for link in soup.find_all("link"):
        if "stylesheet" in link.get("rel",[]) and link.get("href"):
            links.append(urljoin(row["url"],link["href"]))
    row["css"]=[]
    for i,url in enumerate(dict.fromkeys(links)):
        file=ROOT/(row["id"]+f"-style-{i}.css")
        row["css"].append(item(url,file))
    print(row["id"],len(row["css"]),flush=True)
    return row

with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
    rows=list(ex.map(source,SOURCES))
(ROOT/"acquired.json").write_text(json.dumps(rows,indent=2)+"\n")
