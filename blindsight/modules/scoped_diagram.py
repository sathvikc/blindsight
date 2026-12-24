"""Trace box connections inside independently witnessed rectangular frames.

The whole-image diagram detector removes each recovered box and its contents.
On a nested drawing that discards useful interior wires. Re-run the same
detector on *observed* interiors, not caller guesses, without reconnecting
any marks across frame boundaries. Keep every graph in its own namespace.
"""
from __future__ import annotations

from ..context import ImageContext, ModuleUnavailable
from ..descriptor import _containment_parents, _diagram_links, _frame_ancestry, _scoped_graphs
from . import containment, diagram

NAME = "scoped_diagram"
TITLE = "Scoped diagram geometry"

# Repeated nested crops can otherwise multiply whole-image work. Refuse all
# scopes instead of silently favoring large, small, or early frames.
_MAX_SCOPES = 48
_MAX_PIXEL_PASSES = 4


def run(ctx: ImageContext) -> dict:
    if diagram.cv2 is None or containment.cv2 is None:
        raise ModuleUnavailable("opencv-python is not installed")
    evidence = containment.run(ctx)
    frames = evidence["frames"]
    parents = tuple(_containment_parents(evidence))
    out = {"containment": evidence, "scopes": [], "skipped_frames": [],
           "scope_budget_exceeded": False}
    if evidence["frame_budget_exceeded"]:
        return out
    # An overlapping frame or ambiguous parent cannot establish an
    # unambiguous hierarchy. The same is true of all its descendants.
    conflicts = {i for pair in evidence["overlapping_or_touching"] for i in pair}
    conflicts.update(entry["frame"] for entry in evidence["ambiguous_parents"])
    crops = []
    h, w = ctx.gray.shape
    for frame in frames:
        fid = frame["id"]
        ancestor = fid
        while ancestor is not None and ancestor not in conflicts:
            ancestor = parents[ancestor]
        if ancestor is not None:
            out["skipped_frames"].append({"frame": fid, "reason": "ambiguous_enclosure"})
            continue
        l, t, r, b = frame["inner"]
        x0, y0, x1, y1 = round(l*w), round(t*h), round(r*w), round(b*h)
        # containment has already established an interior >=19 pixels.
        crops.append((fid, x0, y0, x1, y1))
    if (len(crops) > _MAX_SCOPES
            or sum((x1-x0)*(y1-y0) for _,x0,y0,x1,y1 in crops) > _MAX_PIXEL_PASSES*w*h):
        out["scope_budget_exceeded"] = True
        return out
    for fid, x0, y0, x1, y1 in crops:
        graph = diagram._run_gray(ctx.gray[y0:y1, x0:x1], scoped=True)
        if len(graph["nodes"]) < 2:
            out["skipped_frames"].append({"frame": fid, "reason": "fewer_than_two_boxes"})
            continue
        # Diagram coordinates are fractions of this *working-raster* crop.
        # Map to the original descriptor's normalized image coordinates.
        cw, ch = x1-x0, y1-y0

        def point(x, y):
            return [(x0 + x*cw)/w, (y0 + y*ch)/h]

        for node in graph["nodes"]:
            l,t,r,b = node["box"]
            node["box"] = point(l,t) + point(r,b)
        for link in graph["links"]:
            link["path"] = [point(x,y) for x,y in link["path"]]
        out["scopes"].append({"frame": fid, "crop": [x0/w,y0/h,x1/w,y1/h], "graph": graph})
    return out


def render(data: dict) -> list[str]:
    parents, by_frame = _scoped_graphs(data)
    malformed = "malformed scoped diagram data"
    containment_data = data["containment"]
    frame_budget = containment_data.get("frame_budget_exceeded")
    scope_budget = data.get("scope_budget_exceeded")
    skipped = data.get("skipped_frames")
    if (type(frame_budget) is not bool or type(scope_budget) is not bool
            or not isinstance(skipped, list)):
        raise ValueError(malformed)
    lines = ["Within witnessed rectangular frames; IDs are local to each graph. No cross-frame routes."]
    if frame_budget or scope_budget:
        if by_frame:
            raise ValueError(malformed)
        lines.append("Budget exceeded; no scoped graphs returned")
        return lines
    for fid, graph in by_frame.items():
        # Validate graph IDs and references before displaying them; the
        # ordinary diagram renderer assumes measured, well-formed input.
        _diagram_links(graph)
        chain = " / ".join(str(i) for i in _frame_ancestry(parents, fid))
        try:
            l, t, r, b = containment_data["frames"][fid]["box"]
            lines.append(f"Frame {chain} [{l:.1%},{t:.1%}–{r:.1%},{b:.1%}]")
            lines.extend("  " + line for line in diagram.render(graph))
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise ValueError(malformed) from exc
    if not by_frame:
        lines.append("No supported frame graphs")
    if skipped:
        lines.append(f"Frames not traced: {len(skipped)} (see JSON for reasons)")
    return lines
