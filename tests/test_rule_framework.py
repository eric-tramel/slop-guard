"""Every packaged rule is checked against its own built-in examples."""

from slop_guard.document import AnalysisDocument
from slop_guard.rules.presets import PRESET_CHOICES, load_preset


def test_every_packaged_rule_flags_its_bad_examples_and_passes_its_good_ones() -> None:
    """One pass over all presets: no rule is dead and none fires on clean text."""
    checked: set[type] = set()
    for preset in PRESET_CHOICES:
        for rule in load_preset(preset).rules:
            if type(rule) in checked:
                continue
            checked.add(type(rule))
            name = type(rule).__name__
            bad_examples = rule.example_violations()
            good_examples = rule.example_non_violations()
            assert bad_examples and good_examples, name

            for text in bad_examples:
                result = rule.forward(AnalysisDocument.from_text(text))
                assert any(
                    row.rule in {rule.name, rule.count_key} for row in result.violations
                ), f"{name} missed: {text!r}"
            for text in good_examples:
                result = rule.forward(AnalysisDocument.from_text(text))
                assert not result.violations, f"{name} flagged: {text!r}"

    assert len(checked) > 30
