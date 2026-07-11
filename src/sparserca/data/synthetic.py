"""Deterministic synthetic microservice trace generation."""

from pathlib import Path

import numpy as np

from sparserca.data.schema import SpanRecord, TraceRecord


def generate_synthetic_dataset(
    traces: int,
    *,
    seed: int = 0,
) -> tuple[list[TraceRecord], list[TraceRecord]]:
    """Generate an 80/20 split of normal training and faulty test traces."""
    if traces < 2:
        raise ValueError("traces must be at least two")

    rng = np.random.default_rng(seed)
    train_count = max(1, int(traces * 0.8))
    test_count = traces - train_count
    training = [
        _generate_trace(f"train-{index}", rng=rng)
        for index in range(train_count)
    ]
    testing = [
        _generate_trace(
            f"test-{index}",
            rng=rng,
            root_cause="ServiceB" if index % 2 == 0 else "Database",
        )
        for index in range(test_count)
    ]
    return training, testing


def write_traces(path: str | Path, traces: list[TraceRecord]) -> None:
    """Write traces as UTF-8 JSONL, creating parent directories as needed."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        "".join(f"{trace.model_dump_json()}\n" for trace in traces),
        encoding="utf-8",
    )


def _generate_trace(
    trace_id: str,
    *,
    rng: np.random.Generator,
    root_cause: str | None = None,
) -> TraceRecord:
    """Generate a Frontend -> ServiceB -> Database chain."""
    frontend_exl = max(6.0, float(rng.normal(10.0, 0.7)))
    service_b_exl = max(6.0, float(rng.normal(20.0, 1.2)))
    database_exl = max(1.0, float(rng.normal(5.0, 0.5)))
    injected_delay = float(rng.uniform(50.0, 80.0)) if root_cause else 0.0

    if root_cause == "ServiceB":
        service_b_exl += injected_delay
    elif root_cause == "Database":
        database_exl += injected_delay
    elif root_cause is not None:
        raise ValueError(f"unsupported synthetic root cause: {root_cause}")

    database_start = 10.0
    database_end = database_start + database_exl
    service_b_start = 5.0
    service_b_end = service_b_start + service_b_exl + database_exl
    frontend_end = service_b_end + frontend_exl - service_b_start

    return TraceRecord(
        trace_id=trace_id,
        root_cause=root_cause,
        spans=[
            SpanRecord(
                span_id=f"{trace_id}-frontend",
                parent_span_id=None,
                service="Frontend",
                start_time=0.0,
                end_time=frontend_end,
            ),
            SpanRecord(
                span_id=f"{trace_id}-service-b",
                parent_span_id=f"{trace_id}-frontend",
                service="ServiceB",
                start_time=service_b_start,
                end_time=service_b_end,
            ),
            SpanRecord(
                span_id=f"{trace_id}-database",
                parent_span_id=f"{trace_id}-service-b",
                service="Database",
                start_time=database_start,
                end_time=database_end,
            ),
        ],
    )
