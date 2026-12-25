"""Frozen viewport sequence experiment; no reference or truth inputs."""
import numpy as np
import cv2
from blindsight.viewport_overlap import _search,_edges

def measure(frames):
    pairs=[]
    offsets=[0]
    if not 3<=len(frames)<=6:return {'status':'abstain','reason':'frame_count'}
    h,w=frames[0].shape[:2]
    if not all(a.shape==(h,w,3) for a in frames):return {'status':'abstain','reason':'shape'}
    if not 160<=w<=1600 or not 200<=h<=1600 or w*h>2_000_000 or w*h*len(frames)>12_000_000:return {'status':'abstain','reason':'input_cap'}
    for a,b in zip(frames,frames[1:]):
        p=_search(a,b)
        pairs.append(p)
        if p['status']!='aligned' or p['offset']<=0:
            return {'status':'abstain','reason':'pair_not_forward','pairs':pairs}
        offsets.append(offsets[-1]+p['offset'])
    span=offsets[-1]+h
    if span>8000:return {'status':'abstain','reason':'span_cap','pairs':pairs}
    tiles=[]
    classified={'insufficient_observations':0,'conflicting_observations':0,'uninformative':0,'same_screen_competitor':0}
    for y in range(0,span-31,32):
        for x in range(0,w-31,32):
            idx=[i for i,d in enumerate(offsets) if d<=y and y+32<=d+h]
            if len(idx)<2:
                classified['insufficient_observations']+=1;continue
            local=[y-offsets[i] for i in idx]
            seen=[frames[i][z:z+32,x:x+32] for i,z in zip(idx,local)]
            if any(not np.array_equal(seen[0],t) for t in seen[1:]):
                classified['conflicting_observations']+=1;continue
            g=cv2.cvtColor(seen[0],cv2.COLOR_RGB2GRAY)
            if g.std()<8 or _edges(g)<12:
                classified['uninformative']+=1;continue
            if any(np.array_equal(t,other[z:z+32,x:x+32])
                   for i,z,t in zip(idx,local,seen) for j,other in enumerate(frames) if i!=j):
                classified['same_screen_competitor']+=1;continue
            tiles.append({'box':[x,y,x+32,y+32],'sources':idx})
            if len(tiles)>2048:return {'status':'abstain','reason':'tile_cap','pairs':pairs}
    if not tiles:return {'status':'abstain','reason':'no_verified_tiles','pairs':pairs}
    return {'status':'mapped','offsets':offsets,'pairs':pairs,'span':[w,span],'tiles':tiles,'unclaimed_complete_tiles':classified,'claimed_pixels':len(tiles)*1024,'unclaimed_pixels':w*span-len(tiles)*1024}
