"""Scoring a document with the default rules gives sensible findings."""

from slop_guard.config import DEFAULT_HYPERPARAMETERS
from slop_guard.engine import analyze_text


def _slop_word_rows(result: dict) -> list[dict]:
    """Return the ``slop_word`` findings of one analysis result."""
    return [row for row in result["violations"] if row["rule"] == "slop_word"]


def test_slop_heavy_text_is_flagged_and_scored_below_clean() -> None:
    """A sentence stuffed with stock AI words loses points and gets advice."""
    text = (
        "This is a crucial and groundbreaking paradigm that feels remarkably "
        "innovative and comprehensive overall."
    )

    result = analyze_text(text, hyperparameters=DEFAULT_HYPERPARAMETERS)

    assert result["score"] < DEFAULT_HYPERPARAMETERS.score_max
    assert result["band"] != "clean"
    assert {"crucial", "groundbreaking"} <= {
        row["match"] for row in _slop_word_rows(result)
    }
    assert result["advice"]


def test_short_text_scores_clean_with_no_findings() -> None:
    """A two-word reply is too short to judge and is left alone."""
    result = analyze_text("too short", hyperparameters=DEFAULT_HYPERPARAMETERS)

    assert result["score"] == DEFAULT_HYPERPARAMETERS.score_max
    assert result["violations"] == []
    assert result["advice"] == []


def test_repeated_word_findings_point_at_each_occurrence() -> None:
    """Two hits on the same word carry two different, correct character spans."""
    text = (
        "Alpha crucial beta gamma delta epsilon zeta eta theta iota kappa "
        "crucial lambda."
    )

    result = analyze_text(text, hyperparameters=DEFAULT_HYPERPARAMETERS)
    spans = [(row["start"], row["end"]) for row in _slop_word_rows(result)]

    assert len(spans) == 2
    assert spans[0] != spans[1]
    assert [text[start:end] for start, end in spans] == ["crucial", "crucial"]


def test_markdown_code_is_not_scored_and_does_not_shift_finding_offsets() -> None:
    """Code spans and fences add no words or findings; spans point at the prose hit."""
    text = (
        "Use `crucial` and `robust journey` as literal tokens.\n\n"
        "```python\n"
        "crucial = navigate('landscape')\n"
        "```\n\n"
        "A crucial fix shipped yesterday after two routine checks."
    )
    prose_only = (
        "Use and as literal tokens.\n\n"
        "A crucial fix shipped yesterday after two routine checks."
    )

    result = analyze_text(text, hyperparameters=DEFAULT_HYPERPARAMETERS)
    rows = _slop_word_rows(result)

    assert [row["match"] for row in rows] == ["crucial"]
    assert rows[0]["start"] == text.rindex("crucial")
    assert result["word_count"] == len(prose_only.split())
