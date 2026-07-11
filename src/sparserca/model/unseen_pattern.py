"""Similarity-based parameter estimation for unseen span patterns."""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from math import sqrt
from typing import Literal

import numpy as np

from sparserca.model.exl_model import FittedPatternModel
from sparserca.trace.patterns import PatternIdentity, SpanPattern

PredictionSource = Literal["related", "service", "global"]


@dataclass(frozen=True, slots=True)
class UnseenPatternPrediction:
    """Estimated parameters and the candidate source used to produce them."""

    parameters: FittedPatternModel
    source: PredictionSource
    candidate_patterns: tuple[PatternIdentity, ...]


def serialize_pattern(pattern: PatternIdentity) -> str:
    """Serialize a pattern deterministically for edit-distance comparison."""
    context, child_services = pattern
    return json.dumps(
        {
            "context": context,
            "child_services": sorted(child_services),
        },
        separators=(",", ":"),
    )


def levenshtein_distance(left: str, right: str) -> int:
    """Return the insertion, deletion, and substitution distance of two strings."""
    if len(left) < len(right):
        left, right = right, left

    previous = list(range(len(right) + 1))
    for left_index, left_character in enumerate(left, start=1):
        current = [left_index]
        for right_index, right_character in enumerate(right, start=1):
            insertion = current[right_index - 1] + 1
            deletion = previous[right_index] + 1
            substitution = previous[right_index - 1] + (
                left_character != right_character
            )
            current.append(min(insertion, deletion, substitution))
        previous = current

    return previous[-1]


class UnseenPatternPredictor:
    """Estimate model parameters for patterns absent from training data."""

    def __init__(
        self,
        recorded_models: Mapping[PatternIdentity, FittedPatternModel],
        *,
        q: float = 75.0,
        distance_epsilon: float = 1e-8,
        std_epsilon: float = 1e-8,
    ) -> None:
        if not recorded_models:
            raise ValueError("at least one recorded pattern model is required")
        if not 0.0 <= q <= 100.0:
            raise ValueError("q must be between 0 and 100")
        if distance_epsilon <= 0 or std_epsilon <= 0:
            raise ValueError("epsilon values must be greater than zero")

        self.recorded_models = dict(recorded_models)
        self.q = q
        self.distance_epsilon = distance_epsilon
        self.std_epsilon = std_epsilon

    def predict_parameters(
        self, pattern: SpanPattern | PatternIdentity
    ) -> UnseenPatternPrediction:
        """Estimate parameters using related, service, then global candidates."""
        identity = pattern.identity if isinstance(pattern, SpanPattern) else pattern
        current_service = self._current_service(identity)
        target_children = identity[1]
        same_service = [
            model
            for model in self.recorded_models.values()
            if self._current_service(model.pattern) == current_service
        ]
        related = [
            model
            for model in same_service
            if not target_children or target_children & model.pattern[1]
        ]

        if related:
            candidates, weights = self._similarity_candidates(identity, related)
            source: PredictionSource = "related"
        elif same_service:
            candidates = self._sort_models(same_service)
            weights = [1.0] * len(candidates)
            source = "service"
        else:
            candidates = self._sort_models(self.recorded_models.values())
            weights = [1.0] * len(candidates)
            source = "global"

        parameters = self._average_parameters(identity, candidates, weights)
        return UnseenPatternPrediction(
            parameters=parameters,
            source=source,
            candidate_patterns=tuple(model.pattern for model in candidates),
        )

    def _similarity_candidates(
        self,
        target: PatternIdentity,
        candidates: Sequence[FittedPatternModel],
    ) -> tuple[list[FittedPatternModel], list[float]]:
        target_serialized = serialize_pattern(target)
        models_with_distances = [
            (
                model,
                levenshtein_distance(
                    target_serialized, serialize_pattern(model.pattern)
                ),
            )
            for model in candidates
        ]
        threshold = float(
            np.percentile(
                np.asarray([distance for _, distance in models_with_distances]),
                self.q,
            )
        )
        retained = [
            (model, distance)
            for model, distance in models_with_distances
            if distance <= threshold
        ]
        retained.sort(key=lambda item: (item[1], serialize_pattern(item[0].pattern)))
        return (
            [model for model, _ in retained],
            [1.0 / (distance + self.distance_epsilon) for _, distance in retained],
        )

    def _average_parameters(
        self,
        target: PatternIdentity,
        candidates: Sequence[FittedPatternModel],
        weights: Sequence[float],
    ) -> FittedPatternModel:
        total_weight = sum(weights)
        normalized = [weight / total_weight for weight in weights]
        intercept = sum(
            weight * model.intercept
            for model, weight in zip(candidates, normalized, strict=True)
        )
        residual_variance = sum(
            weight * model.residual_variance
            for model, weight in zip(candidates, normalized, strict=True)
        )
        coefficients = {
            service: sum(
                weight * model.coefficients.get(service, 0.0)
                for model, weight in zip(candidates, normalized, strict=True)
            )
            for service in sorted(target[1])
        }

        return FittedPatternModel(
            pattern=target,
            intercept=intercept,
            coefficients=coefficients,
            residual_variance=residual_variance,
            residual_std=max(sqrt(residual_variance), self.std_epsilon),
            sample_count=sum(model.sample_count for model in candidates),
        )

    @staticmethod
    def _current_service(pattern: PatternIdentity) -> str:
        if not pattern[0]:
            raise ValueError("pattern context must contain a current service")
        return pattern[0][-1]

    @staticmethod
    def _sort_models(
        models: Iterable[FittedPatternModel],
    ) -> list[FittedPatternModel]:
        return sorted(models, key=lambda model: serialize_pattern(model.pattern))
