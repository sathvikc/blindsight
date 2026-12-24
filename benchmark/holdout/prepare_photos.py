"""Prepare metadata-free RGB derivatives of pinned CC0 grocery photographs.

No decoder is imported or invoked. The visual transcription is from all 54
barcode-named candidate photos, before any Blindsight holdout output exists.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import subprocess
from pathlib import Path

from PIL import Image

PIN = '34cea82c9810d1be15ccfb01126a36ae146587e9'
# Read the printed digits on numbered contact sheets (zoomed unclear spots).
# None is the third view of an already represented product; digits were blurred.
VISUAL = (
 '016000125421','016000149458','016571952679','018627115656','021130070114','021130109494',
 '021130110421','021130306985','021130322312','021130338405','021130465101','02289106',
 '028400070980','028400183833','028400798372','030000579961','031146262571','034856822653',
 '038000222559','038000492761','040000579816','041192102233','041449001104','041501519455',
 '044000058395','044000060114','046000811512','048564002030','049000061017','049000061017',
 None,'050000322909','070847012474','072554001543','072554276569','073141152426',
 '073202892018','075278905630','076410906102','079893116563','079893124858','079893162492',
 '084114901903','192699000864','602652270291','602652276958','742365264757','747479000604',
 '747479000604','760295004212','810220830543','817946020807','850023192059','884912006813',
)
EXTRA_VISIBLE = {1,2,4,6,7,9,10,13,14,15,17,18,19,21,23,26,27,28,29,30,33,34,35,37,40,43,45,51,53}


def git(repo, *args):
    return subprocess.check_output(['git','-C',str(repo),*args], text=True)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check_digit(body):
    return str(-sum(int(d)*(3 if i%2==0 else 1) for i,d in enumerate(reversed(body)))%10)


def prepare(dataset, output, previous):
    if git(dataset,'rev-parse','HEAD').strip() != PIN:
        raise ValueError('Wrong Keetly dataset revision')
    rows = list(csv.DictReader(io.StringIO(git(dataset,'show','HEAD:keetly_core_65.csv'))))
    if len(rows) != 65 or any(r['provenance'] != 'own-photography' for r in rows):
        raise ValueError('Wrong source subset')
    source = {r['Barcode']:r for r in rows}
    tree = {}
    for line in git(dataset,'ls-tree','-r','HEAD','product').splitlines():
        meta,path = line.split('\t',1)
        bits = path.split('/')
        if len(bits)==3 and bits[1] in source and 'barcode' in bits[2].lower():
            tree[path] = meta.split()[2]
    candidates = sorted(tree)
    if len(candidates) != len(VISUAL) or len({p.split('/')[1] for p in candidates}) != 51:
        raise ValueError('Candidate set changed')
    with (previous/'benchmark/photos/manifest.csv').open(newline='',encoding='utf-8') as f:
        prior=list(csv.DictReader(f))
    prior_hash={r['sha256'] for r in prior}
    prior_value={r['expected_value'].zfill(14) for r in prior}
    for filename in ('first.csv','confirm.csv'):
        with (previous/'benchmark/codes'/filename).open(newline='',encoding='utf-8') as f:
            for row in csv.DictReader(f):
                prior_value.update(v.zfill(14) for _,v in json.loads(row['expected']) if v.isdigit())
    output.mkdir(parents=True,exist_ok=False)
    seen, hashes, pixel_hashes = set(), set(), set()
    selection, manifest = [], []
    for i,(name,visible) in enumerate(zip(candidates,VISUAL)):
        value = name.split('/')[1]; row = source[value]
        path = dataset/name
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(dataset.resolve()):
            raise ValueError('Missing/unsafe source image')
        raw=path.read_bytes(); digest=sha(raw)
        if hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()!=tree[name]:
            raise ValueError('Source blob mismatch')
        if digest in prior_hash or digest in hashes:
            raise ValueError('Source image overlaps prior/candidate corpus')
        hashes.add(digest)
        if value in seen:
            selection.append({'source_file':name,'source_sha256':digest,'source_value':value,
                              'visual_transcription':visible or '', 'included':False,
                              'reason':'duplicate product; first lexicographic readable view retained'})
            continue
        if visible != value:
            raise ValueError('Visual transcription disagrees with source label')
        kind=row['barcode_format']; canonical=row['upca_expansion'] or value
        if kind not in ('UPC-A','UPC-E') or len(canonical)!=12 or canonical[-1]!=check_digit(canonical[:-1]):
            raise ValueError('Unexpected or invalid printed code')
        if canonical.zfill(14) in prior_value or value.zfill(14) in prior_value:
            raise ValueError('Prior benchmark payload overlap')
        seen.add(value)
        with Image.open(io.BytesIO(raw)) as original:
            # Only the presence of the GPS tag is recorded in aggregate outside
            # this manifest, never its value. No EXIF access here. Match current
            # ImageContext's raw encoded-frame RGB conversion, not auto-rotation.
            source_rgb=original.convert('RGB')
            pixels=source_rgb.tobytes(); size=source_rgb.size
            clean=Image.frombytes('RGB',size,pixels)
            pixel_digest=sha(pixels)
            if pixel_digest in pixel_hashes:
                raise ValueError('Duplicate decoded pixels')
            pixel_hashes.add(pixel_digest)
            output_name=f'photo-{i:02}.png'
            out=output/output_name; clean.save(out,compress_level=6)
        with Image.open(out) as restored:
            if restored.mode!='RGB' or restored.size!=size or restored.tobytes()!=pixels or restored.info:
                raise ValueError('Derivative changed pixels or contains metadata')
        selection.append({'source_file':name,'source_sha256':digest,'source_value':value,
                          'visual_transcription':visible,'included':True,
                          'reason':'first lexicographic readable target view'})
        manifest.append({'file':output_name,'group':'real_upca' if kind=='UPC-A' else 'real_upce',
                         'expected':[[kind,value]],'source_file':name,'source_sha256':digest,
                         'rgb_sha256':pixel_digest,'width':size[0],'height':size[1],
                         'extra_symbol_noticed':i in EXTRA_VISIBLE,'sha256':sha(out.read_bytes())})
    if len(manifest)!=51 or len(seen)!=51:
        raise ValueError('Unexpected selected count')
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    (output/'selection.json').write_text(json.dumps(selection,indent=2)+'\n',encoding='utf-8')
    print(len(manifest),sha((output/'manifest.json').read_bytes()),sha((output/'selection.json').read_bytes()))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('dataset',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--prior-root',type=Path,default=Path(__file__).resolve().parents[2])
    a=p.parse_args();prepare(a.dataset,a.output,a.prior_root)
