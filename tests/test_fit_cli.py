"""Tests for the ``sg-fit`` command."""

from __future__ import annotations

import json

import pytest

from slop_guard.apps import cli
from slop_guard.apps import fit as fit_cli


@pytest.fixture
def fit_pipeline(patch_pipeline, recording_pipeline_cls):
    """Replace the pipeline so a test can see which samples and labels were fit."""
    patch_pipeline(fit_cli)
    return recording_pipeline_cls


def test_fit_writes_a_config_that_sg_can_score_with(
    write_text_file,
    tmp_path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The whole path: fit from a corpus, save, then score text with ``sg -c``."""
    target = write_text_file(
        "target.jsonl",
        "\n".join(
            [
                '{"text":"The patch reduced p99 latency from 400 ms to 90 ms. '
                'Three retries succeeded; the fourth timed out."}',
                '{"text":"Cache hit rate stayed at 92% across the rollout window. '
                'We measured it twice.","label":1}',
            ]
        ),
    )
    slop = (
        "This is a crucial and groundbreaking paradigm that feels remarkably "
        "innovative and comprehensive overall. It is a rich tapestry of seamless "
        "synergy."
    )
    negative = write_text_file("negative.txt", slop)
    output = tmp_path / "rules.fitted.jsonl"

    exit_code = fit_cli.fit_main(
        ["--output", str(output), str(target), "--negative-dataset", str(negative)]
    )

    assert exit_code == fit_cli.EXIT_OK
    assert "fitted 3 samples" in capsys.readouterr().out
    assert output.read_text(encoding="utf-8").strip()

    assert cli.cli_main(["-c", str(output), "--json", slop]) == cli.EXIT_OK
    payload = json.loads(capsys.readouterr().out)
    assert payload["score"] < 100
    assert any(row["rule"] == "slop_word" for row in payload["violations"])


def test_negative_datasets_are_fit_as_label_zero_whatever_their_rows_say(
    tmp_path,
    write_text_file,
    fit_pipeline,
) -> None:
    """JSONL rows, text files and globs: targets fit as 1, negatives as 0."""
    target = write_text_file(
        "target.jsonl",
        '{"text":"target labeled","label":1}\n{"text":"target unlabeled"}',
    )
    write_text_file("train/nested/a.md", "positive md")
    negative = write_text_file(
        "negative.jsonl",
        '{"text":"negative unlabeled"}\n{"text":"negative says positive","label":1}',
    )
    write_text_file("negative/nested/c.txt", "negative txt")
    output = tmp_path / "rules.fitted.jsonl"

    exit_code = fit_cli.fit_main(
        [
            "--output",
            str(output),
            str(target),
            str(tmp_path / "train" / "**" / "*.md"),
            "--negative-dataset",
            str(negative),
            "--negative-dataset",
            str(tmp_path / "negative" / "**" / "*.txt"),
        ]
    )

    assert exit_code == fit_cli.EXIT_OK
    assert fit_pipeline.fit_calls[0].samples == (
        "target labeled",
        "target unlabeled",
        "positive md",
        "negative unlabeled",
        "negative says positive",
        "negative txt",
    )
    assert fit_pipeline.fit_calls[0].labels == (1, 1, 1, 0, 0, 0)
    assert fit_pipeline.output_paths == [output]


@pytest.mark.parametrize("output_style", ("flag", "inline", "positional"))
def test_negative_flag_placed_first_does_not_swallow_the_training_input(
    output_style: str,
    tmp_path,
    write_text_file,
    fit_pipeline,
) -> None:
    """``--negative-dataset`` takes many values and used to eat the target file."""
    target = write_text_file("target.txt", "target body")
    negative = write_text_file("negative.txt", "negative body")
    output = tmp_path / "rules.fitted.jsonl"
    argv = {
        "flag": ["--output", str(output), "--negative-dataset", str(negative)]
        + [str(target)],
        "inline": [f"--output={output}", "--negative-dataset", str(negative)]
        + [str(target)],
        "positional": ["--negative-dataset", str(negative), str(target), str(output)],
    }[output_style]

    assert fit_cli.fit_main(argv) == fit_cli.EXIT_OK
    assert fit_pipeline.fit_calls[0].samples == ("target body", "negative body")
    assert fit_pipeline.fit_calls[0].labels == (1, 0)
    assert fit_pipeline.output_paths == [output]
