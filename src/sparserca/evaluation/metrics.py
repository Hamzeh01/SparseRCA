"""Top-k root-cause ranking metrics."""

from collections.abc import Iterable, Mapping, Sequence


def top_k_accuracy(
    rankings: Mapping[str, Sequence[str]],
    truth: Mapping[str, str],
    *,
    k: int,
) -> float:
    """Return the fraction of labeled traces whose cause appears in the top k."""
    if k <= 0:
        raise ValueError("k must be greater than zero")
    if not truth:
        raise ValueError("at least one ground-truth label is required")

    missing = sorted(set(truth) - set(rankings))
    if missing:
        raise ValueError(f"rankings are missing trace IDs: {missing}")

    hits = sum(
        root_cause in rankings[trace_id][:k]
        for trace_id, root_cause in truth.items()
    )
    return hits / len(truth)


def evaluate_top_k(
    rankings: Mapping[str, Sequence[str]],
    truth: Mapping[str, str],
    k_values: Iterable[int] = (1, 3, 5),
) -> dict[int, float]:
    """Calculate A@k for each requested cutoff."""
    values = list(k_values)
    if not values:
        raise ValueError("at least one k value is required")
    return {
        k: top_k_accuracy(rankings, truth, k=k)
        for k in sorted(set(values))
    }
