"""Freeze independent authored dependency graph and vector node geometry before raster extraction."""
import hashlib,json,re,subprocess,xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np
from PIL import Image
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
source={'bazel.gv.txt':'729a4e0935d36bf9c1307fdd8500c23d5e79a92094f8bf67188a2a65c7849d80','bazel.png':'4d50570f16cac21e7d3a85139fb9b1b7759526e2af412df7e95a17aadd7a4556','bazel.svg':'5891b54821dd4e2c873c90358065840054491e16ee068f2e7e39b4b578abb857'}
for p,d in source.items():assert sha(p)==d
ns={'s':'http://www.w3.org/2000/svg'};root=ET.parse('bazel.svg').getroot();view=list(map(float,root.attrib['viewBox'].split()));assert view[:2]==[0,0]
g=root.find('s:g',ns);assert g.attrib['transform']=='scale(1 1) rotate(0) translate(4 400)'
labels={};nodes=[];edges=[]
for child in g.findall('s:g',ns):
 title=child.find('s:title',ns).text
 if child.attrib['class']=='node':
  points=[tuple(map(float,p.split(','))) for p in child.find('s:polygon',ns).attrib['points'].split()]
  x=[(p[0]+4)/view[2] for p in points];y=[(p[1]+400)/view[3] for p in points];alias=title.split(':')[-1];labels[title]=alias
  nodes.append({'name':alias,'label':title,'box':[min(x),min(y),max(x),max(y)]})
 elif child.attrib['class']=='edge':edges.append(title.split('->'))
dot_edges=re.findall(r'"([^"]+)"\s*->\s*"([^"]+)"',Path('bazel.gv.txt').read_text());assert sorted(map(tuple,edges))==sorted(dot_edges)
edges=sorted([[labels[e[0]],labels[e[1]]] for e in edges]);assert len(nodes)==8 and len(edges)==15
variants=[('published','bazel.png')]
for width in (672,1344):
 p=f'vector-{width}.png';subprocess.run(['inkscape','bazel.svg','-w',str(width),'-b','white','-y','1','-o',p],check=True,capture_output=True);variants.append((f'vector-{width}',p))
def outline_witness(path,box):
 with Image.open(path) as im:a=np.asarray(im.convert('L'));h,w=a.shape
 x0,y0,x1,y1=[round(v*d) for v,d in zip(box,(w,h,w,h))];radius=max(2,round(w/672)*2);dark=a<170
 def horizontal(y):return float(np.any(dark[max(0,y-radius):min(h,y+radius+1),x0+4:x1-4],axis=0).mean())
 def vertical(x):return float(np.any(dark[y0+4:y1-4,max(0,x-radius):min(w,x+radius+1)],axis=1).mean())
 return [horizontal(y0),vertical(x1),horizontal(y1),vertical(x0)]
rows=[]
for id,p in variants:
 with Image.open(p) as im:size=im.size
 witnesses={n['name']:outline_witness(p,n['box']) for n in nodes};print(id,size,min(min(v) for v in witnesses.values()))
 rows.append({'id':id,'path':p,'sha256':sha(p),'size':list(size),'minimum_outline_witness':min(min(v) for v in witnesses.values()),'outline_witnesses':witnesses})
questions=[['random','strings'],['seed_sequences','nonsecure_base'],['strings','random'],['distributions','seed_sequences']]
freeze={'protocol':'Independent public Bazel build dependency diagram. All literal DOT edges cross-checked against SVG edge titles, all vector polygon bounds frozen; actual published raster plus two fixed source renders (not upscaled bitmap). Normalized node IoU >=0.8 unique highest, no nearest guess. Score all8 nodes,15 direct directed arrow edges, extras and four fixed route questions. Missing measured route is no evidence, not proof of a negative. Source DOT/SVG parsed directly is strongest source-available baseline. No source alteration or tuning. Outline witnesses independently establish source vector geometry against dark raster borders before BlindSight extraction; witness not a detector or proof of semantic identity.','source_page':'https://graphviz.org/Gallery/directed/bazel.html','sources':source,'inkscape':subprocess.run(['inkscape','--version'],capture_output=True,text=True,check=True).stdout.strip(),'viewbox':view,'nodes':nodes,'edges':edges,'questions':questions,'variants':rows}
Path('freeze.json').write_text(json.dumps(freeze,indent=2)+'\n');print('freeze',sha('freeze.json'))
