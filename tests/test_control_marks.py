"""Opt-in small outlined mark evidence and interface tests."""
from __future__ import annotations

import io
import json

import cv2
import numpy as np
import pytest

from blindsight import extract, mcp_server
from blindsight.cli import main
from blindsight.extractor import resolve_modules
from blindsight.modules import control_marks, load_registry


def scene(tmp_path, kind="square", negative=False, big=False, crossing=False):
    img = np.full((460, 650, 3), 245, np.uint8)
    color = (40, 40, 40)
    for i in range(5):
        x, y, s = 60, 38 + 78 * i, 36
        if kind == "square":
            cv2.rectangle(img, (x,y), (x+s-1,y+s-1), color, 2, cv2.LINE_AA)
            if i % 2:
                end=[x+s+12,y-6] if crossing else [x+s-9,y+8]
                cv2.polylines(img,[np.int32([[x+8,y+18],[x+16,y+28],end])],False,color,4 if crossing else 2,cv2.LINE_AA)
        else:
            cv2.circle(img,(x+s//2,y+s//2),s//2,color,2,cv2.LINE_AA)
            if i % 2:
                cv2.circle(img,(x+s//2,y+s//2),s//5,color,-1,cv2.LINE_AA)
        if not negative:
            cv2.putText(img,f"Option {i+1} local",(125,y+27),cv2.FONT_HERSHEY_SIMPLEX,.7,color,1,cv2.LINE_AA)
    if big:
        canvas=np.full((1380,1950,3),245,np.uint8)
        canvas[:img.shape[0],:img.shape[1]]=img
        img=canvas
    path=tmp_path/"marks.png";assert cv2.imwrite(str(path),img)
    return str(path)


@pytest.mark.parametrize("kind",["square","circle"])
def test_mark_states(tmp_path,kind):
    path=scene(tmp_path,kind)
    d=extract(path,modules=["control_marks"]).get("control_marks")
    assert d.available and d.data["status"]=="observed"
    marks=d.data["controls"]
    assert len(marks)==5
    assert [m["kind"] for m in marks]==[kind]*5
    assert [m["state"] for m in marks]==["empty","marked","empty","marked","empty"]
    assert all(0<=v<=1 for m in marks for v in m["box"])
    assert all(len(m["outline_support"])==4 for m in marks)
    assert all(m["interior_pixels"]>=m["interior_ink_pixels"] for m in marks)


def test_large_coordinates(tmp_path):
    d=extract(scene(tmp_path,big=True),modules=["control_marks"]).get("control_marks").data
    assert d["status"]=="observed" and len(d["controls"])==5
    assert max(d["working_size"])==1600
    for r in d["controls"]:
        assert abs(r["box"][0]-60/1950)<.01


def test_unlabeled_negative(tmp_path):
    d=extract(scene(tmp_path,negative=True),modules=["control_marks"]).get("control_marks").data
    assert not d["controls"] and d["status"]=="none"


def test_dark_and_small(tmp_path):
    p=tmp_path/"tiny.png"; assert cv2.imwrite(str(p),np.full((9,20,3),30,np.uint8))
    assert extract(str(p),modules=["control_marks"]).get("control_marks").data["controls"]==[]


def test_selection_and_caps(tmp_path,monkeypatch):
    assert control_marks not in resolve_modules(load_registry(),None,"opencv")
    monkeypatch.setattr(control_marks,"_MAX_RAW_PROPOSALS",0)
    d=extract(scene(tmp_path),modules=["control_marks"]).get("control_marks").data
    assert d=={"status":"ambiguous","reason":"proposal_limit","controls":[]}


def test_unavailable(tmp_path,monkeypatch):
    path=scene(tmp_path);monkeypatch.setattr(control_marks,"cv2",None)
    assert not extract(path,modules=["control_marks"]).get("control_marks").available


def test_cli_mcp(tmp_path,capsys):
    path=scene(tmp_path)
    d=extract(path,modules=["control_marks"])
    assert main([path,"-m","control_marks","-f","json"])==0
    assert json.loads(capsys.readouterr().out)==d.to_json()
    messages=[{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"describe_image","arguments":{"source":path,"format":"json","modules":["control_marks"]}}},
              {"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"describe_image","arguments":{"source":path,"format":"text","modules":["control_marks"]}}},
              {"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"capabilities","arguments":{}}}]
    out=io.StringIO()
    mcp_server.serve(stdin=io.StringIO("".join(json.dumps(m)+"\n" for m in messages)),stdout=out)
    responses=[json.loads(x)["result"]["content"][0]["text"] for x in out.getvalue().splitlines()]
    assert json.loads(responses[0])==d.to_json()
    assert responses[1]==d.to_text()
    assert "opt-in outlined-mark geometry and interior ink" in responses[2]

@pytest.mark.parametrize("big",[False,True])
def test_crossing_marks_conservatively_missed(tmp_path,big):
    # Original test fixture: two protruding strokes now abstain; the three
    # blank outlines still survive. Never relabel the missed marks as empty.
    d=extract(scene(tmp_path,big=big,crossing=True),modules=["control_marks"]).get("control_marks").data
    assert d["status"]=="observed"
    assert [m["state"] for m in d["controls"]]==["empty"]*3
    height=1380 if big else 460
    assert [round(m["box"][1]*height/78) for m in d["controls"]]==[0,2,4]


@pytest.mark.parametrize("kind",["O","Q","D","0","grid"])
def test_peer_glyph_and_shared_grid_regressions(tmp_path,kind):
    img=np.full((480,620,3),245,np.uint8)
    c=(20,20,20)
    for i in range(5):
        x=65;y=50+65*i;s=24
        if kind=="grid":
            for k in range(3):cv2.rectangle(img,(x+k*s,y),(x+(k+1)*s,y+s),c,1)
        else:cv2.putText(img,kind,(x,y+s),0,.8,c,2,cv2.LINE_AA)
        cv2.putText(img,"Row item "+str(i),(x+s+22,y+s-3),0,.55,c,1,cv2.LINE_AA)
    p=tmp_path/"peer.png";assert cv2.imwrite(str(p),img)
    d=extract(str(p),modules=["control_marks"]).get("control_marks").data
    assert d["status"]=="none" and d["controls"]==[]


def test_perimeter_preflight_preserves_supported_geometry():
    """A necessary witness must never reject a later valid candidate."""
    boxes=[]
    g=np.full((520,700),245,np.uint8)
    for i,s in enumerate((8,10,12,16,22,32,48,64)):
        for j in range(2):
            x=18+i*84;y=30+j*160
            color=30 if j==0 else 110
            if j==0:
                cv2.rectangle(g,(x,y),(x+s-1,y+s-1),color,1,cv2.LINE_AA)
            else:
                cv2.circle(g,(x+s//2,y+s//2),s//2-1,color,1,cv2.LINE_AA)
            for dx in (-1,0,1):
                for dy in (-1,0,1):
                    for dw in (-1,0,1):
                        w=s+dw;h=s+dw
                        if 8<=w<=64:
                            boxes.append((x+dx,y+dy,w,h))
    # Clearly impossible candidates are rejected; include image-edge bounds.
    boxes.extend([(24,420,24,24),(0,0,8,8),(692,512,8,8)])
    mask=cv2.adaptiveThreshold(g,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,cv2.THRESH_BINARY_INV,41,13)
    geometric={b for b in boxes if control_marks._geometry(b,mask,g) is not None}
    viable=set(control_marks._preflight(boxes,g))
    assert len(geometric)>20 and geometric<=viable
    assert (24,420,24,24) not in viable and (0,0,8,8) not in viable
    assert (692,512,8,8) not in viable


def test_dense_form_preserves_all_mark_witnesses(tmp_path):
    """A repeatable crowded page, independent of the public held-out forms."""
    g=np.full((1300,1500,3),255,np.uint8)
    for col in range(3):
        for i in range(22):
            x=30+col*485;y=30+i*54
            cv2.circle(g,(x+11,y+11),10,(20,20,20),2,cv2.LINE_AA)
            if i%3==1:
                cv2.circle(g,(x+11,y+11),4,(20,20,20),-1,cv2.LINE_AA)
            cv2.putText(g,'Inspect instrument and record '+str(i),(x+38,y+15),cv2.FONT_HERSHEY_SIMPLEX,.50,(20,20,20),1,cv2.LINE_AA)
    p=tmp_path/'dense-form.png';assert cv2.imwrite(str(p),g)
    marks=extract(str(p),modules=['control_marks']).get('control_marks').data
    assert marks['status']=='observed'
    assert len(marks['controls'])==66
    assert all(m['kind']=='circle' for m in marks['controls'])
    assert sum(m['state']=='marked' for m in marks['controls'])==21
