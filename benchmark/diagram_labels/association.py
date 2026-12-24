"""Associate observed OCR line boxes with observed diagram nodes."""
from __future__ import annotations

import math

from blindsight.context import ModuleUnavailable
from blindsight.descriptor import _indexed_records

NAME = "diagram_labels"
TITLE = "Diagram label evidence"
# The source coordinates are rounded to three decimals. Leave a margin
# between a definite line and any measured node boundary.
_MARGIN = .001
_MAX_PAIRS = 250_000
_MAX_LINES = 2_000


def _box(value):
    if (not isinstance(value, (list, tuple)) or len(value) != 4
            or any(type(v) not in (int, float) or not math.isfinite(v) for v in value)):
        raise ValueError("malformed label evidence box")
    l, t, r, b = value
    if not l < r or not t < b:
        raise ValueError("empty label evidence box")
    return (l, t, r, b)


def _within_image(box):
    return all(0 <= v <= 1 for v in box)


def associate(graph, lines):
    """Return one record for each observed OCR line, without modifying input."""
    nodes = _indexed_records(graph, "nodes", "malformed diagram graph data")
    if len(lines) > _MAX_LINES or len(nodes) * len(lines) > _MAX_PAIRS:
        raise ModuleUnavailable("diagram label comparison limit exceeded")
    boxes = [_box(node.get("box")) for node in nodes]
    if not all(_within_image(box) for box in boxes):
        raise ValueError("diagram node box outside image")
    records = []
    for index, line in enumerate(lines):
        if not isinstance(line, dict) or not isinstance(line.get("text"), str):
            raise ValueError("malformed OCR line data")
        l, t, r, b = box = _box([line.get(k) for k in ("x0", "y0", "x1", "y1")])
        possible, inside = [], []
        if _within_image(box):
            for i, (nl, nt, nr, nb) in enumerate(boxes):
                # Even marginal boundary contact is possible ownership.
                if l <= nr + _MARGIN and r >= nl - _MARGIN and t <= nb + _MARGIN and b >= nt - _MARGIN:
                    possible.append(i)
                    if nl + _MARGIN < l and nt + _MARGIN < t and r < nr - _MARGIN and b < nb - _MARGIN:
                        inside.append(i)
            status = "inside" if len(possible) == len(inside) == 1 else "ambiguous" if possible else "outside"
        else:
            status = "outside_image"
        records.append({"line": index, "text": line["text"], "box": list(box),
                        "status": status, "candidates": possible})
    return records



if __name__ == "__main__":
    graph = {"nodes": [{"id": 0, "box": [.1,.1,.9,.9]},
                       {"id": 1, "box": [.3,.3,.5,.5]}]}
    def line(box):
        return dict(zip(("x0","y0","x1","y1"),box),text="observed")
    cases = associate(graph, [line([.35,.35,.4,.4]), line([.29,.35,.35,.4]),
                              line([.1,.15,.2,.2]), line([.11,.15,.2,.2]),
                              line([-.01,.1,.01,.2]), line([.0,.0,.02,.02])])
    assert [r["status"] for r in cases] == ["ambiguous","ambiguous","ambiguous","inside","outside_image","outside"]
    assert cases[0]["candidates"] == cases[1]["candidates"] == [0,1]
    print("6 explicit nested/boundary/outside controls passed")
