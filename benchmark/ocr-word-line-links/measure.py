"""Compare actual winning OCR identities to public geometry/text reconstruction."""
from __future__ import annotations
import copy,hashlib,itertools,json,math,sys,time
from pathlib import Path
from unittest.mock import patch
import cv2
import numpy as np
from blindsight import extract
from blindsight.modules import ocr

HERE=Path(__file__).parent
root,out=map(Path,sys.argv[1:])
def digest(x):return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def norm_lines(records,w,h):
    return [dict(text=r['text'],x0=round(r['left']/w,3),y0=round(r['top']/h,3),
                 x1=round(r['right']/w,3),y1=round(r['bottom']/h,3)) for r in records]
def oracle(words,order,w,h):
    if order=='engine': groups=[list(v) for _,v in itertools.groupby(range(len(words)),key=lambda i:tuple(words[i]['line']))]
    else:
        grouped={}
        for i,x in enumerate(words):grouped.setdefault(tuple(x['line']),[]).append(i)
        groups=[sorted(v,key=lambda i:words[i]['left']) for v in grouped.values()]
        def bounds(g):return (min(words[i]['top'] for i in g),min(words[i]['left'] for i in g))
        blocks={}
        for g in groups:
            b=words[g[0]]['line'][0];t,l=bounds(g);old=blocks.get(b,(t,l));blocks[b]=(min(t,old[0]),min(l,old[1]))
        groups.sort(key=lambda g:(*blocks[words[g[0]]['line'][0]],*bounds(g)))
    links=[None]*len(words);lines=[]
    for line,g in enumerate(groups):
        for pos,i in enumerate(g):links[i]=[line,pos]
        lines.append(dict(text=' '.join(words[i]['text'] for i in g),
                          x0=round(min(words[i]['left'] for i in g)/w,3),
                          y0=round(min(words[i]['top'] for i in g)/h,3),
                          x1=round(max(words[i]['left']+words[i]['width'] for i in g)/w,3),
                          y1=round(max(words[i]['top']+words[i]['height'] for i in g)/h,3)))
    assert all(x is not None for x in links)
    return links,lines

def public_words(words,w,h):
    boxes=[dict(text=x['text'],cx=round((x['left']+x['width']/2)/w,3),cy=round((x['top']+x['height']/2)/h,3)) for x in words]
    extents=[ocr._word_extent(x,w,h) for x in words]
    return boxes,extents

def token_in(t,s):return (' '+t+' ') in (' '+s+' ')
def edges_center(boxes,lines):
    return [[j for j,l in enumerate(lines) if l['x0']<=b['cx']<=l['x1'] and l['y0']<=b['cy']<=l['y1'] and token_in(b['text'],l['text'])] for b in boxes]
def strong_edges(boxes,extents,lines,w,h):
    dx=.001+1/w;dy=.001+1/h
    e=[]
    for b,x in zip(boxes,extents):
        if x['bbox'] is None: e.append([]);continue
        a,c,d,f=x['bbox']
        e.append([j for j,l in enumerate(lines) if l['x0']-dx<=a and d<=l['x1']+dx and l['y0']-dy<=c and f<=l['y1']+dy and token_in(b['text'],l['text'])])
    return e

def left_key(i,extents,w):
    x=extents[i]['bbox'][0]*w
    return (math.trunc(x+(1e-7 if x>=0 else -1e-7)),i)

def unique_full_sequence(candidates,boxes,target):
    # Count exact ordered subsequences up to two. No selected path for a tie.
    target=target+' '
    states={0:(1,())}
    for i in candidates:
        token=boxes[i]['text']+' '
        nxt=states.copy()
        for off,(count,path) in states.items():
            if target.startswith(token,off):
                dest=off+len(token);prior=nxt.get(dest,(0,()))
                total=min(2,prior[0]+count)
                nxt[dest]=(total,path+(i,) if total==1 else ())
        states=nxt
    count,path=states.get(len(target),(0,()))
    return path if count==1 else None

def unique_partial_positions(indices,boxes,text):
    tokens=text.split(' ')
    if any(' ' in boxes[i]['text'] for i in indices):return {}
    earliest=[];at=0
    for i in indices:
        while at<len(tokens) and tokens[at]!=boxes[i]['text']:at+=1
        if at==len(tokens):return {}
        earliest.append(at);at+=1
    latest=[];at=len(tokens)-1
    for i in reversed(indices):
        while at>=0 and tokens[at]!=boxes[i]['text']:at-=1
        if at<0:return {}
        latest.append(at);at-=1
    return {i:a for i,a,b in zip(indices,earliest,reversed(latest)) if a==b}

