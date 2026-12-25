"""Evaluate frozen actual marks + OCR extents; all methods consume identical extraction."""
import argparse, hashlib, json, time
from pathlib import Path
from collections import Counter
import cv2
from blindsight import extract

def xywh(b):return [b[0],b[1],b[0]+b[2],b[1]+b[3]]
def px(b,w,h):return [v*(w if i%2==0 else h) for i,v in enumerate(b)]
def cx(b):return (b[0]+b[2])/2
def cy(b):return (b[1]+b[3])/2
def iou(a,b):
    v=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]));return v/max(1,(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-v)
def normalized(s):return ' '.join(s.split())

def baseline(marks,lines):
    result={}
    for i,m in enumerate(marks):
        x,y,r,b=m;h=b-y
        candidates=[(abs(cy(t['box'])-cy(m)),max(0,t['box'][0]-r),j,t) for j,t in enumerate(lines) if abs(cy(t['box'])-cy(m))<=h and t['box'][2]>r]
        if candidates:
            _,_,j,t=min(candidates,key=lambda v:v[:3]);result[i]={'text':t['text'],'line_indices':[j],'boxes':[t['box']]}
    return result

def candidate(marks,words,truncated):
    # The complete bounded OCR inventory is required to distinguish adjacent
    # rows/columns. No inference from missing or non-native extents.
    if truncated:return {}
    result={}
    for i,m in enumerate(marks):
        x,y,r,b=m;h=b-y
        # One row, strictly to the right. Do not consume another mark's text.
        stop=min((v[0] for j,v in enumerate(marks) if j!=i and v[0]>r and abs(cy(v)-cy(m))<=.55*max(h,v[3]-v[1])),default=float('inf'))
        eligible=[]
        for j,t in enumerate(words):
            q=t['box']
            if q is None:continue
            a,c,d,e=q;wh=e-c
            overlap=max(0,min(b+.18*h,e)-max(y-.18*h,c))
            if a<r or d>=stop or abs(cy(q)-cy(m))>.55*h or overlap<.70*wh:continue
            # Other vertically competing marks with a near-aligned left edge
            # must not claim the same text. A horizontally nearer mark governs.
            if any(k!=i and v[2]<=a and abs(cy(v)-cy(q))<=.55*(v[3]-v[1]) and v[2]>r for k,v in enumerate(marks)):continue
            eligible.append((a,j,t))
        eligible.sort(key=lambda q:q[:2])
        if not eligible or eligible[0][0]-r>1.8*h:continue
        selected=[];previous=None
        for _,j,t in eligible:
            q=t['box']
            if previous is not None:
                if q[0]-previous[2]>max(.65*h,.9*(q[3]-q[1])):break
                if q[0]<previous[2]-.15*h or abs(cy(q)-cy(previous))>.38*h:
                    selected=[];break
            selected.append((j,t));previous=q
        if selected:result[i]={'text':' '.join(t['text'] for j,t in selected),'word_indices':[j for j,t in selected],'boxes':[t['box'] for j,t in selected]}
    # If the same native word can still serve two marks, refuse both.
    counts=Counter(j for r in result.values() for j in r['word_indices'])
    return {i:r for i,r in result.items() if all(counts[j]==1 for j in r['word_indices'])}

def score(c,raw,marks,answers):
    truth=c['truth'];matches={};used=set()
    pairs=sorted((iou(m,t['box']),i,j) for i,m in enumerate(marks) for j,t in enumerate(truth) if raw[i]['kind']==t['kind'])
    for v,i,j in reversed(pairs):
        if v<.5:break
        if i not in matches and j not in used:matches[i]=j;used.add(j)
    rows=[];wrong=0;false=0;exact=full=state_correct=wrong_state=0;n_complete=sum(t['complete'] and bool(t['text']) for t in truth)
    tol=4 if c['category']=='public' and c['id']!='nih-ui' else 2
    for i,m in enumerate(marks):
        j=matches.get(i);answer=answers.get(i);t=truth[j] if j is not None else None;status=raw[i]['state'];state_ok=t is not None and status==t['state']
        if state_ok:state_correct+=1
        if t and status!='ambiguous' and not state_ok:wrong_state+=1
        text_ok=False;bad=False
        if answer:
            if not t or c['negative'] or not t['label_box']:false+=1;bad=True
            else:
                x,y,r,b=t['label_box'];bad=any(not(x-tol<=cx(q)<=r+tol and y-tol<=cy(q)<=b+tol) for q in answer['boxes'])
                wrong+=int(bad)
                text_ok=normalized(answer['text'])==normalized(t['text']) and not bad
                if text_ok and state_ok:exact+=1;full+=int(t['complete'])
        rows.append(dict(mark=i,truth=j,state=status,state_ok=state_ok,answer=answer,text_ok=text_ok,wrong_region=bad))
    return dict(truth=len(truth),matched=len(matches),extra=len(marks)-len(matches),state_correct=state_correct,wrong_state=wrong_state,associations=len(answers),false_associations=false,wrong_region=wrong,exact=exact,full=full,full_truth=n_complete,rows=rows,missed=sorted(set(range(len(truth)))-used))

def main():
    ap=argparse.ArgumentParser();ap.add_argument('manifest',type=Path);ap.add_argument('cases',type=Path);ap.add_argument('output',type=Path);a=ap.parse_args();cv2.setNumThreads(1)
    with a.output.open('w') as out:
        for c in json.loads(a.manifest.read_text())['cases']:
            path=a.cases/(c['id']+'.png');assert hashlib.sha256(path.read_bytes()).hexdigest()==c['sha256'];w,h=c['size'];start=time.perf_counter()
            d=extract(str(path),modules=['ocr','control_marks'],ocr_word_extents=True,ocr_word_limit=2000);elapsed=time.perf_counter()-start
            oc=d.get('ocr');mc=d.get('control_marks');ocr=oc.data if oc.available else {};ctrl=mc.data if mc.available else {};raw=ctrl.get('controls',[]);marks=[px(xywh(r['box']),w,h) for r in raw]
            lines=[{'text':r['text'],'box':px([r['x0'],r['y0'],r['x1'],r['y1']],w,h)} for r in ocr.get('line_boxes',[])]
            words=[{'text':r['text'],'box':px(r['bbox'],w,h) if r['within_image'] and r['bbox'] else None} for r in ocr.get('word_extents',[])]
            start=time.perf_counter();base=baseline(marks,lines);base_ms=(time.perf_counter()-start)*1000
            start=time.perf_counter();cand=candidate(marks,words,ocr.get('word_boxes_truncated',True));cand_ms=(time.perf_counter()-start)*1000
            res={'id':c['id'],'ocr_available':oc.available,'mark_available':mc.available,'mark_data':ctrl,'ocr_data':ocr,'extraction_s':elapsed,'baseline_ms':base_ms,'candidate_ms':cand_ms,'baseline':score(c,raw,marks,base),'candidate':score(c,raw,marks,cand)}
            out.write(json.dumps(res,ensure_ascii=False)+'\n');out.flush();print(c['id'],'marks',len(marks),'words',len(words),'base',res['baseline']['exact'],'cand',res['candidate']['exact'],'truth',len(c['truth']),flush=True)
if __name__=='__main__':main()
