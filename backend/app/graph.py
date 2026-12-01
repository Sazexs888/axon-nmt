"""Single access layer for prerequisite edges.

Direction is fixed: ``A -[:REQUIRES]-> B`` means the advanced topic A needs the
basic topic B. In JSON this is ``{"id": "A", "requires": ["B"]}``. The prototype
keeps edges in the content file; Neo4j can implement the same interface later.
"""
from __future__ import annotations

from collections.abc import Iterable


class GraphCycleError(ValueError):
    """Raised when the prerequisite graph contains a cycle."""

    def __init__(self, cycle: list[str]):
        self.cycle = cycle
        super().__init__("Цикл у графі передумов: " + " -> ".join(cycle))


def edges_from_topics(topics: Iterable[dict]) -> dict[str, list[str]]:
    """Return adjacency ``topic_id -> [prerequisite_id, ...]``."""
    return {topic["id"]: list(topic.get("requires", [])) for topic in topics}


def find_cycle(edges: dict[str, list[str]]) -> list[str] | None:
    """Return one cycle as a path (first node repeated at the end) or None."""
    white, grey, black = 0, 1, 2
    color = {node: white for node in edges}
    for start in edges:
        if color[start] != white:
            continue
        stack: list[tuple[str, int]] = [(start, 0)]
        path: list[str] = [start]
        color[start] = grey
        while stack:
            node, index = stack[-1]
            children = edges.get(node, [])
            if index < len(children):
                stack[-1] = (node, index + 1)
                child = children[index]
                if child not in color:
                    continue  # unknown ids are reported by content validation
                if color[child] == grey:
                    return path[path.index(child):] + [child]
                if color[child] == white:
                    color[child] = grey
                    stack.append((child, 0))
                    path.append(child)
            else:
                color[node] = black
                stack.pop()
                path.pop()
    return None


def assert_acyclic(edges: dict[str, list[str]]) -> None:
    cycle = find_cycle(edges)
    if cycle:
        raise GraphCycleError(cycle)
