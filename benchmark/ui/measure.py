"""Compare actual descriptor facts with frozen browser DOM annotations."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import platform
import statistics
import sys
import time

def center(box):
    return ((box[0]+box[2])/2,(box[1]+box[3])/2)

def area(box):
    return max(0,box[2]-box[0])*max(0,box[3]-box[1])

def iou(a,b):
    overlap=area([max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3])])
    return overlap/max(area(a)+area(b)-overlap,1e-9)

def contains(box,point,extra=(0,0)):
    return box[0]-extra[0]<=point[0]<=box[2]+extra[0] and box[1]-extra[1]<=point[1]<=box[3]+extra[1]

def match_words(expected,actual,w,h):
    options=[]
    for i,e in enumerate(expected):
        for j,a in enumerate(actual):
            if e['text']==a['text'] and contains(e['box'],(a['cx'],a['cy']),(3/w,3/h)):
                x,y=center(e['box'])
                options.append((math.hypot((x-a['cx'])*w,(y-a['cy'])*h),i,j))
    matched={};used=set()
    for _,i,j in sorted(options):
        if i not in matched and j not in used:
            matched[i]=j;used.add(j)
    return matched

def match_regions(expected,actual):
    options=[]
    for i,e in enumerate(expected):
        for j,a in enumerate(actual):
            try:rgb=tuple(bytes.fromhex(a['hex'].lstrip('#')))
            except ValueError:continue
            if len(rgb)!=3:continue
            overlap=iou(e['box'],a['bbox'])
            distance=math.dist(e['rgb'],rgb)
            if overlap>=0.65 and distance<=50:
                options.append((-overlap,distance,i,j))
    matched={};used=set()
    for _,__,i,j in sorted(options):
        if i not in matched and j not in used:
            matched[i]=j;used.add(j)
    return matched

def score(case,payload):
    def data(key):
        record=payload.get(key,{})
        return record.get('data') or {}
    ocr=data('ocr'); reg=data('regions'); layout=data('layout')
    words=ocr.get('word_boxes',[]); regions=reg.get('regions',[]); links=layout.get('links',[])
    gt_labels=case['labels']; gt_regions=case['regions']; width,height=case['width'],case['height']
    gt_words=[dict(w,label=l['id']) for l in gt_labels for w in l['words']]
    wm=match_words(gt_words,words,width,height); rm=match_regions(gt_regions,regions)
    expected_for_region={r['id']:i for i,r in enumerate(gt_regions)}
    matched_label_ids=set(); classifications=[]
    # Link output does not expose a region identifier or box; repeated name/position is ambiguous.
    for link in links:
        text=link['text']
        labels=[l for l in gt_labels if l['text']==text]
        indices=[j for j,r in enumerate(regions) if not r['background'] and r['name']==link['region'] and r['position']==link['position']]
        result='ambiguous';label_id=None
        if len(labels)==1 and len(indices)==1:
            l=labels[0];label_id=l['id']; ref=expected_for_region.get(l['region'])
            if ref is not None and rm.get(ref)==indices[0]:
                result='correct';matched_label_ids.add(label_id)
            elif indices[0] in rm.values() or l['region'] is None:
                result='wrong'
        elif not gt_labels:
            result='wrong'
        elif len(indices)==1:
            # Merged OCR lines containing several exact labels can cross region boundaries.
            lines=[ln for ln in ocr.get('line_boxes',[]) if ln['text']==text or (len(ln['text'])>40 and ln['text'][:39]+'…'==text)]
            if len(lines)==1:
                ln=lines[0]; box=[ln['x0'],ln['y0'],ln['x1'],ln['y1']]
                covered=[l for l in gt_labels if contains(box,center(l['box']),(2/width,4/height))]
                if len(covered)>1:
                    ordered=sorted(covered,key=lambda l:l['box'][0])
                    if ' '.join(l['text'] for l in ordered)==text and len({l['region'] for l in ordered})>1:
                        result='wrong-cross-region'
        classifications.append({'link':link,'classification':result,'label':label_id})
    # Pair geometry: same annotated region, separated by at least 8 pixels on at least one axis.
    # Assess positions only for pairs with independently matched literal OCR words.
    pairs=0;correct_pairs=0;total_pairs=0
    for i,a in enumerate(gt_words):
        for j in range(i+1,len(gt_words)):
            b=gt_words[j]
            if a['label']==b['label']:continue
            la=next(l for l in gt_labels if l['id']==a['label'])
            lb=next(l for l in gt_labels if l['id']==b['label'])
            if la['region']!=lb['region'] or la['region'] is None:continue
            ca,cb=center(a['box']),center(b['box'])
            dx=(cb[0]-ca[0])*width;dy=(cb[1]-ca[1])*height
            axis=0 if abs(dx)>abs(dy) else 1
            delta=(dx,dy)[axis]
            if abs(delta)<8:continue
            total_pairs+=1
            if i not in wm or j not in wm:continue
            pairs+=1
            key=('cx','cy')[axis]
            if (words[wm[j]][key]-words[wm[i]][key])*delta>0:correct_pairs+=1
    return {'words_expected':len(gt_words),'words_exact_position':len(wm),'words_unmatched':len(words)-len(wm),
            'regions_expected':len(gt_regions),'regions_matched':len(rm),'regions_unmatched':len(regions)-len(rm),
            'links_expected':sum(l['region'] is not None for l in gt_labels),
            'links_exact':len(matched_label_ids),'links_wrong':sum(c['classification'].startswith('wrong') for c in classifications),
            'links_ambiguous':sum(c['classification']=='ambiguous' for c in classifications),
            'links_total':len(links),'pairs_expected':total_pairs,'pairs_observed':pairs,'pairs_correct':correct_pairs,
            'classified_links':classifications,
            'unmatched_word_truth':[w for i,w in enumerate(gt_words) if i not in wm],
            'unmatched_word_predictions':[w for j,w in enumerate(words) if j not in wm.values()],
            'region_matches':[{'expected':gt_regions[i]['id'],'observed':regions[j]} for i,j in rm.items()]}

def main():
    p=argparse.ArgumentParser();p.add_argument('--fixtures',type=Path,required=True);p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--split',choices=['dev','confirm'],required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    from blindsight import extract
    import blindsight,cv2,PIL,numpy,pytesseract
    manifest=json.loads(args.manifest.read_text())
    rows=[]
    for case in manifest['cases']:
        if case['split']!=args.split:continue
        source=args.fixtures/(case['id']+'.png')
        assert hashlib.sha256(source.read_bytes()).hexdigest()==case['sha256'],source
        start=time.perf_counter()
        result=extract(str(source),modules=['ocr','regions','colors','structure']).to_json()
        ms=round((time.perf_counter()-start)*1000,2)
        # The public JSON format exposes a module dictionary.
        modules=result['modules']
        if not all(modules.get(x,{}).get('available',False) for x in ('ocr','regions','colors','structure')):
            raise RuntimeError(f"Required module unavailable: {case['id']}")
        metrics=score(case,modules)
        rows.append({'id':case['id'],'kind':case['kind'],'theme':case['theme'],'width':case['width'],'height':case['height'],'font_size':case['font_size'],'ms':ms,**metrics,'modules':modules})
        print(case['id'],{k:v for k,v in metrics.items() if isinstance(v,int)},flush=True)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps({'environment':{'python':platform.python_version(),'opencv':cv2.__version__,'pillow':PIL.__version__,'numpy':numpy.__version__,'tesseract':str(pytesseract.get_tesseract_version()),'blindsight':blindsight.__version__},'rows':rows},indent=2)+'\n')
    keys=[k for k,v in rows[0].items() if isinstance(v,(str,int,float))]
    with args.out.with_suffix('.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=keys);writer.writeheader();writer.writerows({k:r[k] for k in keys} for r in rows)
if __name__=='__main__':main()
