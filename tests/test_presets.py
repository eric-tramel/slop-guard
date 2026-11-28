"""End-to-end checks of ``sg --preset`` for the packaged rule sets."""

import io
import json

import pytest

from slop_guard.apps import cli as cli_app


def test_writing_quality_preset_tags_every_finding_with_its_category(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`sg --preset writing_quality -j` finds wordy prose and labels the findings."""
    monkeypatch.setattr(
        cli_app.sys,
        "stdin",
        io.StringIO(
            "It is obvious that we should utilize the methodology in order to "
            "move the needle on the end result."
        ),
    )
    exit_code = cli_app.cli_main(["--preset", "writing_quality", "-j", "-"])
    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["violations"], "expected at least one violation"
    assert all(
        violation["category"] == "writing_quality"
        for violation in payload["violations"]
    )
    assert payload["category_counts"]["writing_quality"] == len(payload["violations"])


def test_all_preset_reports_ai_slop_and_writing_quality_together(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`sg --preset all` runs both rule sets and counts findings per category."""
    monkeypatch.setattr(
        cli_app.sys,
        "stdin",
        io.StringIO(
            "This crucial paradigm is groundbreaking. "
            "It is obvious that we should utilize the methodology."
        ),
    )
    exit_code = cli_app.cli_main(["--preset", "all", "-j", "-"])
    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    counts = payload["category_counts"]
    assert counts["ai_slop"] >= 1
    assert counts["writing_quality"] >= 1
    assert sum(counts.values()) == len(payload["violations"])
