"""Scoped routes compose observed frame ancestry with visible stroke paths."""
from __future__ import annotations

import json

import pytest
from PIL import Image, ImageDraw, ImageOps

from blindsight import ImageDescriptor, ModuleResult, extract
from blindsight.cli import main
from blindsight.context import load_context
from blindsight.modules import containment, diagram, scoped_diagram


def nested(tmp_path, *, gap=False, inverted=False, scale=1, boundary=False):
    im=Image.new("L",(760,360),255)
    d=ImageDraw.Draw(im)
    for frame in ((10,10,749,349),(70,50,689,309)):
        d.rectangle(frame,outline=0,width=2)
    for x in (115,335,555):
        d.rectangle((x,125,x+90,215),outline=0,width=3)
    for x in (205,425):
        d.line((x,170,x+130,170),fill=0,width=3)
        d.polygon([(x+130,170),(x+113,163),(x+113,177)],fill=0)
    if gap:
        d.rectangle((260,160,270,180),fill=255)
    if boundary:
        d.line((260,170,260,50),fill=0,width=3)
    if inverted:
        im=ImageOps.invert(im)
    if scale!=1:
        im=im.resize((im.width*scale,im.height*scale),Image.Resampling.NEAREST)
    p=tmp_path/"nested.png"
    im.save(p)
    return str(p)


@pytest.mark.parametrize("inverted",[False,True])
@pytest.mark.parametrize("scale",[1,3])
def test_nested_route_and_original_coordinates(tmp_path,inverted,scale):
    p=nested(tmp_path,inverted=inverted,scale=scale)
    d=extract(p,modules=["scoped_diagram"])
    data=d.get("scoped_diagram").data
    assert data["containment"]==extract(p,modules=["containment"]).get("containment").data
    scope=next(s for s in data["scopes"] if s["frame"]==1)
    assert d.scoped_diagram_path(1,0,2)=={"frames":[0,1],"links":[0,1]}
    assert d.scoped_diagram_path(1,2,0) is None
    assert d.scoped_diagram_path(1,2,0,directed=False)=={"frames":[0,1],"links":[1,0]}
    assert d.scoped_diagram_path(1,0,0)=={"frames":[0,1],"links":[]}
    assert extract(p,modules=["diagram"]).diagram_path(0,1) is None
    # Check direct position in original normalized coordinates even after
    # working-raster resampling. Every route segment is witnessed in that
    # working crop, not inferred by a crop-relative coordinate mistake.
    ctx=load_context(p)
    h,w=ctx.gray.shape
    for n,x in zip(scope["graph"]["nodes"],(115,335,555)):
        assert n["box"][0]==pytest.approx(x/760, abs=2/w)
        assert n["box"][1]==pytest.approx(125/360, abs=2/h)
    for link in scope["graph"]["links"]:
        for (x,y),(u,v) in zip(link["path"],link["path"][1:]):
            assert (x==u)!=(y==v)
            pixel=ctx.gray[int((y+v)/2*h),int((x+u)/2*w)]
            assert pixel>95 if inverted else pixel<160
    assert "Frame 0 / 1" in d.to_text()
    assert data==extract(p,modules=["scoped_diagram"]).get("scoped_diagram").data


@pytest.mark.parametrize("control",["gap","boundary"])
def test_gap_or_crop_boundary_discards_only_affected_route(tmp_path,control):
    p=nested(tmp_path,**{control:True})
    d=extract(p,modules=["scoped_diagram"])
    assert d.scoped_diagram_path(1,0,2) is None
    result=d.scoped_diagram_path(1,1,2)
    assert result=={"frames":[0,1],"links":[0]}
    scope=next(s for s in d.get("scoped_diagram").data["scopes"] if s["frame"]==1)
    if control=="boundary":
        assert scope["graph"]["rejected"]["crop_boundary"]==1


def test_suppress_ambiguous_hierarchy_and_budget(tmp_path,monkeypatch):
    p=nested(tmp_path)
    original=containment.run
    def ambiguous(ctx):
        data=original(ctx)
        data["ambiguous_parents"]=[{"frame":0,"candidates":[1,2]}]
        return data
    monkeypatch.setattr(containment,"run",ambiguous)
    d=extract(p,modules=["scoped_diagram"])
    data=d.get("scoped_diagram").data
    assert data["scopes"]==[]
    assert all(s["reason"]=="ambiguous_enclosure" for s in data["skipped_frames"])
    assert d.scoped_diagram_path(1,0,2) is None
    monkeypatch.setattr(containment,"run",original)
    monkeypatch.setattr(scoped_diagram,"_MAX_SCOPES",1)
    d=extract(p,modules=["scoped_diagram"])
    data=d.get("scoped_diagram").data
    assert data["scope_budget_exceeded"]
    assert len(data["containment"]["frames"])==5
    assert data["scopes"]==[]


