"""Audit the original-image geometry of every emitted scoped path."""
from pathlib import Path
import sys
import json
import numpy as np
from blindsight import extract
from blindsight.context import load_context

def audit(roots):
    scope_count=0
    links=0
    segment_samples=0
    gaps=0
    for root in roots:
        for path in sorted(Path(root).glob("*.png")):
            d=extract(str(path),modules=["scoped_diagram"])
            result=d.get("scoped_diagram")
            assert result.available,path
            data=result.data
            gray=load_context(str(path)).gray
            h,w=gray.shape
            frames=data["containment"]["frames"]
            for scope in data["scopes"]:
                scope_count+=1
                fid=scope["frame"]
                l,t,r,b=scope["crop"]
                assert np.allclose(scope["crop"],frames[fid]["inner"],rtol=0,atol=1e-12)
                x0,y0,x1,y1=round(l*w),round(t*h),round(r*w),round(b*h)
                local=gray[y0:y1,x0:x1]
                dark=np.median(np.r_[local[0],local[-1],local[:,0],local[:,-1]])<128
                ink=(255-gray if dark else gray)<160
                graph=scope["graph"]
                for node in graph["nodes"]:
                    a,c,u,v=node["box"]
                    assert l<a<u<r and t<c<v<b,(path,node,scope["crop"])
                for link in graph["links"]:
                    links+=1
                    assert all(l<x<r and t<y<b for x,y in link["path"]),(path,link)
                    for (x,y),(u,v) in zip(link["path"],link["path"][1:]):
                        assert (x==u)!=(y==v),(path,link)
                        ix,iy,jx,jy=int(x*w),int(y*h),int(u*w),int(v*h)
                        if ix==jx:
                            values=ink[min(iy,jy):max(iy,jy)+1,ix]
                        else:
                            assert iy==jy
                            values=ink[iy,min(ix,jx):max(ix,jx)+1]
                        segment_samples+=len(values)
                        gaps+=int(np.count_nonzero(~values))
                        assert values[len(values)//2],(path,link)
    print(json.dumps({"scopes":scope_count,"links":links,"sampled_segment_pixels_including_endpoints":segment_samples,
                      "non_ink_samples":gaps},indent=2))

if __name__=="__main__":
    audit(sys.argv[1:])
