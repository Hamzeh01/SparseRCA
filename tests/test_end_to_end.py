"""End-to-end tests for the public SparseRCA model API."""

from pathlib import Path

from sparserca import SparseRCA
from sparserca.data.schema import SpanRecord, TraceRecord


def synthetic_trace(
    trace_id: str,
    service_b_latency: float,
    *,
    root_cause: str | None = None,
) -> TraceRecord:
    """Create a chain whose root exclusive latency remains constant."""
    return TraceRecord(
        trace_id=trace_id,
        root_cause=root_cause,
        spans=[
            SpanRecord(
                span_id=f"{trace_id}-a",
                parent_span_id=None,
                service="ServiceA",
                start_time=0.0,
                end_time=service_b_latency + 20.0,
            ),
            SpanRecord(
                span_id=f"{trace_id}-b",
                parent_span_id=f"{trace_id}-a",
                service="ServiceB",
                start_time=5.0,
                end_time=service_b_latency + 5.0,
            ),
        ],
    )


def normal_training_traces() -> list[TraceRecord]:
    """Return deterministic normal traces with modest natural variation."""
    latencies = [9.0, 10.0, 11.0, 10.5, 9.5, 12.0, 8.5, 11.5] * 3
    return [
        synthetic_trace(f"train-{index}", latency)
        for index, latency in enumerate(latencies)
    ]


def test_injected_service_b_is_ranked_in_top_three() -> None:
    model = SparseRCA().fit(normal_training_traces())
    faulty = synthetic_trace("fault", 110.0, root_cause="ServiceB")

    ranking = model.rank_root_causes(faulty)
    ranked_services = [item["service"] for item in ranking]

    assert "ServiceB" in ranked_services[:3]
    assert ranking[0]["service"] == "ServiceB"
    assert ranking[0]["score"] > ranking[1]["score"]


def test_saved_model_round_trip_preserves_ranking(tmp_path: Path) -> None:
    model = SparseRCA(alpha=0.85, pagerank_steps=4).fit(normal_training_traces())
    faulty = synthetic_trace("fault", 110.0, root_cause="ServiceB")
    expected_ranking = model.rank_root_causes(faulty)
    model_path = tmp_path / "artifacts" / "model.json"

    model.save(model_path)
    restored = SparseRCA.load(model_path)

    assert restored.alpha == 0.85
    assert restored.pagerank_steps == 4
    assert restored.rank_root_causes(faulty) == expected_ranking
