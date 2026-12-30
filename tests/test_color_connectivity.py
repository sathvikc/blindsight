"""Exact selected-pixel component membership; independent scalar BFS witnesses."""
from collections import deque
import json

import jsonschema
import numpy as np
from PIL import Image
import pytest

from blindsight import measure_color_connectivity, measure_color_regions, mcp_server
from blindsight import color_regions as native
from blindsight.cli import main
from blindsight.color_connectivity import render_color_connectivity, run_connectivity_query
from blindsight.mcp_schemas import OUTPUT_SCHEMAS

QUERY={"color":"#112233","points":[[0,0]]}


def save(tmp_path, values, name="panel.png"):
    p=tmp_path/name
    Image.fromarray(values).save(p)
    return p


def scalar_oracle(arr,points,color,tolerance):
    h,w,_=arr.shape
    match=lambda x,y: all(abs(int(c)-t)<=tolerance for c,t in zip(arr[y,x],color))
    members={}
    groups=[]
    seeds=[]
    for x,y in points:
        if not match(x,y):
            seeds.append({"point":[x,y],"matches_color":False,"group":None})
            continue
        if (x,y) not in members:
            gid=len(groups)+1;queue=deque([(x,y)]);members[x,y]=gid;seen=[]
            while queue:
                px,py=queue.popleft();seen.append((px,py))
                for dy in (-1,0,1):
                    for dx in (-1,0,1):
                        qx,qy=px+dx,py+dy
                        if 0<=qx<w and 0<=qy<h and (qx,qy) not in members and match(qx,qy):
                            members[qx,qy]=gid;queue.append((qx,qy))
            xx,yy=zip(*seen)
            groups.append({"group":gid,"matched_pixels":len(seen),
                           "box_pixels":[min(xx),min(yy),max(xx)+1,max(yy)+1]})
        seeds.append({"point":[x,y],"matches_color":True,"group":members[x,y]})
    return seeds,groups


@pytest.mark.parametrize("tolerance",[0,1,8,255])
def test_seeded_scalar_oracle(tmp_path,tolerance):
    rng=np.random.default_rng(99)
    palette=np.array([[17,34,51],[18,34,51],[25,34,51],[26,34,51],[0,0,0],[255,255,255]],np.uint8)
    for i in range(15):
        h,w=map(int,rng.integers(1,24,size=2))
        a=palette[rng.integers(len(palette),size=(h,w))]
        points=[(int(rng.integers(w)),int(rng.integers(h))) for j in range(28)]+[(0,0),(w-1,h-1),(0,0),(w-1,0)]
        p=save(tmp_path,a)
        result=measure_color_connectivity(p,"#112233",points=tuple(points),tolerance=tolerance)
        expected_seeds,expected_groups=scalar_oracle(a,points,(17,34,51),tolerance)
        assert result["points"]==[list(pt) for pt in points]
        assert result["seeds"]==expected_seeds and result["groups"]==expected_groups
        assert result["image_size"]==[w,h] and result["connectivity"]==8


def test_holes_diagonal_bridge_and_nonmatch(tmp_path):
    a=np.full((15,15,3),255,np.uint8);color=(17,34,51)
    a[1,1:13]=color;a[12,1:13]=color;a[1:13,1]=color;a[1:13,12]=color
    a[5,5]=color;a[6,6]=color;a[8,8]=color;a[7,7]=(17,34,52)
    pts=[[5,5],[12,12],[6,6],[1,1],[7,7],[8,8],[0,0],[5,5]]
    p=save(tmp_path,a)
    out=measure_color_connectivity(p,"#112233",points=pts)
    assert [s["group"] for s in out["seeds"]]==[1,2,1,2,None,3,None,1]
    assert out["groups"]==[{"group":1,"matched_pixels":2,"box_pixels":[5,5,7,7]},
                           {"group":2,"matched_pixels":44,"box_pixels":[1,1,13,13]},
                           {"group":3,"matched_pixels":1,"box_pixels":[8,8,9,9]}]
    wider=measure_color_connectivity(p,"#112233",points=pts,tolerance=1)
    assert [s["group"] for s in wider["seeds"]]==[1,2,1,2,1,1,None,1]
    assert wider["groups"][0]["matched_pixels"]==4
    # Exact color-connected gap only; changing one bridge pixel breaks the diagonal.
    a[6,6]=255;p=save(tmp_path,a,"cut.png")
    broken=measure_color_connectivity(p,"#112233",points=pts,tolerance=1)
    assert broken["seeds"][0]["group"] != broken["seeds"][5]["group"]
    assert broken["seeds"][0]["matches_color"] and broken["seeds"][5]["matches_color"]


