"""Score observed layout claims against DOM surfaces, including connected groups.

No candidate-specific labels: groups are formed from same-colour DOM rectangles
that physically touch. Region matching is approximate, so unresolved claims
stay ambiguous. Raw labelled decisions expose errors and the recall denominator.
"""
from __future__ import annotations
import math
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"ui"))
from measure import area, iou, center, contains, match_words

def union_area(rects):
    xs=sorted(set(x for b in rects for x in (b[0],b[2])))
    result=0.0
    for lo,hi in zip(xs,xs[1:]):
        intervals=sorted((b[1],b[3]) for b in rects if b[0]<hi and b[2]>lo)
        end=-1
        for a,b in intervals:
            if b>end:
                result+=(hi-lo)*(b-max(a,end))
                end=b
    return result

def groups_for(case):
    rs=case['regions']; groups=[]
    tx=1/case['width'];ty=1/case['height']
    # Same color AND a shared side/positive overlap; a corner alone does not join.
    def joined(a,b):
        if a['rgb']!=b['rgb']:return False
        a,b=a['box'],b['box']
        dx=min(a[2],b[2])-max(a[0],b[0])
        dy=min(a[3],b[3])-max(a[1],b[1])
        return (dx>=-tx and dy>ty) or (dy>=-ty and dx>tx)
    unseen=set(range(len(rs)))
    while unseen:
        todo=[min(unseen)];unseen.remove(todo[0]);idx=[]
        while todo:
            i=todo.pop();idx.append(i)
            added=[j for j in sorted(unseen) if joined(rs[i],rs[j])]
            unseen.difference_update(added);todo.extend(added)
        members=[rs[i] for i in sorted(idx)];boxes=[r['box'] for r in members]
        groups.append({'id':'+'.join(r['id'] for r in members),'members':[r['id'] for r in members],
                       'box':[min(b[0] for b in boxes),min(b[1] for b in boxes),
                              max(b[2] for b in boxes),max(b[3] for b in boxes)],
                       'rgb':members[0]['rgb'],'area':union_area(boxes)})
    return groups

def match_groups(groups,regions):
    options=[]
    for i,g in enumerate(groups):
        for j,r in enumerate(regions):
            if r['background']:continue
            rgb=tuple(bytes.fromhex(r['hex'].lstrip('#')))
            overlap=iou(g['box'],r['bbox']); dist=math.dist(g['rgb'],rgb)
            ratio=r['area_frac']/max(g['area'],1e-9)
            if overlap>=0.65 and dist<=50 and 0.35<=ratio<=1.25:
                options.append((-overlap,dist,abs(1-ratio),i,j))
    matched={};used=set()
    for _,__,___,i,j in sorted(options):
        if i not in matched and j not in used:matched[i]=j;used.add(j)
    return matched

def score(case,payload):
    def data(k):return payload.get(k,{}).get('data') or {}
    ocr=data('ocr');reg=data('regions');layout=data('layout')
    regions=reg.get('regions',[]);lines=ocr.get('line_boxes',[])[:8];links=layout.get('links',[])
    labels=case['labels'];groups=groups_for(case); gm=match_groups(groups,regions)
    lookup={r:i for i,g in enumerate(groups) for r in g['members']}
    rev={j:i for i,j in gm.items()}
    gt_words=[dict(w,label=l['id']) for l in labels for w in l['words']]
    label_by_id={l['id']:l for l in labels}
    wm=match_words(gt_words,ocr.get('word_boxes',[]),case['width'],case['height'])
    confirmed=set();classified=[]
    for link in links:
        text=link['text']; candidates=[l for l in lines if l['text']==text or (len(l['text'])>40 and l['text'][:39]+'…'==text)]
        ri=[i for i,r in enumerate(regions) if not r['background'] and r['name']==link['region'] and r['position']==link['position']]
        status='ambiguous'; ids=[]; evidence='nonunique output'
        if not labels:
            status='wrong'; evidence='no annotated text'
        elif len(candidates)==1 and len(ri)==1:
            ln=candidates[0];box=[ln['x0'],ln['y0'],ln['x1'],ln['y1']]
            # Include DOM words spatially inside the actual line rectangle. A cross-surface
            # assertion needs at least one exact, independently positioned OCR word, but
            # can include corrupted words on another surface.
            covered=[i for i,w in enumerate(gt_words) if contains(box,center(w['box']),(2/case['width'],3/case['height']))]
            ids=list(dict.fromkeys(gt_words[i]['label'] for i in covered))
            gset={lookup.get(label_by_id[id]['region']) for id in ids}
            if len(gset)>1 and len(ids)>1 and any(i in wm for i in covered):
                status='wrong-cross-surface';evidence='line spans annotated labels on different surfaces'
            elif len(gset)==1 and ids:
                # Exact complete label(s), spatially supported, are required for positive recall.
                full=sorted((label_by_id[id] for id in ids),key=lambda l:(l['box'][0],l['box'][1]))
                expected=' '.join(l['text'] for l in full)
                exact=ln['text']==expected and all(i in wm for i,w in enumerate(gt_words) if w['label'] in ids)
                expected_group=next(iter(gset));actual_group=rev.get(ri[0])
                if exact and expected_group is not None and actual_group==expected_group:
                    status='correct';confirmed.update(ids);evidence='literal positioned labels on matched connected surface'
                elif exact and actual_group is not None and expected_group!=actual_group:
                    status='wrong';evidence='literal positioned label, different matched surface'
                else:evidence='incomplete OCR or unmatched surface'
            else:evidence='unresolved spatial label'
        classified.append({'link':link,'class':status,'labels':ids,'evidence':evidence})
    return {'labels_expected':sum(l['region'] is not None for l in labels),
            'valid_label_recall':len(confirmed),'correct_links':sum(c['class']=='correct' for c in classified),
            'wrong_links':sum(c['class'].startswith('wrong') for c in classified),
            'ambiguous_links':sum(c['class']=='ambiguous' for c in classified),
            'total_links':len(links),'matched_groups':len(gm),'groups_expected':len(groups),
            'correct_label_ids':sorted(confirmed),'classifications':classified,
            'group_matches':[{'group':groups[i]['id'],'region':regions[j]} for i,j in gm.items()]}

if __name__=='__main__':
    root=Path(__file__).resolve().parents[1]/'ui'
    manifest=json.loads((root/'manifest.json').read_text())
    for split in ('dev','confirm'):
        obs=[json.loads(line) for line in (root/'observations'/f'{split}-before.jsonl').read_text().splitlines()]
        variants=[json.loads(line) for line in (root/'observations'/f'{split}-candidate.jsonl').read_text().splitlines()]
        cases={c['id']:c for c in manifest['cases']}
        for b,v in zip(obs,variants):
            assert b['id']==v['id']
            if b['id']=='confirm-dashboard-0':
                for r in [b,v]:
                    s=score(cases[r['id']],r['modules'])
                    print(r['id'],json.dumps(s,indent=2))
