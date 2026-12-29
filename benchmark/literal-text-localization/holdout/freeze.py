import xml.etree.ElementTree as ET, json,hashlib
from pathlib import Path
from PIL import Image

def union(boxes):return [min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes)]
def matches(rows, q):
 t=q.split();return [union([r['box'] for r in row[i:i+len(t)]]) for row in rows for i in range(len(row)-len(t)+1) if [r['text'] for r in row[i:i+len(t)]]==t]

def pdf_rows(name):
 tree=ET.parse(name+'.xml'); p=tree.find('.//{*}page');w,h=(float(p.attrib[k]) for k in ['width','height']);rows=[]
 for l in p.findall('.//{*}line'):
  rows.append([{'text':word.text,'box':[float(word.attrib[k])/d for k,d in zip(['xMin','yMin','xMax','yMax'],[w,h,w,h])]} for word in l.findall('{*}word')])
 return rows

def sha(f):return hashlib.sha256(Path(f).read_bytes()).hexdigest()
queries=json.load(open('queries.json')); cases={}
for n,q in queries.items():
 rows=pdf_rows(n) if n=='ssa' else json.load(open(n+'.json'))
 cases[n]={'sha256':sha('rasters/'+n+'.png'),'dimensions':list(Image.open('rasters/'+n+'.png').size),'word_count':sum(map(len,rows)),'queries':{x:matches(rows,x) for x in q}}
Path('frozen.json').write_text(json.dumps({'source_sha256':{str(p):sha(p) for p in sorted(Path('inputs').glob('*')) if p.name.startswith('mdn') or p.name=='ssa.pdf'},'queries_sha256':sha('queries.json'),'cases':cases},indent=2)+'\n')
for n,c in cases.items():print(n,c['dimensions'],[(q,len(v)) for q,v in c['queries'].items()])
