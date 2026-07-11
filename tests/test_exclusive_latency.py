"""Tests for span trees and overlap-aware exclusive latency."""

import pytest

from sparserca.data.schema import SpanRecord, TraceRecord
from sparserca.trace.exclusive_latency import (
    calculate_exclusive_latencies,
    calculate_exclusive_latency,
)
from sparserca.trace.tree import build_span_tree


def span(
    span_id: str,
    start_time: float,
    end_time: float,
    *,
    parent_span_id: str | None = None,
) -> SpanRecord:
    """Create a span for a latency test."""
    return SpanRecord(
        span_id=span_id,
        parent_span_id=parent_span_id,
        service=span_id,
        start_time=start_time,
        end_time=end_time,
    )


def tree(*spans: SpanRecord):
    """Build a test tree from the supplied spans."""
    return build_span_tree(TraceRecord(trace_id="trace-1", spans=list(spans)))


def test_exclusive_latency_with_no_children() -> None:
    root = tree(span("parent", 0.0, 100.0))

    assert calculate_exclusive_latency(root) == pytest.approx(100.0)


def test_exclusive_latency_with_non_overlapping_children() -> None:
    root = tree(
        span("parent", 0.0, 100.0),
        span("child-1", 10.0, 20.0, parent_span_id="parent"),
        span("child-2", 30.0, 50.0, parent_span_id="parent"),
    )

    assert calculate_exclusive_latency(root) == pytest.approx(70.0)


def test_exclusive_latency_uses_union_for_overlapping_children() -> None:
    root = tree(
        span("parent", 0.0, 100.0),
        span("child-1", 10.0, 50.0, parent_span_id="parent"),
        span("child-2", 30.0, 70.0, parent_span_id="parent"),
    )

    assert calculate_exclusive_latency(root) == pytest.approx(40.0)


def test_nested_children_are_only_subtracted_from_direct_parent() -> None:
    root = tree(
        span("parent", 0.0, 100.0),
        span("child", 10.0, 80.0, parent_span_id="parent"),
        span("grandchild", 20.0, 60.0, parent_span_id="child"),
    )

    latencies = calculate_exclusive_latencies(root)

    assert latencies == pytest.approx(
        {"parent": 30.0, "child": 30.0, "grandchild": 40.0}
    )


def test_child_coverage_cannot_produce_negative_exclusive_latency() -> None:
    root = tree(
        span("parent", 0.0, 10.0),
        span("clock-skewed-child", -5.0, 20.0, parent_span_id="parent"),
    )

    assert calculate_exclusive_latency(root) == 0.0
