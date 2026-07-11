# AGENTS.md

## Project Goal

Implement a clean-room, research-quality Python reproduction of the paper:

**SparseRCA: Unsupervised Root Cause Analysis in Sparse Microservice Testing Traces**

The goal is to build a complete Python package named `sparserca` that can analyze sparse microservice testing traces and rank likely root-cause services when a test trace violates an SLO.

This project should be implemented as a real repository, not as a notebook-only prototype.

---

## Core Scientific Idea

SparseRCA performs trace-based root cause analysis in sparse and frequently changing testing environments.

The implementation should follow this high-level pipeline:

1. Load microservice traces.
2. Build span trees from parent-child span relationships.
3. Compute each span's inclusive latency.
4. Compute each span's exclusive latency by subtracting the non-overlapping duration of direct child spans.
5. Extract each span's pattern:
   - context path from root to current span;
   - direct child service set.
6. Count direct child calls per child service.
7. Train normal exclusive-latency models per span pattern.
8. During inference, estimate expected exclusive latency for each span.
9. Score span abnormality by comparing observed exclusive latency with expected exclusive latency.
10. Predict parameters for unseen span patterns using similar historical patterns.
11. Apply topology-aware score refinement using a personalized PageRank-like update.
12. Aggregate final span scores into service-level root-cause rankings.
13. Evaluate rankings with A@1, A@3, and A@5.

---

## Implementation Scope

Build a clean, modular Python package under:

```text
src/sparserca/
```

The project should include:

```text
sparserca/
├── AGENTS.md
├── README.md
├── pyproject.toml
├── .gitignore
├── src/
│   └── sparserca/
│       ├── __init__.py
│       ├── data/
│       │   ├── schema.py
│       │   ├── loader.py
│       │   └── synthetic.py
│       ├── trace/
│       │   ├── tree.py
│       │   ├── exclusive_latency.py
│       │   └── patterns.py
│       ├── model/
│       │   ├── pipeline.py
│       │   ├── exl_model.py
│       │   ├── unseen_pattern.py
│       │   ├── scoring.py
│       │   └── pagerank.py
│       ├── evaluation/
│       │   ├── metrics.py
│       │   └── runner.py
│       ├── cli.py
│       └── utils/
│           └── logging.py
├── tests/
├── examples/
├── docs/
└── notebooks/
```

---

## Engineering Rules

Use:

- Python 3.11+
- type hints
- `pytest` for tests
- `ruff` for linting/formatting
- `mypy` for static type checking where practical
- `numpy`, `pandas`, `scipy`, `networkx`, `pydantic`, `typer`, and `rich`

Avoid:

- heavy deep learning dependencies unless explicitly requested;
- notebook-only implementation;
- hardcoded absolute paths;
- silent exception swallowing;
- claims that the implementation reproduces the paper's exact numbers without the original dataset.

Prefer:

- small modules;
- small functions;
- clear type signatures;
- deterministic tests;
- readable code over clever code;
- ask questions where the paper is ambiguous.

---

## Data Format

The first supported trace format should be JSONL, where each line is one trace:

```json
{
  "trace_id": "T1",
  "root_cause": "ServiceB",
  "spans": [
    {
      "span_id": "S1",
      "parent_span_id": null,
      "service": "ServiceA",
      "start_time": 0.0,
      "end_time": 100.0
    },
    {
      "span_id": "S2",
      "parent_span_id": "S1",
      "service": "ServiceB",
      "start_time": 20.0,
      "end_time": 70.0
    }
  ]
}
```

`root_cause` is optional and should only be required for evaluation.

Validation requirements:

- `span_id` must be unique within a trace.
- `parent_span_id` must be either `null` or reference an existing span.
- `end_time` must be greater than or equal to `start_time`.
- Every trace should have exactly one root span unless the loader explicitly supports multi-root traces.

---

## Exclusive Latency Requirement

For each span:

```text
inclusive_latency = end_time - start_time
exclusive_latency = inclusive_latency - union_duration(direct_child_intervals)
```

Important: subtract the union of child intervals, not the simple sum, because child spans may overlap.

Example:

```text
Parent A: [0, 100]
Child B: [10, 50]
Child C: [30, 70]

Child union: [10, 70] = 60
Exclusive latency of A: 100 - 60 = 40
```

Nested children should not be subtracted directly from the parent unless they are direct children of that parent.

---

## Span Pattern Requirement

For every span, extract:

```python
context: tuple[str, ...]
child_services: frozenset[str]
child_call_counts: dict[str, int]
```

Pattern identity:

```python
pattern = (context, child_services)
```

Example:

```text
User -> ServiceA -> ServiceB
ServiceB calls ServiceD twice and ServiceE once.

Pattern for ServiceB:
context = ("User", "ServiceA", "ServiceB")
child_services = {"ServiceD", "ServiceE"}
child_call_counts = {"ServiceD": 2, "ServiceE": 1}
```

Repeated calls to the same child service must be counted correctly.

---

## Exclusive-Latency Model

Implement the practical model:

```text
ExL = intercept(pattern) + sum(coef_child_service(pattern) * child_call_count) + residual_noise
```

For each span pattern, learn:

- intercept;
- coefficient per child service;
- residual variance;
- residual standard deviation;
- sample count.

Use least squares for mean parameters.

Use residual variance as the first implementation of uncertainty. EM-based variance estimation may be added later as an advanced improvement.

The model API should support:

```python
mean, std = exl_model.predict_distribution(pattern, child_call_counts)
```

Use an epsilon floor for standard deviation to avoid division by zero.

