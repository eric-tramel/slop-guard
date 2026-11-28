"""Behavioral calibration fixtures for explicit audience writing profiles.

These synthetic examples protect stated preferences; they are not user-authored
samples or evidence of a completed semantic review.
"""

import json
import os
import subprocess
import sysconfig
from pathlib import Path

import pytest

from slop_guard.apps import cli
from slop_guard.engine import analyze_text
from slop_guard.rules.pipeline import Pipeline
from slop_guard.rules.presets import PROFILE_NAMES, load_preset
from slop_guard.rules.prose import ProsePipeline

GOOD = (
    "The model was trained on 2,000 sequences. The report that contains the revised "
    "total is attached. Today we measured 18 ms; tomorrow we will repeat the experiment. "
    "Preliminary results suggest a smaller memory requirement. I checked the artifact "
    "provenance and linked the [source](https://example.com). We still need measurements "
    "from the larger sample before drawing a conclusion."
)
BAD = (
    "Bottom line: this is a game-changing solution. Here's the thing: we will think "
    "outside the box in order to move the needle. This isn't about tooling. It's about "
    "excellence. The simplest mental model is a team working through a long list of "
    "requests while the operator writes a report for the reviewer at the end of the week."
)


@pytest.mark.parametrize("profile", PROFILE_NAMES)
def test_profiles_preserve_natural_technical_prose(profile: str) -> None:
    """Grammar, uncertainty, references, and technical terms remain unpenalized."""
    result = analyze_text(GOOD, pipeline=load_preset(profile))
    assert result["violations"] == []
    assert result["score"] == 100
    requirement = result["review_requirements"][0]
    assert "Pending" in requirement["reason"]


@pytest.mark.parametrize("profile", PROFILE_NAMES)
def test_profiles_find_stock_prose_with_exact_source_spans(profile: str) -> None:
    """Bad prose triggers distinct rules and keeps semantic review after tagging."""
    result = analyze_text(BAD, pipeline=load_preset(profile))
    assert result["score"] < 100
    assert result["category_counts"]
    assert result["review_requirements"]
    assert {row["rule"] for row in result["violations"]} >= {
        "substantial_prose_style",
        "cliche_phrase",
        "setup_resolution",
        "verbose_phrase",
    }
    for row in result["violations"]:
        assert BAD[row["start"] : row["end"]].casefold() == row["match"].casefold()
    substantial = [
        row["match"].lower()
        for row in result["violations"]
        if row["rule"] == "substantial_prose_style"
    ]
    assert "move the needle" not in substantial


def test_profile_intensity_and_audience_are_explicit_and_distinct() -> None:
    """Casual checks are lighter; leadership catches repeated report phrasing."""
    pipelines = {name: load_preset(name) for name in PROFILE_NAMES}
    results = {
        name: analyze_text(BAD, pipeline=value) for name, value in pipelines.items()
    }
    assert (
        results["casual"]["total_penalty"]
        > results["professional-email"]["total_penalty"]
    )
    audience = {
        name: result["review_requirements"][0]["criteria"][-1]["instruction"]
        for name, result in results.items()
    }
    assert len(set(audience.values())) == 3
    repeated = "The sample contains several missing measurements. The sample contains several missing measurements."
    assert (
        analyze_text(repeated, pipeline=pipelines["casual"])["counts"]["phrase_reuse"]
        == 0
    )
    assert (
        analyze_text(repeated, pipeline=pipelines["leadership-update"])["counts"][
            "phrase_reuse"
        ]
        > 0
    )


def test_cli_profile_json_and_verbose_keep_pending_review(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Both JSON and human output disclose semantic work despite a clean score."""
    assert cli.cli_main(["--preset", "professional-email", "--json", GOOD]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["profile"] == "professional-email"
    assert result["review_requirements"]
    assert cli.cli_main(["--preset", "casual", "--verbose", GOOD]) == 0
    assert "Pending semantic review:" in capsys.readouterr().out


def test_casual_short_reply_and_useful_structure_are_preserved() -> None:
    """Friendly replies, real headings, and lists should survive all profiles."""
    for profile in PROFILE_NAMES:
        for text in (
            "Thanks! I’ll check it tomorrow.",
            "## What changed?\n\n" + GOOD,
            "1. **Runtime**\n   - We measured 18 ms.\n2. **Memory**\n   - Usage fell to 4 GB.\n"
            + GOOD,
        ):
            assert not analyze_text(text, pipeline=load_preset(profile))["violations"]


@pytest.mark.parametrize("profile", PROFILE_NAMES)
def test_code_examples_neither_trigger_nor_dilute_profile_checks(profile: str) -> None:
    """All reused rules ignore code; HTML code cannot inflate score density."""
    pipeline = load_preset(profile)
    baseline = analyze_text(GOOD, pipeline=pipeline)
    for code in (f"```text\n{BAD}\n```\n", f"<pre>{BAD}</pre>\n", f"`{BAD}`\n"):
        result = analyze_text(code + GOOD, pipeline=pipeline)
        assert result["violations"] == []
        assert result["word_count"] == baseline["word_count"]
    flagged = analyze_text(BAD, pipeline=pipeline)
    with_code = analyze_text(f"<code>{GOOD * 5}</code>\n" + BAD, pipeline=pipeline)
    assert with_code["score"] == flagged["score"]
    assert with_code["word_count"] == flagged["word_count"]
    assert (
        analyze_text(f"<pre>{BAD * 5}</pre> Thanks!", pipeline=pipeline)["word_count"]
        == 1
    )


def test_code_duplicate_cannot_capture_prose_finding_location() -> None:
    """Legacy implicit locations resolve against prose before source restoration."""
    prefix = "```text\nin order to move the needle\n```\n"
    text = prefix + BAD
    result = analyze_text(text, pipeline=load_preset("casual"))
    for row in result["violations"]:
        assert row["start"] >= len(prefix)
        assert text[row["start"] : row["end"]].casefold() == row["match"].casefold()


def test_fit_roundtrip_preserves_zero_penalties_and_code_masking(
    tmp_path: Path,
) -> None:
    """An ordinary fitted export reloads zero penalties and the prose projection."""
    pipeline = load_preset("casual")
    pipeline.fit([BAD, GOOD], [1, 0])
    assert pipeline.rules[-1].to_dict()["penalty"] == 0
    target = tmp_path / "fitted.jsonl"
    pipeline.to_jsonl(target)
    restored = Pipeline.from_jsonl(target)
    assert isinstance(restored, ProsePipeline)
    assert restored.rules[-1].to_dict()["penalty"] == 0
    text = f"<pre>{BAD}</pre>\n" + GOOD
    assert analyze_text(text, pipeline=restored) == analyze_text(
        text, pipeline=pipeline
    )


def test_installed_hook_entrypoint_is_report_only(tmp_path: Path) -> None:
    """Exercise the wheel's hook executable outside the checkout directory."""
    executable = Path(sysconfig.get_path("scripts")) / (
        "sg-hook.exe" if os.name == "nt" else "sg-hook"
    )
    payload = json.dumps(
        {
            "hook_event_name": "Stop",
            "stop_hook_active": False,
            "last_assistant_message": BAD,
        }
    )
    result = subprocess.run(
        [str(executable), "--preset", "casual"],
        input=payload,
        text=True,
        capture_output=True,
        cwd=tmp_path,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert set(json.loads(result.stdout)) == {"systemMessage"}
    assert BAD not in result.stdout
