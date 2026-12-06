"""Stage 5: Multi-dimensional scoring and diversity-aware selection of 5 tasks."""

from __future__ import annotations

from task_factory.config import ScoringWeights
from task_factory.models import (
    FeatureProposal,
    NoveltyAssessment,
    ScoreBreakdown,
    SelectedTaskPlan,
    TaskSelectionReport,
)

_COMPLEXITY_BASE = {
    "low": 0.78,
    "medium": 0.90,
    "high": 0.85,
}


def _score_candidate(
    proposal: FeatureProposal,
    novelty: NoveltyAssessment,
    weights: ScoringWeights,
    *,
    same_ext_selected_count: int = 0,
) -> ScoreBreakdown:
    # Distinctness favors core architectural extension points over narrow type wrappers
    distinctness = 0.95 if proposal.extension_point != "param_types" else 0.55
    feasibility = _COMPLEXITY_BASE[proposal.estimated_complexity]
    user_value = 0.92 if len(proposal.acceptance_criteria) >= 5 else 0.72
    testability = min(1.0, 0.55 + 0.08 * len(proposal.acceptance_criteria))
    repo_fit = 0.94 if proposal.relevant_existing_tests else 0.50
    novelty_score = 0.95 if not novelty.api_symbol_hits else max(0.55, 0.95 - 0.1 * len(novelty.api_symbol_hits))
    reg_safety = 0.88 if len(proposal.target_modules) <= 3 else 0.82

    raw_total = (
        distinctness * weights.feature_distinctness
        + feasibility * weights.implementation_feasibility
        + user_value * weights.user_value
        + testability * weights.testability
        + repo_fit * weights.repository_fit
        + novelty_score * weights.novelty_evidence
        + reg_safety * weights.regression_safety
    )
    diversity_penalty = round(0.25 * same_ext_selected_count, 4)
    total = round(max(0.0, raw_total - diversity_penalty), 4)

    return ScoreBreakdown(
        feature_distinctness=round(distinctness, 3),
        implementation_feasibility=round(feasibility, 3),
        user_value=round(user_value, 3),
        testability=round(testability, 3),
        repository_fit=round(repo_fit, 3),
        novelty_evidence=round(novelty_score, 3),
        regression_safety=round(reg_safety, 3),
        diversity_penalty=diversity_penalty,
        total_score=total,
    )


def select_tasks(
    proposals: list[FeatureProposal],
    assessments: list[NoveltyAssessment],
    weights: ScoringWeights,
    *,
    target_count: int = 5,
) -> TaskSelectionReport:
    """Rank passing candidates greedily with extension-point diversity and pick top N."""
    assess_by_id = {a.feature_id: a for a in assessments}
    passing_props: list[FeatureProposal] = []
    rejected_plans: list[SelectedTaskPlan] = []

    for prop in proposals:
        nov = assess_by_id[prop.feature_id]
        if not nov.passed:
            zero_scores = ScoreBreakdown(
                feature_distinctness=0.0,
                implementation_feasibility=0.0,
                user_value=0.0,
                testability=0.0,
                repository_fit=0.0,
                novelty_evidence=0.0,
                regression_safety=0.0,
                diversity_penalty=0.0,
                total_score=0.0,
            )
            rejected_plans.append(
                SelectedTaskPlan(
                    rank=0,
                    task_dir_name="",
                    proposal=prop,
                    novelty=nov,
                    scores=zero_scores,
                    selected=False,
                    decision_reason="; ".join(nov.rejection_reasons) or nov.status,
                )
            )
        else:
            passing_props.append(prop)

    remaining = list(passing_props)
    ext_counts: dict[str, int] = {}
    selected_plans: list[SelectedTaskPlan] = []

    while remaining and len(selected_plans) < target_count:
        scored_pool = [
            (
                prop,
                _score_candidate(
                    prop,
                    assess_by_id[prop.feature_id],
                    weights,
                    same_ext_selected_count=ext_counts.get(prop.extension_point, 0),
                ),
            )
            for prop in remaining
        ]
        scored_pool.sort(key=lambda item: (-item[1].total_score, item[0].feature_id))
        best_prop, best_scores = scored_pool[0]
        remaining.remove(best_prop)
        ext_counts[best_prop.extension_point] = ext_counts.get(best_prop.extension_point, 0) + 1
        idx = len(selected_plans) + 1
        selected_plans.append(
            SelectedTaskPlan(
                rank=idx,
                task_dir_name=f"task_{idx:02d}_{best_prop.slug}",
                proposal=best_prop,
                novelty=assess_by_id[best_prop.feature_id],
                scores=best_scores,
                selected=True,
                decision_reason=(
                    f"Selected rank {idx} (score={best_scores.total_score}, "
                    f"extension_point={best_prop.extension_point})."
                ),
            )
        )

    for prop in remaining:
        nov = assess_by_id[prop.feature_id]
        scores = _score_candidate(
            prop,
            nov,
            weights,
            same_ext_selected_count=ext_counts.get(prop.extension_point, 0),
        )
        rejected_plans.append(
            SelectedTaskPlan(
                rank=0,
                task_dir_name="",
                proposal=prop,
                novelty=nov,
                scores=scores,
                selected=False,
                decision_reason=(
                    f"Not selected in top {target_count} "
                    f"(score={scores.total_score}, penalty={scores.diversity_penalty} "
                    f"for repeated extension_point={prop.extension_point})."
                ),
            )
        )

    return TaskSelectionReport(
        selected_count=len(selected_plans),
        selected_tasks=selected_plans,
        rejected_candidates=rejected_plans,
    )
