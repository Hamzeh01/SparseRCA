"""Tests for pattern-specific exclusive-latency distributions."""

import numpy as np
import pytest

from sparserca.model.exl_model import ExclusiveLatencyModel, ExLObservation
from sparserca.trace.patterns import SpanPattern


def pattern(child_call_counts: dict[str, int]) -> SpanPattern:
    """Create one observation of a stable two-child pattern."""
    return SpanPattern(
        context=("Frontend",),
        child_services=frozenset({"Catalog", "Payment"}),
        child_call_counts=child_call_counts,
    )


def test_fit_recovers_synthetic_linear_parameters() -> None:
    rng = np.random.default_rng(2026)
    observations = []
    for _ in range(500):
        catalog_calls = int(rng.integers(0, 5))
        payment_calls = int(rng.integers(0, 4))
        latency = (
            10.0
            + 2.5 * catalog_calls
            + 4.0 * payment_calls
            + float(rng.normal(0.0, 0.2))
        )
        observations.append(
            ExLObservation(
                pattern=pattern(
                    {"Catalog": catalog_calls, "Payment": payment_calls}
                ),
                observed_exl=latency,
            )
        )

    model = ExclusiveLatencyModel().fit(observations)
    parameters = model.get_parameters(pattern({"Catalog": 0, "Payment": 0}))

    assert parameters.intercept == pytest.approx(10.0, abs=0.05)
    assert parameters.coefficients == pytest.approx(
        {"Catalog": 2.5, "Payment": 4.0}, abs=0.03
    )
    assert parameters.residual_variance == pytest.approx(0.04, abs=0.01)
    assert parameters.residual_std == pytest.approx(0.2, abs=0.03)
    assert parameters.sample_count == 500


def test_predict_distribution_uses_new_child_call_counts() -> None:
    observations = [
        ExLObservation(pattern=pattern({"Catalog": x, "Payment": y}), observed_exl=z)
        for x, y, z in [
            (0, 0, 10.0),
            (1, 0, 12.0),
            (0, 1, 13.0),
            (1, 1, 15.0),
            (2, 1, 17.0),
            (1, 2, 18.0),
        ]
    ]
    model = ExclusiveLatencyModel(std_epsilon=1e-6).fit(observations)

    mean, std = model.predict_distribution(
        pattern({"Catalog": 0, "Payment": 0}),
        {"Catalog": 2, "Payment": 3},
    )

    assert mean == pytest.approx(23.0)
    assert std == pytest.approx(1e-6)


def test_fit_keeps_models_for_distinct_patterns_separate() -> None:
    frontend = pattern({"Catalog": 1, "Payment": 0})
    database = SpanPattern(
        context=("Frontend", "Catalog", "Database"),
        child_services=frozenset(),
        child_call_counts={},
    )
    model = ExclusiveLatencyModel().fit(
        [
            ExLObservation(pattern=frontend, observed_exl=12.5),
            ExLObservation(pattern=database, observed_exl=7.0),
        ]
    )

    assert len(model.models) == 2
    assert model.get_parameters(frontend).pattern == frontend.identity
    assert model.get_parameters(database).sample_count == 1
