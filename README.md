# SparseRCA

SparseRCA is a clean-room, research-oriented Python reproduction of
*SparseRCA: Unsupervised Root Cause Analysis in Sparse Microservice Testing
Traces*. The package will analyze distributed traces and rank services that are
likely to have caused an SLO violation.

This repository is currently at the initial scaffolding stage. The modules
describe the intended architecture, but the RCA algorithm is not implemented
yet.

## Development setup

SparseRCA requires Python 3.11 or newer.

```bash
python -m venv .venv
python -m pip install -e ".[dev]"
pytest
ruff check src tests
mypy src
```

## Planned package layout

- `sparserca.data`: validated trace schemas, JSONL loading, and synthetic data.
- `sparserca.trace`: span trees, exclusive latency, and span patterns.
- `sparserca.model`: model fitting, scoring, unseen-pattern handling, and
  topology refinement.
- `sparserca.evaluation`: root-cause ranking metrics and evaluation workflows.
- `sparserca.cli`: command-line entry points.

## Scientific scope and limitations

This is a clean-room implementation. The paper's private industrial dataset is
not included, so synthetic evaluation will validate implementation behavior but
cannot establish an exact reproduction of the reported accuracy. Some details,
including variance estimation, may require documented practical approximations
where the paper is underspecified.

