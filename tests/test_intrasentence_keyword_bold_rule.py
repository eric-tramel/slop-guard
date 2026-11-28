"""Tests for mid-sentence keyword bold detection."""

from slop_guard.config import DEFAULT_HYPERPARAMETERS
from slop_guard.document import AnalysisDocument
from slop_guard.rules.sentence import (
    IntrasentenceKeywordBoldRule,
    IntrasentenceKeywordBoldRuleConfig,
)


def _matches(text: str) -> list[str]:
    """Return the bold spans the default-configured rule flags in ``text``."""
    rule = IntrasentenceKeywordBoldRule(
        IntrasentenceKeywordBoldRuleConfig(
            penalty=DEFAULT_HYPERPARAMETERS.intrasentence_keyword_bold_penalty,
            record_cap=DEFAULT_HYPERPARAMETERS.intrasentence_keyword_bold_record_cap,
            advice_min=DEFAULT_HYPERPARAMETERS.intrasentence_keyword_bold_advice_min,
            max_words=DEFAULT_HYPERPARAMETERS.intrasentence_keyword_bold_max_words,
            context_window_chars=DEFAULT_HYPERPARAMETERS.context_window_chars,
        )
    )
    result = rule.forward(AnalysisDocument.from_text(text))
    for row in result.violations:
        assert text[row.start : row.end] == row.match
    return [row.match for row in result.violations]


def test_bold_keywords_dropped_into_running_prose_are_flagged() -> None:
    """Emphasis in the middle or end of a sentence, including across a soft break."""
    cases = {
        "We need to **carefully consider** every option before deciding.": [
            "**carefully consider**"
        ],
        "We acted with **careful planning.**": ["**careful planning.**"],
        "We must carefully review every change before\n"
        "**carefully shipping** to production users.": ["**carefully shipping**"],
        "We must carefully review every change before  \n"
        "**carefully shipping** to prod.": ["**carefully shipping**"],
        "Run `script.py.` **quickly** before midnight.": ["**quickly**"],
    }
    for text, expected in cases.items():
        assert _matches(text) == expected, text


def test_useful_bold_is_left_alone() -> None:
    """Labels, list terms, headings, quotes, numbers, code and sentence openers."""
    for text in (
        "**Problem:** the API is slow under load.",
        "Earlier we added **Note:** to the doc without flagging it.",
        "**Background** matters when scoping the change.",
        "- **glossary term** with a definition that follows it.",
        "1. **first step** which we always perform first.",
        "## The **important** section heading",
        "> The author argues that this is **deeply significant** evidence.",
        "Revenue grew by **42%** and total ARR reached **$1.2M** for the quarter.",
        "Use the `**bold**` syntax to emphasize text in Markdown.",
        'Run the snippet below.\n```python\nprint("**carefully consider**")\n```\n'
        "Then review the output.",
        "Earlier this week we noticed that "
        "**the pipeline drops every retried message after a partial outage** "
        "and we are still investigating.",
        "Some prior context that ends a paragraph cleanly here.\n\n"
        "**Background** matters for scoping the upcoming change.",
        "We made the changes to the deploy.\n**Carefully reviewed** them later.",
        "We made the changes to the deploy.\r\n**Carefully reviewed** them later.",
        "We shipped the change. **Carefully reviewed** later that day.",
    ):
        assert _matches(text) == [], text