def test_opt_in_unavailable_and_cli(tmp_path,monkeypatch,capsys):
    p=nested(tmp_path)
    assert extract(p).get("scoped_diagram") is None
    assert main([p,"-m","scoped_diagram","-f","json"])==0
    assert json.loads(capsys.readouterr().out)==extract(p,modules=["scoped_diagram"]).to_json()
    monkeypatch.setattr(diagram,"cv2",None)
    d=extract(p,modules=["stats","scoped_diagram"])
    assert d.get("stats").available
    assert not d.get("scoped_diagram").available
    assert d.scoped_diagram_path(0,0,1) is None


def test_query_validation(tmp_path):
    d=extract(nested(tmp_path),modules=["scoped_diagram"])
    with pytest.raises(ValueError,match="expected scoped diagram frame ID"):
        d.scoped_diagram_path(True,0,2)
    with pytest.raises(ValueError,match="expected diagram node IDs"):
        d.scoped_diagram_path(1,0,50)
    data=d.get("scoped_diagram").data
    data["scopes"].append(data["scopes"][0])
    with pytest.raises(ValueError,match="malformed scoped diagram data"):
        d.scoped_diagram_path(1,0,2)
    data["scopes"].pop()
    data["containment"]["frames"][0]["parent"]=1
    with pytest.raises(ValueError,match="malformed containment frame data"):
        d.scoped_diagram_path(1,0,2)
    assert ImageDescriptor("x",1,1).scoped_diagram_path(0,0,1) is None
    bad=ImageDescriptor("x",1,1,[ModuleResult("scoped_diagram","",True,{})])
    with pytest.raises(ValueError):
        bad.scoped_diagram_path(0,0,1)


def test_real_overlap_prevents_local_route(tmp_path):
    im=Image.new("L",(720,420),255)
    d=ImageDraw.Draw(im)
    for f in [(30,30,460,330),(260,160,690,390),(60,70,160,140),(300,70,400,140)]:
        d.rectangle(f,outline=0,width=2)
    d.line((160,105,300,105),fill=0,width=2)
    p=tmp_path/"overlap.png"
    im.save(p)
    data=extract(str(p),modules=["scoped_diagram"]).get("scoped_diagram").data
    assert data["containment"]["overlapping_or_touching"]
    assert data["scopes"]==[]
    assert any(s["reason"]=="ambiguous_enclosure" for s in data["skipped_frames"])


def test_pixel_pass_budget_and_containment_refusal(tmp_path,monkeypatch):
    p=nested(tmp_path)
    monkeypatch.setattr(scoped_diagram,"_MAX_PIXEL_PASSES",1)
    data=extract(p,modules=["scoped_diagram"]).get("scoped_diagram").data
    assert data["scope_budget_exceeded"] and data["scopes"]==[]
    monkeypatch.setattr(containment,"_MAX_FRAMES",1)
    data=extract(p,modules=["scoped_diagram"]).get("scoped_diagram").data
    assert data["containment"]["frame_budget_exceeded"] and data["scopes"]==[]


@pytest.mark.parametrize("bad_id", [-1, True, 123, 0.0, None])
def test_mutable_scope_ids_rejected_in_render_and_query(tmp_path, bad_id):
    d = extract(nested(tmp_path), modules=["scoped_diagram"])
    data = d.get("scoped_diagram").data
    data["scopes"][0]["frame"] = bad_id
    with pytest.raises(ValueError, match="malformed scoped diagram data"):
        d.to_text()
    with pytest.raises(ValueError, match="malformed scoped diagram data"):
        d.scoped_diagram_path(1, 0, 2)


def test_duplicate_scope_id_rejected_in_render_and_query(tmp_path):
    d = extract(nested(tmp_path), modules=["scoped_diagram"])
    data = d.get("scoped_diagram").data
    data["scopes"].append(data["scopes"][0])
    with pytest.raises(ValueError, match="malformed scoped diagram data"):
        d.to_text()
    with pytest.raises(ValueError, match="malformed scoped diagram data"):
        d.scoped_diagram_path(1, 0, 2)


