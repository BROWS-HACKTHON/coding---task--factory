"""Isolated snapshot and commit management without mutating the source repository."""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from task_factory.repository import RepositoryError


def _handle_remove_readonly(func, path, exc_info):  # type: ignore[no-untyped-def]
    os.chmod(path, stat.S_IWRITE)
    func(path)


def safe_rmtree(path: Path) -> None:
    """Remove a directory tree cleanly on Windows (including read-only .git objects)."""
    if path.exists():
        shutil.rmtree(path, onerror=_handle_remove_readonly)


def verify_commit_exists(repo_path: Path, commit: str) -> str:
    """Verify that commit exists in repo_path and return its 40-char SHA."""
    proc = subprocess.run(
        ["git", "-C", str(repo_path), "rev-parse", "--verify", f"{commit}^{{commit}}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RepositoryError(f"Commit {commit!r} not found in {repo_path}: {proc.stderr.strip()}")
    return proc.stdout.strip()


def create_isolated_snapshot(
    source_repo: Path,
    dest_dir: Path,
    base_commit: str,
) -> Path:
    """Clone an isolated local copy at base_commit without altering source_repo."""
    dest_dir = dest_dir.resolve()
    safe_rmtree(dest_dir)
    dest_dir.parent.mkdir(parents=True, exist_ok=True)

    clone_proc = subprocess.run(
        ["git", "clone", "--local", "--no-checkout", str(source_repo), str(dest_dir)],
        capture_output=True,
        text=True,
        check=False,
    )
    if clone_proc.returncode != 0:
        raise RepositoryError(f"Failed to create isolated clone: {clone_proc.stderr.strip()}")

    checkout_proc = subprocess.run(
        ["git", "-C", str(dest_dir), "checkout", "--detach", base_commit],
        capture_output=True,
        text=True,
        check=False,
    )
    if checkout_proc.returncode != 0:
        safe_rmtree(dest_dir)
        raise RepositoryError(
            f"Failed to checkout {base_commit} in snapshot: {checkout_proc.stderr.strip()}"
        )
    return dest_dir


@contextmanager
def isolated_snapshot(
    source_repo: Path,
    dest_dir: Path,
    base_commit: str,
    *,
    keep: bool = False,
) -> Iterator[Path]:
    """Context manager yielding an isolated clean repository snapshot at base_commit."""
    snap = create_isolated_snapshot(source_repo, dest_dir, base_commit)
    try:
        yield snap
    finally:
        if not keep:
            safe_rmtree(snap)


def generate_patch_from_snapshot(snapshot_dir: Path) -> str:
    """Capture staged/unstaged changes (including new files) as a unified git diff."""
    subprocess.run(
        ["git", "-C", str(snapshot_dir), "add", "-N", "."],
        capture_output=True,
        text=True,
        check=True,
    )
    diff_proc = subprocess.run(
        ["git", "-C", str(snapshot_dir), "diff", "--no-color"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return diff_proc.stdout
