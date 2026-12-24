"""Local-only representation probe. Never interprets a numeric payload as product identity."""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import importlib.metadata
import json
from pathlib import Path
import random
import statistics
import sys
import time

import cv2
import numpy as np
from PIL import Image, ImageFilter
import zxingcpp as zx

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from blindsight import extract
from benchmark.holdout.synthetic import L, G, R, check_digit, modules, render

# UPC-E number system 0: the parity combination encodes the full UPC-A
# check digit. These are module rules, not a decoder output.
UPC_E_PARITY = ('GGGLLL', 'GGLGLL', 'GGLLGL', 'GGLLLG', 'GLGGLL',
                'GLLGGL', 'GLLLGG', 'GLGLGL', 'GLGLLG', 'GLLGLG')
SEED = 23841906

def key(code: dict) -> str | None:
    """A comparison string for selected complete, typed EAN/UPC readings.
    No type guessing, repair, UPC-E expansion or global-assignment claim.
    """
    value = code.get("value")
    length = {"EAN-8": 8, "UPC-A": 12, "EAN-13": 13}.get(code.get("type"))
    if (not length or not isinstance(value, str) or len(value) != length
        or any(c not in "0123456789" for c in value) or "bytes_base64" in code):
        return None
    if value[-1] != check_digit(value[:-1]):
        return None
    return value.zfill(14)

def expand_body(six):
    """Construct the corresponding eleven-digit number system-0 body for fixtures only."""
    a,b,c,d,e,f = six
    if f in '012':
        return '0'+a+b+f+'0000'+c+d+e
    if f == '3':
        return '0'+a+b+c+'00000'+d+e
    if f == '4':
        return '0'+a+b+c+d+'00000'+e
    return '0'+a+b+c+d+e+'0000'+f

def bits(kind, value, invalid=False):
    if kind == 'UPC-E':
        parity = UPC_E_PARITY[int(value[-1])]
        return '101'+''.join((G if p=='G' else L)[int(d)] for d,p in zip(value[1:-1],parity))+'010101'
    if kind == 'EAN-8':
        if invalid:
            value = value[:-1]+str((int(value[-1])+1)%10)
        return '101'+''.join(L[int(d)] for d in value[:4])+'01010'+''.join(R[int(d)] for d in value[4:])+'101'
    return modules(kind,value,'checksum' if invalid else '')

