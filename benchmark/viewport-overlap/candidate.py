"""Fixed viewport translation candidate. All evidence comes from pixels."""
import cv2,numpy as np
from collections import defaultdict

def abstain(reason,**kw):return dict(status='abstain',reason=reason,**kw)
def identity():return dict(status='identical_raster',reason='no_displacement_claim')
def overlap(h,w,d):
 a=max(0,d);b=max(0,-d);n=h-abs(d)
 return [0,a,w,a+n],[0,b,w,b+n]
def edges(g):
 signed=g.astype(np.int16)
 return sum(int(np.count_nonzero(np.abs(np.diff(signed,axis=ax))>=16)) for ax in (0,1))
def stats(a,b,threshold):
 e=np.abs(a.astype(np.int16)-b.astype(np.int16))
 return float(e.mean()),float((e.max(axis=2)>threshold).mean())
def fixed(a,b):
 mean,frac=stats(a,b,16);return mean<=1 and frac<=.01
def min_overlap(h):return max(128,round(.28*h))
def propose(a,b,ga,gb):
 h,w=ga.shape;votes=defaultdict(list);patch_count=0;repeated=0
 for sign,src,dest,gs,gd in [(1,b,a,gb,ga),(-1,a,b,ga,gb)]:
  for c in range(4):
   lo,hi=c*w//4,(c+1)*w//4;pw=min(160,hi-lo-2);x=lo+(hi-lo-pw)//2
   if pw<32:continue
   for row in range(6):
    ylo,yhi=row*h//6,(row+1)*h//6
    starts=range(ylo,max(ylo+1,yhi-48+1),24)
    ranked=[]
    for y in starts:
     if y+48>h:continue
     p=gs[y:y+48,x:x+pw];e=edges(p)
     if e>=24 and float(p.std())>=6:
      ranked.append((e,y))
    if not ranked:continue
    _,y=max(ranked,key=lambda t:(t[0],-t[1]))
    if fixed(src[y:y+48,x:x+pw],dest[y:y+48,x:x+pw]):continue
    patch_count+=1
    score=cv2.matchTemplate(gd[:,x:x+pw],gs[y:y+48,x:x+pw],cv2.TM_CCOEFF_NORMED).ravel()
    peaks=np.flatnonzero(np.isfinite(score)&(score>=.97)&(score>=np.r_[-np.inf,score[:-1]])&(score>=np.r_[score[1:],-np.inf]))
    if len(peaks)>32:repeated+=1;continue
    for hit in peaks:
     d=sign*(int(hit)-y)
     if d and h-abs(d)>=min_overlap(h):votes[d].append((sign,row,c,float(score[hit])))
 return {d:v for d,v in votes.items() if len(v)>=2},patch_count,repeated

def verify(a,b,ga,gb,d):
 h,w=ga.shape;ab,bb=overlap(h,w,d);ay,by=ab[1],bb[1];n=ab[3]-ay
 eligible=excluded=informative=matches=area=0;errors=[];samples=[];rows=set();cols=set()
 for y in range(0,n,32):
  th=min(32,n-y)
  if th<16:continue
  ya,yb=ay+y,by+y
  for x in range(0,w,64):
   tw=min(64,w-x)
   if tw<16:continue
   p=ga[ya:ya+th,x:x+tw];q=gb[yb:yb+th,x:x+tw]
   if not ((float(p.std())>=8 and edges(p)>=12) or (float(q.std())>=8 and edges(q)>=12)):continue
   informative+=1
   ap=a[ya:ya+th,x:x+tw];bp=b[yb:yb+th,x:x+tw]
   if fixed(ap,b[ya:ya+th,x:x+tw]) or fixed(bp,a[yb:yb+th,x:x+tw]):
    excluded+=1;continue
   eligible+=1
   mean,frac=stats(ap,bp,24)
   if mean>3 or frac>.015:continue
   matches+=1;area+=tw*th;errors.append(mean);rows.add(y);cols.add(x)
   if len(samples)<24:samples.append(dict(first=[x,ya,x+tw,ya+th],second=[x,yb,x+tw,yb+th],mean_rgb_error=mean,fraction_error_gt24=frac))
 frac=matches/max(eligible,1);area_frac=area/(w*n)
 valid=(matches>=8 and frac>=.8 and area_frac>=.035 and len(rows)>=3 and max(rows,default=0)-min(rows,default=0)>=.35*n and len(cols)>=2)
 return dict(offset=d,first_overlap=ab,second_overlap=bb,supported=bool(valid),matched_tiles=matches,eligible_tiles=eligible,excluded_fixed_tiles=excluded,informative_tiles=informative,matched_area=area,matched_overlap_fraction=area_frac,mean_matched_tile_error=float(np.mean(errors)) if errors else None,sample_tiles=samples)

def search(a,b):
 h,w=a.shape[:2]
 if a.shape!=b.shape:return abstain('different_dimensions')
 if min(w,160)<160 or h<200 or max(h,w)>1600 or h*w>2_000_000:return abstain('input_cap')
 if np.array_equal(a,b):return identity()
 ga=cv2.cvtColor(a,cv2.COLOR_RGB2GRAY);gb=cv2.cvtColor(b,cv2.COLOR_RGB2GRAY)
 votes,patch_count,repeated=propose(a,b,ga,gb)
 if not votes:return abstain('no_candidate',patch_count=patch_count,repetitive_patches=repeated)
 if len(votes)>32:return abstain('candidate_cap',candidate_count=len(votes),patch_count=patch_count,repetitive_patches=repeated)
 results=[verify(a,b,ga,gb,d)|{'proposal_votes':len(votes[d])} for d in sorted(votes)]
 accepted=[m for m in results if m['supported']]
 if not accepted:return abstain('insufficient_moving_evidence',candidate_count=len(votes),patch_count=patch_count,repetitive_patches=repeated,attempted=results)
 if max(m['offset'] for m in accepted)-min(m['offset'] for m in accepted)>1:return abstain('ambiguous_offsets',candidate_count=len(votes),patch_count=patch_count,repetitive_patches=repeated,attempted=results)
 best=min(accepted,key=lambda m:(m['mean_matched_tile_error'],-m['matched_area'],m['offset']))
 return dict(status='aligned',**best,candidate_count=len(votes),patch_count=patch_count,repetitive_patches=repeated,attempted=results)
