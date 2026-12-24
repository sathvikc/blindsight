"""Non-production, single-process test of an explicit expanded ZXing filter."""
from __future__ import annotations
import argparse
from collections import Counter
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import random
import re
import sys
import time

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import zxingcpp as zx

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from blindsight import extract
from benchmark.retail_keys.probe import bits, expand_body
from benchmark.holdout.synthetic import check_digit, render

SEEDS = {"dev": 91824783, "confirm": 51037628}
BASE = Path(__file__).resolve().parents[2]

def json_write(path, obj):
    path.write_text(json.dumps(obj, indent=2) + "\n")

def prepare(root):
    root.mkdir(parents=True, exist_ok=False)
    rows = []
    # Check exact digit representations against previously exposed retail data.
    prior = set()
    inputs = [BASE/'benchmark/retail_keys/manifest.json',
              BASE/'benchmark/holdout/synthetic-manifest.json',
              BASE/'benchmark/holdout/photo-manifest.json',
              BASE/'benchmark/photos/manifest.csv',
              BASE/'benchmark/codes/first.csv',
              BASE/'benchmark/codes/confirm.csv']
    for p in inputs:
        prior.update(x.zfill(14) for x in re.findall(r'(?<![0-9])[0-9]{8,14}(?![0-9])', p.read_text()))
    generated = set()
    def item(kind, value):
        obj = {"type": kind, "value": value}
        if kind == "UPC-E":
            # Known encoding relationship from generated ground truth, not a
            # replacement for a decoder's reported type or text.
            obj["expanded13"] = '0'+expand_body(value[1:-1])+value[-1]
        return obj
    for split, seed in SEEDS.items():
        rng = random.Random(seed)
        np_rng = np.random.default_rng(seed)
        def fresh(kind):
            while True:
                if kind == "UPC-E":
                    body = ''.join(str(rng.randrange(10)) for _ in range(6))
                    # Ensure canonical zero-suppression case (avoid ambiguous
                    # expansion classes with redundant zeros).
                    if (body[-1] == '3' and body[2] in '012'
                        or body[-1] == '4' and body[3] == '0'
                        or body[-1] in '56789' and body[4] == '0'):
                        continue
                    value = '0'+body+check_digit(expand_body(body))
                else:
                    length = {"EAN-8": 8, "UPC-A": 12, "EAN-13": 13,
                              "QR": 12, "Code 128": 12}[kind]
                    prefix = '5' if kind == 'EAN-13' else '7'
                    body = prefix+''.join(str(rng.randrange(10)) for _ in range(length-2))
                    value = body + check_digit(body)
                keys = {value.zfill(14)}
                if kind == 'UPC-E':
                    keys.add(item(kind,value)['expanded13'].zfill(14))
                if not keys & (generated|prior):
                    generated.update(keys)
                    return item(kind,value)
        def symbol(label, scale=4, height=100, invalid=False):
            kind,value=label['type'],label['value']
            if kind in ('QR','Code 128'):
                fmt=zx.BarcodeFormat.QRCode if kind=='QR' else zx.BarcodeFormat.Code128
                return Image.fromarray(np.asarray(zx.write_barcode_to_image(
                    zx.create_barcode(value,fmt),scale=scale)).copy()).convert('L')
            # UPC-E invalid parity implies a different expanded check digit.
            if kind=='UPC-E' and invalid:
                value=value[:-1]+str((int(value[-1])+1)%10)
            return render(bits(kind,value,invalid),scale,height,quiet=16)
        def frame(im):
            out=Image.new('L',(im.width+48,im.height+48),247)
            out.paste(im,(24,24));return out
        def save(name,group,im,expected,condition,invalid=None):
            file=root/(split+'-'+name+'.png'); im.save(file,compress_level=6)
            rows.append(dict(file=file.name,split=split,group=group,expected=expected,
                condition=condition,invalid=invalid,sha256=hashlib.sha256(file.read_bytes()).hexdigest()))
        for kind in ('EAN-8','UPC-E'):
            for i in range(12):
                label=fresh(kind); case=i%6
                scale=(2,3,4)[i%3];height=(36,72,120)[i//4]
                im=frame(symbol(label,scale,height))
                condition=['clean','rotate','blur','low contrast','resize','local occlusion'][case]
                if case==1: im=im.rotate(11 if split=='dev' else -13,expand=True,fillcolor=247,resample=Image.Resampling.BICUBIC)
                elif case==2: im=im.filter(ImageFilter.GaussianBlur(.75))
                elif case==3: im=im.point(lambda x: 90+int(x*.32))
                elif case==4: im=im.resize((int(im.width*.7),int(im.height*.8)),Image.Resampling.BICUBIC)
                elif case==5:
                    draw=ImageDraw.Draw(im);x=im.width//2;draw.rectangle((x,im.height//2-4,x+8,im.height//2+4),fill=247)
                save(f'{kind}-{i}',kind,im,[label],condition)
        pairs=[('EAN-8','EAN-13'),('UPC-E','UPC-A'),('EAN-8','QR'),
               ('UPC-E','Code 128'),('EAN-8','UPC-E'),('QR','Code 128'),
               ('EAN-13','UPC-A'),('EAN-8','EAN-8')]
        for i,(a,b) in enumerate(pairs):
            first=fresh(a);second=first if i==7 else fresh(b)
            x=symbol(first,3,70);y=symbol(second,4,100)
            im=Image.new('L',(max(x.width,y.width)+60,x.height+y.height+100),247)
            im.paste(x,(20,20)); im.paste(y,(40,x.height+60))
            save(f'mixed-{i}','mixed',im,[first,second],
                 'separate physical repeated' if i==7 else 'mixed independently encoded symbols')
        for kind in ('EAN-8','UPC-E','EAN-13'):
            for i in range(2):
                label=fresh(kind)
                if i==0: im=frame(symbol(label,4,80,invalid=True));cond='wrong checksum/parity'
                else:
                    im=symbol(label,4,80);im=frame(im.crop((0,0,im.width//2,im.height)));cond='truncated symbol'
                save(f'malformed-{kind}-{i}','malformed',im,[],cond,invalid=label)
        for i in range(12):
            im=Image.new('L',(520,260),247)
            draw=ImageDraw.Draw(im);condition=['blank','random bands','grid','noise'][i%4]
            if i%4==1:
                x=15
                while x<im.width-15:
                    w=rng.randint(1,19);draw.rectangle((x,25,x+w,235),fill=rng.randint(0,65));x+=w+rng.randint(1,19)
            elif i%4==2:
                for x in range(5,im.width,rng.randint(9,21)):draw.line((x,0,x,259),fill=50,width=2)
                for y in range(9,im.height,17):draw.line((0,y,519,y),fill=50,width=2)
            elif i%4==3:
                im=Image.fromarray(np_rng.integers(0,256,(260,520),dtype=np.uint8)).filter(ImageFilter.GaussianBlur((i//4)+.5))
            save(f'negative-{i}','negative',im,[],condition)
    json_write(root/'manifest.json',rows)

@contextmanager
def filter_profile(extended):
    original = zx.read_barcodes
    if extended:
        def widened(image,**kwargs):
            assert list(kwargs["formats"])==[zx.BarcodeFormat.QRCode,zx.BarcodeFormat.EAN13,zx.BarcodeFormat.Code128]
            kwargs["formats"]=list(kwargs["formats"])+[zx.BarcodeFormat.EAN8,zx.BarcodeFormat.UPCE]
            return original(image,**kwargs)
        zx.read_barcodes=widened
    try: yield
    finally: zx.read_barcodes=original

def accepted(label):
    kind,value=label['type'],label['value']
    alternatives=[(kind,value)]
    if kind=='UPC-A':alternatives.append(('EAN-13','0'+value))
    if kind=='UPC-E':alternatives.append((kind,label['expanded13']))
    return alternatives

def score(expected,raw):
    values=Counter((x['type'],x['value']) for x in raw['codes'])
    matches=0
    for label in expected:
        for key in accepted(label):
            if values[key]:
                values[key]-=1;matches+=1;break
    exact=Counter((x['type'],x['value']) for x in expected)
    read=Counter((x['type'],x['value']) for x in raw['codes'])
    return dict(expected=len(expected),strict_hits=sum((exact&read).values()),
        representation_hits=matches,unexpected=sum(values.values()))

def measure(root,out,split):
    cv2.setNumThreads(1)
    rows=json.loads((root/'manifest.json').read_text())
    results=[]
    for row in rows:
        if row['split']!=split:continue
        path=root/row['file'];assert hashlib.sha256(path.read_bytes()).hexdigest()==row['sha256']
        pair={}
        for extended in (False,True):
            samples=[]
            for _ in range(2):
                start=time.perf_counter()
                with filter_profile(extended):
                    desc=extract(path,modules=['codes'],codes_backend='zxing').to_json()
                if isinstance(desc,str):desc=json.loads(desc)
                data=desc['modules']['codes']['data'];samples.append((data,round((time.perf_counter()-start)*1000,3)))
            if samples[0][0]!=samples[1][0]:
                raise AssertionError(f"unstable codes: {row['file']} {extended}")
            raw=samples[0][0]
            pair['extended' if extended else 'default']={'raw':raw,'score':score(row['expected'],raw),'wall_ms':[s[1] for s in samples]}
        results.append({'file':row['file'],'group':row['group'],**pair})
    json_write(out,results)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['prepare','dev','confirm'])
    parser.add_argument('root',type=Path)
    parser.add_argument('out',type=Path,nargs='?')
    a=parser.parse_args()
    if a.action=='prepare':prepare(a.root)
    else:measure(a.root,a.out,a.action)
