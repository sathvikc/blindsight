"""Freeze actual source annotations, byte hashes and separate drawn controls."""
import hashlib,json,sys,xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
root,out=map(Path,sys.argv[1:])
images=root/'images'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
rows=[]
def record(id,file,kind,source,license_,family,regions=[],order=[],other=None):
    path=images/file
    with Image.open(path) as im: size=list(im.size)
    rows.append(dict(id=id,file=file,kind=kind,source=source,rights=license_,family=family,size=size,
                     sha256=sha(path),regions=regions,ordered_region_ids=order,**(other or {})))
def rect(x,y,w,h):return [[x,y],[x+w,y],[x+w,y+h],[x,y+h]]
for i in (1200,3100,1801,4000,2600,2000,4700,710):
    r=json.load(open(root/f'dl-row{i}.json'));meta=r['metadata'];w,h=meta['coco_width'],meta['coco_height']
    regs=[{'id':str(j),'category':c,'polygon':[[x/w,y/h] for x,y in rect(*b)]} for j,(b,c) in enumerate(zip(r['bboxes'],r['category_id']))]
    record(f'dl-{i}',f'dl-{i}.jpg','rendered','https://huggingface.co/datasets/docling-project/DocLayNet-v1.2',
           'CDLA-Permissive-1.0 https://cdla.io/permissive-1-0/; DocLayNet Pfitzmann et al., IBM Research',meta['original_filename'],regs,[],
           {'row_idx':i,'split':'test','revision':'0daf93102e2efce76c3e11a274a5e0d0969391d3','metadata':meta,'annotation_sha256':hashlib.sha256(json.dumps([r['bboxes'],r['category_id']],separators=(',',':')).encode()).hexdigest()})
for i,credit in [(150,'A. G. Butler, Birds of Great Britain and Ireland vol. 2 (1907)'),(1350,'Cuvier and Valenciennes, Histoire naturelle des poissons vol. 10 (1835)')]:
    r=json.load(open(root/f'bhl-row{i}.json'));xml=ET.fromstring(r['xml'])
    page=next(x for x in xml.iter() if x.tag.endswith('Page'));w,h=int(page.get('imageWidth')),int(page.get('imageHeight'))
    regs=[]
    for x in page.iter():
        if not x.tag.endswith('TextRegion'):continue
        p=next(q for q in x if q.tag.endswith('Coords'))
        coords=([[float(a)/w,float(b)/h] for a,b in (v.split(',') for v in p.get('points').split())]
                if p.get('points') else [[float(q.get('x'))/w,float(q.get('y'))/h] for q in p])
        regs.append({'id':x.get('id'),'category':x.get('type'),'polygon':coords})
    order=[x.get('regionRef') for x in sorted((x for x in page.iter() if x.tag.endswith('RegionRefIndexed')),key=lambda x:int(x.get('index')))]
    record(f'bhl-{i}',f'bhl-{i}.webp','scan',r['image']['src'],'Public-domain BHL scan; IMPACT/BHL PAGE ground truth CC BY 3.0 https://creativecommons.org/licenses/by/3.0/',r['BarCode'],regs,order,
           {'credit':credit,'dataset':'https://huggingface.co/datasets/finebooks/bhl-impact-gt','row_idx':i,'page_id':r['PageID'],'xml_sha256':hashlib.sha256(r['xml'].encode()).hexdigest(),'xml_path':r['xml_path']})
r=json.load(open(root/'europeana-newspapers-ground-truth.sample.json'))['rows'][0]['row'];w,h=int(r['width']),int(r['height'])
regs=[{'id':x['id'],'category':x['type'],'polygon':[[a/w,b/h] for a,b in x['polygon']]} for x in r['regions'] if x['kind']=='TextRegion' and x['polygon']]
order=[x for x in r['reading_order'] if x in {q['id'] for q in regs}]
record('enp-5','enp-5.jpg','historic-script','https://huggingface.co/datasets/biglam/europeana-newspapers-ground-truth',
       'Berlin State Library historical newspaper; ENP PAGE annotations CC0-1.0 https://zenodo.org/records/2583866','ENP Der Leuchtthurm page',regs,order,{'row_idx':5,'page_id':r['page_id'],'revision':'c2528399ac5870c1bcecf0a6b7bfafce0dcd1b65'})
record('arabic-newspaper','arabic-newspaper.jpg','rtl-stress','https://commons.wikimedia.org/wiki/File:Al-Iqb%C4%81l_Newspaper.jpg',
       'Public domain first issue 9 April 1902','Al-Iqbal first issue')
with Image.open(images/'dl-3100.jpg') as im:im.convert('RGB').rotate(4,resample=Image.Resampling.BICUBIC,expand=True,fillcolor='white').save(images/'rotated.png')
record('rotated','rotated.png','derived-rotation','generated from dl-3100','same source rights','00-80T-80.pdf',other={'derivative_of':'dl-3100','rotation_degrees':4})
im=Image.new('RGB',(1000,700),'white');im.save(images/'blank.png')
record('blank','blank.png','drawn-blank','local generated','MIT benchmark code','drawn')
draw=ImageDraw.Draw(im)
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',22)
draw.text((40,24),'QUICK REFERENCE   QUICK REFERENCE',font=font,fill='black')
for i in range(6):
 draw.text((45,120+i*45),'Item amount total 2024',font=font,fill='black')
 draw.text((540,100+i*42),'Item amount total 2024',font=font,fill='black')
draw.rectangle((30,410,970,640),outline='black',width=2)
for i in range(4):
 y=430+i*45;draw.text((50,y),'Item 14  amount 14',font=font,fill='black');draw.text((600,y),'Item 14  amount 14',font=font,fill='black')
im.save(images/'mixed-drawn.png')
record('mixed-drawn','mixed-drawn.png','drawn-mixed','local generated','MIT benchmark code','drawn')
out.write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n')
print(len(rows),sha(out))
