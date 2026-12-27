"""Retrieve pinned public study inputs locally; refuse any byte drift."""
from pathlib import Path
import hashlib,json,sys,urllib.parse,urllib.request,subprocess
here=Path(__file__).resolve().parent
root=Path(sys.argv[1]).resolve(); images=root/'images';images.mkdir(parents=True,exist_ok=True)
rows=json.loads((here/'frozen.json').read_text())
def get(url):
    req=urllib.request.Request(url,headers={'User-Agent':'BlindSight OCR evidence research (github.com/sathvikc/blindsight)'})
    with urllib.request.urlopen(req,timeout=120) as response:return response.read()
def dataset(name,split,i):
    q=urllib.parse.urlencode(dict(dataset=name,config='default',split=split,offset=i,length=1))
    data=json.loads(get('https://datasets-server.huggingface.co/rows?'+q))
    assert data['rows'][0]['row_idx']==i
    return data
def download(row,url):
    p=images/row['file'];data=p.read_bytes() if p.exists() else get(url)
    assert hashlib.sha256(data).hexdigest()==row['sha256'],row['id']
    if not p.exists():p.write_bytes(data)
for row in rows:
    i=row.get('row_idx')
    if row['kind']=='rendered':
        r=dataset('docling-project/DocLayNet-v1.2','test',i)['rows'][0]['row']
        assert row['revision'] in r['image']['src'] and r['metadata']==row['metadata']
        assert hashlib.sha256(json.dumps([r['bboxes'],r['category_id']],separators=(',',':')).encode()).hexdigest()==row['annotation_sha256']
        download(row,r['image']['src'])
        (root/f'dl-row{i}.json').write_text(json.dumps({'row_idx':i,**{k:r[k] for k in ('image','bboxes','category_id','metadata')}}))
    elif row['kind']=='scan':
        r=dataset('finebooks/bhl-impact-gt','train',i)['rows'][0]['row']
        assert r['image']['src']==row['source'] and r['PageID']==row['page_id']
        assert hashlib.sha256(r['xml'].encode()).hexdigest()==row['xml_sha256']
        download(row,row['source'])
        (root/f'bhl-row{i}.json').write_text(json.dumps({k:r[k] for k in ('image','PageID','BarCode','xml','xml_path')}))
    elif row['kind']=='historic-script':
        data=dataset('biglam/europeana-newspapers-ground-truth','train',i)
        r=data['rows'][0]['row']
        assert row['revision'] in r['image']['src'] and r['page_id']==row['page_id']
        download(row,r['image']['src'])
        (root/'europeana-newspapers-ground-truth.sample.json').write_text(json.dumps(data))
    elif row['kind']=='rtl-stress':
        name='Al-Iqbāl_Newspaper.jpg';h=hashlib.md5(name.encode()).hexdigest()
        download(row,f'https://upload.wikimedia.org/wikipedia/commons/{h[0]}/{h[:2]}/{urllib.parse.quote(name)}')
dest=root/'recreated-frozen.json'
subprocess.run([sys.executable,str(here/'freeze.py'),str(root),str(dest)],check=True)
assert dest.read_bytes()==(here/'frozen.json').read_bytes(),'frozen source annotations or local rendering drift'
print('Exact frozen source inputs verified.')