def strong(boxes,extents,lines,w,h):
    edges=strong_edges(boxes,extents,lines,w,h)
    candidates=[[] for _ in lines]
    for i,ids in enumerate(edges):
        for j in ids:candidates[j].append(i)
    proposed=[[] for _ in boxes]
    for j,(line,indices) in enumerate(zip(lines,candidates)):
        ordered=sorted(indices,key=lambda i:left_key(i,extents,w))
        exact=unique_full_sequence(ordered,boxes,line['text'])
        if exact is not None:
            for pos,i in enumerate(exact):proposed[i].append([j,pos])
    mem=[];links=[]
    for i,ids in enumerate(edges):
        if len(proposed[i])==1:
            link=proposed[i][0];mem.append(link[0]);links.append(link)
        elif len(proposed[i])>1:
            mem.append(None);links.append(None)
        else:
            mem.append(ids[0] if len(ids)==1 else None);links.append(None)
    perline=[[] for _ in lines]
    for i,j in enumerate(mem):
        if j is not None:perline[j].append(i)
    for j,indices in enumerate(perline):
        ordered=sorted(indices,key=lambda i:left_key(i,extents,w))
        partial=unique_partial_positions(ordered,boxes,lines[j]['text'])
        for i,pos in partial.items():
            if links[i] is None:links[i]=[j,pos]
    return mem,links

def engine_sequential(boxes,lines):
    links=[None]*len(boxes);at=0
    for j,line in enumerate(lines):
        text=line['text']+' ';p=0;pos=0;start=at;verified=[]
        while p<len(text) and at<len(boxes):
            token=boxes[at]['text']+' '
            if not text.startswith(token,p):return links
            verified.append([j,pos]);p+=len(token);at+=1;pos+=1
        if p==len(text) or at==len(boxes):
            links[start:at]=verified
        if at==len(boxes):break
    return links

def score(expected,mem,links):
    n=len(expected)
    out={}
    for key,truth,got in [('membership',[x[0] for x in expected],mem),('position',expected,links)]:
        out[key]={'correct':sum(a==b for a,b in zip(truth,got)), 'wrong':sum(b is not None and a!=b for a,b in zip(truth,got)), 'abstained':sum(x is None for x in got),'total':n}
    bylink={tuple(v):i for i,v in enumerate(expected)}
    pairs=[(i,bylink[(line,pos+1)]) for i,(line,pos) in enumerate(expected) if (line,pos+1) in bylink]
    out['adjacent_pairs']={'total':len(pairs),'correct':sum(links[a]==expected[a] and links[b]==expected[b] for a,b in pairs)}
    out['adjacent_pairs']['not_exact']=len(pairs)-out['adjacent_pairs']['correct']
    return out

def segment_interior(a,b,box):
    # Does a polygon edge enter the interior of the line rectangle?
    l,t,r,s=box;eps=1e-8;l+=eps;t+=eps;r-=eps;s-=eps
    if l>=r or t>=s:return False
    lo,hi=0.,1.
    for x,y,mn,mx in zip(a,b,(l,t),(r,s)):
        delta=y-x
        if delta==0:
            if not mn<=x<=mx:return False
        else:
            p,q=sorted(((mn-x)/delta,(mx-x)/delta));lo=max(lo,p);hi=min(hi,q)
            if lo>hi:return False
    return True

def region_rank(lines,row):
    regions=row.get('regions',[]);rank={k:i for i,k in enumerate(row.get('ordered_region_ids',[]))}
    assigned=[];ranks=[]
    for line in lines:
        box=[line[k] for k in ('x0','y0','x1','y1')];l,t,r,b=box
        if r<=l or b<=t:assigned.append(None);ranks.append(None);continue
        corners=[(l,t),(r,t),(r,b),(l,b)]
        ids=[]
        for reg in regions:
            poly=reg['polygon']
            if len(poly)<3:continue
            pts=np.asarray(poly,dtype=np.float32)
            if (all(cv2.pointPolygonTest(pts,xy,False)>=0 for xy in corners)
                    and not any(segment_interior(a,b,box) for a,b in zip(poly,poly[1:]+poly[:1]))):
                ids.append(reg['id'])
        ident=ids[0] if len(ids)==1 else None
        assigned.append(ident);ranks.append(rank.get(ident))
    pairs=[(a,b) for a,b in itertools.combinations((r for r in ranks if r is not None),2) if a!=b]
    return {'unique_region_lines':sum(x is not None for x in assigned),'ordered_region_lines':sum(x is not None for x in ranks),
            'cross_region_pairs':len(pairs),'correct_pairs':sum(a<b for a,b in pairs)}

