"""End-to-end command-line workflow tests."""

from pathlib import Path

from typer.testing import CliRunner

from sparserca.cli import app

runner = CliRunner()


def test_generate_train_infer_and_evaluate(tmp_path: Path) -> None:
    train_path = tmp_path / "demo.jsonl"
    test_path = tmp_path / "demo_test.jsonl"
    model_path = tmp_path / "model.json"
    rankings_path = tmp_path / "rankings.jsonl"

    generated = runner.invoke(
        app,
        [
            "generate-synthetic",
            "--out",
            str(train_path),
            "--test-out",
            str(test_path),
            "--traces",
            "20",
            "--seed",
            "7",
        ],
    )
    assert generated.exit_code == 0, generated.output
    assert train_path.exists()
    assert test_path.exists()

    trained = runner.invoke(
        app,
        ["train", "--train", str(train_path), "--model-out", str(model_path)],
    )
    assert trained.exit_code == 0, trained.output
    assert model_path.exists()

    inferred = runner.invoke(
        app,
        [
            "infer",
            "--model",
            str(model_path),
            "--trace",
            str(test_path),
            "--output",
            str(rankings_path),
        ],
    )
    assert inferred.exit_code == 0, inferred.output
    assert rankings_path.exists()

    evaluated = runner.invoke(
        app,
        [
            "evaluate",
            "--rankings",
            str(rankings_path),
            "--truth",
            str(test_path),
            "--k",
            "1",
            "--k",
            "3",
        ],
    )
    assert evaluated.exit_code == 0, evaluated.output
    assert "A@1" in evaluated.output
    assert "A@3" in evaluated.output
