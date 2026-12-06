"""Stage 6 orchestrator: assemble complete Harbor-compatible task packages."""

from __future__ import annotations

from pathlib import Path

from task_factory.commit_manager import safe_rmtree
from task_factory.config import FactoryConfig
from task_factory.environment_generator import generate_environment
from task_factory.instruction_generator import generate_instruction
from task_factory.metadata_generator import generate_metadata
from task_factory.models import (
    GeneratedTaskPackage,
    RepositoryAnalysis,
    SelectedTaskPlan,
)
from task_factory.solution_generator import generate_solution
from task_factory.test_generator import generate_tests


def generate_task_package(
    plan: SelectedTaskPlan,
    cfg: FactoryConfig,
    analysis: RepositoryAnalysis,
    *,
    clean_existing: bool = True,
) -> GeneratedTaskPackage:
    """Create a complete self-contained task package under generated_tasks/."""
    templates_dir = cfg.project_root / "templates"
    task_dir = cfg.generated_tasks_path / plan.task_dir_name
    if clean_existing:
        safe_rmtree(task_dir)
    task_dir.mkdir(parents=True, exist_ok=True)

    instruction_path = generate_instruction(
        plan, analysis, templates_dir, task_dir / "instruction.md"
    )
    task_toml_path = generate_metadata(
        plan, cfg, analysis, templates_dir, task_dir / "task.toml"
    )
    dockerfile_path = generate_environment(
        cfg, analysis, templates_dir, task_dir / "environment"
    )
    patch_path, solve_path = generate_solution(
        plan,
        analysis,
        templates_dir,
        task_dir / "solution",
        cfg.worktree_base_path,
    )
    feature_test_path, f2p_path, p2p_path, test_sh_path, f2p_cnt, p2p_cnt = generate_tests(
        plan, analysis, templates_dir, task_dir / "tests"
    )

    return GeneratedTaskPackage(
        task_id=plan.task_dir_name,
        task_dir=str(task_dir),
        feature_id=plan.proposal.feature_id,
        title=plan.proposal.title,
        base_commit=analysis.repo.base_commit,
        instruction_file=str(instruction_path),
        task_toml_file=str(task_toml_path),
        dockerfile_file=str(dockerfile_path),
        reference_patch_file=str(patch_path),
        solve_script_file=str(solve_path),
        test_script_file=str(test_sh_path),
        feature_test_file=str(feature_test_path),
        fail_to_pass_file=str(f2p_path),
        pass_to_pass_file=str(p2p_path),
        fail_to_pass_count=f2p_cnt,
        pass_to_pass_count=p2p_cnt,
    )


def generate_all_tasks(
    selected_plans: list[SelectedTaskPlan],
    cfg: FactoryConfig,
    analysis: RepositoryAnalysis,
) -> list[GeneratedTaskPackage]:
    """Generate all selected task packages."""
    return [generate_task_package(plan, cfg, analysis) for plan in selected_plans]
