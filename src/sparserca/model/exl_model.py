"""Pattern-specific exclusive-latency regression models."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from math import sqrt

import numpy as np
from scipy.linalg import lstsq  # type: ignore[import-untyped]

from sparserca.trace.patterns import PatternIdentity, SpanPattern


@dataclass(frozen=True, slots=True)
class ExLObservation:
    """One observed exclusive latency and its span-pattern features."""

    pattern: SpanPattern
    observed_exl: float


@dataclass(frozen=True, slots=True)
class FittedPatternModel:
    """Least-squares parameters and residual uncertainty for one pattern."""

    pattern: PatternIdentity
    intercept: float
    coefficients: dict[str, float]
    residual_variance: float
    residual_std: float
    sample_count: int


class ExclusiveLatencyModel:
    """Fit and query exclusive-latency distributions by span pattern."""

    def __init__(self, *, std_epsilon: float = 1e-8) -> None:
        if std_epsilon <= 0:
            raise ValueError("std_epsilon must be greater than zero")
        self.std_epsilon = std_epsilon
        self.models: dict[PatternIdentity, FittedPatternModel] = {}

    def fit(self, observations: Iterable[ExLObservation]) -> ExclusiveLatencyModel:
        """Fit an independent linear model for every observed pattern."""
        grouped: dict[PatternIdentity, list[ExLObservation]] = defaultdict(list)
        for observation in observations:
            grouped[observation.pattern.identity].append(observation)

        if not grouped:
            raise ValueError("at least one exclusive-latency observation is required")

        fitted: dict[PatternIdentity, FittedPatternModel] = {}
        for identity, pattern_observations in grouped.items():
            child_services = sorted(identity[1])
            design = np.ones(
                (len(pattern_observations), len(child_services) + 1),
                dtype=float,
            )
            observed = np.empty(len(pattern_observations), dtype=float)

            for row, observation in enumerate(pattern_observations):
                observed[row] = observation.observed_exl
                for column, service in enumerate(child_services, start=1):
                    design[row, column] = observation.pattern.child_call_counts.get(
                        service, 0
                    )

            parameters, *_ = lstsq(design, observed)
            residuals = observed - design @ parameters
            residual_variance = float(np.mean(np.square(residuals)))
            residual_std = max(sqrt(residual_variance), self.std_epsilon)

            fitted[identity] = FittedPatternModel(
                pattern=identity,
                intercept=float(parameters[0]),
                coefficients={
                    service: float(parameters[column])
                    for column, service in enumerate(child_services, start=1)
                },
                residual_variance=residual_variance,
                residual_std=residual_std,
                sample_count=len(pattern_observations),
            )

        self.models = fitted
        return self

    def predict_distribution(
        self,
        pattern: SpanPattern | PatternIdentity,
        child_call_counts: Mapping[str, int],
    ) -> tuple[float, float]:
        """Predict the exclusive-latency mean and residual standard deviation."""
        identity = pattern.identity if isinstance(pattern, SpanPattern) else pattern
        fitted = self.models[identity]

        unexpected_services = set(child_call_counts) - set(fitted.coefficients)
        if unexpected_services:
            formatted = ", ".join(sorted(unexpected_services))
            raise ValueError(
                f"child call counts contain services outside the pattern: {formatted}"
            )
        if any(count < 0 for count in child_call_counts.values()):
            raise ValueError("child call counts must be non-negative")

        mean = fitted.intercept + sum(
            coefficient * child_call_counts.get(service, 0)
            for service, coefficient in fitted.coefficients.items()
        )
        return mean, fitted.residual_std

    def get_parameters(
        self, pattern: SpanPattern | PatternIdentity
    ) -> FittedPatternModel:
        """Return stored parameters for inspection and persistence."""
        identity = pattern.identity if isinstance(pattern, SpanPattern) else pattern
        return self.models[identity]