def test_near_max_fragmentation_bounded_scratch_and_single_decode(tmp_path,monkeypatch):
    a=np.full((976,4096,3),255,np.uint8)
    a[::2,::2]=(17,34,51)
    p=save(tmp_path,a)
    loads=[];sizes=[];ids=[]
    old_load=native.load_measured_source;old_equal=np.equal
    def load(*args,**kwargs):
        loads.append(1);return old_load(*args,**kwargs)
    def equal(*args,**kwargs):
        out=kwargs.get("out")
        if isinstance(out,np.ndarray) and len(args)==2 and args[0].dtype==np.int32:
            sizes.append((args[0].nbytes,out.nbytes));ids.append(id(out))
        return old_equal(*args,**kwargs)
    monkeypatch.setattr(native,"load_measured_source",load)
    monkeypatch.setattr(np,"equal",equal)
    monkeypatch.setattr(native.cv2,"connectedComponentsWithStatsWithAlgorithm",
                        lambda *a,**k:pytest.fail("all-component statistics allocated"))
    pts=[[2*i,0] for i in range(32)]
    out=measure_color_connectivity(p,"#112233",points=pts)
    assert loads==[1] and len(sizes)==32 and len(set(ids))==1
    assert sizes==[(976*4096*4,976*4096)]*32
    assert len(out["groups"])==32 and [s["group"] for s in out["seeds"]]==list(range(1,33))
    assert all(g=={"group":i+1,"matched_pixels":1,"box_pixels":[2*i,0,2*i+1,1]} for i,g in enumerate(out["groups"]))
    jsonschema.validate(out,OUTPUT_SCHEMAS["measure_color_connectivity"])


def test_dense_and_zero_match_avoids_label(tmp_path,monkeypatch):
    p=save(tmp_path,np.zeros((976,4096,3),np.uint8))
    out=measure_color_connectivity(p,"#000000",points=[[4095,975],[0,0],[4095,975]])
    assert out["groups"]==[{"group":1,"matched_pixels":976*4096,"box_pixels":[0,0,4096,976]}]
    monkeypatch.setattr(native,"_label_mask",lambda a:pytest.fail("labeling when no seed matches"))
    out=measure_color_connectivity(p,"#112233",points=[[4095,975],[0,0]])
    assert out["groups"]==[] and all(s["group"] is None and not s["matches_color"] for s in out["seeds"])


@pytest.mark.parametrize("options",[
    {"color":"black"},{"points":None},{"points":[]},{"points":[[0,0]]*33},
    {"points":[None]},{"points":[[1]]},{"points":[[1,2,3]]},{"points":[[False,0]]},
    {"points":[[0,1.0]]},{"points":[[-1,0]]},{"points":[[4096,0]]},{"points":["00"]},
    {"points":[[0,0],[0,4096]]},{"tolerance":False},{"tolerance":256}
])
def test_invalid_query_before_path(options):
    class Unread:
        def __fspath__(self):
            pytest.fail("invalid points reached source")
    with pytest.raises(ValueError):
        measure_color_connectivity(Unread(),**(QUERY|options))


@pytest.mark.parametrize("points",[[[3,0]],[[0,2]],[[0,0],[2,2]]])
def test_all_physical_geometry_preflight(tmp_path,monkeypatch,points):
    p=save(tmp_path,np.zeros((2,3,3),np.uint8))
    monkeypatch.setattr(native,"load_measured_source",lambda *a,**k:pytest.fail("invalid point decoded"))
    with pytest.raises(ValueError,match="outside"):
        measure_color_connectivity(p,"#000000",points=points)


