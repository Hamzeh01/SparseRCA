"""Validated domain models for traces and spans."""

from typing import Any, Self

from pydantic import BaseModel, model_validator


class SpanRecord(BaseModel):
    """A single timed operation in a distributed trace."""

    span_id: str
    parent_span_id: str | None
    service: str
    start_time: float
    end_time: float
    metadata: dict[str, Any] | None = None

    @model_validator(mode="after")
    def validate_time_range(self) -> Self:
        """Ensure that a span does not end before it starts."""
        if self.end_time < self.start_time:
            raise ValueError("end_time must be greater than or equal to start_time")
        return self


class TraceRecord(BaseModel):
    """A trace and its optional evaluation label."""

    trace_id: str
    spans: list[SpanRecord]
    root_cause: str | None = None

    @model_validator(mode="after")
    def validate_span_relationships(self) -> Self:
        """Ensure span identifiers and parent references are valid."""
        span_ids = [span.span_id for span in self.spans]
        unique_span_ids = set(span_ids)

        if len(unique_span_ids) != len(span_ids):
            raise ValueError("span_id values must be unique within a trace")

        missing_parents = {
            span.parent_span_id
            for span in self.spans
            if span.parent_span_id is not None
            and span.parent_span_id not in unique_span_ids
        }
        if missing_parents:
            formatted = ", ".join(sorted(missing_parents))
            raise ValueError(f"parent_span_id values do not exist: {formatted}")

        return self
