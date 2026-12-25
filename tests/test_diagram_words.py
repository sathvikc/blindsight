"""Queries compose existing evidence only, including ambiguity and caps."""
from copy import deepcopy

import pytest
from blindsight import ImageDescriptor, ModuleResult


def word(text, b):
    if b is None:
        return dict(text=text, quad=None, bbox=None, within_image=False)
    l,t,r,z=b
    return dict(text=text, quad=[[l,t],[r,t],[r,z],[l,z]],bbox=b,
                within_image=all(0<=v<=1 for v in b))


def make(words=None, boxes=None, *, truncated=False, scoped=False):
    if boxes is None: boxes=[[.1,.1,.3,.5],[.4,.1,.6,.5],[.7,.1,.9,.5]]
    if words is None: words=[word("Read",[.13,.2,.17,.25]),word("file",[.18,.2,.25,.25]),
                             word("Write",[.75,.2,.85,.25])]
    graph=dict(nodes=[dict(id=i,box=b) for i,b in enumerate(boxes)],
               links=[dict(ends=[0,1],heads=[1]),dict(ends=[1,2],heads=[2])])
    ocr=dict(word_extents=words,word_boxes_count=len(words),word_count=len(words)+int(truncated),
             word_boxes_truncated=truncated)
    d=ImageDescriptor("fake",1000,1000,[ModuleResult("ocr","OCR",True,ocr),
        ModuleResult("diagram","Diagram",True,graph)])
    if scoped:
        data=dict(containment=dict(frames=[dict(id=0,parent=None),dict(id=1,parent=0)]),
                  scopes=[dict(frame=1,graph=deepcopy(graph))])
        d.results.append(ModuleResult("scoped_diagram","Scopes",True,data))
    return d


def test_query_and_empty_intermediate_no_mutation():
    d=make()
    before=deepcopy(d.to_json())
    assert d.diagram_word_evidence()["groups"]==[
        dict(node=0,indices=[0,1],words=["Read","file"]),dict(node=2,indices=[2],words=["Write"])]
    got=d.diagram_word_path(["Read","file"],["Write"])
    assert got["links"]==[0,1] and got["frames"]==[]
    assert got["nodes"][1]==dict(node=1,groups=[],ambiguous_words=[])
    assert d.diagram_word_path(["Write"],["Read","file"]) is None
    assert d.diagram_word_path(["Write"],["Read","file"],directed=False)["links"]==[1,0]
    assert d.diagram_word_path(["Read"],["Write"]) is None
    assert d.diagram_word_path(["read","file"],["Write"]) is None
    assert d.to_json()==before


def test_crossing_word_and_rotated_extent_not_assigned():
    crossing=word("cross",[.27,.2,.31,.24])
    d=make([word("Read",[.13,.2,.22,.25]),crossing,word("Write",[.75,.2,.85,.25])])
    info=d.diagram_word_evidence()
    assert info["words"][1]["status"]=="ambiguous" and info["words"][1]["candidates"]==[0]
    got=d.diagram_word_path(["Read"],["Write"])
    assert got["nodes"][0]["ambiguous_words"]==[1]
    assert d.diagram_word_path(["cross"],["Write"]) is None
    d.get("ocr").data["word_extents"][1]["quad"]=[[.29,.2],[.31,.22],[.29,.24],[.27,.22]]
    assert d.diagram_word_evidence()==info  # same enclosing bounds, full native quad
    # Center at .29 fits inside first box but actual extent crosses its edge.


def test_duplicate_nodes_and_split_groups_abstain():
    d=make([word("Read",[.13,.2,.22,.25]),word("Read",[.43,.2,.52,.25]),
            word("Write",[.75,.2,.85,.25])])
    assert d.diagram_word_path(["Read"],["Write"]) is None
    d=make([word("Read",[.13,.2,.22,.25]),word("outside",[.32,.2,.36,.25]),
            word("file",[.13,.33,.22,.37]),word("Write",[.75,.2,.85,.25])])
    assert d.diagram_word_path(["Read","file"],["Write"]) is None
    assert d.diagram_word_path(["Read"],["Write"]) is None


def test_scope_namespaces_and_nested_ambiguity():
    d=make(scoped=True)
    assert d.diagram_word_path(["Read","file"],["Write"],frame=1)["frames"]==[0,1]
    assert d.diagram_word_evidence(frame=0) is None
    assert d.diagram_word_path(["Read","file"],["Write"],frame=0) is None
    with pytest.raises(ValueError): d.diagram_word_evidence(frame=2)
    d.get("diagram").data["nodes"][1]["box"]=[.05,.05,.65,.6]
    rec=d.diagram_word_evidence()["words"][0]
    assert rec["status"]=="ambiguous" and rec["candidates"]==[0,1]
    assert d.diagram_word_path(["Read","file"],["Write"]) is None
    assert d.diagram_word_path(["Read","file"],["Write"],frame=1) is not None


