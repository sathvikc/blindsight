"""Measure actual installed API output, not synthetic layout metadata."""
from __future__ import annotations
import argparse, hashlib, json, time
from pathlib import Path
from statistics import median
from blindsight import extract

HERE=Path(__file__).parent
def inside(a,b):
    return a[0] < b[0] and a[1] < b[1] and a[2] > b[2] and a[3] > b[3]

def area(a):
    return max(0,a[2]-a[0])*max(0,a[3]-a[1])

def iou(a,b):
    intersection=area((max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3])))
    return intersection/(area(a)+area(b)-intersection) if intersection else 0

def choose_parents(boxes):
    parents=[]
    for child in boxes:
        viable=[i for i,p in enumerate(boxes) if inside(p,child)]
        parents.append(min(viable,key=lambda i:area(boxes[i])) if viable else None)
    return parents

def chain(parents, a, b):
    if a==b: return [a]
    path=[b]
    while parents[b] is not None:
        b=parents[b]
        path.append(b)
        if b==a: return path[::-1]
    return None

def evaluate(root, mode, split):
    out={}
    for name,c in json.loads((HERE/'cases.json').read_text()).items():
        if split!='all' and split!=c['split']: continue
        path=root/(name+'.png')
        w,h=c['size']
        expected=[[l/w,t/h,r/w,b/h] for l,t,r,b in c['boxes']]
        times=[]
        module='containment' if mode=='candidate' else 'diagram'
        for _ in range(3):
            start=time.perf_counter_ns()
            d=extract(str(path),modules=[module])
            times.append((time.perf_counter_ns()-start)/1e6)
        result=d.get(module)
        assert result.available, result.note
        data=result.data
        nodes=data['frames'] if mode=='candidate' else data['nodes']
        boxes=[n['box'] for n in nodes]
        parents=[n['parent'] for n in nodes] if mode=='candidate' else choose_parents(boxes)
        matches={}
        used=set()
        pairs=sorted(((iou(a,b),i,j) for i,a in enumerate(boxes) for j,b in enumerate(expected)),reverse=True)
        for overlap,i,j in pairs:
            if overlap>=.85 and i not in matches and j not in used:
                matches[i]=j; used.add(j)
        true_edges={(p,i) for i,p in enumerate(c['parents']) if p is not None}
        pred_edges={(matches.get(p,-1),matches.get(i,-1)) for i,p in enumerate(parents) if p is not None}
        inverse={j:i for i,j in matches.items()}
        answers={'positive':0,'positive_correct':0,'false':0,'abstain':0,'negative':0,'negative_correct':0}
        for a in range(len(expected)):
            for b in range(len(expected)):
                if a==b: continue
                truth=chain(c['parents'],a,b)
                answers['positive' if truth else 'negative']+=1
                path_ids=None
                if a in inverse and b in inverse:
                    path_ids=(d.containment_path(inverse[a],inverse[b]) if mode=='candidate'
                              else chain(parents,inverse[a],inverse[b]))
                mapped=[matches.get(i,-1) for i in path_ids] if path_ids else None
                if truth:
                    if mapped==truth: answers['positive_correct']+=1
                    elif mapped is None: answers['abstain']+=1
                    else: answers['false']+=1
                elif mapped is not None: answers['false']+=1
                elif a in inverse and b in inverse: answers['negative_correct']+=1
                else: answers['abstain']+=1
        # Count unmatchable frames' emitted edges even when no truth query can target them.
        out[name]=dict(split=c['split'], ambiguity=c.get('ambiguity'), boxes=[len(matches),len(boxes)-len(matches),len(expected)-len(matches)],
          edges=[len(true_edges&pred_edges),len(pred_edges-true_edges),len(true_edges-pred_edges)],
          answers=answers, exact=(len(boxes)==len(expected)==len(matches) and pred_edges==true_edges),
          payload=len(json.dumps(data,separators=(',',':')).encode()), median_ms=round(median(times),3), data=data)
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path);p.add_argument('mode',choices=['candidate','baseline']);p.add_argument('split',choices=['all','dev','confirm','public'])
    args=p.parse_args()
    print(json.dumps(evaluate(args.root,args.mode,args.split),indent=2))
