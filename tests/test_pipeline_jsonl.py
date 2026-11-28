"""Tests for JSONL-backed rule pipelines."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from slop_guard.config import DEFAULT_HYPERPARAMETERS
from slop_guard.document import AnalysisDocument
from slop_guard.models import RuleResult, Violation
from slop_guard.rules import Pipeline, Rule, RuleConfig
from slop_guard.scoring import compute_weighted_sum


def test_pipeline_jsonl_round_trip_preserves_rules_and_configs(
    tmp_path: Path,
) -> None:
    """Writing then reading a pipeline should preserve order and settings."""
    pipeline = Pipeline.from_jsonl()
    output_path = tmp_path / "round_trip.jsonl"
    pipeline.to_jsonl(output_path)

    rebuilt = Pipeline.from_jsonl(output_path)
    assert [type(rule) for rule in rebuilt.rules] == [
        type(rule) for rule in pipeline.rules
    ]
    assert [rule.to_dict() for rule in rebuilt.rules] == [
        rule.to_dict() for rule in pipeline.rules
    ]


@dataclass
class _MarkerPenaltyConfig(RuleConfig):
    """Config for marker-triggered penalty test rules."""

    penalty: int
    marker: str


class _MarkerPenaltyRule(Rule[_MarkerPenaltyConfig]):
    """Emit one violation when a marker token is present."""

    name = "marker_penalty"
    count_key = "marker_penalty"

    def forward(self, document: AnalysisDocument) -> RuleResult:
        """Return one marker-based violation when configured marker is present."""
        if self.config.marker not in document.text:
            return RuleResult()
        return RuleResult(
            violations=[
                Violation(
                    rule=self.name,
                    match=self.config.marker,
                    context=self.config.marker,
                    penalty=self.config.penalty,
                )
            ],
            count_deltas={self.count_key: 1},
        )

    def example_violations(self) -> list[str]:
        """Return one synthetic violation example."""
        return [self.config.marker]

    def example_non_violations(self) -> list[str]:
        """Return one synthetic non-violation example."""
        return ["absent marker"]

    def _fit(
        self, samples: list[str], labels: list[int] | None
    ) -> _MarkerPenaltyConfig:
        """Keep config unchanged so calibration behavior is isolated."""
        _ = samples
        _ = labels
        return self.config


def test_pipeline_fit_calibrates_penalties_for_contrastive_labels() -> None:
    """Contrastive calibration should disable anti-correlated penalties."""
    positive_rule = _MarkerPenaltyRule(
        _MarkerPenaltyConfig(penalty=-5, marker="POS_ONLY_MARKER")
    )
    negative_rule = _MarkerPenaltyRule(
        _MarkerPenaltyConfig(penalty=-5, marker="NEG_ONLY_MARKER")
    )
    pipeline = Pipeline([positive_rule, negative_rule])

    samples = [
        "This text has POS_ONLY_MARKER",
        "This text has NEG_ONLY_MARKER",
    ]
    labels = [1, 0]
    pipeline.fit(samples, labels)

    assert positive_rule.config.penalty == 0
    assert negative_rule.config.penalty < 0

    positive_doc = AnalysisDocument.from_text(samples[0])
    negative_doc = AnalysisDocument.from_text(samples[1])
    positive_state = pipeline.forward(positive_doc)
    negative_state = pipeline.forward(negative_doc)
    positive_weighted = compute_weighted_sum(
        list(positive_state.violations),
        positive_state.counts,
        DEFAULT_HYPERPARAMETERS,
    )
    negative_weighted = compute_weighted_sum(
        list(negative_state.violations),
        negative_state.counts,
        DEFAULT_HYPERPARAMETERS,
    )
    assert positive_weighted < negative_weighted
