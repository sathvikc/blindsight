"""Compare geometry and literal OCR against frozen artist ground truth."""
from __future__ import annotations
import itertools, math
def norm(t): return str(t).replace('−','-')
def area(b): return max(0,b[2]-b[0])*max(0,b[3]-b[1])
def iou(a,b):
    i=area([max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3])])
    return i/max(area(a)+area(b)-i,1e-12)
def score(c,modules):
    o=modules['ocr']['data']; r=modules['regions']['data']
    labels=c['text']; bars=c['bars']; regions=r['regions']
    words=o.get('word_boxes',[])
    word_pairs=[]
    for i,t in enumerate(labels):
        b=t['box']; cx=(b[0]+b[2])/2;cy=(b[1]+b[3])/2
        for j,w in enumerate(words):
            if norm(t['text'])==norm(w['text']) and b[0]-.012<=w['cx']<=b[2]+.012 and b[1]-.012<=w['cy']<=b[3]+.012:
                word_pairs.append((math.hypot(w['cx']-cx,w['cy']-cy),i,j))
    usedt=set();usedw=set()
    for _,i,j in sorted(word_pairs):
        if i not in usedt and j not in usedw:usedt.add(i);usedw.add(j)
    pairs=[]
    for i,b in enumerate(bars):
        for j,p in enumerate(regions):
            if p['background']:continue
            overlap=iou(b['box'],p['bbox']); color=tuple(int(p['hex'][k:k+2],16) for k in (1,3,5))
            distance=math.dist(b['rgb'],color)
            if overlap>=.65 and distance<=50:
                pairs.append((-overlap,distance,i,j))
    mapping={}; usedbars=set()
    for _,__,i,j in sorted(pairs):
        if i not in usedbars and j not in mapping: mapping[j]=i;usedbars.add(i)
    def edge(orient,b): return b[3] if orient=='vertical' else b[0]
    def extent(orient,b): return b[3]-b[1] if orient=='vertical' else b[2]-b[0]
    groups=[]; seen_rank=set(); correct_rank=set()
    for orient, key, span, length in [('vertical','baseline_groups',('x0','x1'),'height_frac'),('horizontal','left_edge_groups',('y0','y1'),'width_frac')]:
        for gi,g in enumerate(r[key]):
            items=[]
            for e in g['elements']:
                axis=0 if orient=='vertical' else 1
                found=[j for j,p in enumerate(regions)
                       if p['name']==e['name']
                       and abs(p['bbox'][axis]-e[span[0]])<=.0011
                       and abs(p['bbox'][axis+2]-e[span[1]])<=.0011
                       and abs(extent(orient,p['bbox'])-e[length])<=.0011]
                item=None
                if len(found)==1 and found[0] in mapping:
                    i=mapping[found[0]]
                    if bars[i]['orientation']==orient:item=i
                items.append(item)
            valid=[bars[i]['box'] for i in items if i is not None]
            spread=max((edge(orient,b) for b in valid),default=0)-min((edge(orient,b) for b in valid),default=0)
            # A span above .035 exceeds the runtime's advertised .03
            # alignment tolerance plus a small raster quantisation allowance.
            # A partially matched group can still prove excessive span.
            status='wrong-span' if len(valid)>=2 and spread>.035 else ('supported' if len(valid)==len(items) and len(set(items))==len(items) else 'unresolved')
            gids=[bars[i]['id'] if i is not None else None for i in items]
            groups.append({'orientation':orient,'index':gi,'status':status,'matched':gids,'true_edge_span':round(spread,5),'elements':g['elements']})
            if status=='supported':
                for i,j in itertools.combinations(range(len(items)),2):
                    bi,bj=items[i],items[j]
                    diff=extent(orient,bars[bi]['box'])-extent(orient,bars[bj]['box'])
                    if abs(diff)<.02:continue
                    pair=tuple(sorted((bi,bj)));seen_rank.add(pair)
                    actual=g['elements'][i][length]-g['elements'][j][length]
                    if diff*actual>0:correct_rank.add(pair)
    # Eligible pairs of actual same-edge rectangles, not data-value ranking.
    eligible=set()
    for i,j in itertools.combinations(range(len(bars)),2):
        a,b=bars[i],bars[j];orient=a['orientation']
        if orient==b['orientation'] and abs(edge(orient,a['box'])-edge(orient,b['box']))<=.003 and abs(extent(orient,a['box'])-extent(orient,b['box']))>=.02:
            eligible.add((i,j))
    # Category correspondence of published baseline labels; no inference of a
    # series from an arbitrary legend and don't assume unlabeled groups align.
    matches=wrong=unresolved=omitted=0;label_detail=[]
    layout=modules.get('layout',{}).get('data') or {}
    for lbl in layout.get('baseline_labels',[]):
        entries=lbl['labels']
        possible=[g for g in groups if g['orientation']=='vertical' and [e['name'] for e in g['elements']]==[e['name'] for e in entries]]
        for i,e in enumerate(entries):
            if e['label'] is None: omitted+=1;continue
            bar=None
            if len(possible)==1 and possible[0]['matched'][i] is not None:
                bar=next(b for b in bars if b['id']==possible[0]['matched'][i])
            status='unresolved' if bar is None else 'match' if norm(e['label'])==norm(bar['category']) else 'noncategory'
            matches+=status=='match';wrong+=status=='noncategory';unresolved+=status=='unresolved'
            label_detail.append({'label':e['label'],'expected':bar['category'] if bar else None,'bar_id':bar['id'] if bar else None,'group_status':possible[0]['status'] if len(possible)==1 else 'unresolved','status':status})
    return {'text_expected':len(labels),'positioned_exact':len(usedt),'ocr_words':o.get('word_count',0),
            'ocr_word_boxes':len(words),'ocr_unmatched_boxes':len(words)-len(usedw),
            'bars_expected':len(bars),'bar_matches':len(usedbars),'region_count':len(regions),
            'groups_supported':sum(g['status']=='supported' for g in groups),
            'groups_wrong_span':sum(g['status']=='wrong-span' for g in groups),
            'groups_unresolved':sum(g['status']=='unresolved' for g in groups),
            'rank_eligible_pairs':len(eligible),'rank_observed_pairs':len(seen_rank&eligible),'rank_correct_pairs':len(correct_rank&eligible),
            'category_match':matches,'category_nonmatch':wrong,'category_unresolved':unresolved,'category_omitted':omitted,
            'matched_bars':[bars[i]['id'] for i in sorted(usedbars)],'groups':groups,'category_details':label_detail}
