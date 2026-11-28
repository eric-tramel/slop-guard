"""Tests for fitting rule thresholds from labeled samples."""

from copy import deepcopy

from slop_guard.document import AnalysisDocument
from slop_guard.rules import build_default_rules
from slop_guard.rules.paragraph import HorizontalRuleOveruseRule


def test_fit_thresholds_align_with_inclusive_count_based_rules() -> None:
    """Inclusive ``>=`` count rules should preserve contrastive separation."""
    defaults = {type(rule): rule for rule in build_default_rules()}
    rule = deepcopy(defaults[HorizontalRuleOveruseRule])

    positive_corpus = ["---\n---\ntext"] * 20
    negative_corpus = ["---\n---\n---\ntext"] * 20
    fitted = rule.fit(
        positive_corpus + negative_corpus,
        [1] * len(positive_corpus) + [0] * len(negative_corpus),
    )

    positive_hits = sum(
        1
        for sample in positive_corpus
        if fitted.forward(AnalysisDocument.from_text(sample)).violations
    )
    negative_hits = sum(
        1
        for sample in negative_corpus
        if fitted.forward(AnalysisDocument.from_text(sample)).violations
    )

    assert negative_hits > positive_hits
    assert fitted.config.penalty < 0