def prepare(root):
    root.mkdir(parents=True,exist_ok=False)
    rng = random.Random(SEED)
    rows = []
    labels = []
    def fresh(n,prefix=''):
        body = prefix+''.join(str(rng.randrange(10)) for _ in range(n-1-len(prefix)))
        return body+check_digit(body)
    def item(kind,value):
        return {'type':kind,'value':value}
    def image(kind,value,invalid=False,scale=4,height=130):
        return render(bits(kind,value,invalid),scale,height,quiet=16)
    def write(name,group,im,expected,**other):
        file=root/(name+'.png')
        im.save(file,compress_level=6)
        rows.append(dict(file=file.name,group=group,expected=expected,
                         sha256=hashlib.sha256(file.read_bytes()).hexdigest(),**other))
    def framed(im):
        out=Image.new('L',(im.width+40,im.height+40),247)
        out.paste(im,(20,20))
        return out
    for kind,n,prefix in [('UPC-A',12,''),('EAN-13',13,'7'),('EAN-13',13,'0'),('EAN-8',8,'3')]:
        group=kind+('-zero' if prefix=='0' else '')
        for i in range(5):
            value=fresh(n,prefix)
            labels.append(item(kind,value))
            im=framed(image(kind,value,scale=(3,4,5)[i%3],height=130))
            # simple transformations, not independent photographs
            if i==3:
                im=im.transpose(Image.Transpose.ROTATE_90)
            elif i==4:
                im=im.filter(ImageFilter.GaussianBlur(.8))
            write(f'{group}-{i}',group,im,[item(kind,value)])
    for i, six in enumerate(('648290','539623','472184','386715')):
        body=expand_body(six)
        value='0'+six+check_digit(body)
        write(f'upce-{i}','UPC-E',framed(image('UPC-E',value)),[item('UPC-E',value)],
              equivalent_full=body+value[-1])
    # Distinct physical copies with identical content and mixed typed numeric
    # content; never deduplicate detection as part of comparison.
    for i,(kind,other) in enumerate((('UPC-A','EAN-13'),('EAN-13','EAN-8'),('UPC-A','UPC-A'))):
        a=fresh(12 if kind=='UPC-A' else 13)
        b=a if i==2 else fresh(13 if other=='EAN-13' else 8, '7' if other=='EAN-13' else '3')
        x=image(kind,a);y=image(other,b)
        out=Image.new('L',(max(x.width,y.width)+40,x.height+y.height+80),247)
        out.paste(x,(20,20));out.paste(y,(20,x.height+60))
        write(f'multiple-{i}','multiple',out,[item(kind,a),item(other,b)])
    for kind,n,prefix in [('UPC-A',12,''),('EAN-13',13,'8'),('EAN-8',8,'3')]:
        value=fresh(n,prefix)
        write(f'invalid-{kind}','invalid_checksum',framed(image(kind,value,True)),[],
              intended_invalid=value[:-1]+str((int(value[-1])+1)%10))
    # Use ZXing writer ONLY for the nonretail controls; these do not provide
    # independent evidence of ZXing reading its own symbologies.
    for format_,kind in [(zx.BarcodeFormat.QRCode,'QR'),(zx.BarcodeFormat.Code128,'Code 128')]:
        value=fresh(12)
        symbol=zx.create_barcode(value,format_)
        im=Image.fromarray(np.asarray(zx.write_barcode_to_image(symbol,scale=4)).copy()).convert('L')
        write(f'numeric-{kind}','nonretail',framed(im),[item(kind,value)],generator='ZXing writer')
    write('blank','negative',Image.new('L',(520,200),247),[])
    (root/'manifest.json').write_text(json.dumps(rows,indent=2)+'\n')
    # Direct consumer normalization cases: fixed labels independent of detector
    # behavior, including restricted/local identifiers and nonretail numerics.
    a=labels[0]['value']; b=labels[5]['value']; e8=labels[15]['value']
    direct=[(item('UPC-A',a),a.zfill(14)),(item('EAN-13','0'+a),a.zfill(14)),
            (item('EAN-13',b),b.zfill(14)),(item('EAN-8',e8),e8.zfill(14)),
            (item('UPC-A','0'+a),None),(item('EAN-13',a),None),
            (item('UPC-A',a[:-1]+str((int(a[-1])+1)%10)),None),
            (item('UPC-A',' '+a),None),(item('UPC-A',''.join(chr(0xff10+int(d)) for d in a)),None),
            (item('barcode',a),None),(item('QR',a),None),(item('Code 128',a),None),
            (item('UPC-E',rows[20]['expected'][0]['value']),None),
            (item('UPC-E','0'+rows[20]['equivalent_full']),None),
            (dict(item('UPC-A',a),bytes_base64='AA=='),None),
            (item('EAN-8',''),None),(item('EAN-13',a+'12'),None)]
    for kind,n,prefix in [('EAN-13',13,'02'),('EAN-13',13,'21'),('EAN-8',8,'2')]:
        value=fresh(n,prefix)
        direct.append((item(kind,value),value.zfill(14))) # comparison only, not GTIN verification
    (root/'comparison.json').write_text(json.dumps(direct,indent=2)+'\n')
    return rows

def run(root,out):
    rows=json.loads((root/'manifest.json').read_text())
    direct=json.loads((root/'comparison.json').read_text())
    for code,expected in direct:
        assert key(code)==expected,(code,key(code),expected)
    results=[]
    cv2.setNumThreads(1)
    for row in rows:
        path=root/row['file']
        assert hashlib.sha256(path.read_bytes()).hexdigest()==row['sha256']
        for backend in ['opencv','zxing']:
            samples=[]
            for i in range(4):
                start=time.perf_counter()
                d=extract(path,modules=['codes'],codes_backend=backend).to_json()
                elapsed=(time.perf_counter()-start)*1000
                # to_json returns a dict in this version
                if isinstance(d,str): d=json.loads(d)
                data=d['modules']['codes']['data']
                samples.append((data,elapsed))
            first=samples[0][0]
            assert all(s[0]==first for s in samples)
            expected=Counter((c['type'],c['value']) for c in row['expected'])
            got=Counter((c['type'],c['value']) for c in first['codes'])
            ek=Counter(k for c in row['expected'] if (k:=key(c)) is not None)
            gk=Counter(k for c in first['codes'] if (k:=key(c)) is not None)
            results.append(dict(file=row['file'],group=row['group'],backend=backend,raw=first,
                                strict_hits=sum((expected&got).values()),strict_expected=sum(expected.values()),
                                strict_extra=sum((got-expected).values()),key_hits=sum((ek&gk).values()),
                                key_expected=sum(ek.values()),key_extra=sum((gk-ek).values()),
                                median_ms=round(statistics.median(s[1] for s in samples[1:]),3)))
    obj=dict(versions={p:importlib.metadata.version(p) for p in ['numpy','pillow','opencv-python','zxing-cpp']},results=results,direct_cases=len(direct))
    out.write_text(json.dumps(obj,indent=2)+'\n')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['prepare','measure'])
    parser.add_argument('root',type=Path)
    parser.add_argument('out',type=Path,nargs='?')
    args=parser.parse_args()
    if args.action=='prepare': prepare(args.root)
    else: run(args.root,args.out)
