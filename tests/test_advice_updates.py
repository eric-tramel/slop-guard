"""Regression tests for false positives and duplicated advice."""

from slop_guard.config import DEFAULT_HYPERPARAMETERS
from slop_guard.engine import analyze_text


def test_names_containing_slop_words_are_not_flagged_but_the_verb_still_is() -> None:
    """``Norman Foster`` and ``Landscape Forms`` are names; ``Foster ...`` is a verb."""
    for text in (
        "The bridge was designed by Norman Foster, one of the most celebrated "
        "architects in the world.",
        "Landscape Forms supplied the benches for the renovated plaza this year.",
    ):
        result = analyze_text(text, hyperparameters=DEFAULT_HYPERPARAMETERS)

        assert result["score"] == DEFAULT_HYPERPARAMETERS.score_max, text
        assert result["violations"] == [], text

    verb = analyze_text(
        "Foster stronger review habits by naming the concrete change each week.",
        hyperparameters=DEFAULT_HYPERPARAMETERS,
    )
    assert any(
        row["rule"] == "slop_word" and row["match"] == "foster"
        for row in verb["violations"]
    )


def test_ordinary_transition_words_are_not_flagged() -> None:
    """``However``, ``moreover`` and similar connectives are normal prose."""
    for word in (
        "however",
        "overall",
        "furthermore",
        "additionally",
        "moreover",
        "particularly",
        "notably",
        "importantly",
    ):
        text = (
            "The migration completed on schedule. "
            f"{word.capitalize()}, three reports still need one indexed join."
        )

        result = analyze_text(text, hyperparameters=DEFAULT_HYPERPARAMETERS)

        assert result["score"] == DEFAULT_HYPERPARAMETERS.score_max, word
        assert result["violations"] == [], word


def test_a_phrase_caught_by_two_rules_gets_one_advice_line() -> None:
    """Phrase and tone rules overlap on these phrases; advice must not repeat."""
    text = (
        "The metrics looked stable at first today. "
        "This is where things get interesting. "
        "Let me know if you want the rollback details after tomorrow morning."
    )

    result = analyze_text(text, hyperparameters=DEFAULT_HYPERPARAMETERS)

    assert any("this is where things get interesting" in a for a in result["advice"])
    assert any("let me know if" in a for a in result["advice"])
    assert len(result["advice"]) == len(set(result["advice"]))
