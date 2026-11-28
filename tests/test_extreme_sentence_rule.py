"""Tests for Markdown-aware extreme sentence detection."""

from slop_guard.document import AnalysisDocument
from slop_guard.rules.passage import (
    ExtremeSentenceRule,
    ExtremeSentenceRuleConfig,
)


def test_long_code_blocks_and_tables_are_not_run_on_sentences_but_prose_is() -> None:
    """A 100-word code fence or a wide table is not a sentence; 25 prose words are."""
    rule = ExtremeSentenceRule(ExtremeSentenceRuleConfig(min_words=20, penalty=-5))
    rows = "\n".join(
        f"| row {index} | {' '.join(['cell'] * 8)} |" for index in range(8)
    )
    markdown = (
        "Intro sentence.\n\n"
        "```text\n" + " ".join(["code"] * 100) + "\n```\n\n"
        "| column | details |\n"
        "| --- | --- |\n"
        f"{rows}\n\n"
        "Closing sentence."
    )

    assert rule.forward(AnalysisDocument.from_text(markdown)).violations == []

    prose = " ".join(["word"] * 25) + "."
    flagged = rule.forward(AnalysisDocument.from_text(prose)).violations
    assert [row.rule for row in flagged] == ["extreme_sentence"]