---

## Unseen Pattern Prediction

When a test trace contains a span pattern not observed during training, estimate its parameters from similar recorded patterns.

Implement:

1. Find related patterns:
   - same current service;
   - overlapping child services if the new pattern has children.
2. Serialize patterns into strings.
3. Compute Levenshtein/edit distance.
4. Convert distance to similarity weight:

```text
weight = 1 / (distance + epsilon)
```

5. Filter the most dissimilar patterns using percentile `q`.
6. Return the weighted average of pattern parameters.

Fallback order:

1. related recorded patterns;
2. service-level average model;
3. global average model.

All fallback decisions should be logged or exposed for debugging.

---

## Span Anomaly Scoring

Implement the paper-like score:

```text
score = ((observed_exl - expected_exl) ** 2) / ((expected_exl + eps) * (std + eps))
```

Also support optional scoring modes:

- `paper_like`
- `z_score`
- `relative_deviation`

Requirements:

- normal spans should receive low scores;
- strongly delayed spans should receive high scores;
- zero or tiny expected values must not crash;
- zero or tiny standard deviations must not crash.

---

## Topology-Aware Score Refinement

Implement a personalized PageRank-like score refinement:

```text
Y_next = alpha * Y_raw + (1 - alpha) * M @ Y_current
```

Defaults:

```text
alpha = 0.9
steps = 3
```

Where:

- `Y_raw` is the raw span anomaly score vector;
- `M` is a normalized adjacency matrix over spans;
- final span scores are produced after `steps` iterations.

Then aggregate span scores into service scores:

```text
service_score(service) = max(final_score(span) for span in spans_of_service)
```

The final output should be a deterministic ranked list of services.

---

## Public Python API

Expose a clean public API:

```python
from sparserca import SparseRCA

model = SparseRCA(alpha=0.9, pagerank_steps=3)
model.fit(train_traces)

ranking = model.rank_root_causes(test_trace)
print(ranking)
```

Expected ranking format:

```python
[
    {"service": "ServiceB", "score": 12.91},
    {"service": "ServiceA", "score": 3.22},
    {"service": "ServiceD", "score": 1.17},
]
```

Support model persistence:

```python
model.save("artifacts/model.json")
model = SparseRCA.load("artifacts/model.json")
```

---

## CLI Requirements

Implement a CLI with `typer`:

```bash
sparserca train \
  --train examples/traces_train.jsonl \
  --model-out artifacts/model.json

sparserca infer \
  --model artifacts/model.json \
  --trace examples/traces_test.jsonl \
  --output artifacts/rankings.jsonl

sparserca evaluate \
  --rankings artifacts/rankings.jsonl \
  --truth examples/traces_test.jsonl \
  --k 1 3 5

sparserca generate-synthetic \
  --out examples/demo.jsonl \
  --traces 500
```

---

## Synthetic Data Requirement

Because the original industrial dataset may not be available, create a synthetic trace generator.

It should generate realistic microservice trace trees such as:

```text
Frontend -> Auth -> UserDB
Frontend -> Catalog -> Pricing
Frontend -> Cart -> Payment
```

It should support injecting root causes by increasing exclusive latency of selected services, for example:

```text
Payment +100ms
Catalog +80ms
UserDB +50ms
```

The synthetic generator should produce:

- training traces without injected faults;
- test traces with injected faults;
- ground-truth root-cause labels for evaluation.

---

## Evaluation Metrics

Implement top-k accuracy:

```text
A@k = probability that the true root cause appears in the top-k ranked services
```

Example:

```text
truth = Payment
ranking = [Catalog, Payment, Cart]

A@1 = 0
A@3 = 1
A@5 = 1
```

Add tie-aware top-k evaluation later if needed.

---

## Testing Requirements

Add unit tests for:

- JSONL loading and validation;
- span tree construction;
- exclusive latency with no children;
- exclusive latency with non-overlapping children;
- exclusive latency with overlapping children;
- nested span behavior;
- pattern extraction;
- repeated child-service calls;
- ExL model fitting;
- unseen pattern prediction;
- anomaly scoring;
- PageRank-like topology refinement;
- service-level aggregation;
- end-to-end synthetic RCA.

Every meaningful implementation step should end with:

```bash
pytest
ruff check src tests
```

For typing-heavy changes, also run:

```bash
mypy src
```

---

## Documentation Requirements

Create or update:

```text
README.md
docs/data_format.md
docs/algorithm_notes.md
docs/reproduction_plan.md
```

The documentation should explain:

- what SparseRCA is;
- what problem it solves;
- expected input format;
- how exclusive latency is computed;
- how span patterns are defined;
- how unseen patterns are handled;
- how root-cause scores are calculated;
- how to run training, inference, evaluation, and synthetic demos;
- known limitations.

---

## Limitations to State Clearly

Do not claim exact reproduction of the paper's reported accuracy unless the original dataset and preprocessing are available.

State clearly:

- this is a clean-room implementation;
- the original private e-commerce dataset is not included;
- synthetic evaluation is for implementation validation, not final scientific reproduction;
- EM variance estimation may differ from the paper unless fully implemented;
- some engineering choices may be practical approximations where paper details are underspecified.

---

## Development Workflow for Codex

Work incrementally.

For each task:

1. inspect the current repository;
2. make the smallest coherent change;
3. add or update tests;
4. run the relevant checks;
5. summarize what changed;
6. mention any assumptions or limitations;
7. propose the next task.

Do not implement the whole project in one giant change unless explicitly requested.

---