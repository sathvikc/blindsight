"""Public descriptor data may be mutable or constructed by the caller."""

import pytest

from blindsight import ImageDescriptor, ModuleResult


def descriptor(module, data, *, available=True):
    return ImageDescriptor("x", 1, 1, [ModuleResult(module, module, available, data)])


def frames(*parents):
    return {"frames": [{"id": i, "parent": p} for i, p in enumerate(parents)]}


def graph(*links):
    return {"nodes": [{"id": i} for i in range(3)], "links": list(links)}


@pytest.mark.parametrize("data", [
    None,
    [],
    {},
    {"frames": None},
    {"frames": [None]},
    {"frames": [{"parent": None}]},
    {"frames": [{"id": 0}]},
    {"frames": [{"id": True, "parent": None}]},
    {"frames": [{"id": 1, "parent": None}]},
    {"frames": [{"id": 0, "parent": None}, {"id": 0, "parent": None}]},
    frames(None, True),
    frames(None, -1),
    frames(None, 2),
    frames(None, "0"),
    frames(None, []),
    frames(None, 1),  # the reported self-cycle; path(0, 1) previously never returned
    frames(None, 2, 1),  # multi-node cycle
    frames(None, 2, 3, 1),  # cycle disconnected from requested root
])
def test_malformed_available_containment(data):
    d = descriptor("containment", data)
    with pytest.raises(ValueError, match="malformed containment frame data"):
        d.containment_path(0, 1)
    with pytest.raises(ValueError, match="malformed containment frame data"):
        d.containment_children(0)


def test_valid_containment_with_unrelated_fields_ignored():
    data = frames(None, 0, 1, None)
    data["frames"][0]["box"] = "not query data"
    d = descriptor("containment", data)
    assert d.containment_path(0, 2) == [0, 1, 2]
    assert d.containment_path(2, 0) is None
    assert d.containment_path(3, 3) == [3]
    assert d.containment_children(0) == [1]
    assert d.containment_children(2) == []
    assert d.containment_children(3) == []
    # Validate mutable public data anew, even for a self-query that would
    # otherwise return immediately.
    data["frames"][1]["parent"] = 2
    with pytest.raises(ValueError, match="malformed containment frame data"):
        d.containment_path(0, 0)


def test_deep_forest_is_iterative():
    d = descriptor("containment", frames(None, *range(2000)))
    assert d.containment_path(0, 2000) == list(range(2001))
    assert d.containment_children(1999) == [2000]


@pytest.mark.parametrize("value", [True, -1, 1, "0", None])
def test_invalid_containment_caller_id(value):
    d = descriptor("containment", frames(None))
    with pytest.raises(ValueError, match="expected containment frame IDs"):
        d.containment_path(0, value)
    with pytest.raises(ValueError, match="expected containment frame ID"):
        d.containment_children(value)


@pytest.mark.parametrize("data", [
    None, [], {}, {"nodes": []},
    {"nodes": None, "links": []},
    {"nodes": [{"id": False}], "links": []},
    {"nodes": [{"id": 0}, {"id": 0}], "links": []},
    {"nodes": [{}], "links": []},
    {"nodes": [{"id": 0}], "links": None},
    graph(None), graph({}), graph({"ends": [0, 1]}),
    graph({"ends": [0], "heads": []}),
    graph({"ends": [0, 1, 2], "heads": []}),
    graph({"ends": [0, 0], "heads": []}),
    graph({"ends": [False, 1], "heads": []}),
    graph({"ends": [0, 3], "heads": []}),
    graph({"ends": [0, -1], "heads": []}),
    graph({"ends": [0, []], "heads": []}),
    graph({"ends": [0, 1], "heads": 1}),
    graph({"ends": [0, 1], "heads": [True]}),
    graph({"ends": [0, 1], "heads": [2]}),
    graph({"ends": [0, 1], "heads": [1, 1]}),
    graph({"ends": [0, 1], "heads": [[]]}),
])
def test_malformed_available_diagram(data):
    d = descriptor("diagram", data)
    # Available malformed data is an error even for a self-query or when
    # arrowheads are not used to choose the route.
    with pytest.raises(ValueError, match="malformed diagram graph data"):
        d.diagram_path(0, 0)
    with pytest.raises(ValueError, match="malformed diagram graph data"):
        d.diagram_path(0, 2, directed=False)


def test_valid_diagram_cycles_and_parallel_links():
    d = descriptor("diagram", graph(
        {"ends": [0, 1], "heads": [1]},
        {"ends": [0, 1], "heads": []},  # parallel link is allowed
        {"ends": [1, 2], "heads": [2]},
        {"ends": [2, 0], "heads": [0]},
    ))
    assert d.diagram_path(0, 2) == [0, 2]
    assert d.diagram_path(2, 1) == [3, 0]
    assert d.diagram_path(0, 2, directed=False) == [3]
    assert d.diagram_path(2, 2) == []
    with pytest.raises(ValueError, match="expected diagram node IDs"):
        d.diagram_path(3, 0)
    with pytest.raises(ValueError, match="expected diagram node IDs"):
        d.diagram_path(False, 0)
    d = descriptor("diagram", graph({"ends": [0, 1], "heads": [1]}))
    assert d.diagram_path(1, 0) is None
    assert d.diagram_path(2, 0, directed=False) is None


@pytest.mark.parametrize("module", ["diagram", "containment"])
def test_unavailable_and_omitted_results_ignore_malformed_data(module):
    d = descriptor(module, None, available=False)
    for desc in (d, ImageDescriptor("x", 1, 1)):
        assert desc.diagram_path(False, None) is None
        assert desc.containment_path(False, None) is None
        assert desc.containment_children(False) is None
