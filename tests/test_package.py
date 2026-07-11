"""Smoke tests for the initial package skeleton."""

from importlib import import_module

import pytest


@pytest.mark.parametrize(
    "module_name",
    [
        "sparserca",
        "sparserca.cli",
        "sparserca.data.loader",
        "sparserca.data.schema",
        "sparserca.data.synthetic",
        "sparserca.evaluation.metrics",
        "sparserca.evaluation.runner",
        "sparserca.model.exl_model",
        "sparserca.model.pagerank",
        "sparserca.model.pipeline",
        "sparserca.model.scoring",
        "sparserca.model.unseen_pattern",
        "sparserca.trace.exclusive_latency",
        "sparserca.trace.patterns",
        "sparserca.trace.tree",
        "sparserca.utils.logging",
    ],
)
def test_module_is_importable(module_name: str) -> None:
    """Each planned module should be importable from the source tree."""
    assert import_module(module_name).__doc__

