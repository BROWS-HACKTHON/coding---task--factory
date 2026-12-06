"""Stage 9a: Aggregate validation summaries and compute pipeline metrics."""

from __future__ import annotations

from datetime import datetime, timezone

from task_factory.models import (
    GeneratedTaskPackage,
    NoveltyAssessment,
    PipelineMetrics,
    TaskValidationSummary,
)


def compute_pipeline_metrics(
    *,
    started_at: datetime,
    finished_at: datetime,
    total_candidates: int,
    novelty_assessments: list[NoveltyAssessment],
    packages: list[GeneratedTaskPackage],
    validations: list[TaskValidationSummary],
) -> PipelineMetrics:
    """Compute aggregate runtime and quality metrics from actual stage outputs."""
    novelty_passed = sum(1 for a in novelty_assessments if a.passed)
    novelty_rejected = len(novelty_assessments) - novelty_passed
    local_validated = sum(
        1
        for v in validations
        if v.structure_valid and (v.regression is not None and v.regression.passed)
    )
    nop_passed = sum(
        1 for v in validations if v.harbor_nop is not None and v.harbor_nop.status == "passed"
    )
    oracle_passed = sum(
        1 for v in validations if v.harbor_oracle is not None and v.harbor_oracle.status == "passed"
    )

    return PipelineMetrics(
        started_at=started_at.astimezone(timezone.utc).isoformat(),
        finished_at=finished_at.astimezone(timezone.utc).isoformat(),
        duration_sec=round((finished_at - started_at).total_seconds(), 2),
        total_candidates_discovered=total_candidates,
        novelty_passed_count=novelty_passed,
        novelty_rejected_count=novelty_rejected,
        tasks_generated=len(packages),
        tasks_validated_local=local_validated,
        harbor_nop_passed=nop_passed,
        harbor_oracle_passed=oracle_passed,
    )
