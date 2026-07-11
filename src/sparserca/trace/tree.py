"""Construction and validation of span trees."""

from __future__ import annotations

from dataclasses import dataclass, field

from sparserca.data.schema import SpanRecord, TraceRecord


@dataclass(slots=True)
class SpanNode:
    """A span and its direct children within a trace tree."""

    span: SpanRecord
    children: list[SpanNode] = field(default_factory=list)


def build_span_tree(trace: TraceRecord) -> SpanNode:
    """Build a rooted tree from a trace's parent-span relationships.

    Child nodes are sorted by timing and identifier so downstream processing is
    deterministic even when spans arrive out of order.

    Raises:
        ValueError: If the trace does not contain exactly one root or cannot be
            represented as one connected acyclic tree.
    """
    nodes = {span.span_id: SpanNode(span=span) for span in trace.spans}
    roots: list[SpanNode] = []

    for node in nodes.values():
        parent_id = node.span.parent_span_id
        if parent_id is None:
            roots.append(node)
        else:
            nodes[parent_id].children.append(node)

    if len(roots) != 1:
        raise ValueError(
            f"trace {trace.trace_id!r} must contain exactly one root span; "
            f"found {len(roots)}"
        )

    for node in nodes.values():
        node.children.sort(
            key=lambda child: (
                child.span.start_time,
                child.span.end_time,
                child.span.span_id,
            )
        )

    root = roots[0]
    visited: set[str] = set()
    active: set[str] = set()

    def visit(node: SpanNode) -> None:
        span_id = node.span.span_id
        if span_id in active:
            raise ValueError(f"trace {trace.trace_id!r} contains a span cycle")
        if span_id in visited:
            return

        active.add(span_id)
        for child in node.children:
            visit(child)
        active.remove(span_id)
        visited.add(span_id)

    visit(root)
    if len(visited) != len(nodes):
        raise ValueError(
            f"trace {trace.trace_id!r} is not connected to its root span"
        )

    return root
