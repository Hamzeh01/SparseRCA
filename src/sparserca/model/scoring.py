"""Numerically stable span anomaly scoring strategies."""

from math import isfinite
from typing import Literal

ScoringMode = Literal["paper_like", "z_score", "relative_deviation"]


def score_span_anomaly(
    observed_exl: float,
    expected_exl: float,
    std: float,
    *,
    mode: ScoringMode = "paper_like",
    eps: float = 1e-8,
) -> float:
    """Calculate a non-negative anomaly score for one span.

    ``z_score`` and ``relative_deviation`` use absolute deviations so higher
    values consistently indicate stronger anomalies regardless of direction.

    Raises:
        ValueError: If inputs are non-finite, latencies or uncertainty are
            negative, epsilon is not positive, or the scoring mode is unknown.
    """
    values = (observed_exl, expected_exl, std, eps)
    if not all(isfinite(value) for value in values):
        raise ValueError("scoring inputs must be finite")
    if observed_exl < 0 or expected_exl < 0:
        raise ValueError("exclusive latencies must be non-negative")
    if std < 0:
        raise ValueError("standard deviation must be non-negative")
    if eps <= 0:
        raise ValueError("eps must be greater than zero")

    deviation = observed_exl - expected_exl
    if mode == "paper_like":
        return (deviation**2) / ((expected_exl + eps) * (std + eps))
    if mode == "z_score":
        return abs(deviation) / (std + eps)
    if mode == "relative_deviation":
        return abs(deviation) / (expected_exl + eps)
    raise ValueError(f"unknown scoring mode: {mode}")
