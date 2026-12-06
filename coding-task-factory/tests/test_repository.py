"""Unit tests for Stage 1 repository ingestion and Stage 2 AST analysis."""

from __future__ import annotations

from pathlib import Path

import pytest

from task_factory.repository import RepositoryError, ingest_repository
from task_factory.repository_analyzer import analyze_repository


def test_ingest_repository_detects_python_and_pytest(sample_repo: tuple[Path, str]) -> None:
    repo, sha = sample_repo
    info = ingest_repository(repo, expected_base_commit=sha)
    assert info.language == "Python"
    assert info.test_framework == "pytest"
    assert info.base_commit == sha
    assert info.base_commit_verified is True
    assert info.license == "BSD-3-Clause"
    assert info.is_clean is True


def test_ingest_repository_rejects_missing_commit(sample_repo: tuple[Path, str]) -> None:
    repo, _ = sample_repo
    with pytest.raises(RepositoryError):
        ingest_repository(repo, expected_base_commit="0" * 40)


def test_analyze_repository_collects_symbols_and_extension_points(
    sample_repo: tuple[Path, str],
) -> None:
    repo, sha = sample_repo
    info = ingest_repository(repo, expected_base_commit=sha)
    analysis = analyze_repository(info)
    assert "command_dispatch" in analysis.extension_points
    assert "interactive_prompting" in analysis.extension_points
    assert any(tf.path == "tests/test_commands.py" for tf in analysis.test_files)
    assert "Command" in analysis.public_exports
