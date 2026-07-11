"""Run a small in-memory SparseRCA demonstration."""

from sparserca import SparseRCA
from sparserca.data.synthetic import generate_synthetic_dataset


def main() -> None:
    """Train on normal traces and rank the first injected test fault."""
    training, testing = generate_synthetic_dataset(100, seed=7)
    model = SparseRCA().fit(training)
    trace = testing[0]
    ranking = model.rank_root_causes(trace)

    print(f"Trace: {trace.trace_id}")
    print(f"Expected root cause: {trace.root_cause}")
    for position, item in enumerate(ranking, start=1):
        print(f"{position}. {item['service']}: {item['score']:.4f}")


if __name__ == "__main__":
    main()
