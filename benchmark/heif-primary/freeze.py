"""Freeze selected lawful inputs and an independent wrapper's primary pixels."""
import hashlib,json,subprocess,sys,tempfile
from pathlib import Path
from PIL import Image
import numpy as np
root,out=map(Path,sys.argv[1:3]);images=root/'images'
H=lambda b:hashlib.sha256(b).hexdigest()
actual=[('sewing-threads.heic','HEIC Digital','Samsung Galaxy A32'),('soundboard.heic','HEIC Digital','Samsung Galaxy A32'),('classic-car.heic','Marc (Brottdog)','iPhone 12 Pro'),('old-safe-wall.heic','Marc (Brottdog)','iPhone 12 Pro'),('flower-iphone11.heic','Tom R Baker','iPhone 11 family')]
names=('basic-8bit-srgb.heic','generic-mif1-brand.heif','grid-12mp-512px-tiles.heic','thumbnail-embedded.heic','multi-image-burst.heic','image-sequence.heics','alpha-transparency.heic','depth-map.heic','display-p3-10bit.heic','hdr-pq-10bit-bt2020.heic','exif-gps-date.heic','broken-truncated.heic','broken-ftyp.heic','jpeg-with-heic-extension.heic','heic-with-jpg-extension.jpg',*[f'orientation-{i}.heic' for i in range(1,9)])
manifest=json.load(open(root/'manifest-upstream.json'))['files']
rows=[]
for name,credit,device in actual:
    if name.startswith('flower'):
        url='https://raw.githubusercontent.com/ianare/exif-samples/5332a9cf0220e9c6c93f88a187daa90808051e10/heic/IMG_5195.HEIC'
        source='https://github.com/ianare/exif-samples/pull/6';rights='CC BY-SA 4.0 https://creativecommons.org/licenses/by-sa/4.0/'
    else:
        url='https://heic.digital/download-sample/'+name;source='https://heic.digital/samples/';rights='Published permission for testing/development including commercial software; no image redistribution here'
    rows.append(dict(file=name,origin='actual-camera',source=source,asset_url=url,rights=rights,credit=credit,device_family=device,kind='camera'))
for n in names:
    u=manifest[n];row=dict(file=n,origin='published-control',source='https://heic.fyi/heic-sample-files',asset_url='https://heic.fyi'+u['url'],rights='CC0 1.0 https://creativecommons.org/publicdomain/zero/1.0/',credit='heic.fyi')
    kind='malformed' if n.startswith('broken-') else 'mislabel' if n in ('jpeg-with-heic-extension.heic','heic-with-jpg-extension.jpg') else 'collection' if n in ('multi-image-burst.heic','image-sequence.heics') else 'single'
    row.update(kind=kind,upstream_sha256=u['sha256'],declared_stored=[u.get('stored_width'),u.get('stored_height')],declared_decoded=[u.get('width'),u.get('height')],declared_depth=u.get('bit_depth'),features=u.get('features',[]))
    if n.startswith('orientation-'):row['declared_orientation']=int(n.split('-')[1].split('.')[0])
    if n=='multi-image-burst.heic':row.update(expected_primary_index=2,expected_top_count=4)
    rows.append(row)
rows.append(dict(file='local-primary-second.heic',origin='literal-control',source='Generated three flat images; second green image primary',rights='MIT benchmark code',kind='collection',expected_primary_index=1,expected_top_count=3,declared_decoded=[64,48],primary_rgb=[10,240,10]))
# Output only hashes and dimensions, not source metadata or raw image pixels.
with tempfile.TemporaryDirectory() as tmp:
    for row in rows:
        p=images/row['file'];b=p.read_bytes();row.update(sha256=H(b),bytes=len(b))
        if 'upstream_sha256' in row:assert row['sha256']==row['upstream_sha256']
        ref=Path(tmp)/'ref.png'
        cmd=['magick','-limit','thread','1','-limit','memory','256MiB','-limit','map','512MiB','-define','heic:primary-image=true',str(p),'+profile','*','-depth','8','PNG32:'+str(ref)]
        proc=subprocess.run(cmd,capture_output=True,timeout=60)
        if not proc.returncode and ref.exists():
            with Image.open(ref) as im:
                a=np.asarray(im.convert('RGBA'));row.update(reference_size=list(im.size),reference_rgba_sha256=H(a.tobytes()),reference_alpha_sha256=H(a[:,:,3].tobytes()))
                if 'primary_rgb' in row:row['reference_primary_mean_rgb']=a[:,:,:3].mean(axis=(0,1)).round(3).tolist()
            ref.unlink()
        else:
            row['reference_refused']=True
        row['reference_diagnostic']=bool(proc.stderr)
out.write_text(json.dumps(rows,indent=2)+'\n');print(len(rows),H(out.read_bytes()))