@pytest.mark.parametrize("kind",["animated.gif","unsupported.tiff","oversized.png","bytes.png"])
def test_abstain_no_groups_or_seeds(tmp_path,kind):
    p=tmp_path/kind
    if kind=="bytes.png":
        with p.open("wb") as fh:fh.truncate(32*1024*1024+1)
    elif kind=="animated.gif":
        Image.new("RGB",(2,2),"red").save(p,save_all=True,append_images=[Image.new("RGB",(2,2),"blue")])
    else:
        Image.new("RGB",(4097,1) if kind=="oversized.png" else (2,2),"red").save(p)
    out=measure_color_connectivity(p,**QUERY)
    assert out["status"]=="abstain" and out["seeds"]==out["groups"]==[]
    assert out["reason"]==measure_color_regions(p,"#112233")["reason"]
    assert (out["image_size"] is None)==(kind=="bytes.png")
    assert out["reason"] in render_color_connectivity(out)
    jsonschema.validate(out,OUTPUT_SCHEMAS["measure_color_connectivity"])


def test_same_native_alpha_gray16_exif_policy(tmp_path):
    p=save(tmp_path,np.array([[[17,34,51,0],[17,34,51,255],[255,255,255,255]]],np.uint8))
    out=measure_color_connectivity(p,"#ffffff",points=[[0,0],[1,0],[2,0]])
    assert [s["group"] for s in out["seeds"]]==[1,None,2]
    assert out["groups"]==[{"group":1,"matched_pixels":1,"box_pixels":[0,0,1,1]},
                           {"group":2,"matched_pixels":1,"box_pixels":[2,0,3,1]}]
    gray=save(tmp_path,np.array([[0,32768,65535]],np.uint16),"gray.png")
    out=measure_color_connectivity(gray,"#808080",points=[[0,0],[1,0],[2,0]])
    assert [s["group"] for s in out["seeds"]]==[None,1,None]
    assert out["groups"][0]["matched_pixels"]==measure_color_regions(gray,"#808080")["matched_pixels"]
    pal=Image.new("P",(3,1));pal.putpalette([17,34,51,17,34,51,255,255,255]+[0]*759)
    pal.putdata([0,1,2]);p=tmp_path/"p.png";pal.save(p,transparency=bytes([0,255,255]))
    assert [s["group"] for s in measure_color_connectivity(p,"#112233",points=[[0,0],[1,0],[2,0]])["seeds"]]==[None,1,None]
    im=Image.new("RGB",(5,3),"red");exif=im.getexif();exif[274]=6
    p=tmp_path/"native.jpg";im.save(p,exif=exif)
    with Image.open(p) as decoded:color="#%02x%02x%02x"%decoded.getpixel((0,0))
    out=measure_color_connectivity(p,color,points=[[4,2],[0,0]])
    assert out["image_size"]==[5,3] and out["exif_applied"] is False and out["groups"][0]["matched_pixels"]==15


def call(args):
    return mcp_server.handle_message({"jsonrpc":"2.0","id":1,"method":"tools/call",
        "params":{"name":"measure_color_connectivity","arguments":args}})["result"]


