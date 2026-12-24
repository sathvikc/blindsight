"""Freeze independent, deterministic retail-code stress cases; do not decode them."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

# Standard EAN module patterns, expressed directly instead of asking any reader
# or writer library to create our ground truth. R and G are derived from L.
L = ('0001101','0011001','0010011','0111101','0100011','0110001','0101111','0111011','0110111','0001011')
G = tuple(''.join('1' if x == '0' else '0' for x in s[::-1]) for s in L)
R = tuple(''.join('1' if x == '0' else '0' for x in s) for s in L)
PARITY = ('LLLLLL','LLGLGG','LLGGLG','LLGGGL','LGLLGG','LGGLLG','LGGGLL','LGLGLG','LGLGGL','LGGLGL')
SEED = 6735602841


def check_digit(body: str) -> str:
    return str(-sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(body))) % 10)


def modules(kind: str, value: str, damage: str = '') -> str:
    full = '0' + value if kind == 'UPC-A' else value
    assert len(full) == 13 and full[-1] == check_digit(full[:-1])
    parity = PARITY[int(full[0])]
    if damage == 'parity':
        # No valid EAN first digit has exactly one G in its left half.
        parity = 'GLLLLL'
    if damage == 'checksum':
        full = full[:-1] + str((int(full[-1])+1) % 10)
    left = ''.join((G if p == 'G' else L)[int(d)] for d, p in zip(full[1:7], parity))
    bits = '101' + left + '01010' + ''.join(R[int(d)] for d in full[7:]) + '101'
    assert len(bits) == 95
    if damage == 'guard':
        bits = bits[:45] + '00000' + bits[50:]
    if damage == 'truncated':
        bits = bits[:74]
    return bits


def render(bits: str, scale: int, height: int, quiet: int = 12) -> Image.Image:
    image = Image.new('L', ((len(bits) + 2*quiet)*scale, height), 247)
    draw = ImageDraw.Draw(image)
    for j, bit in enumerate(bits):
        if bit == '1':
            x = (quiet+j)*scale
            draw.rectangle((x, 0, x+scale-1, height-1), fill=15)
    return image


def generate(root: Path) -> list[dict]:
    root.mkdir(parents=True, exist_ok=False)
    rng = random.Random(SEED)
    manifest = []
    seen = set()

    def fresh(kind: str) -> str:
        while True:
            n = 11 if kind == 'UPC-A' else 12
            body = str(rng.randrange(0 if kind == 'UPC-A' else 10**(n-1), 10**n)).zfill(n)
            if kind == 'EAN-13' and body.startswith(('978', '979')):
                continue  # ISBN representation is a different format policy.
            value = body + check_digit(body)
            canonical = value.zfill(14)
            if canonical not in seen:
                seen.add(canonical)
                return value

    def save(name, group, image, expected, note=''):
        path = root / (name + '.png')
        image.save(path, compress_level=6)
        manifest.append({'file': path.name, 'group': group, 'expected': expected,
                         'note': note, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})

    def padded(symbol, margin=18):
        image = Image.new('L', (symbol.width+2*margin, symbol.height+2*margin), 247)
        image.paste(symbol, (margin, margin))
        return image

    for kind in ('EAN-13', 'UPC-A'):
        tag = kind.replace('-', '').lower()
        for i in range(42):
            value = fresh(kind)
            # 7 heights * 6 independent payloads; 2-, 3-, 4-pixel module widths.
            height = (4, 7, 12, 24, 48, 96, 160)[i//6]
            scale = (2, 3, 4)[i%3]
            im = padded(render(modules(kind, value), scale, height))
            if i%6 == 3:
                im = im.transpose(Image.Transpose.ROTATE_90)
            elif i%6 == 4:
                im = im.rotate(7, expand=True, fillcolor=247, resample=Image.Resampling.BICUBIC)
            elif i%6 == 5:
                im = im.filter(ImageFilter.GaussianBlur(0.65))
            save(f'{tag}-single-{i:02}', 'thin_single' if height <= 12 else 'single', im,
                 [[kind,value]], f'bar_height={height}; module_width={scale}')

        for i in range(20):
            value = fresh(kind)
            other = fresh(kind)
            scale = (2, 3, 4)[i%3]
            main = render(modules(kind,value), scale, 80)
            band_height = (4,5,7,10,16)[i%5]
            mutation = ('checksum','parity','guard','truncated')[i//5]
            band = render(modules(kind,other,mutation), scale, band_height)
            im = Image.new('L', (main.width+36, main.height+band.height+64), 247)
            im.paste(main, (18,18)); im.paste(band, (18,main.height+36))
            if i%2: im = im.transpose(Image.Transpose.ROTATE_180)
            save(f'{tag}-damaged-band-{i:02}', 'positive_with_invalid_band', im, [[kind,value]],
                 f'invalid {mutation} secondary strip; bar_height={band_height}; module_width={scale}')

        for i in range(12):
            first, second = fresh(kind), fresh(kind)
            scale = (2,3,4)[i%3]
            a, b = render(modules(kind,first), scale, 80), render(modules(kind,second), scale, (5,12,30,90)[i//3])
            im = Image.new('L', (a.width+36,a.height+b.height+64),247)
            im.paste(a,(18,18)); im.paste(b,(18,a.height+36))
            save(f'{tag}-two-{i:02}', 'two_valid', im, [[kind,first],[kind,second]],
                 'Both symbols have valid guards, parity and checksums; one can be thin.')

        for i in range(16):
            value = fresh(kind)
            mutation = ('checksum','parity','guard','truncated')[i//4]
            symbol = render(modules(kind,value,mutation), (2,3,4,5)[i%4], (5,12,32,80)[i%4])
            save(f'{tag}-negative-{i:02}', 'invalid_retail', padded(symbol), [],
                 f'No intentionally encoded valid retail symbol; mutation={mutation}')
    (root / 'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf-8')
    return manifest


def validate_nonoverlap(rows: list[dict], prior_root: Path):
    previous = set()
    for path in (prior_root/'benchmark/photos/manifest.csv', prior_root/'benchmark/codes/first.csv', prior_root/'benchmark/codes/confirm.csv'):
        with path.open(newline='', encoding='utf-8') as f:
            for row in csv.DictReader(f):
                values = [row['expected_value']] if 'expected_value' in row else [v for _,v in json.loads(row['expected'])]
                previous.update(v.zfill(14) for v in values if v.isdigit())
    actual = [v.zfill(14) for r in rows for _,v in r['expected']]
    assert len(actual) == len(set(actual)), 'duplicate synthetic labels'
    assert not set(actual) & previous, 'prior benchmark payload overlap'


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('--prior-root', type=Path, default=Path(__file__).resolve().parents[2])
    args = p.parse_args()
    rows = generate(args.output)
    validate_nonoverlap(rows, args.prior_root)
    print(len(rows), hashlib.sha256((args.output/'manifest.json').read_bytes()).hexdigest())
