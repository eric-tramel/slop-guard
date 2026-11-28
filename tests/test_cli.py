"""End-to-end checks of the ``sg`` command."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from slop_guard.apps import cli
from slop_guard.document import word_count


def test_inline_text_prints_a_score_line_and_score_only_prints_a_number(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Quoted prose on the command line is scored, not treated as a path."""
    assert cli.cli_main(["This is some test text"]) == cli.EXIT_OK
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out.startswith("<text:1>: ")
    assert "/100 [" in captured.out

    assert cli.cli_main(["-s", "This is some test text"]) == cli.EXIT_OK
    assert capsys.readouterr().out.strip().isdigit()


def test_long_inline_text_is_scored_instead_of_failing_as_a_file_name(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Prose longer than a legal file name used to raise OSError in the path check."""
    long_text = "This is a long inline prose sample. " * 16

    assert cli.cli_main(["--json", long_text]) == cli.EXIT_OK
    captured = capsys.readouterr()

    assert captured.err == ""
    assert json.loads(captured.out)["source"] == long_text


def test_json_from_stdin_reports_prose_findings_and_skips_markdown_code(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Slop words inside code spans and fences are neither counted nor reported."""
    text = (
        "The snippet below is only an implementation example for the guide.\n\n"
        '`navigate("landscape")` and `robust journey` are code samples.\n\n'
        "```python\n"
        'result = navigate("landscape")\n'
        "return robust_framework.journey()\n"
        "```\n\n"
        "The actual rollout detail is crucial for operators today."
    )
    prose_only = (
        "The snippet below is only an implementation example for the guide.\n\n"
        "and are code samples.\n\n"
        "The actual rollout detail is crucial for operators today."
    )
    monkeypatch.setattr(cli.sys, "stdin", io.StringIO(text))

    exit_code = cli.cli_main(["--json", "-"])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    matches = [
        violation["match"]
        for violation in payload["violations"]
        if violation["rule"] == "slop_word"
    ]

    assert exit_code == cli.EXIT_OK
    assert captured.err == ""
    assert payload["source"] == text
    assert payload["word_count"] == word_count(prose_only)
    assert matches == ["crucial"]


def test_missing_config_file_fails_with_a_message_not_a_traceback(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A wrong ``-c`` path exits 2 with one readable line."""
    missing_config = tmp_path / "missing.jsonl"

    exit_code = cli.cli_main(["-c", str(missing_config), "This is some test text"])
    captured = capsys.readouterr()

    assert exit_code == cli.EXIT_ERROR
    assert captured.out == ""
    assert str(missing_config) in captured.err
    assert "Traceback" not in captured.err
