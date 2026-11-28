"""Regression test for staged contrast-pair detection (issue 80)."""

from slop_guard.config import DEFAULT_HYPERPARAMETERS
from slop_guard.engine import analyze_text


def test_not_only_but_contrasts_are_found_with_or_without_a_comma() -> None:
    """Issue 80: ``not only X but Y`` forms were missed by the contrast rule."""
    text = (
        "The platform is not only fast but also reliable. "
        "It is not just affordable but truly cost-effective. "
        "The team achieved not only their goals but exceeded expectations. "
        "This approach is not only innovative, but practical. "
        "The design is not merely functional, but beautiful."
    )

    result = analyze_text(text, hyperparameters=DEFAULT_HYPERPARAMETERS)
    matches = [
        row["match"] for row in result["violations"] if row["rule"] == "contrast_pair"
    ]

    assert matches == [
        "not only fast but also reliable",
        "not just affordable but truly cost-effective",
        "not only their goals but exceeded expectations",
        "not only innovative, but practical",
        "not merely functional, but beautiful",
    ]
