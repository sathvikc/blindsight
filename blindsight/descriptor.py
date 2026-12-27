"""Core data model for an extracted image description.

A descriptor is an ordered collection of module results. Each module knows how
to render its own data to text, which keeps presentation next to the logic that
produces it and lets the descriptor stay agnostic about module internals.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


def _indexed_records(data: Any, key: str, message: str) -> list[dict]:
    """Read a JSON record array whose IDs must match its array indices."""
    records = data.get(key) if isinstance(data, dict) else None
    if not isinstance(records, list):
        raise ValueError(message)
    for index, item in enumerate(records):
        if (not isinstance(item, dict) or type(item.get("id")) is not int
                or item["id"] != index):
            raise ValueError(message)
    return records


def _valid_id(value: Any, count: int) -> bool:
    return type(value) is int and 0 <= value < count


def _diagram_links(data: Any) -> tuple[int, tuple[tuple[int, int, tuple[int, ...]], ...]]:
    """Validate node IDs and snapshot each link's endpoints and heads."""
    malformed = "malformed diagram graph data"
    count = len(_indexed_records(data, "nodes", malformed))
    links = data.get("links")
    if not isinstance(links, list):
        raise ValueError(malformed)
    validated = []
    for link in links:
        if not isinstance(link, dict):
            raise ValueError(malformed)
        ends, heads = link.get("ends"), link.get("heads")
        if (not isinstance(ends, list) or len(ends) != 2
                or not all(_valid_id(i, count) for i in ends)
                or ends[0] == ends[1] or not isinstance(heads, list)
                or not all(_valid_id(i, count) and i in ends for i in heads)
                or len(set(heads)) != len(heads)):
            raise ValueError(malformed)
        a, b = ends
        validated.append((a, b, tuple(heads)))
    return count, tuple(validated)


def _diagram_path(data: Any, start: int, end: int, *, directed: bool) -> list[int] | None:
    """Validate the graph and return its shortest observed link path."""
    from collections import defaultdict, deque

    count, links = _diagram_links(data)
    neighbors = defaultdict(list)
    for index, (a, b, heads) in enumerate(links):
        for u, v in ((a, b), (b, a)):
            if not directed or v in heads:
                neighbors[u].append((v, index))
    if not all(_valid_id(i, count) for i in (start, end)):
        raise ValueError("expected diagram node IDs from this descriptor")
    queue = deque([start])
    previous = {start: None}
    while queue:
        node = queue.popleft()
        if node == end:
            path = []
            while node != start:
                node, index = previous[node]
                path.append(index)
            return path[::-1]
        for target, index in neighbors[node]:
            if target not in previous:
                previous[target] = node, index
                queue.append(target)
    return None


def _containment_parents(data: Any) -> list[int | None]:
    """Validate and snapshot a forest, iteratively rejecting cycles."""
    malformed = "malformed containment frame data"
    frames = _indexed_records(data, "frames", malformed)
    parents = []
    for frame in frames:
        if "parent" not in frame:
            raise ValueError(malformed)
        parent = frame["parent"]
        if parent is not None and not _valid_id(parent, len(frames)):
            raise ValueError(malformed)
        parents.append(parent)
    settled = set()
    for node in range(len(parents)):
        seen = set()
        while node is not None and node not in settled:
            if node in seen:
                raise ValueError(malformed)
            seen.add(node)
            node = parents[node]
        settled.update(seen)
    return parents


def _scoped_graphs(data: Any) -> tuple[tuple[int | None, ...], dict[int, dict]]:
    """Validate the forest and scope IDs before any ancestry walk.

    Snapshot parent IDs as a tuple. Neither text rendering nor queries follow
    mutable dictionaries, and duplicate or non-integer frame IDs cannot alias
    another graph. Graph-specific fields are validated separately when used.
    """
    malformed = "malformed scoped diagram data"
    if not isinstance(data, dict):
        raise ValueError(malformed)
    parents = tuple(_containment_parents(data.get("containment")))
    scopes = data.get("scopes")
    if not isinstance(scopes, list):
        raise ValueError(malformed)
    by_frame = {}
    for scope in scopes:
        if (not isinstance(scope, dict)
                or not _valid_id(scope.get("frame"), len(parents))
                or scope["frame"] in by_frame
                or not isinstance(scope.get("graph"), dict)):
            raise ValueError(malformed)
        by_frame[scope["frame"]] = scope["graph"]
    return parents, by_frame


