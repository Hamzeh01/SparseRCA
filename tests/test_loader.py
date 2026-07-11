"""Tests for validated trace records and JSONL loading."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from sparserca.data.loader import load_traces
from sparserca.data.schema import SpanRecord, TraceRecord


def make_span(**overrides: object) -> dict[str, object]:
    """Create a minimal span payload with optional field overrides."""
    span: dict[str, object] = {
        "span_id": "root",
        "parent_span_id": None,
        "service": "Frontend",
        "start_time": 0.0,
        "end_time": 10.0,
    }
    span.update(overrides)
    return span


def write_jsonl(path: Path, *records: dict[str, object]) -> None:
    """Write records using the line-oriented format consumed by the loader."""
    path.write_text(
        "\n".join(json.dumps(record) for record in records) + "\n",
        encoding="utf-8",
    )


def test_span_record_accepts_equal_start_and_end_time() -> None:
    span = SpanRecord.model_validate(make_span(end_time=0.0, metadata={"env": "test"}))

    assert span.end_time == span.start_time
    assert span.metadata == {"env": "test"}


def test_span_record_rejects_end_before_start() -> None:
    with pytest.raises(ValidationError, match="end_time must be greater"):
        SpanRecord.model_validate(make_span(start_time=5.0, end_time=4.0))


def test_trace_record_rejects_duplicate_span_ids() -> None:
    payload = {
        "trace_id": "trace-1",
        "spans": [make_span(), make_span(service="Catalog")],
    }

    with pytest.raises(ValidationError, match="span_id values must be unique"):
        TraceRecord.model_validate(payload)


def test_trace_record_rejects_missing_parent() -> None:
    payload = {
        "trace_id": "trace-1",
        "spans": [make_span(parent_span_id="unknown")],
    }

    with pytest.raises(ValidationError, match="parent_span_id values do not exist"):
        TraceRecord.model_validate(payload)


def test_load_traces_returns_valid_records_in_file_order(tmp_path: Path) -> None:
    source = tmp_path / "traces.jsonl"
    first = {
        "trace_id": "trace-1",
        "spans": [
            make_span(),
            make_span(
                span_id="child",
                parent_span_id="root",
                service="Catalog",
                start_time=1.0,
                end_time=4.0,
            ),
        ],
    }
    second = {
        "trace_id": "trace-2",
        "root_cause": "Payment",
        "spans": [make_span(span_id="second-root")],
    }
    write_jsonl(source, first, second)

    traces = load_traces(source)

    assert [trace.trace_id for trace in traces] == ["trace-1", "trace-2"]
    assert traces[0].spans[1].parent_span_id == "root"
    assert traces[1].root_cause == "Payment"


def test_load_traces_reports_invalid_line_number(tmp_path: Path) -> None:
    source = tmp_path / "traces.jsonl"
    source.write_text(
        json.dumps({"trace_id": "valid", "spans": [make_span()]})
        + "\n"
        + "{not valid json}\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match=r"line 2"):
        load_traces(source)
