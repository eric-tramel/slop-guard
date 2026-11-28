"""Behavior tests for the report-only ``sg-hook`` adapter."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest
from _pytest.capture import CaptureResult

from slop_guard.apps import hook

FIXTURE_ROOT = Path(__file__).parent / "fixtures" / "hooks"
VIOLATING_TEXT = (
    "This is a crucial and groundbreaking paradigm that feels remarkably "
    "innovative and comprehensive overall."
)


def _stop_event(message: object, active: object = False) -> str:
    """Serialize a Stop hook payload the way Claude and Codex send it."""
    return json.dumps(
        {
            "hook_event_name": "Stop",
            "stop_hook_active": active,
            "last_assistant_message": message,
        }
    )


def _invoke_hook(
    payload: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    argv: list[str] | None = None,
) -> tuple[int, CaptureResult[str]]:
    """Run the adapter against one stdin payload and capture its protocol streams."""
    monkeypatch.setattr(hook.sys, "stdin", io.StringIO(payload))
    exit_code = hook.hook_main(["--preset", "default"] if argv is None else argv)
    return exit_code, capsys.readouterr()


@pytest.mark.parametrize("fixture_name", ("claude-stop.json", "codex-stop.json"))
def test_recorded_client_stop_events_get_one_summary_without_the_message_text(
    fixture_name: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Recorded Claude and Codex Stop payloads produce a summary, never the prose."""
    serialized = (FIXTURE_ROOT / fixture_name).read_text(encoding="utf-8")

    exit_code, captured = _invoke_hook(serialized, monkeypatch, capsys)

    assert exit_code == hook.EXIT_OK
    assert captured.err == ""
    response = json.loads(captured.out)
    assert set(response) == {"systemMessage"}
    assert "Slop-Guard score" in response["systemMessage"]
    assert "slop_word" in response["systemMessage"]
    for private in (VIOLATING_TEXT, "crucial", "groundbreaking"):
        assert private not in captured.out


@pytest.mark.parametrize(
    "payload",
    (
        json.dumps(None),
        json.dumps({"hook_event_name": "SessionEnd"}),
        json.dumps({"hook_event_name": "Stop", "stop_hook_active": False}),
        _stop_event(VIOLATING_TEXT, active=True),
        _stop_event("All done."),
        _stop_event(
            "The cache returned the stored record. The handler sent that record "
            "to the caller without another database query."
        ),
    ),
    ids=(
        "null-payload",
        "other-event",
        "no-message",
        "stop-hook-already-active",
        "short-message",
        "clean-message",
    ),
)
def test_events_with_nothing_to_report_print_nothing(
    payload: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Other events, a re-entrant Stop and clean prose leave the session untouched."""
    exit_code, captured = _invoke_hook(payload, monkeypatch, capsys)

    assert exit_code == hook.EXIT_OK
    assert captured.out == ""
    assert captured.err == ""


@pytest.mark.parametrize(
    ("payload", "argv"),
    (("{", None), ("{}", ["--unknown"]), (_stop_event(VIOLATING_TEXT), [])),
    ids=("malformed-json", "unknown-flag", "no-preset"),
)
def test_bad_input_exits_one_never_two_and_prints_no_decision(
    payload: str,
    argv: list[str] | None,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Exit code 2 would block the client's turn; usage and JSON errors must not."""
    exit_code, captured = _invoke_hook(payload, monkeypatch, capsys, argv)

    assert exit_code == 1
    assert captured.out == ""
    assert captured.err.startswith("sg-hook: ")


def test_analyzer_crash_exits_one_without_stdout_or_exception_text(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A crash in analysis must not block the turn or echo exception details."""

    def fail_analysis(_text: str, **_kwargs: object) -> dict[str, object]:
        raise RuntimeError("PRIVATE_ANALYZER_FAILURE_DETAIL")

    monkeypatch.setattr(hook, "analyze_text", fail_analysis)

    exit_code, captured = _invoke_hook(_stop_event(VIOLATING_TEXT), monkeypatch, capsys)

    assert exit_code == 1
    assert captured.out == ""
    assert "PRIVATE_ANALYZER_FAILURE_DETAIL" not in captured.err
