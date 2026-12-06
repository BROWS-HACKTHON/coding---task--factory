"""Stage 6c: Synthesize solution/reference.patch from an isolated snapshot and emit solve.sh."""

from __future__ import annotations

from pathlib import Path

from task_factory.commit_manager import generate_patch_from_snapshot, isolated_snapshot
from task_factory.feature_blueprints import BLUEPRINTS
from task_factory.models import RepositoryAnalysis, SelectedTaskPlan


def generate_solution(
    plan: SelectedTaskPlan,
    analysis: RepositoryAnalysis,
    templates_dir: Path,
    solution_dir: Path,
    worktree_base: Path,
) -> tuple[Path, Path]:
    """Apply feature synthesis in a clean snapshot at base_commit and capture git diff."""
    solution_dir.mkdir(parents=True, exist_ok=True)
    prop = plan.proposal
    bp = BLUEPRINTS[prop.feature_id]

    snap_dir = worktree_base / f"synth_{plan.task_dir_name}"
    with isolated_snapshot(
        Path(analysis.repo.local_path), snap_dir, analysis.repo.base_commit, keep=False
    ) as snap:
        bp.apply_solution(snap)
        patch_text = generate_patch_from_snapshot(snap)

    if not patch_text.strip():
        raise RuntimeError(f"Generated empty reference patch for {prop.feature_id}.")

    patch_path = solution_dir / "reference.patch"
    patch_path.write_text(patch_text, encoding="utf-8", newline="\n")

    solve_path = solution_dir / "solve.sh"
    solve_text = (templates_dir / "solve.sh.tmpl").read_text(encoding="utf-8")
    solve_path.write_text(solve_text, encoding="utf-8", newline="\n")

    return patch_path, solve_path