def evaluate(words,spatial,engine,row,boxes,extents,w,h):
    assert spatial==oracle(words,'spatial',w,h)[1]
    assert engine==oracle(words,'engine',w,h)[1]
    s,eng=oracle(words,'spatial',w,h)[0],oracle(words,'engine',w,h)[0]
    runs=[]
    for limit in (80,2000):
        b,x=boxes[:limit],extents[:limit];gold=s[:len(b)];gold_e=eng[:len(b)]
        start=time.perf_counter()
        a=edges_center(b,spatial);am=[ids[0] if len(ids)==1 else None for ids in a]
        bm,bl=strong(b,x,spatial,w,h)
        el=engine_sequential(b,engine)
        baseline_seconds=time.perf_counter()-start
        start=time.perf_counter()
        # Native group identity link, not a new detector; hypothetical
        # compact pair array aligned to native-returned word boxes.
        direct=oracle(words,'spatial',w,h)[0][:len(b)]
        link_seconds=time.perf_counter()-start
        assert direct==gold
        examples=[{'word_index':i,'expected':gold[i],'public_baseline_membership':bm[i],'public_baseline_link':bl[i],'word_center':[b[i]['cx'],b[i]['cy']]} for i in range(len(b)) if bl[i]!=gold[i]][:8]
        runs.append(dict(limit=limit,returned=len(b),truncated=len(b)<len(words),
                         center_membership=score(gold,am,[None]*len(gold))['membership'],
                         strong_spatial=score(gold,bm,bl),existing_engine=score(gold_e,[v[0] if v is not None else None for v in el],el),
                         native_link_exact=score(gold,[v[0] for v in direct],direct),hypothetical_compact_json_bytes=len(json.dumps({'word_line_links':direct},separators=(',',':')).encode()),
                         baseline_seconds=round(baseline_seconds,7),native_link_seconds=round(link_seconds,7),miss_examples=examples))
    return {'evaluations':runs,'spatial_external_order':region_rank(spatial,row),'engine_external_order':region_rank(engine,row)}

checkpoint=out.with_suffix('.partial.json')
results=json.loads(checkpoint.read_text()) if checkpoint.exists() else []
done={x['id'] for x in results}
for row in json.load(open(HERE/'frozen.json')):
    if row['id'] in done:continue
    path=root/row['file'];assert hashlib.sha256(path.read_bytes()).hexdigest()==row['sha256']
    captured=[];calls=[];original=ocr._order_lines;recognition=ocr._extract_words
    def capture(words,*args,**kwargs):
        captured.append(copy.deepcopy(words));return original(words,*args,**kwargs)
    def engine_call(*args,**kwargs):
        calls.append(1);return recognition(*args,**kwargs)
    start=time.perf_counter()
    with patch.object(ocr,'_order_lines',capture),patch.object(ocr,'_extract_words',engine_call):
        d=extract(str(path),modules=['ocr'],ocr_word_extents=True,ocr_word_limit=2000)
    seconds=time.perf_counter()-start
    o=d.get('ocr');r=dict(id=row['id'],kind=row['kind'],family=row['family'],available=o.available,ocr_calls=len(calls),seconds=round(seconds,5))
    if not o.available:r['note']=o.note
    else:
        data=o.data;words=captured[0] if captured else []
        assert len(words)==data['word_count']
        assert not captured or all(x==words for x in captured)
        w,h=d.width,d.height
        b,x=data['word_boxes'],data['word_extents']
        e=norm_lines(original(words,order='engine'),w,h)
        s=data['line_boxes']
        r.update(word_count=len(words),confidence=data['confidence'],pass_=data['pass'],line_count=len(s),default_ocr_sha256=digest(data),
                 **evaluate(words,s,e,row,b,x,w,h))
    results.append(r);checkpoint.write_text(json.dumps(results,indent=2,ensure_ascii=False)+'\n');print(row['id'],r.get('word_count'),r.get('note'),flush=True)
for row in json.load(open(HERE/'engine-controls.json')):
    if row['id'] in done:continue
    words=[dict(x,line=tuple(x['line'])) for x in row['words']];w,h=row['size'];b,x=public_words(words,w,h)
    s=norm_lines(ocr._order_lines(words),w,h);e=norm_lines(ocr._order_lines(words,order='engine'),w,h)
    results.append(dict(id=row['id'],kind='literal-control',available=True,word_count=len(words),**evaluate(words,s,e,{},b,x,w,h)))
out.write_text(json.dumps(results,indent=2,ensure_ascii=False)+'\n')
checkpoint.unlink(missing_ok=True)
