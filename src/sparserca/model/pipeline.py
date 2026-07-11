"""High-level SparseRCA training, inference, and persistence orchestration."""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any, Self, TypedDict

from sparserca.data.schema import TraceRecord
from sparserca.model.exl_model import (
    ExclusiveLatencyModel,
    ExLObservation,
    FittedPatternModel,
)
from sparserca.model.pagerank import aggregate_service_scores, refine_span_scores
from sparserca.model.scoring import ScoringMode, score_span_anomaly
from sparserca.model.unseen_pattern import UnseenPatternPredictor
from sparserca.trace.exclusive_latency import calculate_exclusive_latencies
from sparserca.trace.patterns import PatternIdentity, SpanPattern, extract_span_patterns
from sparserca.trace.tree import build_span_tree

MODEL_FORMAT_VERSION = 1


class ServiceRanking(TypedDict):
    """One service and its final root-cause score."""

    service: str
    score: float


class SparseRCA:
    """Train normal latency models and rank root-cause services for a trace."""

    def __init__(
        self,
        *,
        alpha: float = 0.9,
        pagerank_steps: int = 3,
        scoring_mode: ScoringMode = "paper_like",
        score_epsilon: float = 1e-8,
        std_epsilon: float = 1e-8,
        unseen_q: float = 75.0,
    ) -> None:
        if not 0.0 <= alpha <= 1.0:
            raise ValueError("alpha must be between zero and one")
        if pagerank_steps < 0:
            raise ValueError("pagerank_steps must be non-negative")
        if scoring_mode not in {"paper_like", "z_score", "relative_deviation"}:
            raise ValueError(f"unknown scoring mode: {scoring_mode}")
        if score_epsilon <= 0 or std_epsilon <= 0:
            raise ValueError("epsilon values must be greater than zero")
        if not 0.0 <= unseen_q <= 100.0:
            raise ValueError("unseen_q must be between zero and 100")

        self.alpha = alpha
        self.pagerank_steps = pagerank_steps
        self.scoring_mode = scoring_mode
        self.score_epsilon = score_epsilon
        self.std_epsilon = std_epsilon
        self.unseen_q = unseen_q
        self.exl_model = ExclusiveLatencyModel(std_epsilon=std_epsilon)

    def fit(self, train_traces: Iterable[TraceRecord]) -> Self:
        """Fit exclusive-latency distributions from normal training traces."""
        observations: list[ExLObservation] = []
        for trace in train_traces:
            root = build_span_tree(trace)
            latencies = calculate_exclusive_latencies(root)
            patterns = extract_span_patterns(root)
            observations.extend(
                ExLObservation(pattern=pattern, observed_exl=latencies[span_id])
                for span_id, pattern in patterns.items()
            )

        self.exl_model.fit(observations)
        return self

    def rank_root_causes(self, test_trace: TraceRecord) -> list[ServiceRanking]:
        """Return services ordered from most to least likely root cause."""
        self._require_fitted()
        root = build_span_tree(test_trace)
        observed_latencies = calculate_exclusive_latencies(root)
        patterns = extract_span_patterns(root)
        unseen_predictor = UnseenPatternPredictor(
            self.exl_model.models,
            q=self.unseen_q,
            std_epsilon=self.std_epsilon,
        )

        raw_scores: dict[str, float] = {}
        for span_id, pattern in patterns.items():
            expected, std = self._predict_distribution(pattern, unseen_predictor)
            raw_scores[span_id] = score_span_anomaly(
                observed_latencies[span_id],
                max(0.0, expected),
                std,
                mode=self.scoring_mode,
                eps=self.score_epsilon,
            )

        refined_scores = refine_span_scores(
            root,
            raw_scores,
            alpha=self.alpha,
            steps=self.pagerank_steps,
        )
        service_scores = aggregate_service_scores(root, refined_scores)
        return [
            {"service": service, "score": score}
            for service, score in sorted(
                service_scores.items(), key=lambda item: (-item[1], item[0])
            )
        ]

    def save(self, path: str | Path) -> None:
        """Persist model configuration and fitted parameters as JSON."""
        self._require_fitted()
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(
            json.dumps(self._to_dict(), indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    @classmethod
    def load(cls, path: str | Path) -> Self:
        """Load a model previously written by :meth:`save`."""
        source = Path(path)
        payload: dict[str, Any] = json.loads(source.read_text(encoding="utf-8"))
        if payload.get("format_version") != MODEL_FORMAT_VERSION:
            raise ValueError("unsupported SparseRCA model format version")

        config = payload["config"]
        model = cls(
            alpha=float(config["alpha"]),
            pagerank_steps=int(config["pagerank_steps"]),
            scoring_mode=config["scoring_mode"],
            score_epsilon=float(config["score_epsilon"]),
            std_epsilon=float(config["std_epsilon"]),
            unseen_q=float(config["unseen_q"]),
        )
        fitted_models: dict[PatternIdentity, FittedPatternModel] = {}
        for stored in payload["models"]:
            identity: PatternIdentity = (
                tuple(stored["context"]),
                frozenset(stored["child_services"]),
            )
            fitted_models[identity] = FittedPatternModel(
                pattern=identity,
                intercept=float(stored["intercept"]),
                coefficients={
                    service: float(coefficient)
                    for service, coefficient in stored["coefficients"].items()
                },
                residual_variance=float(stored["residual_variance"]),
                residual_std=float(stored["residual_std"]),
                sample_count=int(stored["sample_count"]),
            )

        if not fitted_models:
            raise ValueError("stored SparseRCA model contains no fitted patterns")
        model.exl_model.models = fitted_models
        return model

    def _predict_distribution(
        self,
        pattern: SpanPattern,
        unseen_predictor: UnseenPatternPredictor,
    ) -> tuple[float, float]:
        if pattern.identity in self.exl_model.models:
            return self.exl_model.predict_distribution(
                pattern, pattern.child_call_counts
            )

        parameters = unseen_predictor.predict_parameters(pattern).parameters
        mean = parameters.intercept + sum(
            coefficient * pattern.child_call_counts.get(service, 0)
            for service, coefficient in parameters.coefficients.items()
        )
        return mean, parameters.residual_std

    def _to_dict(self) -> dict[str, Any]:
        stored_models = []
        for parameters in sorted(
            self.exl_model.models.values(),
            key=lambda model: (model.pattern[0], sorted(model.pattern[1])),
        ):
            stored_models.append(
                {
                    "context": list(parameters.pattern[0]),
                    "child_services": sorted(parameters.pattern[1]),
                    "intercept": parameters.intercept,
                    "coefficients": parameters.coefficients,
                    "residual_variance": parameters.residual_variance,
                    "residual_std": parameters.residual_std,
                    "sample_count": parameters.sample_count,
                }
            )

        return {
            "format_version": MODEL_FORMAT_VERSION,
            "config": {
                "alpha": self.alpha,
                "pagerank_steps": self.pagerank_steps,
                "scoring_mode": self.scoring_mode,
                "score_epsilon": self.score_epsilon,
                "std_epsilon": self.std_epsilon,
                "unseen_q": self.unseen_q,
            },
            "models": stored_models,
        }

    def _require_fitted(self) -> None:
        if not self.exl_model.models:
            raise RuntimeError("SparseRCA must be fitted before inference or saving")