@pytest.mark.parametrize("bad_parent", [True, -1, 123, 0.0])
def test_mutable_parent_ids_rejected_in_render_and_query(tmp_path, bad_parent):
    d = extract(nested(tmp_path), modules=["scoped_diagram"])
    data = d.get("scoped_diagram").data
    data["containment"]["frames"][0]["parent"] = bad_parent
    with pytest.raises(ValueError, match="malformed containment frame data"):
        d.to_text()
    with pytest.raises(ValueError, match="malformed containment frame data"):
        d.scoped_diagram_path(1, 0, 2)


@pytest.mark.parametrize("cycle", ["self", "pair", "unvisited"])
def test_mutable_parent_cycles_terminate_in_render_and_query(tmp_path, cycle):
    # A subprocess timeout makes a reintroduced infinite loop fail the test
    # instead of wedging pytest or exhausting memory.
    import subprocess
    import sys

    p = nested(tmp_path)
    code = """
from blindsight import extract
import sys
d = extract(sys.argv[1], modules=["scoped_diagram"])
frames = d.get("scoped_diagram").data["containment"]["frames"]
kind = sys.argv[2]
if kind == "self":
    frames[1]["parent"] = 1
elif kind == "pair":
    frames[0]["parent"] = 1
else:
    frames[2]["parent"] = 3
    frames[3]["parent"] = 2
for call in (d.to_text, lambda: d.scoped_diagram_path(1, 0, 2)):
    try:
        call()
    except ValueError as exc:
        assert "malformed containment frame data" in str(exc)
    else:
        raise AssertionError("invalid parent cycle accepted")
"""
    subprocess.run([sys.executable, "-c", code, p, cycle], check=True, timeout=5)


@pytest.mark.parametrize("mutation", ["duplicate_node", "bool_node", "negative_end", "bool_head", "duplicate_head"])
def test_mutable_graph_ids_rejected_in_render_and_query(tmp_path, mutation):
    d = extract(nested(tmp_path), modules=["scoped_diagram"])
    graph = next(s["graph"] for s in d.get("scoped_diagram").data["scopes"] if s["frame"] == 1)
    if mutation == "duplicate_node":
        graph["nodes"][1]["id"] = graph["nodes"][0]["id"]
    elif mutation == "bool_node":
        graph["nodes"][1]["id"] = True
    elif mutation == "negative_end":
        graph["links"][0]["ends"][0] = -1
    elif mutation == "bool_head":
        graph["links"][0]["heads"] = [True]
    else:
        graph["links"][0]["heads"] *= 2
    with pytest.raises(ValueError, match="malformed diagram graph data"):
        d.to_text()
    with pytest.raises(ValueError, match="malformed diagram graph data"):
        d.scoped_diagram_path(1, 0, 2)


def test_deep_validated_parent_snapshot_is_iterative():
    # Large, manually assembled payload exercises the shared traversal.
    # Real extraction has a much smaller frame cap.
    count = 25_000
    frames = [{"id": i, "parent": i - 1 if i else None, "box": [0, 0, 1, 1]}
              for i in range(count)]
    graph = {"nodes": [{"id": 0, "box": [.1, .1, .2, .2]},
                       {"id": 1, "box": [.8, .1, .9, .2]}],
             "links": [{"ends": [0, 1], "heads": [1], "path": [[.2, .15], [.8, .15]]}],
             "rejected": {}}
    data = {"containment": {"frames": frames, "frame_budget_exceeded": False},
            "scopes": [{"frame": count - 1, "graph": graph}],
            "skipped_frames": [], "scope_budget_exceeded": False}
    d = ImageDescriptor("x", 1, 1,
                        [ModuleResult("scoped_diagram", "Scoped", True, data,
                                      render=scoped_diagram.render)])
    assert d.scoped_diagram_path(count - 1, 0, 1) == {"frames": list(range(count)), "links": [0]}
    assert f" / {count - 1} [" in d.to_text()
    # The prior query result cannot be changed by later data mutation;
    # recreating the ancestry must validate again rather than cache it.
    frames[0]["parent"] = count - 1
    with pytest.raises(ValueError, match="malformed containment frame data"):
        d.scoped_diagram_path(count - 1, 0, 1)
    with pytest.raises(ValueError, match="malformed containment frame data"):
        d.to_text()


def test_invalid_containment_output_does_not_hang_scoped_extraction(tmp_path, monkeypatch):
    original = containment.run
    def invalid(ctx):
        data = original(ctx)
        data["frames"][0]["parent"] = 0
        return data
    monkeypatch.setattr(containment, "run", invalid)
    d = extract(nested(tmp_path), modules=["stats", "scoped_diagram"])
    assert d.get("stats").available
    result = d.get("scoped_diagram")
    assert not result.available
    assert "malformed containment frame data" in result.note
