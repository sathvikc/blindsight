"""Independent opt-in page geometry, explicit ambiguity and interface tests."""
from __future__ import annotations

import io
import json

import cv2
import numpy as np
import pytest

from blindsight import extract
from blindsight.cli import main
from blindsight.context import load_context
from blindsight.extractor import resolve_modules
from blindsight.modules import load_registry, page_outline
from blindsight import mcp_server


def scene(tmp_path, kind="sheet", big=False):
    page=np.full((480,350,3),224,np.uint8)
    if kind!="blank":
        for i in range(6):
            cv2.putText(page,f"LINE {i} DATA",(27,48+65*i),cv2.FONT_HERSHEY_SIMPLEX,.85,(30,30,30),2,cv2.LINE_AA)
    a=np.full((700,900,3),58,np.uint8)
    q=np.float32([[250,80],[610,125],[650,590],[190,620]])
    if kind=="partial":q[:,0]-=250
    if kind=="two":q=np.float32([[45,100],[385,130],[381,550],[54,580]])
    def put(q):
        t=cv2.getPerspectiveTransform(np.float32([[0,0],[349,0],[349,479],[0,479]]),q)
        b=cv2.warpPerspective(page,t,(900,700))
        mask=cv2.warpPerspective(np.full(page.shape[:2],255,np.uint8),t,(900,700))>0
        a[mask]=b[mask]
    put(q)
    if kind=="two":put(q+np.float32([445,0]))
    if big:
        a=cv2.resize(a,(2700,2100),interpolation=cv2.INTER_LINEAR)
    path=tmp_path/f"{kind}-{big}.png"
    assert cv2.imwrite(str(path),a)
    return str(path),q/np.array([899,699])


@pytest.mark.parametrize("big",[False,True])
def test_page_quad_and_witness(tmp_path,big):
    path,q=scene(tmp_path,big=big)
    result=extract(path,modules=["page_outline"]).get("page_outline")
    assert result.available and result.data["status"]=="located"
    found=np.float32(result.data["quad"])
    assert np.max(np.linalg.norm(found-q,axis=1))<.01
    assert len(result.data["edge_support"])==4
    assert all(x["samples"]==48 and x["brighter_inward"]>=35 for x in result.data["edge_support"])
    assert result.data["interior_evidence"]["compact_mark_components"]>=4
    assert max(result.data["working_size"])<=1000


@pytest.mark.parametrize("kind",["blank","partial","two"])
def test_page_negative_and_ambiguity(tmp_path,kind):
    path,_=scene(tmp_path,kind)
    result=extract(path,modules=["page_outline"]).get("page_outline")
    assert result.available and result.data["status"]!="located"
    assert "quad" not in result.data
    if kind=="two":assert result.data["status"]=="ambiguous"


def test_page_default_and_budget(tmp_path,monkeypatch):
    path,_=scene(tmp_path)
    assert page_outline not in resolve_modules(load_registry(),None,"opencv")
    monkeypatch.setattr(page_outline,"_MAX_PROPOSALS",0)
    data=extract(path,modules=["page_outline"]).get("page_outline").data
    assert data=={"status":"ambiguous","reason":"proposal_limit"}


def test_page_unavailable(tmp_path,monkeypatch):
    path,_=scene(tmp_path)
    monkeypatch.setattr(page_outline,"cv2",None)
    assert not extract(path,modules=["page_outline"]).get("page_outline").available


def test_page_cli_mcp(tmp_path,capsys):
    path,_=scene(tmp_path)
    d=extract(path,modules=["page_outline"])
    assert main([path,"-m","page_outline","-f","json"])==0
    assert json.loads(capsys.readouterr().out)==d.to_json()
    msgs=[{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"describe_image","arguments":{"source":path,"format":"json","modules":["page_outline"]}}},
          {"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"describe_image","arguments":{"source":path,"format":"text","modules":["page_outline"]}}},
          {"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"capabilities","arguments":{}}}]
    out=io.StringIO()
    mcp_server.serve(stdin=io.StringIO("".join(json.dumps(m)+"\n" for m in msgs)),stdout=out)
    response=[json.loads(x)["result"]["content"][0]["text"] for x in out.getvalue().splitlines()]
    assert json.loads(response[0])==d.to_json()
    assert response[1]==d.to_text()
    assert "opt-in marked bright quadrilateral geometry" in response[2]
