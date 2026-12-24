"""Tests exercising actual input pixels and spatial queries, not caller rectangles."""
import json

import numpy as np
import pytest
from PIL import Image, ImageDraw

from blindsight import extract
from blindsight.cli import main
from blindsight.modules import containment

def scene(path, variant="nested", bg=255, ink=0, width=2):
    im=Image.new("L",(440,320),bg)
    d=ImageDraw.Draw(im)
    if variant != "removed":
        d.rectangle((20,20,419,299),outline=ink,width=width)
    d.rectangle((40,50,205,280),outline=ink,width=width)
    d.rectangle((235,50,395,280),outline=ink,width=width)
    x=70 if variant!="moved" else 265
    d.rectangle((x,100,x+99,169),outline=ink,width=width)
    im.save(path)
    return im

@pytest.mark.parametrize("bg,ink",[(255,0),(255,220),(40,200),(210,120)])
@pytest.mark.parametrize("width",[1,3])
def test_geometry_and_four_stroke_witnesses(tmp_path,bg,ink,width):
    path=tmp_path/"scene.png"
    im=scene(path,bg=bg,ink=ink,width=width)
    d=extract(str(path),modules=["containment"])
    result=d.get("containment")
    assert result.available, result.note
    frames=result.data["frames"]
    assert [f["parent"] for f in frames]==[None,0,0,1]
    assert d.containment_children(0)==[1,2]
    assert d.containment_path(0,3)==[0,1,3]
    assert d.containment_path(3,0) is None
    assert d.containment_path(3,3)==[3]
    assert d.containment_children(3)==[]
    for i in (-1,True,44):
        with pytest.raises(ValueError): d.containment_path(i,0)
        with pytest.raises(ValueError): d.containment_children(i)
    for f in frames:
        mask=np.asarray(im)<f["threshold"]
        if f["polarity"]=="light": mask=~mask
        for side,box in f["sides"].items():
            l,t,r,b=(round(x*y) for x,y in zip(box,(440,320,440,320)))
            strip=mask[t:b,l:r]
            axis=1 if side in ("top","bottom") else 0
            assert np.any(np.all(strip,axis=axis)), (side,box)
    assert d.to_json()==extract(str(path),modules=["containment"]).to_json()

def test_rearrangement_and_border_removal_change_queries(tmp_path):
    path=tmp_path/"original.png"
    scene(path)
    original=extract(str(path),modules=["containment"])
    assert original.containment_path(1,3)==[1,3]
    scene(path,"moved")
    moved=extract(str(path),modules=["containment"])
    assert moved.containment_path(1,3) is None
    assert moved.containment_path(2,3)==[2,3]
    scene(path,"removed")
    removed=extract(str(path),modules=["containment"])
    assert removed.containment_children(0)==[2]
    assert removed.containment_children(1)==[]
    assert len(removed.get("containment").data["frames"])==3

def test_shared_edge_ambiguity_same_raster(tmp_path):
    # Two frame borders + two lines = three rectangles sharing two sides.
    # Different source intentions, exactly equal raster; do not invent a middle frame.
    a=Image.new("L",(640,240),255)
    b=a.copy()
    for im in (a,b):
        draw=ImageDraw.Draw(im)
        for box in ((20,40,180,200),(460,40,620,200)):
            draw.rectangle(box,outline=0,width=1)
    draw=ImageDraw.Draw(a)
    for y in (95,145): draw.line((180,y,460,y),fill=0)
    ImageDraw.Draw(b).rectangle((180,95,460,145),outline=0,width=1)
    assert a.tobytes()==b.tobytes()
    results=[]
    for name,im in (("a",a),("b",b)):
        path=tmp_path/(name+".png");im.save(path)
        results.append(extract(str(path),modules=["containment"]).get("containment").data)
    assert results[0]==results[1]
    assert len(results[0]["frames"])==2
    assert all(f["parent"] is None for f in results[0]["frames"])

def test_blank_and_open_rectangles(tmp_path):
    path=tmp_path/"open.png"
    im=Image.new("L",(320,240),255)
    d=ImageDraw.Draw(im)
    d.line(((30,20),(290,20),(290,220),(30,220)),fill=0,width=2)
    d.rectangle((70,80,220,150),outline=0,width=2)
    im.save(path)
    result=extract(str(path),modules=["containment"]).get("containment").data
    assert len(result["frames"])==1
    assert result["frames"][0]["parent"] is None
    for shape in [(1,1),(640,2),(320,240)]:
        Image.new("L",shape,0).save(path)
        assert extract(str(path),modules=["containment"]).get("containment").data["frames"]==[]

def test_explicit_unavailable_and_budget(tmp_path,monkeypatch):
    path=tmp_path/"scene.png";scene(path)
    desc=extract(str(path),modules=["stats"])
    assert desc.containment_path(0,0) is None
    assert desc.containment_children(0) is None
    monkeypatch.setattr(containment,"_MAX_FRAMES",2)
    d=extract(str(path),modules=["containment","stats"])
    data=d.get("containment").data
    assert data["frame_budget_exceeded"] and data["frames"]==[]
    assert d.get("stats").available
    monkeypatch.setattr(containment,"cv2",None)
    d=extract(str(path),modules=["containment","stats"])
    assert not d.get("containment").available
    assert d.containment_path(0,0) is None
    assert d.get("stats").available

def test_cli_and_default_opt_in(tmp_path,capsys):
    path=tmp_path/"scene.png";scene(path)
    assert main([str(path),"-m","containment","-f","json"])==0
    assert json.loads(capsys.readouterr().out)==extract(str(path),modules=["containment"]).to_json()
    assert extract(str(path)).get("containment") is None
