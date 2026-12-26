"""Research-only tests: represented half-open edges, support and refusal."""
from fractions import Fraction
import math
import numpy as np
import pytest
from measure import mask_center,residual,summarize,recipe

@pytest.mark.parametrize("matrix,box",[
 ([[1.,0.,0.],[0.,1.,0.]], [.125,.125,.875,.875]),
 ([[.25,-.25,.5],[.25,.25,.25]],[.375,.375,.625,.625]),
 ([[.8,.12,.04],[-.12,.8,.2]],[.2,.2,.8,.8]),
 ([[1.,0.,math.nextafter(.125,0.)],[0.,1.,0.]],[.25,.25,.75,.75])
])
def test_half_open_against_literal_fraction(matrix,box):
    h,w=8,12
    actual=mask_center(matrix,box,(h,w))
    a,b,c,d,e,f=(Fraction(v) for row in matrix for v in row)
    l,t,r,v=map(Fraction,box)
    expect=np.zeros((h,w),bool)
    for y in range(h):
        for x in range(w):
            u,z=Fraction(2*x+1,2*w),Fraction(2*y+1,2*h)
            expect[y,x]=l<=a*u+b*z+c<r and t<=d*u+e*z+f<v
    assert np.array_equal(actual,expect)
def test_support_prevents_adjacent_edit_alarm():
    r=np.full((64,64,3),120,np.uint8);q=r.copy()
    q[12:52,14:18]=255
    M=np.array([[1,0,0],[0,1,0]],np.float64)
    mask=np.zeros((64,64),bool);mask[12:52,18:52]=True
    d=residual(q,r,M)
    s=summarize(mask,d)
    assert s["status"]=="measured" and not s["study_alarm"]
    assert s["boundary_centers_omitted"]>0 and s["max_local_rgb_residual"]==0
    q[26:38,26:38]=255
    s=summarize(mask,residual(q,r,M))
    assert s["study_alarm"] and s["strong_centers"]>=16
def test_partial_unsupported_and_small_refused():
    bad={"status":"abstain","location":{"status":"abstain","reason":"unrelated"}}
    a,b,c=recipe(None,None,bad,[.2,.2,.7,.7])
    assert a["status"]=="abstain" and b is None and c is None
    with pytest.raises(ValueError):
        recipe(None,None,bad,[.2,.2,float("nan"),.7])
    r=np.zeros((48,48,3),np.uint8)
    d=residual(r,r,np.array([[1,0,0],[0,1,0]],np.float64))
    mask=np.zeros((48,48),bool);mask[15:19,15:19]=True
    assert summarize(mask,d)["reason"]=="insufficient_interior_samples"
def test_recipe_refuses_clipped_interpolation_support():
    q=np.zeros((48,48,3),np.uint8);r=q.copy()
    d=residual(q,r,np.array([[1,0,-10],[0,1,0]],np.float64))
    mask=np.zeros((48,48),bool);mask[4:44,2:38]=True
    assert summarize(mask,d)["reason"]=="unchecked_sampling_support"
