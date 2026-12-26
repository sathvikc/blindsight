"""Research-only geometric and direct witness checks."""
import numpy as np
import pytest
from candidate import overlap,search,feasible

@pytest.mark.parametrize('dx,dy',[(100,80),(-100,-80),(-100,80),(100,-80),(100,0),(0,-80)])
def test_half_open_boxes(dx,dy):
    a,b=overlap(480,640,dx,dy)
    assert a[2]-a[0]==b[2]-b[0]==640-abs(dx)
    assert a[3]-a[1]==b[3]-b[1]==480-abs(dy)
    assert [a[0]-b[0],a[1]-b[1]]==[dx,dy]
    assert [a[2]-b[2],a[3]-b[3]]==[dx,dy]

def test_dense_exact_diagonal_witness():
    rng=np.random.default_rng(71822)
    base=rng.integers(0,256,(320,430,3),dtype=np.uint8)
    a=base[:240,:320].copy();b=base[37:277,71:391].copy()
    result=search(a,b)
    assert result['status']=='aligned' and result['offset']==[71,37]
    for tile in result['sample_tiles']:
        x,y,X,Y=tile['first'];l,t,r,v=tile['second']
        assert np.array_equal(a[y:Y,x:X],b[t:v,l:r])
        assert tile['mean_rgb_error']==tile['fraction_error_gt24']==0

def test_repeat_and_identity_refuse_motion():
    rng=np.random.default_rng(6873)
    patch=rng.integers(0,256,(32,40,3),dtype=np.uint8)
    base=np.tile(patch,(12,12,1))
    a=base[:240,:320].copy();b=base[13:253,17:337].copy()
    assert search(a,b)['status']!='aligned'
    assert search(a,a)['status']=='identical_raster'
    assert search(a,b[:-1])['reason']=='different_dimensions'
    assert not feasible(480,640,0,0)
    assert not feasible(480,640,600,0)
