"""Verify exact coordinate declarations and visual parity against frozen truth."""
import gzip,json,statistics,sys
from pathlib import Path
root=Path(sys.argv[1])
def receipts(name):
    p=root/(name+'.jsonl')
    fh=p.open() if p.exists() else gzip.open(root/(name+'.jsonl.gz'),'rt')
    with fh:return {r['id']:r for r in map(json.loads,fh)}
rows=json.load(open(root/'manifest.json'));b=receipts('baseline');c=receipts('candidate')
assert set(b)==set(c)=={r['id'] for r in rows}
transforms={1:"identity",2:"mirror-horizontal",3:"rotate-180",4:"mirror-vertical",5:"transpose",6:"rotate-90-clockwise",7:"transverse",8:"rotate-90-counterclockwise"}
diffs=[];real_bad=[]
for r in rows:
    n=r['id'];old=b[n];new=c[n];code=r['code'];valid=code in range(1,9)
    assert old['pixel_hash']==new['pixel_hash']==r['frame_sha256'],n
    assert old['frame_size']==new['frame_size']==r['frame_size'],n
    assert old['modules']==new['modules'],n
    assert old['image_view']==new['image_view'],n
    assert old['exif']['other_metadata_hash']==new['exif']['other_metadata_hash'],n
    assert old['crop_modules']==new['crop_modules']==new['crop_reference_modules']==old['crop_reference_modules'],n
    assert new['crop']['box_pixels']==old['crop']['box_pixels']==r['crop_box'],n
    assert new['crop']['original_width']==r['frame_size'][0] and new['crop']['original_height']==r['frame_size'][1],n
    assert old['crop_size']==new['crop_size']==[r['crop_box'][2]-r['crop_box'][0],r['crop_box'][3]-r['crop_box'][1]],n
    applied=r['frame']=='display'
    assert new['crop']['exif_applied']==applied,n
    assert new['crop']['coordinate_frame']==('crop-local-display' if applied else 'crop-local-encoded'),n
    if code is None:
        assert new['source_orientation'] is None and not new['reduced_notice'],n
        assert old['json_hash']==new['json_hash'] and old['text_hash']==new['text_hash'],n
    else:
        expected=dict(code=code,valid=valid,transform=transforms.get(code),encoded_size=r['encoded_size'],display_size=r['display_size'],decoded_size=r['frame_size'],coordinate_frame='display-image-normalized' if applied else 'encoded-image-normalized',exif_applied=applied)
        assert new['source_orientation']==new['crop_orientation']==new['reduced_orientation']==expected,n
        assert new['reduced_notice'],n
    if valid:
        w,h=r['display_size'];aspect='portrait' if h>w else 'landscape' if w>h else 'square'
        assert new['exif']['orientation']==aspect,n
        bad=old['exif']['orientation']!=aspect
        if bad and r['kind']=='published-oriented-photo':real_bad.append(n)
    else:
        assert new['exif']['orientation'] is None,n
        bad=old['exif']['orientation'] is not None
    diffs.append(dict(id=n,kind=r['kind'],family=r['family'],old_aspect_wrong=bad,old_crop_frame_wrong=applied and not old['crop']['exif_applied'],new_frame=new['source_orientation'],visual_modules_equal=True,baseline_seconds=old['seconds'],candidate_seconds=new['seconds']))
assert len(real_bad)>=4
print(json.dumps(dict(rows=diffs,old_published_photo_aspect_failures=real_bad,native_aspect_failures=sum(d['old_aspect_wrong'] for d in diffs if d['kind']=='camera-sample'),old_decoder_tiff_frame_failures=sum(d['old_crop_frame_wrong'] for d in diffs),candidate_metadata_failures=0,all_pixel_crop_module_checks=len(rows),observed_median_baseline_seconds=statistics.median(x['seconds'] for x in b.values()),observed_median_candidate_seconds=statistics.median(x['seconds'] for x in c.values())),indent=2))
