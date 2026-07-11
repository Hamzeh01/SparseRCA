"""Tests for topology-aware score refinement and service aggregation."""

import pytest

from sparserca.data.schema import SpanRecord, TraceRecord
from sparserca.model.pagerank import aggregate_service_scores, refine_span_scores
from sparserca.trace.tree import SpanNode, build_span_tree


def span(
    span_id: str,
    service: str,
    *,
    parent_span_id: str | None = None,
    start_time: float = 0.0,
) -> SpanRecord:
    """Create a span for a topology-refinement test."""
    return SpanRecord(
        span_id=span_id,
        parent_span_id=parent_span_id,
        service=service,
        start_time=start_time,
        end_time=start_time + 10.0,
    )


def small_tree() -> SpanNode:
    """Build a root with two child spans belonging to one service."""
    trace = TraceRecord(
        trace_id="trace-1",
        spans=[
            span("root", "Frontend"),
            span("db-1", "Database", parent_span_id="root", start_time=1.0),
            span("db-2", "Database", parent_span_id="root", start_time=2.0),
        ],
    )
    return build_span_tree(trace)


def test_default_refinement_is_deterministic_on_small_trace() -> None:
    scores = refine_span_scores(
        small_tree(),
        {"root": 0.0, "db-1": 10.0, "db-2": 0.0},
    )

    assert scores == pytest.approx(
        {"root": 0.91, "db-1": 9.045, "db-2": 0.045}
    )


def test_refinement_matches_one_step_update_equation() -> None:
    scores = refine_span_scores(
        small_tree(),
        {"root": 0.0, "db-1": 10.0, "db-2": 0.0},
        alpha=0.5,
        steps=1,
    )

    assert scores == pytest.approx({"root": 5.0, "db-1": 5.0, "db-2": 0.0})


def test_service_aggregation_uses_maximum_span_score() -> None:
    root = small_tree()
    refined = refine_span_scores(
        root,
        {"root": 0.0, "db-1": 10.0, "db-2": 0.0},
    )

    assert aggregate_service_scores(root, refined) == pytest.approx(
        {"Database": 9.045, "Frontend": 0.91}
    )


def test_single_span_uses_self_loop_and_keeps_its_score() -> None:
    root = build_span_tree(
        TraceRecord(trace_id="single", spans=[span("root", "Frontend")])
    )

    assert refine_span_scores(root, {"root": 7.5}) == {"root": 7.5}
