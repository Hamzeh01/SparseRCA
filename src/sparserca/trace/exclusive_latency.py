"""Inclusive and overlap-aware exclusive latency calculations."""

from collections.abc import Iterable

from sparserca.data.schema import SpanRecord
from sparserca.trace.tree import SpanNode


def inclusive_latency(span: SpanRecord) -> float:
    """Return the total duration of a span."""
    return span.end_time - span.start_time


def _union_duration(intervals: Iterable[tuple[float, float]]) -> float:
    """Return the duration covered by one or more possibly overlapping intervals."""
    ordered = sorted(intervals)
    if not ordered:
        return 0.0

    total = 0.0
    current_start, current_end = ordered[0]
    for start, end in ordered[1:]:
        if start <= current_end:
            current_end = max(current_end, end)
        else:
            total += current_end - current_start
            current_start, current_end = start, end

    return total + current_end - current_start


def calculate_exclusive_latency(node: SpanNode) -> float:
    """Return time spent in a span excluding direct-child execution.

    Child intervals are clipped to the parent interval. This handles malformed
    or clock-skewed traces without allowing an impossible negative exclusive
    latency. Nested descendants are not subtracted directly.
    """
    parent = node.span
    child_intervals = []
    for child in node.children:
        start = max(parent.start_time, child.span.start_time)
        end = min(parent.end_time, child.span.end_time)
        if end > start:
            child_intervals.append((start, end))

    result = inclusive_latency(parent) - _union_duration(child_intervals)
    return max(0.0, result)


def calculate_exclusive_latencies(root: SpanNode) -> dict[str, float]:
    """Calculate exclusive latency for every span in a tree."""
    latencies: dict[str, float] = {}
    pending = [root]

    while pending:
        node = pending.pop()
        latencies[node.span.span_id] = calculate_exclusive_latency(node)
        pending.extend(reversed(node.children))

    return latencies
