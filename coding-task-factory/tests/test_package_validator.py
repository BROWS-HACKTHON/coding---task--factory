"""Unit tests for Stage 6 task generation and Stage 8 package validation."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

from task_factory.config import load_config
from task_factory.package_validator import validate_package_structure
from task_factory.pipeline import TaskFactoryPipeline


def test_task_generator_and_package_validator(tmp_path: Path) -> None:
    cfg = load_config(output_override=str(tmp_path / "out"))
    cfg.pipeline.generated_tasks_dir = str(tmp_path / "gen_tasks")
    cfg.pipeline.worktree_base = str(tmp_path / "wt")

    pipe = TaskFactoryPipeline(cfg)
    analysis = pipe.stage_inspect()
    _, _, _, selection = pipe.stage_discover(analysis)
    packages = pipe.stage_generate(analysis, selection)

    assert len(packages) == 5
    for pkg in packages:
        task_dir = Path(pkg.task_dir)
        assert (task_dir / "instruction.md").is_file()
        assert (task_dir / "task.toml").is_file()
        assert (task_dir / "environment" / "Dockerfile").is_file()
        assert (task_dir / "solution" / "reference.patch").is_file()
        assert (task_dir / "solution" / "solve.sh").is_file()
        assert (task_dir / "tests" / "test_feature.py").is_file()
        assert (task_dir / "tests" / "fail_to_pass.json").is_file()
        assert (task_dir / "tests" / "pass_to_pass.json").is_file()

        toml_data = tomllib.loads((task_dir / "task.toml").read_text(encoding="utf-8"))
        assert toml_data["metadata"]["base_commit"] == cfg.repository.base_commit
        assert toml_data["metadata"]["license"] == "BSD-3-Clause"

        f2p = json.loads((task_dir / "tests" / "fail_to_pass.json").read_text(encoding="utf-8"))
        assert len(f2p) >= 6

        struct_ok, lint_clean, _, notes = validate_package_structure(
            pkg,
            expected_base_commit=cfg.repository.base_commit,
            source_repo=Path(cfg.repository.local_path),
            worktree_base=cfg.worktree_base_path,
        )
        assert struct_ok, f"{pkg.task_id} failed structure validation: {notes}"
        assert lint_clean, f"{pkg.task_id} failed harbor lint"
