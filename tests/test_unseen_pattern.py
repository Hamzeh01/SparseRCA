"""Tests for similarity-based unseen-pattern parameter prediction."""

import pytest

from sparserca.model.exl_model import FittedPatternModel
from sparserca.model.unseen_pattern import (
    UnseenPatternPredictor,
    levenshtein_distance,
    serialize_pattern,
)
from sparserca.trace.patterns import PatternIdentity


def identity(
    *context: str, children: frozenset[str] = frozenset()
) -> PatternIdentity:
    """Create a pattern identity for a predictor test."""
    return context, children


def fitted(
    pattern: PatternIdentity,
    intercept: float,
    *,
    coefficients: dict[str, float] | None = None,
    variance: float = 4.0,
    sample_count: int = 10,
) -> FittedPatternModel:
    """Create recorded parameters without running model fitting."""
    return FittedPatternModel(
        pattern=pattern,
        intercept=intercept,
        coefficients=coefficients or {},
        residual_variance=variance,
        residual_std=variance**0.5,
        sample_count=sample_count,
    )


def test_related_patterns_use_edit_distance_weights() -> None:
    target = identity("User", "Checkout", children=frozenset({"DB", "Cache"}))
    first = fitted(
        identity("User", "Checkout", children=frozenset({"DB"})),
        10.0,
        coefficients={"DB": 2.0},
    )
    second = fitted(
        identity("Gateway", "Checkout", children=frozenset({"DB", "Queue"})),
        30.0,
        coefficients={"DB": 6.0, "Queue": 1.0},
    )
    unrelated = fitted(
        identity("User", "Checkout", children=frozenset({"Search"})), 100.0
    )
    predictor = UnseenPatternPredictor(
        {model.pattern: model for model in [first, second, unrelated]}, q=100.0
    )

    prediction = predictor.predict_parameters(target)

    first_distance = levenshtein_distance(
        serialize_pattern(target), serialize_pattern(first.pattern)
    )
    second_distance = levenshtein_distance(
        serialize_pattern(target), serialize_pattern(second.pattern)
    )
    first_weight = 1.0 / (first_distance + predictor.distance_epsilon)
    second_weight = 1.0 / (second_distance + predictor.distance_epsilon)
    expected_intercept = (
        first_weight * first.intercept + second_weight * second.intercept
    ) / (first_weight + second_weight)

    assert prediction.source == "related"
    assert set(prediction.candidate_patterns) == {first.pattern, second.pattern}
    assert prediction.parameters.intercept == pytest.approx(expected_intercept)
    assert prediction.parameters.coefficients["Cache"] == 0.0


def test_percentile_filter_keeps_closest_pattern() -> None:
    target = identity("Frontend", "Catalog", children=frozenset({"DB"}))
    close = fitted(
        identity("Frontend", "Catalog", children=frozenset({"DB", "Cache"})),
        12.0,
    )
    distant = fitted(
        identity("Long", "Unrelated", "Context", "Catalog", children=frozenset({"DB"})),
        90.0,
    )
    predictor = UnseenPatternPredictor(
        {close.pattern: close, distant.pattern: distant}, q=0.0
    )

    prediction = predictor.predict_parameters(target)

    assert prediction.source == "related"
    assert prediction.candidate_patterns == (close.pattern,)
    assert prediction.parameters.intercept == 12.0


def test_service_level_average_is_used_without_child_overlap() -> None:
    target = identity("Frontend", "Catalog", children=frozenset({"NewDB"}))
    first = fitted(
        identity("Frontend", "Catalog", children=frozenset({"Cache"})), 10.0
    )
    second = fitted(
        identity("Gateway", "Catalog", children=frozenset({"Search"})), 30.0
    )
    other_service = fitted(identity("Frontend", "Payment"), 100.0)
    predictor = UnseenPatternPredictor(
        {
            model.pattern: model
            for model in [first, second, other_service]
        }
    )

    prediction = predictor.predict_parameters(target)

    assert prediction.source == "service"
    assert set(prediction.candidate_patterns) == {first.pattern, second.pattern}
    assert prediction.parameters.intercept == pytest.approx(20.0)
    assert prediction.parameters.sample_count == 20


def test_global_average_is_used_for_unknown_service() -> None:
    target = identity("Frontend", "UnknownService")
    first = fitted(identity("Frontend", "Catalog"), 10.0, variance=1.0)
    second = fitted(identity("Frontend", "Payment"), 30.0, variance=9.0)
    predictor = UnseenPatternPredictor(
        {first.pattern: first, second.pattern: second}
    )

    prediction = predictor.predict_parameters(target)

    assert prediction.source == "global"
    assert prediction.parameters.intercept == pytest.approx(20.0)
    assert prediction.parameters.residual_variance == pytest.approx(5.0)
    assert prediction.parameters.residual_std == pytest.approx(5.0**0.5)


def test_childless_pattern_only_requires_same_current_service() -> None:
    target = identity("Alternate", "Catalog")
    candidate = fitted(
        identity("Frontend", "Catalog", children=frozenset({"DB"})), 15.0
    )
    predictor = UnseenPatternPredictor({candidate.pattern: candidate})

    prediction = predictor.predict_parameters(target)

    assert prediction.source == "related"
    assert prediction.candidate_patterns == (candidate.pattern,)
