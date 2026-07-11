"""Tests for context and direct-child span pattern extraction."""

from sparserca.data.schema import SpanRecord, TraceRecord
from sparserca.trace.patterns import extract_span_patterns
from sparserca.trace.tree import build_span_tree


def span(
    span_id: str,
    service: str,
    *,
    parent_span_id: str | None = None,
    start_time: float = 0.0,
    end_time: float = 10.0,
) -> SpanRecord:
    """Create a span for a pattern extraction test."""
    return SpanRecord(
        span_id=span_id,
        parent_span_id=parent_span_id,
        service=service,
        start_time=start_time,
        end_time=end_time,
    )


def extract(*spans: SpanRecord):
    """Build a trace tree and extract all of its patterns."""
    trace = TraceRecord(trace_id="trace-1", spans=list(spans))
    return extract_span_patterns(build_span_tree(trace))


def test_repeated_direct_child_services_are_counted() -> None:
    patterns = extract(
        span("root", "Frontend", end_time=100.0),
        span(
            "catalog-1",
            "Catalog",
            parent_span_id="root",
            start_time=10.0,
            end_time=20.0,
        ),
        span(
            "catalog-2",
            "Catalog",
            parent_span_id="root",
            start_time=30.0,
            end_time=40.0,
        ),
        span(
            "payment",
            "Payment",
            parent_span_id="root",
            start_time=50.0,
            end_time=60.0,
        ),
    )

    root_pattern = patterns["root"]
    assert root_pattern.context == ("Frontend",)
    assert root_pattern.child_services == frozenset({"Catalog", "Payment"})
    assert root_pattern.child_call_counts == {"Catalog": 2, "Payment": 1}
    assert root_pattern.identity == (
        ("Frontend",),
        frozenset({"Catalog", "Payment"}),
    )


def test_nested_trace_context_runs_from_root_to_current_span() -> None:
    patterns = extract(
        span("frontend", "Frontend", end_time=100.0),
        span(
            "auth",
            "Auth",
            parent_span_id="frontend",
            start_time=10.0,
            end_time=80.0,
        ),
        span(
            "database",
            "UserDB",
            parent_span_id="auth",
            start_time=20.0,
            end_time=60.0,
        ),
    )

    assert patterns["frontend"].context == ("Frontend",)
    assert patterns["frontend"].child_services == frozenset({"Auth"})
    assert patterns["auth"].context == ("Frontend", "Auth")
    assert patterns["auth"].child_call_counts == {"UserDB": 1}
    assert patterns["database"].context == ("Frontend", "Auth", "UserDB")
    assert patterns["database"].child_services == frozenset()
    assert patterns["database"].child_call_counts == {}