def test_transport_and_schema_errors(tmp_path,capsys):
    p=save(tmp_path,np.array([[[17,34,51],[255,255,255],[17,34,51]]],np.uint8))
    q={"color":"#112233","points":[[2,0],[0,0],[1,0],[2,0]]}
    out=measure_color_connectivity(p,**q)
    assert main([str(p),"--measure-color-connectivity",json.dumps(q),"-f","json"])==0
    assert json.loads(capsys.readouterr().out)==out
    assert main([str(p),"--measure-color-connectivity",json.dumps(q)])==0
    assert capsys.readouterr().out.strip()==render_color_connectivity(out)
    assert json.loads(call({"source":str(p),**q,"format":"json"})["content"][0]["text"])==out
    assert call({"source":str(p),**q})["content"][0]["text"]==render_color_connectivity(out)
    schema=OUTPUT_SCHEMAS["measure_color_connectivity"];jsonschema.validate(out,schema)
    wrong=json.loads(json.dumps(out));wrong["seeds"][2]["group"]=1
    with pytest.raises(jsonschema.ValidationError):jsonschema.validate(wrong,schema)
    wrong=json.loads(json.dumps(out));wrong["seeds"][0]["group"]=None
    with pytest.raises(jsonschema.ValidationError):jsonschema.validate(wrong,schema)
    for bad in [{"format":"html"},{"source":17},{"unknown":1},{"crop":[0,0,1,1]}]:
        assert call({"source":str(p),**q,**bad})["isError"]
    for invalid in ["{}", "[]", '{"color":"#112233","color":"#000000"}', '{"tolerance":NaN}']:
        assert main([str(p),"--measure-color-connectivity",invalid])==1
    with pytest.raises(SystemExit):
        main([str(p),"--measure-color-connectivity",json.dumps(q),"--measure-color-connectivity",json.dumps(q)])
    with pytest.raises(SystemExit):
        main([str(p),"--measure-color-connectivity",json.dumps(q),"--crop","0","0","1","1"])
    assert main([str(p),"--measure-color-connectivity",json.dumps(q),"--modules","stats"])==2
    assert main([str(p),"--measure-color-connectivity",json.dumps(q),"--color-tolerance","1"])==2
    with pytest.raises(ValueError):run_connectivity_query(p,[])


def test_legacy_bounding_rect_last_row_two_pixels(tmp_path):
    # OpenCV 4.8's uint8 mask boundingRect can report width 1 here.
    # The independently witnessed selected component has two actual pixels.
    a=np.zeros((2,2,3),np.uint8);a[1,:]=(17,34,51)
    p=save(tmp_path,a);points=[[0,1],[1,1],[0,0]]
    out=measure_color_connectivity(p,"#112233",points=points)
    seeds,groups=scalar_oracle(a,points,(17,34,51),0)
    assert out["seeds"]==seeds and out["groups"]==groups==[{"group":1,"matched_pixels":2,"box_pixels":[0,1,2,2]}]
    jsonschema.validate(out,OUTPUT_SCHEMAS["measure_color_connectivity"])


def test_mask_projection_small_edge_geometry(tmp_path):
    # Native image dimensions, including widths that misalign legacy OpenCV
    # mask rows. Use actual decoded PNGs and independent scalar BFS.
    for h in range(1,10):
        for w in range(1,18):
            a=np.zeros((h,w,3),np.uint8);a[-1,:min(w,3)]=(17,34,51)
            if w>6:a[-1,-1]=(17,34,51)
            p=save(tmp_path,a);points=[[min(w-1,2),h-1],[w-1,h-1],[0,0],[0,h-1]]
            out=measure_color_connectivity(p,"#112233",points=points)
            seeds,groups=scalar_oracle(a,points,(17,34,51),0)
            assert out["seeds"]==seeds and out["groups"]==groups,(w,h,out,groups)


def test_single_pixel_connectivity_match_and_miss(tmp_path):
    p=save(tmp_path,np.array([[[17,34,51]]],np.uint8))
    hit=measure_color_connectivity(p,"#112233",points=[[0,0],[0,0]])
    assert hit["groups"]==[{"group":1,"matched_pixels":1,"box_pixels":[0,0,1,1]}]
    assert [s["group"] for s in hit["seeds"]]==[1,1]
    miss=measure_color_connectivity(p,"#ffffff",points=[[0,0]])
    assert miss["groups"]==[] and miss["seeds"]==[{"point":[0,0],"matches_color":False,"group":None}]
    jsonschema.validate(hit,OUTPUT_SCHEMAS["measure_color_connectivity"])
    jsonschema.validate(miss,OUTPUT_SCHEMAS["measure_color_connectivity"])
