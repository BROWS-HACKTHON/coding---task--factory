"""Unit tests for isolated snapshot and commit management."""

from __future__ import annotations

import subprocess
from pathlib import Path

from task_factory.commit_manager import (
    generate_patch_from_snapshot,
    isolated_snapshot,
    verify_commit_exists,
)


def test_isolated_snapshot_preserves_source_repo(sample_repo: tuple[Path, str], tmp_path: Path) -> None:
    repo, sha = sample_repo
    assert verify_commit_exists(repo, sha) == sha

    snap_dir = tmp_path / "snap"
    with isolated_snapshot(repo, snap_dir, sha, keep=False) as snap:
        assert (snap / "pyproject.toml").exists()
        (snap / "src" / "click" / "core.py").write_text("# modified\n", encoding="utf-8")
        patch = generate_patch_from_snapshot(snap)
        assert "diff --git" in patch

    assert not snap_dir.exists()
    status = subprocess.run(
        ["git", "-C", str(repo), "status", "--porcelain"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    assert status == ""
