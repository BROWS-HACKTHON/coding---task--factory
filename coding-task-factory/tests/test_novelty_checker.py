"""Unit tests for Stage 4 novelty checking and filtering."""

from __future__ import annotations

from pathlib import Path

from task_factory.models import FeatureProposal
from task_factory.novelty_checker import check_novelty
from task_factory.repository import ingest_repository
from task_factory.repository_analyzer import analyze_repository


def test_novelty_checker_filters_bugfix_untestable_existing_and_duplicates(
    sample_repo: tuple[Path, str],
) -> None:
    repo, sha = sample_repo
    info = ingest_repository(repo, expected_base_commit=sha)
    analysis = analyze_repository(info)

    proposals = [
        FeatureProposal(
            feature_id="f-novel",
            title="Retry-Limited Prompts",
            slug="retry",
            extension_point="interactive_prompting",
            problem_statement="Add bounded retries to prompt.",
            expected_behavior="Limit retries via max_retries.",
            proposed_api=["click.prompt(..., max_retries=...)"],
            target_modules=["src/click/termui.py"],
            relevant_existing_tests=["tests/test_commands.py"],
            acceptance_criteria=["Respects max_retries"],
            regression_risks=["Low"],
            estimated_complexity="medium",
            keywords=["max_retries", "prompt"],
        ),
        FeatureProposal(
            feature_id="f-dup",
            title="Bounded Prompt Retries",
            slug="retry_dup",
            extension_point="interactive_prompting",
            problem_statement="Add bounded retries to prompt.",
            expected_behavior="Limit retries via max_retries.",
            proposed_api=["click.prompt(..., max_retries=...)"],
            target_modules=["src/click/termui.py"],
            relevant_existing_tests=["tests/test_commands.py"],
            acceptance_criteria=["Respects max_retries"],
            regression_risks=["Low"],
            estimated_complexity="medium",
            keywords=["max_retries", "prompt"],
        ),
        FeatureProposal(
            feature_id="f-bug",
            title="Fix crash in prompt",
            slug="fix_crash",
            extension_point="interactive_prompting",
            problem_statement="Bug fix only.",
            expected_behavior="Fix crash.",
            proposed_api=["click.prompt"],
            target_modules=["src/click/termui.py"],
            relevant_existing_tests=[],
            acceptance_criteria=["No crash"],
            regression_risks=[],
            estimated_complexity="low",
            is_bug_fix=True,
        ),
        FeatureProposal(
            feature_id="f-vague",
            title="Smart UI",
            slug="vague",
            extension_point="interactive_prompting",
            problem_statement="Be smart.",
            expected_behavior="Auto-adapt.",
            proposed_api=[],
            target_modules=["src/click/termui.py"],
            relevant_existing_tests=[],
            acceptance_criteria=[],
            regression_risks=[],
            estimated_complexity="high",
        ),
    ]

    results = {r.feature_id: r for r in check_novelty(proposals, analysis, snapshot_path=repo)}
    assert results["f-novel"].passed is True
    assert results["f-novel"].status == "novel"
    assert results["f-dup"].passed is False
    assert results["f-dup"].status == "rejected_duplicate"
    assert results["f-bug"].passed is False
    assert results["f-bug"].status == "rejected_bug_fix"
    assert results["f-vague"].passed is False
    assert results["f-vague"].status == "rejected_untestable"