def _frame_ancestry(parents: tuple[int | None, ...], frame: int) -> list[int]:
    """Return root-to-frame IDs from an already validated parent snapshot."""
    chain = [frame]
    while (parent := parents[frame]) is not None:
        chain.append(parent)
        frame = parent
    return chain[::-1]


@dataclass
class ModuleResult:
    """Outcome of a single extraction module.

    Attributes:
        name: Stable machine key (used in JSON output).
        title: Human/LLM facing section label, e.g. ``"Colors"``.
        available: Whether the module ran. False means a missing dependency or
            an unrecoverable error — never a crash that aborts extraction.
        data: Serializable payload produced by the module.
        note: Short explanation, typically why a module is unavailable.
        render: Callable turning ``data`` into text lines for the section body.
    """

    name: str
    title: str
    available: bool
    data: dict[str, Any] = field(default_factory=dict)
    note: str | None = None
    render: Callable[[dict[str, Any]], list[str]] | None = None

    def to_lines(self) -> list[str]:
        """Render this section, including its ``[Title]`` header."""
        header = f"[{self.title}]"
        if not self.available:
            reason = self.note or "not available"
            return [header, f"  unavailable: {reason}"]
        if self.render is None:
            return [header]
        body = self.render(self.data)
        if not body:
            return [header, "  none"]
        return [header, *(f"  {line}" for line in body)]


