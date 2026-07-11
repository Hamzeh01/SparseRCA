"""Tests for span anomaly scoring strategies."""

from math import isfinite

import pytest

from sparserca.model.scoring import ScoringMode, score_span_anomaly


@pytest.mark.parametrize(
    "mode", ["paper_like", "z_score", "relative_deviation"]
)
def test_normal_span_has_zero_score(mode: ScoringMode) -> None:
    assert score_span_anomaly(10.0, 10.0, 2.0, mode=mode) == 0.0


@pytest.mark.parametrize(
    "mode", ["paper_like", "z_score", "relative_deviation"]
)
def test_strongly_abnormal_span_scores_higher(mode: ScoringMode) -> None:
    normal_score = score_span_anomaly(11.0, 10.0, 2.0, mode=mode)
    abnormal_score = score_span_anomaly(30.0, 10.0, 2.0, mode=mode)

    assert abnormal_score > normal_score > 0.0


def test_zero_variance_is_stabilized_by_epsilon() -> None:
    score = score_span_anomaly(
        12.0,
        10.0,
        0.0,
        mode="z_score",
        eps=1e-6,
    )

    assert score == pytest.approx(2.0 / 1e-6)
    assert isfinite(score)


@pytest.mark.parametrize("mode", ["paper_like", "relative_deviation"])
def test_tiny_expected_mean_does_not_divide_by_zero(mode: ScoringMode) -> None:
    score = score_span_anomaly(
        1.0,
        1e-15,
        0.5,
        mode=mode,
        eps=1e-6,
    )

    assert score > 0.0
    assert isfinite(score)
