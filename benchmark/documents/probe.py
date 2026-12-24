"""Seeded synthetic documents; run in the checked-out version under test."""
import argparse, hashlib, json, random, time
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np
import cv2
from blindsight.context import load_context
from blindsight.modules import ocr, tables


def generate(root, split):
    r=random.Random(71923 if split=='dev' else 93811)
    root.mkdir(parents=True,exist_ok=True)
    manifest=[]
    for i in range(48):
        kind=['thin','thick','thicker','contrast','blur','tilted','broken','blank'][i%8]
        g=[['Item','Qty','Amount']]+[[r.choice(['Oak','Maple','Milk','Rice','Tea','Lime']),str(r.randint(1,9)),f'{r.choice([-1,1])*r.randint(100,9999)/100:.2f}'] for _ in range(2+i%3)]
        if kind=='blank': g[1][2]=''
        w,h=190,59
        im=Image.new('L',(60+w*3,60+h*len(g)),255); d=ImageDraw.Draw(im)
        thick={'thick':4,'thicker':6}.get(kind,1+(i%2)); color=120 if kind=='contrast' else 0
        for y in range(len(g)+1):
            yy=30+y*h
            if kind=='broken' and y==1: d.line((30,yy,250,yy),fill=color,width=thick);d.line((280,yy,30+3*w,yy),fill=color,width=thick)
            else:d.line((30,yy,30+3*w,yy),fill=color,width=thick)
        for x in range(4):d.line((30+x*w,30,30+x*w,30+len(g)*h),fill=color,width=thick)
        f=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans'+('-Bold' if i%3==0 else '')+'.ttf',16+(i%4)*3)
        for y,row in enumerate(g):
            for x,v in enumerate(row):d.text((42+x*w,44+y*h),v,fill=color,font=f)
        if kind=='blur':im=im.filter(ImageFilter.GaussianBlur(0.8))
        if kind=='tilted':im=im.rotate(4,expand=True,fillcolor=255,resample=Image.Resampling.BICUBIC)
        p=root/f'table-{i:02}.png'; im.save(p);manifest.append(dict(file=p.name,kind=kind,cells=g,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    for i in range(36):
        kind=['clean','small','inverse','shade','tilted','columns'][i%6]
        amount=f'{r.choice([-1,1])*r.randint(100,9999)/100:.2f}'
        lines=[f'Order {r.randint(1000,9999)}',f'Total {amount}','Payment received']
        im=Image.new('L',(600,250),0 if kind=='inverse' else 255);d=ImageDraw.Draw(im)
        fg=255 if kind=='inverse' else (135 if kind=='shade' else 0)
        f=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',12 if kind=='small' else 24)
        for j,line in enumerate(lines):d.text((30,30+j*42),line,fill=fg,font=f)
        if kind=='columns':d.text((340,30),'Reference 771',fill=fg,font=f)
        if kind=='tilted':im=im.rotate(12,expand=True,fillcolor=255,resample=Image.Resampling.BICUBIC)
        p=root/f'text-{i:02}.png';im.save(p);manifest.append(dict(file=p.name,kind=kind,lines=lines,amount=amount,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    for i in range(12):
        im=Image.new('L',(400,300),255)
        if i%3==1: im=Image.fromarray(np.random.default_rng(i+123).integers(0,256,(300,400),dtype=np.uint8))
        if i%3==2:
            d=ImageDraw.Draw(im)
            for y in range(20,290,29):d.line((15,y,385,y),fill=0,width=2)
        p=root/f'negative-{i:02}.png';im.save(p);manifest.append(dict(file=p.name,kind='negative',sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    (root/'manifest.json').write_text(json.dumps(manifest,indent=2))


def run(root,out):
    cv2.setNumThreads(1); records=[]
    for row in json.loads((root/'manifest.json').read_text()):
        path=root/row['file']; assert hashlib.sha256(path.read_bytes()).hexdigest()==row['sha256']
        ctx=load_context(str(path)); result=dict(row)
        for name,module in [('table',tables),('ocr',ocr)]:
            if name=='table' and 'lines' in row or name=='ocr' and 'cells' in row:continue
            t=time.perf_counter();data=module.run(ctx);result[name]=data;result[name+'_ms']=(time.perf_counter()-t)*1000
        records.append(result)
    out.write_text(json.dumps(records,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['generate','run']);p.add_argument('root',type=Path);p.add_argument('arg');a=p.parse_args()
    generate(a.root,a.arg) if a.mode=='generate' else run(a.root,Path(a.arg))
