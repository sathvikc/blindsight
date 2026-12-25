"""Experimental, not a public API; benchmark conservative measured word association."""
import math
MARGIN=.001

def association(box,boxes,center_only=False):
    if box is None or len(box)!=4 or not all(math.isfinite(v) for v in box):
        return ("outside_image",())
    l,t,r,b=box
    if not (0 <= l < r <= 1 and 0 <= t < b <= 1):return ("outside_image",())
    if center_only:l=r=(l+r)/2;t=b=(t+b)/2
    possible=[];inside=[]
    for j,(x,y,X,Y) in enumerate(boxes):
        if l<=X+MARGIN and r>=x-MARGIN and t<=Y+MARGIN and b>=y-MARGIN:
            possible.append(j)
            if x+MARGIN<l and y+MARGIN<t and r<X-MARGIN and b<Y-MARGIN:inside.append(j)
    return ("inside",tuple(inside)) if len(inside)==len(possible)==1 else ("ambiguous",tuple(possible)) if possible else ("outside",())

def picked(record):
    state,ids=record
    return ids[0] if state=="inside" else None

def groups(words,boxes):
    # Only contiguous engine order, retain indices and original tokens. No joining
    # across unassigned or ambiguous tokens, no extrapolation to unread labels.
    out=[]
    for i,word in enumerate(words):
        node=picked(association(word["bbox"],boxes))
        if node is not None:
            if out and out[-1]["node"]==node and out[-1]["indices"][-1]==i-1:
                out[-1]["indices"].append(i);out[-1]["words"].append(word["text"])
            else:out.append({"node":node,"indices":[i],"words":[word["text"]]})
    return out

def controls():
    boxes=[[.1,.1,.5,.5],[.3,.3,.6,.6]]
    cases=[([.2,.2,.25,.25],"inside"),([.3,.3,.4,.4],"ambiguous"),([.49,.2,.51,.23],"ambiguous"),([.1,.12,.14,.17],"ambiguous"),([.01,.01,.02,.02],"outside"),([-.1,.2,.2,.3],"outside_image")]
    assert all(association(b,boxes)[0]==s for b,s in cases)
    assert association([.2,.2,.25,.25],[boxes[0],boxes[0]])[0]=="ambiguous"
    return len(cases)+1
