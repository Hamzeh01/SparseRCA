"""Command-line interface for training, inference, and evaluation workflows."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import typer
from rich.console import Console
from rich.table import Table

from sparserca import SparseRCA
from sparserca.data.loader import load_traces
from sparserca.data.synthetic import generate_synthetic_dataset, write_traces
from sparserca.evaluation.metrics import evaluate_top_k

app = typer.Typer(
    name="sparserca",
    help="Train and evaluate SparseRCA models on microservice traces.",
    no_args_is_help=True,
)
console = Console()


@app.command()
def train(
    train_path: Path = typer.Option(
        ..., "--train", exists=True, dir_okay=False, readable=True
    ),
    model_out: Path = typer.Option(..., "--model-out", dir_okay=False),
) -> None:
    """Train a model from normal JSONL traces."""
    traces = load_traces(train_path)
    SparseRCA().fit(traces).save(model_out)
    console.print(f"Trained on {len(traces)} traces; saved model to {model_out}")


@app.command()
def infer(
    model_path: Path = typer.Option(
        ..., "--model", exists=True, dir_okay=False, readable=True
    ),
    trace_path: Path = typer.Option(
        ..., "--trace", exists=True, dir_okay=False, readable=True
    ),
    output: Path = typer.Option(..., "--output", dir_okay=False),
) -> None:
    """Rank root-cause services for every trace in a JSONL file."""
    model = SparseRCA.load(model_path)
    traces = load_traces(trace_path)
    records = [
        {
            "trace_id": trace.trace_id,
            "ranking": model.rank_root_causes(trace),
        }
        for trace in traces
    ]
    _write_jsonl(output, records)
    console.print(f"Ranked {len(records)} traces; wrote {output}")


@app.command()
def evaluate(
    rankings_path: Path = typer.Option(
        ..., "--rankings", exists=True, dir_okay=False, readable=True
    ),
    truth_path: Path = typer.Option(
        ..., "--truth", exists=True, dir_okay=False, readable=True
    ),
    k: list[int] | None = typer.Option(None, "--k", help="Repeat for each cutoff."),
) -> None:
    """Evaluate rankings against labeled JSONL traces using A@k."""
    rankings = _load_rankings(rankings_path)
    truth = {
        trace.trace_id: trace.root_cause
        for trace in load_traces(truth_path)
        if trace.root_cause is not None
    }
    metrics = evaluate_top_k(rankings, truth, k or [1, 3, 5])

    table = Table("Metric", "Accuracy")
    for cutoff, accuracy in metrics.items():
        table.add_row(f"A@{cutoff}", f"{accuracy:.4f}")
    console.print(table)


@app.command("generate-synthetic")
def generate_synthetic(
    out: Path = typer.Option(..., "--out", dir_okay=False),
    traces: int = typer.Option(500, "--traces", min=2),
    seed: int = typer.Option(0, "--seed"),
    test_out: Path | None = typer.Option(None, "--test-out", dir_okay=False),
) -> None:
    """Generate normal training traces and faulty labeled test traces."""
    training, testing = generate_synthetic_dataset(traces, seed=seed)
    resolved_test_out = test_out or out.with_name(f"{out.stem}_test.jsonl")
    write_traces(out, training)
    write_traces(resolved_test_out, testing)
    console.print(f"Wrote {len(training)} training traces to {out}")
    console.print(f"Wrote {len(testing)} test traces to {resolved_test_out}")


def _write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    """Write generic JSON-compatible records in JSONL format."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(f"{json.dumps(record, sort_keys=True)}\n" for record in records),
        encoding="utf-8",
    )


def _load_rankings(path: Path) -> dict[str, list[str]]:
    """Load the ranking JSONL format produced by :func:`infer`."""
    rankings: dict[str, list[str]] = {}
    with path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
                trace_id = str(record["trace_id"])
                rankings[trace_id] = [
                    str(item["service"]) for item in record["ranking"]
                ]
            except (json.JSONDecodeError, KeyError, TypeError) as error:
                raise ValueError(
                    f"Invalid ranking in {path} at line {line_number}: {error}"
                ) from error
    return rankings


if __name__ == "__main__":
    app()
