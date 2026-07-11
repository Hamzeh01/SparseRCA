"""JSONL trace loading and input validation."""

import json
from pathlib import Path

from pydantic import ValidationError

from sparserca.data.schema import TraceRecord


def load_traces(path: str | Path) -> list[TraceRecord]:
    """Load and validate one trace per non-empty JSONL line.

    Args:
        path: Path to a UTF-8 encoded JSONL file.

    Returns:
        Validated traces in file order.

    Raises:
        ValueError: If a line is malformed JSON or fails trace validation.
        OSError: If the file cannot be opened or read.
    """
    source = Path(path)
    traces: list[TraceRecord] = []

    with source.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue

            try:
                payload = json.loads(line)
                traces.append(TraceRecord.model_validate(payload))
            except (json.JSONDecodeError, ValidationError) as error:
                raise ValueError(
                    f"Invalid trace in {source} at line {line_number}: {error}"
                ) from error

    return traces
