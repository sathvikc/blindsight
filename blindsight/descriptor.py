"""Core data model for an extracted image description.

A descriptor is an ordered collection of module results. Each module knows how
to render its own data to text, which keeps presentation next to the logic that
produces it and lets the descriptor stay agnostic about module internals.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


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
        measured graph are a caller error. IDs are local to this extraction.
        """
        from collections import defaultdict, deque

        result = self.get("diagram")
        if result is None or not result.available:
            return None
        count = len(result.data["nodes"])
        if any(type(i) is not int or not 0 <= i < count for i in (start, end)):
            raise ValueError("expected diagram node IDs from this descriptor")
        neighbors = defaultdict(list)
        for index, link in enumerate(result.data["links"]):
            a, b = link["ends"]
            for u, v in ((a, b), (b, a)):
                if not directed or v in link["heads"]:
                    neighbors[u].append((v, index))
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

    def containment_path(self, ancestor: int, child: int) -> list[int] | None:
        """Return frame IDs from ancestor to child, or None without a measured path.

        IDs are local to the opt-in containment module. The nearest *observed*
        enclosing frame need not be the true semantic parent. Omitted/unavailable
        modules return None. Invalid IDs on available data raise ValueError.
        """
        result = self.get("containment")
        if result is None or not result.available:
            return None
        frames = result.data["frames"]
        if any(type(i) is not int or not 0 <= i < len(frames) for i in (ancestor, child)):
            raise ValueError("expected containment frame IDs from this descriptor")
        path = [child]
        while child != ancestor:
            child = frames[child]["parent"]
            if child is None:
                return None
            path.append(child)
        return path[::-1]

    def containment_children(self, parent: int) -> list[int] | None:
        """Return measured immediate child IDs, or None if omitted/unavailable."""
        result = self.get("containment")
        if result is None or not result.available:
            return None
        frames = result.data["frames"]
        if type(parent) is not int or not 0 <= parent < len(frames):
            raise ValueError("expected containment frame ID from this descriptor")
        return [f["id"] for f in frames if f["parent"] == parent]

    def to_text(self, *, max_chars: int | None = None) -> str:
        """Render the descriptor as a single LLM-friendly text block."""
        from .formatter import to_text

        return to_text(self, max_chars=max_chars)

    def to_json(self) -> dict[str, Any]:
        """Render the descriptor as a serializable dictionary."""
        from .formatter import to_json

        return to_json(self)