def test_missing_truncated_unlocated_and_budget(monkeypatch):
    d=make(truncated=True)
    assert d.diagram_word_evidence()["truncated"]
    assert d.diagram_word_path(["Read","file"],["Write"]) is None
    d=make([word("A",[.13,.2,.22,.25]),word("lost",None),word("B",[.75,.2,.85,.25])])
    assert d.diagram_word_evidence()["words"][1]["status"]=="no_extent"
    assert d.diagram_word_path(["A"],["B"]) is None
    d=make()
    del d.get("ocr").data["word_extents"]
    assert d.diagram_word_evidence() is None
    assert d.diagram_word_path(["Read","file"],["Write"]) is None
    d=make([])
    assert d.diagram_word_evidence()["words"]==[]
    d=make()
    monkeypatch.setattr("blindsight.diagram_words._MAX_PAIRS",1)
    assert d.diagram_word_evidence()["budget_exceeded"]
    assert d.diagram_word_path(["Read","file"],["Write"]) is None


@pytest.mark.parametrize("kind",["box","quad","flag","id","cycle","count","tokens","direction"])
def test_invalid_data_rejected(kind):
    d=make(scoped=True)
    if kind=="box":d.get("ocr").data["word_extents"][0]["bbox"]=[.12,.2,.17,.25]
    if kind=="quad":d.get("ocr").data["word_extents"][0]["quad"][0][0]=float("nan")
    if kind=="flag":d.get("ocr").data["word_extents"][0]["within_image"]=False
    if kind=="id":d.get("diagram").data["nodes"][0]["id"]=2
    if kind=="cycle":d.get("scoped_diagram").data["containment"]["frames"][0]["parent"]=1
    if kind=="count":d.get("ocr").data["word_boxes_count"]=0
    with pytest.raises(ValueError):
        if kind=="tokens":d.diagram_word_path("Read file",["Write"])
        elif kind=="direction":d.diagram_word_path(["Read","file"],["Write"],directed=1)
        else:d.diagram_word_evidence(frame=1 if kind=="cycle" else None)


@pytest.mark.parametrize("bad_count", [True, False, 1.0, "1", None])
def test_word_count_must_be_integer(bad_count):
    d = make([word("A", [.13,.2,.17,.25])])
    d.get("ocr").data["word_boxes_count"] = bad_count
    with pytest.raises(ValueError, match="malformed diagram word evidence"):
        d.diagram_word_evidence()
    with pytest.raises(ValueError, match="malformed diagram word evidence"):
        d.diagram_word_path(["A"], ["A"])


@pytest.mark.parametrize("payload", [None, [], "ocr", 1, True])
def test_ocr_payload_must_be_dictionary(payload):
    d = make()
    d.get("ocr").data = payload
    with pytest.raises(ValueError, match="malformed diagram word evidence"):
        d.diagram_word_evidence()
    with pytest.raises(ValueError, match="malformed diagram word evidence"):
        d.diagram_word_path(["Read", "file"], ["Write"])


@pytest.mark.parametrize("number", [10**200, 1e308, 10**1000])
def test_overflowing_quad_is_value_error(number):
    d = make([word("A", [0, 0, number, number])])
    with pytest.raises(ValueError, match="malformed diagram word evidence"):
        d.diagram_word_evidence()
    with pytest.raises(ValueError, match="malformed diagram word evidence"):
        d.diagram_word_path(["A"], ["A"])


def long_chain(count):
    boxes = [[.05,.05,.2,.3]] + [[.4,.4,.6,.6]] * (count - 2) + [[.8,.7,.95,.95]]
    d = make([word("A", [.08,.08,.15,.15]), word("overlap", [.45,.45,.55,.55]),
              word("B", [.82,.75,.92,.85])], boxes)
    d.get("diagram").data["links"] = [
        {"ends": [i, i+1], "heads": [i+1]} for i in range(count - 1)]
    return d


def test_long_route_indexes_each_ambiguous_candidate_once(monkeypatch):
    from blindsight import diagram_words

    class Candidates(list):
        # Iteration is allowed. Membership scans over the candidate list
        # for each node caused quadratic work even below the pair cap.
        def __contains__(self, value):
            raise AssertionError("path construction scans ambiguous candidates")

    original = diagram_words.evidence
    def instrument(graph, ocr, frames):
        info = original(graph, ocr, frames)
        for record in info["words"]:
            if record["status"] == "ambiguous":
                record["candidates"] = Candidates(record["candidates"])
        return info

    monkeypatch.setattr(diagram_words, "evidence", instrument)
    count = 10_000
    result = long_chain(count).diagram_word_path(["A"], ["B"])
    assert result["links"] == list(range(count - 1))
    assert [entry["node"] for entry in result["nodes"]] == list(range(count))
    assert result["nodes"][0]["groups"][0]["words"] == ["A"]
    assert result["nodes"][-1]["groups"][0]["words"] == ["B"]
    assert not result["nodes"][0]["ambiguous_words"]
    assert not result["nodes"][-1]["ambiguous_words"]
    assert all(entry["ambiguous_words"] == [1] and not entry["groups"]
               for entry in result["nodes"][1:-1])


def test_mixed_numeric_overflow_is_value_error():
    d = make([word("A", [0, 0, 10**200, 10**200])])
    d.get("ocr").data["word_extents"][0]["quad"][0][0] = 0.0
    with pytest.raises(ValueError, match="malformed diagram word evidence"):
        d.diagram_word_evidence()
