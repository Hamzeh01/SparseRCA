# SparseRCA

SparseRCA is a clean-room Python implementation of *SparseRCA: Unsupervised
Root Cause Analysis in Sparse Microservice Testing Traces*. It learns normal
exclusive-latency behavior from distributed traces and ranks likely root-cause
services for an anomalous trace.

## Installation

Python 3.11 or newer is required.

```bash
python -m venv .venv
python -m pip install -e ".[dev]"
```

Run development checks with:

```bash
pytest
ruff check src tests
mypy src
```

## Data format

Input files are UTF-8 JSONL with one trace per line. Each trace contains a
`trace_id`, a list of parent-linked spans, and an optional `root_cause` label
used only for evaluation. See [docs/data_format.md](docs/data_format.md) for the
schema, validation rules, and ranking-output format.

## Quickstart

Generate deterministic normal training data and labeled faulty test data:

```bash
sparserca generate-synthetic --out examples/demo.jsonl --traces 500
```

This writes training traces to `examples/demo.jsonl` and test traces to
`examples/demo_test.jsonl`.

```bash
sparserca train --train examples/demo.jsonl --model-out artifacts/model.json
sparserca infer --model artifacts/model.json --trace examples/demo_test.jsonl --output artifacts/rankings.jsonl
sparserca evaluate --rankings artifacts/rankings.jsonl --truth examples/demo_test.jsonl --k 1 --k 3 --k 5
```

The Python API provides the same core workflow:

```python
from sparserca import SparseRCA
from sparserca.data.loader import load_traces

model = SparseRCA().fit(load_traces("examples/demo.jsonl"))
ranking = model.rank_root_causes(load_traces("examples/demo_test.jsonl")[0])
print(ranking)
```

## Algorithm summary

SparseRCA builds span trees, calculates overlap-aware exclusive latency,
extracts contextual span patterns, and fits pattern-specific linear latency
models. Inference scores deviations from expected latency, estimates parameters
for unseen patterns using edit-distance similarity and fallbacks, propagates
scores over trace topology, and aggregates each service by its maximum span
score. More detail is in [docs/algorithm_notes.md](docs/algorithm_notes.md).

## Limitations

- This is a clean-room implementation, not an official release from the paper's
  authors.
- The original private e-commerce dataset and preprocessing are unavailable.
- Synthetic evaluation validates implementation behavior but does not reproduce
  the paper's reported industrial accuracy.
- Residual variance is a practical first implementation and may differ from the
  paper's EM-based uncertainty estimation.
- Edit-distance serialization, percentile filtering, and topology direction are
  documented engineering choices where paper details are underspecified.
