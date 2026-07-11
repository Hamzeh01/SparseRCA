"""Topology-aware refinement and service-level score aggregation."""

from collections.abc import Mapping
from math import isfinite

import numpy as np

from sparserca.trace.tree import SpanNode


def _ordered_nodes(root: SpanNode) -> list[SpanNode]:
    """Return nodes in deterministic root-first traversal order."""
    nodes: list[SpanNode] = []
    pending = [root]
    while pending:
        node = pending.pop()
        nodes.append(node)
        pending.extend(reversed(node.children))
    return nodes


def _normalized_adjacency(nodes: list[SpanNode]) -> np.ndarray:
    """Build a column-normalized undirected parent-child adjacency matrix."""
    indices = {node.span.span_id: index for index, node in enumerate(nodes)}
    matrix = np.zeros((len(nodes), len(nodes)), dtype=float)

    for parent in nodes:
        parent_index = indices[parent.span.span_id]
        for child in parent.children:
            child_index = indices[child.span.span_id]
            matrix[parent_index, child_index] = 1.0
            matrix[child_index, parent_index] = 1.0

    for column in range(len(nodes)):
        column_sum = float(matrix[:, column].sum())
        if column_sum == 0.0:
            matrix[column, column] = 1.0
        else:
            matrix[:, column] /= column_sum

    return matrix


def refine_span_scores(
    root: SpanNode,
    raw_scores: Mapping[str, float],
    *,
    alpha: float = 0.9,
    steps: int = 3,
) -> dict[str, float]:
    """Refine raw span scores using personalized PageRank-like propagation."""
    if not 0.0 <= alpha <= 1.0:
        raise ValueError("alpha must be between zero and one")
    if steps < 0:
        raise ValueError("steps must be non-negative")

    nodes = _ordered_nodes(root)
    span_ids = [node.span.span_id for node in nodes]
    expected_ids = set(span_ids)
    provided_ids = set(raw_scores)
    if provided_ids != expected_ids:
        missing = sorted(expected_ids - provided_ids)
        extra = sorted(provided_ids - expected_ids)
        raise ValueError(
            f"raw score IDs do not match trace; missing={missing}, extra={extra}"
        )

    raw = np.asarray([raw_scores[span_id] for span_id in span_ids], dtype=float)
    if not np.all(np.isfinite(raw)) or np.any(raw < 0.0):
        raise ValueError("raw span scores must be finite and non-negative")

    transition = _normalized_adjacency(nodes)
    current = raw.copy()
    for _ in range(steps):
        current = alpha * raw + (1.0 - alpha) * transition @ current

    return {
        span_id: float(score)
        for span_id, score in zip(span_ids, current, strict=True)
    }


def aggregate_service_scores(
    root: SpanNode, span_scores: Mapping[str, float]
) -> dict[str, float]:
    """Aggregate span scores using the maximum score observed per service."""
    nodes = _ordered_nodes(root)
    expected_ids = {node.span.span_id for node in nodes}
    if set(span_scores) != expected_ids:
        raise ValueError("span score IDs must exactly match the trace")
    if any(not isfinite(score) or score < 0.0 for score in span_scores.values()):
        raise ValueError("span scores must be finite and non-negative")

    service_scores: dict[str, float] = {}
    for node in nodes:
        service = node.span.service
        score = span_scores[node.span.span_id]
        service_scores[service] = max(service_scores.get(service, 0.0), score)

    return dict(sorted(service_scores.items()))
