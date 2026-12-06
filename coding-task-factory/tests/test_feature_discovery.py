"""Unit tests for Stage 3 feature discovery and Stage 5 task planning."""

from __future__ import annotations

from pathlib import Path

from task_factory.config import ScoringWeights
from task_factory.feature_discovery import discover_features
from task_factory.novelty_checker import check_novelty
from task_factory.repository import ingest_repository
from task_factory.repository_analyzer import analyze_repository
from task_factory.task_planner import select_tasks


def test_discover_and_select_five_diverse_tasks(sample_repo: tuple[Path, str]) -> None:
    repo, sha = sample_repo
    info = ingest_repository(repo, expected_base_commit=sha)
    analysis = analyze_repository(info)

    proposals = discover_features(analysis, mode="deterministic")
    assert len(proposals) >= 8

    assessments = check_novelty(proposals, analysis, snapshot_path=repo)
    selection = select_tasks(proposals, assessments, ScoringWeights(), target_count=5)

    assert selection.selected_count == 5
    ext_points = [t.proposal.extension_point for t in selection.selected_tasks]
    assert len(set(ext_points)) == 5
    assert len(selection.rejected_candidates) >= 3