@dataclass
class ImageDescriptor:
    """Full descriptor for one image."""

    source: str
    width: int
    height: int
    results: list[ModuleResult] = field(default_factory=list)

    region: dict[str, Any] | None = None
    image_view: dict[str, Any] | None = None
    source_orientation: dict[str, Any] | None = None
    source_frame: dict[str, Any] | None = None
    color_view: dict[str, Any] | None = None
    source_page: dict[str, Any] | None = None

    def get(self, name: str) -> ModuleResult | None:
        """Return the result for a module by machine name, if present."""
        for result in self.results:
            if result.name == name:
                return result
        return None

    def diagram_path(self, start: int, end: int, *, directed: bool = True) -> list[int] | None:
        """Return link indices witnessing a shortest path through detected boxes.

        By default, follow only visible arrowhead evidence. Set directed=False
        for connectivity irrespective of heads. None means no supported route,
        including when the module was omitted or unavailable. Bad IDs on a
        measured graph are a caller error. Malformed available graph data also
        raise ValueError. IDs are local to this extraction.
        """
        result = self.get("diagram")
        if result is None or not result.available:
            return None
        return _diagram_path(result.data, start, end, directed=directed)

    def _containment_parents(self) -> list[int | None] | None:
        """Validate the measured forest and snapshot only fields queries use.

        Parent walks are iterative; each validated node is settled once.
        Reject even a cycle on a branch not visited by the requested path.
        """
        result = self.get("containment")
        if result is None or not result.available:
            return None
        return _containment_parents(result.data)

    def containment_path(self, ancestor: int, child: int) -> list[int] | None:
        """Return frame IDs from ancestor to child, or None without a measured path.

        IDs are local to the opt-in containment module. The nearest *observed*
        enclosing frame need not be the true semantic parent. Omitted/unavailable
        modules return None. Invalid IDs or malformed available data raise
        ValueError.
        """
        parents = self._containment_parents()
        if parents is None:
            return None
        if not all(_valid_id(i, len(parents)) for i in (ancestor, child)):
            raise ValueError("expected containment frame IDs from this descriptor")
        path = [child]
        while child != ancestor:
            child = parents[child]
            if child is None:
                return None
            path.append(child)
        return path[::-1]

    def containment_children(self, parent: int) -> list[int] | None:
        """Return measured immediate child IDs, or None if omitted/unavailable.

        Invalid IDs or malformed available frame data raise ValueError.
        """
        parents = self._containment_parents()
        if parents is None:
            return None
        if not _valid_id(parent, len(parents)):
            raise ValueError("expected containment frame ID from this descriptor")
        return [i for i, enclosing in enumerate(parents) if enclosing == parent]

    def scoped_diagram_path(
        self, frame: int, start: int, end: int, *, directed: bool = True
    ) -> dict[str, list[int]] | None:
        """Return frame ancestry and observed link IDs within one frame.

        Frame and node IDs belong to the opt-in scoped_diagram result. Node
        IDs are local to that frame's graph, not globally interchangeable.
        No path is inferred across scopes. None means the scope or route was
        not supported (including omitted/unavailable extraction).
        """
        result = self.get("scoped_diagram")
        if result is None or not result.available:
            return None
        parents, by_frame = _scoped_graphs(result.data)
        if not _valid_id(frame, len(parents)):
            raise ValueError("expected scoped diagram frame ID")
        if frame not in by_frame:
            return None
        links = _diagram_path(by_frame[frame], start, end, directed=directed)
        if links is None:
            return None
        return {"frames": _frame_ancestry(parents, frame), "links": links}

    def _diagram_word_graph(self, frame: int | None):
        """Return one measured graph and its frame ancestry, never join scopes."""
        if frame is None:
            result = self.get("diagram")
            return (result.data, []) if result is not None and result.available else None
        result = self.get("scoped_diagram")
        if result is None or not result.available:
            return None
        parents, by_frame = _scoped_graphs(result.data)
        if not _valid_id(frame, len(parents)):
            raise ValueError("expected scoped diagram frame ID")
        if frame not in by_frame:
            return None
        return by_frame[frame], _frame_ancestry(parents, frame)

    def diagram_word_evidence(self, *, frame: int | None = None) -> dict | None:
        """Associate existing measured word extents with uniquely containing boxes.

        Select diagram (or scoped_diagram) and OCR with ocr_word_extents=True.
        Words, groups and IDs are observed evidence, not inferred node labels.
        None means required evidence was omitted or unavailable.
        """
        from .diagram_words import evidence

        selected = self._diagram_word_graph(frame)
        ocr = self.get("ocr")
        if selected is None or ocr is None or not ocr.available:
            return None
        graph, frames = selected
        return evidence(graph, ocr.data, frames)

    def diagram_word_path(self, start: list[str] | tuple[str, ...],
                          end: list[str] | tuple[str, ...], *,
                          frame: int | None = None, directed: bool = True) -> dict | None:
        """Follow existing links between uniquely observed word sequences.

        Exact consecutive OCR tokens must match one definite group at each
        endpoint. Missing, duplicate, truncated or unsupported evidence returns None.
        Returns measured link IDs and the observed groups for each route node;
        intermediate nodes may have no recognized tokens. Ambiguous word indices
        are reported separately; this does not assert complete labels or causality.
        """
        from .diagram_words import evidence, tokens, unique_node

        a, b = tokens(start), tokens(end)
        if type(directed) is not bool:
            raise ValueError("directed must be a boolean")
        selected = self._diagram_word_graph(frame)
        ocr = self.get("ocr")
        if selected is None or ocr is None or not ocr.available:
            return None
        graph, frames = selected
        info = evidence(graph, ocr.data, frames)
        if info is None:
            return None
        u, v = unique_node(info, a), unique_node(info, b)
        if u is None or v is None:
            return None
        links = _diagram_path(graph, u, v, directed=directed)
        if links is None:
            return None
        ids = [u]
        for i in links:
            x, y = graph["links"][i]["ends"]
            ids.append(y if x == ids[-1] else x)
        # Index each observed group and ambiguous candidate once. Repeated
        # membership scans along a long route otherwise exceed the pair budget.
        groups_by_node: dict[int, list[dict]] = {}
        ambiguous_by_node: dict[int, list[int]] = {}
        for group in info["groups"]:
            groups_by_node.setdefault(group["node"], []).append(group)
        for record in info["words"]:
            if record["status"] == "ambiguous":
                for node in record["candidates"]:
                    ambiguous_by_node.setdefault(node, []).append(record["word"])
        return {"frames": frames, "links": links,
                "nodes": [{"node": i, "groups": groups_by_node.get(i, []),
                           "ambiguous_words": ambiguous_by_node.get(i, [])}
                          for i in ids]}

    def to_text(self, *, max_chars: int | None = None) -> str:
        """Render the descriptor as a single LLM-friendly text block."""
        from .formatter import to_text

        return to_text(self, max_chars=max_chars)

    def to_json(self) -> dict[str, Any]:
        """Render the descriptor as a serializable dictionary."""
        from .formatter import to_json

        return to_json(self)
